"""Пакет orchestrator/doctor -- цена набора тестов против пределов CI и
локального прогона (ADR-0032 п. 6, SPEC 01M6Y44ZPXPQCNYDXQG6FMZPK5,
требование 7).

Три строки `suite-cost:<проект>`: «CI:» — длительность попытки задания
полного набора последней сводки (`suite-cost --record…`) против
`config.SUITE_COST_CI_LIMIT_SEC`; «цель CI:» — та же длительность против
цели `config.SUITE_COST_CI_GOAL_SEC` (поправка 02.12.2026 к ADR-0033, А7;
только при длительности в сводке); «локальный прогон:» — длительность
последней записи «прогон: время» задач проекта против предела профиля.
Цена набора — сигнал, не провал окружения: статусы только `ok`, `warn`,
`skip`; уровень «тревога» заводит алерт `suite.cost`, у строки цели —
`suite.goal`.
"""
import json

from orchestrator import doctor

SOURCE = "suite.cost"
GOAL_SOURCE = "suite.goal"
_LEVEL_TEXT = {"ok": "в норме", "warn": "предупреждение", "alert": "тревога"}


def _alert_message(target: str) -> str:
    # Без чисел и sha: дедуп `raise_alert` держит один открытый алерт на
    # проект, пока Оператор его не подтвердит.
    return (f"цена набора тестов проекта {target} у предела (CI или "
            f"локальный прогон) — строки `suite-cost:{target}` в `doctor`")


def _leveled(conn, target: str, name: str, prefix: str, seconds: float,
             limit, tail: str) -> doctor.Check:
    level = doctor.suite_cost_core.limit_level(seconds, limit)
    detail = (f"{prefix} {seconds:.0f} с из предела {limit} с "
              f"({seconds / limit * 100:.1f} %), {tail} — "
              f"{_LEVEL_TEXT[level]}")
    if level == doctor.suite_cost_core.ALERT:
        doctor.alerts.raise_alert(conn, target, "trigger", SOURCE,
                                  _alert_message(target))
    status = "ok" if level == doctor.suite_cost_core.OK else "warn"
    return doctor.Check(name, status, detail)


def _goal_alert_message(target: str) -> str:
    # Без чисел и sha — по той же причине, что у `_alert_message`.
    return (f"задание CI проекта {target} у цели длительности — строка "
            f"«цель CI:» `suite-cost:{target}` в `doctor`")


def goal_line(seconds: float, tail: str) -> tuple[str, str, str]:
    """(статус, текст, уровень) строки «цель CI:» — без обращения к базе.

    Цель читается в момент вызова, уровень — по точной длительности;
    в тексте длительность округлена, как у строки «CI:».
    """
    goal = doctor.config.SUITE_COST_CI_GOAL_SEC
    level = doctor.suite_cost_core.limit_level(seconds, goal)
    text = (f"цель CI: попытка задания {seconds:.0f} с из цели {goal} с "
            f"({seconds / goal * 100:.1f} %), {tail} — {_LEVEL_TEXT[level]}")
    status = "ok" if level == doctor.suite_cost_core.OK else "warn"
    return status, text, level


def _last_goal_ack(conn, target: str) -> str | None:
    acks = [row["ack_ts"] for row in doctor.store.alerts_older_than(
        conn, doctor._FAR_FUTURE_TS)
        if row["target"] == target and row["kind"] == "trigger"
        and row["source"] == GOAL_SOURCE and row["ack_ts"] is not None]
    return max(acks) if acks else None


def _goal_check(conn, target: str, name: str, seconds: float, tail: str,
                recorded_at: str) -> doctor.Check:
    status, text, level = goal_line(seconds, tail)
    if level == doctor.suite_cost_core.ALERT:
        # В отличие от `suite.cost`, подтверждённое оповещение цели держит
        # ту же сводку: новое — только по сводке, записанной после самого
        # позднего подтверждения (SPEC 01M91C9YZW42VCKZB0W1KGMWJ5, тр. 4).
        last_ack = _last_goal_ack(conn, target)
        if last_ack is None or recorded_at > last_ack:
            doctor.alerts.raise_alert(conn, target, "trigger", GOAL_SOURCE,
                                      _goal_alert_message(target))
    return doctor.Check(name, status, text)


def _ci_line(conn, target: str, name: str) -> tuple[doctor.Check, tuple | None]:
    """Строка «CI:» и (длительность, хвост, `recorded_at`) последней сводки
    для строки цели; None — длительности нет, строки цели не будет."""
    rows = doctor.store.suite_costs(conn, target)
    if not rows:
        return doctor.Check(name, "skip",
                            "CI: сводок цены набора нет — `artel.py "
                            "suite-cost --record-latest` запишет"), None
    row = rows[0]
    job = json.loads(row["summary"]).get("job_seconds")
    if not isinstance(job, (int, float)):
        return doctor.Check(name, "skip", f"CI: у сводки {row['sha'][:12]} "
                                          f"нет длительности попытки"), None
    tail = (f"сводка {row['sha'][:12]}, возраст "
            f"{doctor.suite_cost_core.age_text(row['recorded_at'])}")
    if row["reason"]:
        tail += f", отчёта junit нет: {row['reason']}"
    check = _leveled(conn, target, name, "CI: попытка задания",
                     float(job), doctor.config.SUITE_COST_CI_LIMIT_SEC, tail)
    return check, (float(job), tail, row["recorded_at"])


def _local_line(conn, target: str, name: str, rows: list) -> doctor.Check:
    if not rows:
        return doctor.Check(name, "skip",
                            "локальный прогон: записей «прогон: время» задач "
                            "проекта нет")
    row = max(rows, key=lambda r: (r["ts"] or "", r["id"]))
    try:
        seconds = json.loads(row["detail"]).get("duration_seconds")
    except (TypeError, ValueError, AttributeError):
        seconds = None
    if not isinstance(seconds, (int, float)) or isinstance(seconds, bool):
        return doctor.Check(name, "skip",
                            f"локальный прогон: в записи задачи "
                            f"{row['task_id']} нет duration_seconds")
    try:
        limit, source = doctor.project_profile.full_suite_limit(target)
    except doctor.targets.TargetsError as exc:
        return doctor.Check(name, "skip", f"локальный прогон: предел не "
                                          f"определён — {exc}")
    tail = (f"источник предела: {source}, задача {row['task_id']}, возраст "
            f"{doctor.suite_cost_core.age_text(row['ts'])}")
    return _leveled(conn, target, name, "локальный прогон:", float(seconds),
                    limit, tail)


def check_suite_cost(conn) -> list[doctor.Check]:
    steps = doctor.store.steps_of_action(
        conn, doctor.acceptance.SUITE_DURATION_ACTION)
    task_targets = {task["id"]: task["target"]
                    for task in doctor.store.all_tasks(conn)}
    local = {}
    for row in steps:
        if row["task_id"] in task_targets:
            local.setdefault(task_targets[row["task_id"]], []).append(row)
    projects = sorted(set(local) | set(doctor.store.suite_cost_targets(conn)))
    checks = []
    for target in projects:
        name = f"suite-cost:{target}"
        ci, goal_input = _ci_line(conn, target, name)
        checks.append(ci)
        if goal_input is not None:
            checks.append(_goal_check(conn, target, name, *goal_input))
        checks.append(_local_line(conn, target, name, local.get(target, [])))
    return checks
