"""Пакет orchestrator/doctor -- разрозненные проверки: бэкап, счётчики, base-branch, срок токена хостинга.

Коллаборанты читаются лениво через фасад doctor (см. докстринг
orchestrator/doctor/__init__.py) -- не импортируются напрямую.
"""
import datetime
import os
import time

from orchestrator import doctor


# --- прочие проверки (требование 9) --------------------------------------

def check_backup_age(conn) -> doctor.Check:
    """Деградировано до информационной строки (SPEC T049, требование 6;
    легализовано ADR-0005 п.3: отдельный бэкап `.artel/` не ведётся —
    сохранность определяется уровнем target'а, не бэкапом пульта).
    Больше не заводит `incident`: маркер, если Оператор всё же его ведёт
    по своей воле, остаётся диагностической строкой, не гейтом. Любой
    открытый алерт этого источника, заведённый ДО этой правки,
    авто-ack'ается — условие, которое его подняло, снято настоящей
    задачей, не наблюдением doctor.
    """
    doctor._auto_ack_gone(conn, "doctor.backup_age", lambda _msg: False)
    marker = doctor.config.BACKUP_MARKER
    if not marker.exists():
        return doctor.Check("backup-age", "ok",
                     "бэкап .artel/ отдельно не ведётся (ADR-0005 п.3) — "
                     "информационно, не гейт")
    age_days = (time.time() - marker.stat().st_mtime) / 86400
    return doctor.Check("backup-age", "ok",
                 f"маркер найден, {age_days:.1f} дн. назад — информационно "
                 f"(ADR-0005 п.3, бэкап .artel/ не обязателен)")


def check_pending_notes() -> doctor.Check:
    """Требование 6 SPEC 01M1VBEHTDYPK3E4RRFHWYYYW3: заметки `note`,
    удержанные из-за сетевого отказа push либо исчерпания повторов
    non-fast-forward (`notes.pending_notes()`), — предупреждение, пока
    Оператор/следующий вызов `note`/`note --flush` не допушит их."""
    pending = doctor.notes.pending_notes()
    if not pending:
        return doctor.Check("pending-notes", "ok", "нет удержанных заметок note")
    return doctor.Check("pending-notes", "warn",
                 f"{len(pending)} удержанных заметок note — "
                 f"artel.py note --flush отправит их в origin")


BACKLOG_TASK_ROWS_CHECK = "backlog-task-rows"
_FLUSH_COMMAND = "artel.py note --flush"


def _set_state_command(task_id: str, text: str) -> str:
    return f'artel.py note --set-state "в задаче {task_id}" --text "{text}"'


def _backlog_finding(table: str, line: str, task_id: str, info: dict | None,
                     rows: list, pending: list) -> dict | None:
    """Расхождение строки «в задаче» (SPEC 01M8MXC9Q0BZDRSMPPKQQ31A9N,
    требования 3-5); `None` — задача живая."""
    if info is None:
        kind = "absent"
    elif info["state"] == "done":
        kind = "done"
    elif info["state"] == "killed":
        kind = "divided" if info.get("divided") else "killed"
    else:
        return None
    key = f"в задаче {task_id}"
    # Ключ ищется так, как его ищет `note --set-state`: подстрокой полной
    # строки среди всех строк трёх таблиц, не только строк «в задаче».
    matches = sum(1 for _table, other in rows if key in other)
    held = any(record.get("kind") == "set-state" and record.get("key")
               and record["key"] in line for record in pending)
    if held:
        command = _FLUSH_COMMAND
    elif kind == "done" and matches < 2:
        command = _set_state_command(task_id, f"закрыто {task_id}")
    elif kind == "killed" and matches < 2:
        command = _set_state_command(task_id, "открыто")
    else:
        command = None
    return {"table": table, "row": doctor.notes.row_text(line),
            "task_id": task_id, "kind": kind, "command": command,
            "ambiguous": matches >= 2, "parts": (info or {}).get("parts") or [],
            "matches": matches, "held": held}


