"""Окончательный цвет CI main после слияния задачи пульта (SPEC
01M91HJWSKEQRK9F21A8Q7N3ZY).

Гейт мержа читает цвет новой головы main один раз и ждать исхода внутри
`approve` не вправе (ADR-0031 п.6): `record_merge` заводит строку
`merge_ci_watch` на sha слияния, а `settle` — из цикла `auto` и надзора
эпика — доводит её до окончательного цвета. Частоту чтений держит таблица
(`last_read_at`), не процесс: несколько циклов `auto` на машине читают
каждый sha не чаще раза в `READ_INTERVAL_SEC`.
"""
from datetime import datetime, timedelta, timezone

from . import alerts, ci, config, store

PENDING_ACTION = "CI main после мержа: ждёт окончательного цвета"
GREEN_ACTION = "CI main после мержа: зелёный"
NOT_GREEN_ACTION = "CI main после мержа: не зелёный"
ACTOR = "orchestrator"
ALERT_SOURCE = "merge.main_ci"
ALERT_MESSAGE = ("CI main после слияния не зелёный или не окончательный — "
                 "разбор по записи «CI main после мержа: не зелёный» в "
                 "журнале задачи; подтверди alert-ack с решением")
FAILURE_MESSAGE = ("доведение цвета CI main после слияния не выполнено — "
                   "разбор по журналу процесса; ожидающие строки "
                   "merge_ci_watch не читаются")
MIN_AGE_SEC = 300
READ_INTERVAL_SEC = 90
FINAL_LIMIT_SEC = 1800
LATE_READS = 2

EMPTY_HEAD_DETAIL = "голова main после мержа не определена"
_TIME_FORMAT = "%Y-%m-%d %H:%M:%SZ"


def verdict(kind: str, age_sec: int, late_reads: int) -> str | None:
    """Исход чтения: «green»/«red» — окончательный цвет; `None` — ждать;
    «late» — предел прошёл, но чтений после него ещё мало; «timeout» —
    цвет не окончательный и после `LATE_READS` поздних чтений."""
    if kind == ci.MAIN_GREEN:
        return "green"
    if kind == ci.MAIN_RED:
        return "red"
    if age_sec < FINAL_LIMIT_SEC:
        return None
    if late_reads + 1 >= LATE_READS:
        return "timeout"
    return "late"


def final_detail(sha: str, verdict: str, note: str) -> str:
    if verdict == "green":
        return f"{sha}: {note}"
    if verdict == "red":
        return f"{sha}: красный — {note}"
    return (f"{sha}: не окончательный за {FINAL_LIMIT_SEC // 60} мин "
            f"после двух чтений — {note}")


def read_colour(sha: str) -> ci.MainLineStatus:
    """Цвет CI main от `sha` слияния; сбой чтения — исход «неизвестен»,
    его дочитает следующий интервал."""
    try:
        return ci.main_line_status(sha)
    except Exception as exc:
        return ci.MainLineStatus(ci.MAIN_UNKNOWN, sha, [], [], "", str(exc))


def _raise_incident(conn) -> None:
    alerts.raise_alert(conn, config.DEFAULT_TARGET, "incident", ALERT_SOURCE,
                       ALERT_MESSAGE)


def record_merge(conn, task_id: str, sha: str) -> None:
    """Строка наблюдения за sha слияния задачи; пустой sha доводить нечем —
    сразу не зелёный исход и алерт."""
    if not sha:
        store.journal(conn, task_id, ACTOR, NOT_GREEN_ACTION, EMPTY_HEAD_DETAIL)
        _raise_incident(conn)
        return
    store.merge_ci_watch_add(conn, task_id, sha, ACTOR, PENDING_ACTION, sha)


def _parse(stamp: str) -> datetime:
    return datetime.strptime(stamp, _TIME_FORMAT).replace(tzinfo=timezone.utc)


def _format(moment: datetime) -> str:
    return moment.strftime(_TIME_FORMAT)


def settle(conn) -> list[str]:
    """Доводит строки, годные к чтению; перечень «<task_id> <действие>»
    исходов, записанных этим вызовом. Сбой не роняет вызывающий цикл:
    `warning` и следующая попытка через интервал."""
    finished = []
    try:
        now_ts = store.now()
        moment = _parse(now_ts)
        due = store.merge_ci_due(
            conn, now_ts,
            _format(moment - timedelta(seconds=MIN_AGE_SEC)),
            _format(moment - timedelta(seconds=READ_INTERVAL_SEC)))
        for row in due:
            sha = row["sha"]
            status = read_colour(sha)
            age = int((moment - _parse(row["recorded_at"])).total_seconds())
            outcome = verdict(status.kind, age, row["late_reads"])
            if outcome is None:
                continue
            if outcome == "late":
                store.merge_ci_late(conn, sha)
                continue
            action = GREEN_ACTION if outcome == "green" else NOT_GREEN_ACTION
            if not store.merge_ci_finish(conn, sha, outcome, ACTOR, action,
                                         final_detail(sha, outcome,
                                                      status.note)):
                continue
            finished.append(f"{row['task_id']} {action}")
            if outcome != "green":
                _raise_incident(conn)
    except Exception as exc:
        try:
            alerts.raise_alert(conn, config.DEFAULT_TARGET, "warning",
                               ALERT_SOURCE,
                               f"{FAILURE_MESSAGE}: {type(exc).__name__}")
        except Exception:
            pass
    return finished