def _backlog_finding_text(finding: dict) -> str:
    kind, task_id = finding["kind"], finding["task_id"]
    if kind == "done":
        what = "задача в done"
    elif kind == "killed":
        what = "задача в killed"
    elif kind == "divided":
        what = "задача поделена на " + ", ".join(
            f"{part_id} ({state})" for part_id, state in finding["parts"])
    else:
        what = "задачи нет в базе"
    notes = [what]
    if finding["ambiguous"]:
        notes.append(f"ключ «в задаче {task_id}» неоднозначен (строк с ним: "
                     f"{finding['matches']}) — правь строку вручную")
    if finding["held"]:
        notes.append(f"удержана запись состояния — сначала {_FLUSH_COMMAND}")
    elif finding["command"] is not None:
        notes.append(f"исправить: {finding['command']}")
    return (f"{finding['table']}: «{finding['row']}» — {task_id}: "
            + "; ".join(notes))


def backlog_task_rows_verdict(text: str, tasks: dict, pending: list) -> dict:
    """Правило строки `backlog-task-rows` от текста `docs/backlog.md`,
    сведений о задачах (id -> `state`/`divided`/`parts`) и удержанных
    записей `note` (форма `notes.pending_notes()`)."""
    rows = doctor.notes.table_rows(text)
    count, findings = 0, []
    for table, line in rows:
        task_id = doctor.notes.task_row_id(line)
        if task_id is None:
            continue
        count += 1
        finding = _backlog_finding(table, line, task_id, tasks.get(task_id),
                                   rows, pending)
        if finding is not None:
            findings.append(finding)
    if not findings:
        return {"status": "ok", "findings": [],
                "detail": f"строк «в задаче»: {count}, расхождений с базой нет"}
    detail = (f"{len(findings)} строк «в задаче» с задачей в done/killed или "
              f"без задачи в базе (из {count}): "
              + "; ".join(f"[{n}] {_backlog_finding_text(f)}"
                          for n, f in enumerate(findings, 1)))
    public = ("table", "row", "task_id", "kind", "command", "ambiguous")
    return {"status": "warn", "detail": detail,
            "findings": [{key: f[key] for key in public} for f in findings]}


def _backlog_tasks(conn) -> dict:
    """Сведения о задачах БД для правила: состояние, признак деления и
    части поделённой задачи по `parent_task_id`."""
    rows = doctor.store.all_tasks(conn)
    parts: dict = {}
    for row in rows:
        if row["parent_task_id"]:
            parts.setdefault(row["parent_task_id"], []).append(
                [row["id"], row["state"]])
    return {row["id"]: {
        "state": row["state"],
        "divided": row["closed_as"] == doctor.store.CLOSED_AS_DIVIDED,
        "parts": parts.get(row["id"], [])} for row in rows}


def check_backlog_task_rows(conn) -> doctor.Check:
    """Строки `docs/backlog.md` «в задаче <id>», чья задача в `done`/`killed`
    или отсутствует в базе (SPEC 01M8MXC9Q0BZDRSMPPKQQ31A9N). Документ — из
    вершины `origin/main`, известной клону артели: без сети и без записи,
    под `--fix` тот же вызов."""
    try:
        text, reason = doctor.notes.known_origin_backlog()
    except Exception as exc:  # строка диагностическая — перечень не роняет
        text, reason = None, f"чтение не удалось: {exc}"
    if text is None:
        return doctor.Check(BACKLOG_TASK_ROWS_CHECK, "skip",
                            f"{doctor.notes.BACKLOG_REL} не прочитан: {reason}")
    result = backlog_task_rows_verdict(text, _backlog_tasks(conn),
                                       doctor.notes.pending_notes())
    return doctor.Check(BACKLOG_TASK_ROWS_CHECK, result["status"], result["detail"])


def check_task_counters(conn) -> doctor.Check:
    """Контур счётчика номеров задач — замороженный legacy (SPEC T094,
    требование 6; ADR-0005 п.5 правки этой же задачи): генератором id
    стал ULID (`orchestrator/idgen.py`), `cmd_new` больше не расходует
    `store.next_task_number` ни для одного target — коллизия номеров,
    которую эта проверка когда-то ловила, для ULID структурно не
    существует. Сверка деградирована до информационной (AC-7): статус
    никогда не `fail`, алерт `doctor.task_counter` не заводится — только
    дословная формулировка «счётчик не движется» в detail.

    Полное удаление самого контура (`task_counters`, `seed_task_counters`,
    `next_task_number`/`peek_task_number`) — отдельная мелочь после M1
    (SPEC «Не входит»); эта функция лишь перестаёт его блокирующе
    сверять. Прежний incident-алерт мог остаться открытым от прогона
    до этой задачи — авто-ack безусловно закрывает его (условие
    «ещё живо» теперь всегда `False`).
    """
    try:
        declared = doctor.targets.load()
    except doctor.targets.TargetsError:
        declared = {}
    checked_targets = ({doctor.config.DEFAULT_TARGET} | doctor.store.counter_targets(conn)
                       | set(declared))
    for target in sorted(checked_targets):
        doctor._auto_ack_gone(conn, "doctor.task_counter", lambda _msg: False,
                      target=target)
    return doctor.Check("task-counters", "ok",
                 "счётчик номеров задач заморожен как legacy (ULID — "
                 "основной генератор, SPEC T094) — счётчик не движется")


def gh_env(name: str, entry: dict) -> tuple[dict | None, str | None]:
    """(окружение, отказ) прямого вызова `gh` проекта `name`: `None`
    окружения — окружение процесса, прежняя авторизация (артель, запись
    без `token_slot`); иначе — с `GH_TOKEN` слота проекта."""
    token, refusal = doctor.gitcmd.hosting_token(name, entry)
    if refusal is not None or token is None:
        return None, refusal
    return dict(os.environ, GH_TOKEN=token), None


def check_base_branch(name: str, entry: dict) -> doctor.Check:
    """Сверка базовой ветки/merge-политики — по возможностям forge, иначе
    честный skip с причиной (SPEC требование 9 явно это допускает).
    Единая логика для ЛЮБОГО объявленного target, включая артель (A7,
    требование 2, AC-2).

    `gh` внешнего проекта — с токеном слота `token_slot` его записи
    (`gh_env`, SPEC 01M545EDTHS47HSB59AKC1EZ9C, требование 1).

    Реализация хостинга — из реестра `forge` по полю `forge` записи (SPEC
    01M5WCXBR9K8CN586W1AP3ZN6Q, требование 1): у реализации со сведениями
    проекта (`project_info`) база сверяется с её `default_branch`, у
    реализации без них — прежним `gh repo view`."""
    implementation = _forge_implementation(entry)
    if implementation is None:
        return doctor.Check("base-branch", "skip",
                     f"forge {entry.get('forge')} — сверка не реализована")
    if hasattr(implementation, "project_info"):
        return _base_branch_by_project_info(name, entry)
    gh = doctor.shutil.which("gh")
    if gh is None:
        return doctor.Check("base-branch", "skip", "gh CLI не найден — сверка пропущена")
    env, refusal = gh_env(name, entry)
    if refusal is not None:
        return doctor.Check("base-branch", "skip", refusal)
    try:
        res = doctor.subprocess.run(
            ["gh", "repo", "view", entry["url"], "--json", "defaultBranchRef",
             "-q", ".defaultBranchRef.name"],
            capture_output=True, text=True, timeout=doctor.config.GH_TIMEOUT_SEC,
            env=env)
    except (OSError, doctor.subprocess.TimeoutExpired) as exc:
        return doctor.Check("base-branch", "skip", f"gh не ответил: {exc}")
    if res.returncode != 0:
        return doctor.Check("base-branch", "skip",
                     f"gh repo view отказал: {res.stderr.strip()[:200]}")
    remote_base = res.stdout.strip()
    if not remote_base:
        return doctor.Check("base-branch", "skip", "gh не вернул defaultBranchRef")
    if remote_base != entry["base"]:
        return doctor.Check("base-branch", "warn",
                     f"targets.yaml base={entry['base']!r}, у форджа "
                     f"{remote_base!r}")
    return doctor.Check("base-branch", "ok", f"база сходится: {remote_base}")


def _forge_implementation(entry: dict):
    """Реализация хостинга записи из реестра `forge`; `None` — значения
    поля `forge` в реестре нет."""
    return doctor.forge.IMPLEMENTATIONS.get(entry.get("forge"))


def _base_branch_by_project_info(name: str, entry: dict) -> doctor.Check:
    """Сверка базы записи с `default_branch` проекта у хостинга; причина
    адаптера (нет токена, ошибка HTTP, сеть, адрес) — `skip` с ней."""
    info = doctor.forge.project_info(name)
    if info.reason:
        return doctor.Check("base-branch", "skip",
                            f"сверка базы пропущена: {info.reason}")
    if not info.default_branch:
        return doctor.Check("base-branch", "skip",
                            "хостинг не вернул ветку проекта по умолчанию")
    if info.default_branch != entry.get("base"):
        return doctor.Check("base-branch", "warn",
                            f"targets.yaml base={entry.get('base')!r}, у форджа "
                            f"{info.default_branch!r}")
    return doctor.Check("base-branch", "ok", f"база сходится: {info.default_branch}")


def check_token_expiry(conn, name: str, entry: dict) -> doctor.Check | None:
    """Строка `token-expiry-<проект>` — срок токена хостинга (SPEC
    01M5WCXBR9K8CN586W1AP3ZN6Q, требование 2); `None` — у реализации
    хостинга записи срока токена нет, строки нет вовсе.

    Срок через `TOKEN_EXPIRY_WARN_DAYS` дней реализации или раньше —
    `warn`. Токен без срока — информационная строка, пока задач проекта в
    БД пульта (кроме `killed`) меньше `TOKEN_NO_EXPIRY_TASKS_WARN`, затем
    `warn`: бессрочный токен с правом записи — тем больший риск, чем
    больше проект ведётся пультом. Нет токена или запрос не удался —
    `skip` с причиной адаптера (Н-4 родительской задачи): строка
    диагностическая и не должна краснеть от сети."""
    implementation = _forge_implementation(entry)
    if not hasattr(implementation, "token_expiry"):
        return None
    check_name = f"token-expiry-{name}"
    expiry = doctor.forge.token_expiry(name)
    if expiry.reason:
        return doctor.Check(check_name, "skip",
                            f"проект {name}: срок токена не прочитан — {expiry.reason}")
    if expiry.expires_at is None:
        tasks = sum(1 for row in doctor.store.project_tasks(conn, name)
                    if row["state"] != "killed")
        limit = implementation.TOKEN_NO_EXPIRY_TASKS_WARN
        status = "warn" if tasks >= limit else "ok"
        return doctor.Check(check_name, status,
                            f"проект {name}: токен без срока; задач проекта "
                            f"{tasks} (порог {limit}) — бессрочный токен "
                            f"стоит заменить токеном со сроком")
    days = (expiry.expires_at - datetime.date.today()).days
    limit = implementation.TOKEN_EXPIRY_WARN_DAYS
    if days < 0:
        return doctor.Check(check_name, "warn",
                            f"проект {name}: срок токена истёк "
                            f"{expiry.expires_at.isoformat()}")
    if days <= limit:
        return doctor.Check(check_name, "warn",
                            f"проект {name}: токен истекает "
                            f"{expiry.expires_at.isoformat()}, через {days} дн. "
                            f"(порог {limit}) — выпусти новый")
    return doctor.Check(check_name, "ok",
                        f"проект {name}: токен действует до "
                        f"{expiry.expires_at.isoformat()}, через {days} дн.")
