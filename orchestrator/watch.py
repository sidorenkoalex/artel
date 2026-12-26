"""Команда `watch`: дозор событий журнала для сессии Оператора (SPEC
01M1VBEKRN0GA029J98S0K2DAQ).

Заменяет внерепозиторные сценарии сессии (`watch_tasks.py`,
`watch_spec_gate.py`, docs/operator-session.md, «Возобновление сессии»,
п.4): то же чтение БД, что и у остального CLI (`store.db()`), без
lease, без записи в `steps`/`alerts`, без мутации `tasks.state` —
только печать потока новых записей журнала выбранных задач, начиная с
момента запуска. Режим `--observation` дополнительно записывает связь
наблюдения в том же цикле опроса.

Монолит — один модуль на разбор argv, выборку задач, опрос и печать
(решение Оператора 06.09, SPEC «Оценка объёма»): резать нечего — ни
поток без фильтров, ни фильтры без потока не дают наблюдаемого
поведения ТЗ по отдельности. `cmd_watch(argv)` — единственная точка
входа, разбирает сырой argv сама, тем же приёмом ручного разбора, что
и остальные команды `artel.py` (`_tz_arg`/`_k_arg`/`_reason_arg`).
"""
import re
import os
import socket
import subprocess
import sys
import time
import unicodedata
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

from . import (agent_log, ci, config, fsm, gitcmd, mr_sync, session, spend,
               store, verify, workspace)
from .advance_gates import refusal_classes
from .providers.claude import TOOL_CALL_LINE_PREFIX

_SELECTOR_FLAGS = ("--tasks", "--mine", "--all", "--observation")
_EVENT_CLASSES = {"transitions", "refusals", "gates", "steps", "budget",
                  "alerts", "stops", "ci", "pytest"}
_DEFAULT_EVENTS = ("transitions", "refusals", "gates", "steps", "stops", "ci",
                   "pytest")
# `awaiting_human` (SPEC 01M5XZ9Z68V75VXF5Z66C708T4, требование 10) —
# остановка, о которой Оператору надо знать: MR ждёт людей проекта.
_GATE_STATES = ("spec_gate", "acceptance", "merge_gate", fsm.AWAITING_HUMAN,
                "escalated")
_GATE_ACTIONS = tuple(f"state -> {state}" for state in _GATE_STATES)
_TERMINAL_STATES = fsm.TERMINAL_STATES

# Действие журнала остановки цикла `auto` (`auto.auto_stop`, `orchestrator/
# auto.py:421`) — любой `actor`, любая причина (SPEC 01M290PP4KBTG1KYS1PWKQJH6T,
# требование 1, AC-2).
_AUTO_STOP_ACTION = "auto остановлен"
# Префикс действия журнала статуса CI ветки — покрывает и
# `fsm.VERIFYING_STATUS_ACTION` ("статус CI ветки (verifying)"), и
# "статус CI ветки (ре-ран)" `fsm_merge_gate.py` (требование 1, AC-3);
# вердикт «не зелёный» решает `ci.verifying_is_red` по тексту detail —
# та же подстрока, которой сам `ci.py` помечает красный исход что в
# `verifying_status`, что в `branch_status`, переиспользуется, а не
# копируется заново.
_CI_STATUS_ACTION_PREFIX = "статус CI ветки"
# Сводки прогонов тестов шага — класс `pytest` с общим бюджетом строк задачи
# (SPEC 01M5ENWTDD8NP9SMPFX3JN08J9, требование 4).
_TEST_RUN_ACTIONS = (agent_log.PYTEST_RUN_ACTION, agent_log.VITEST_RUN_ACTION)

# Отказы предварительного advance подкласса «роль ещё не закончила» (SPEC
# 01M290PP4KBTG1KYS1PWKQJH6T, требование 5) — из единого перечня классов
# отказов (SPEC 01M446WEVJXARR5CDED8RE9CCR, требование 1). Артефакт роли
# просто ещё не готов — не событие, которое Оператору нужно видеть в
# дозоре наравне с настоящими отказами.
_PRE_ADVANCE_REFUSAL_ACTIONS = refusal_classes.ROLE_NOT_FINISHED_REFUSAL_ACTIONS

# Ход живого шага роли (SPEC 01M446X1B7FB8JDMYFP5APWTVE, требования 3-7).
# Живой шаг — последняя «agent run started» задачи без более поздней
# записи завершения; строки хода печатает сам дозор actor'ом `watch`, в
# журнал они не пишутся.
_STEP_START_ACTION = "agent run started"
_STEP_END_ACTIONS = ("agent run finished", "agent run TIMEOUT",
                     "agent run FAILED")
_WATCH_ACTOR = "watch"
_PROGRESS_ACTION = "ход шага"
_WARNING_ACTION = "предупреждение"
_TS_FORMAT = "%Y-%m-%d %H:%M:%SZ"
# Путь лога в detail «agent run started» (`runner.py`): «…, лог: <path>,
# промпт: <path>, …».
_STEP_LOG_RE = re.compile(r"лог: (.+?)(?:, промпт: |$)")
# События начисления стоимости шага для строки предупреждения 80 %
# конверта эпика (SPEC 01M5TBCY7WTN121S136XP2C6SR, требование 4): LOST,
# UNKNOWN и UNCHARGED денег в потраченное не вносят.
_CHARGE_ACTIONS = (spend.KNOWN_COST_JOURNAL_ACTION, "agent cost PARTIAL",
                   "agent cost ESTIMATED")
_LAST_CALLS = 3
_CALL_CHARS = 40
_PROGRESS_LINE_CHARS = 240
# Хвост лога шага, в котором ищутся последние вызовы инструментов: лог
# 45-минутного шага бывает в мегабайты, а нужны три последние строки.
_LOG_TAIL_BYTES = 64 * 1024
_LINES_WINDOW_SEC = 3600
# Зависший `osascript` не должен останавливать опрос дозора.
_NOTIFY_TIMEOUT_SEC = 10


def _flag_value(argv: list, flag: str) -> str | None:
    """Значение флага `<flag> <value>` — тем же приёмом, что
    `artel._tz_arg`/`artel._reason_arg`: флаг без значения последним
    аргументом — именованный отказ, не `IndexError`."""
    if flag not in argv:
        return None
    idx = argv.index(flag)
    if idx + 1 >= len(argv):
        sys.exit(f"{flag} требует значение следующим аргументом.")
    return argv[idx + 1]


def _split_csv(value: str) -> list:
    return [item for item in value.split(",") if item]


def _parse_event_set(raw: str, flag: str) -> set:
    """Множество классов из `<flag> a,b,c` — общий разбор/валидация для
    `--events` и `--exit-on` (SPEC 01M290PP4KBTG1KYS1PWKQJH6T, требования
    1/4): неизвестный класс — именованный отказ, перечисляющий ВСЕ
    доступные классы (AC-1), не только сам неизвестный."""
    classes = set(_split_csv(raw))
    unknown = classes - _EVENT_CLASSES
    if unknown:
        sys.exit(f"watch: неизвестные классы событий у {flag}: "
                 f"{', '.join(sorted(unknown))} (доступны: "
                 f"{', '.join(sorted(_EVENT_CLASSES))})")
    return classes


def _parse_args(argv: list) -> dict:
    """Разбор и валидация argv — БЕЗ единого обращения к БД (AC-1):
    счётчик селекторов `--tasks`/`--mine`/`--all` проверяется первым
    действием, до разбора значений остальных флагов."""
    present = [flag for flag in _SELECTOR_FLAGS if flag in argv]
    if len(present) != 1:
        sys.exit(
            "watch: нужен ровно один селектор — --tasks <id>[,<id>...], "
            "--mine, --all либо --observation <ID>")
    if "--observation" in argv:
        incompatible = [flag for flag in ("--once", "--exit-on", "--until")
                        if flag in argv]
        if incompatible:
            sys.exit("watch --observation: несовместимые флаги "
                     f"{', '.join(incompatible)}; завершайте дозор через observe stop")

    events_raw = _flag_value(argv, "--events")
    events = _parse_event_set(events_raw, "--events") if events_raw is not None \
        else set(_DEFAULT_EVENTS) | ({"alerts"} if "--observation" in argv else set())

    interval_raw = _flag_value(argv, "--interval")
    if interval_raw is None:
        interval = float(config.OBSERVATION_HEARTBEAT_PERIOD)
    else:
        try:
            interval = float(interval_raw)
        except ValueError:
            sys.exit(f"--interval требует число, получено {interval_raw!r}.")
    if interval <= 0 or ("--observation" in argv and
                         interval > config.OBSERVATION_HEARTBEAT_PERIOD):
        sys.exit("watch: interval должен быть положительным и не больше периода heartbeat")

    exit_on_raw = _flag_value(argv, "--exit-on")
    once = "--once" in argv
    if once and exit_on_raw is not None:
        sys.exit("watch: --once и --exit-on взаимоисключающие — выбери один")
    if once:
        exit_on = set(_DEFAULT_EVENTS)
    elif exit_on_raw is not None:
        exit_on = _parse_event_set(exit_on_raw, "--exit-on")
    else:
        exit_on = None

    tasks_raw = _flag_value(argv, "--tasks")
    return {
        "tasks": _split_csv(tasks_raw) if tasks_raw is not None else None,
        "observation": _flag_value(argv, "--observation"),
        "mine": "--mine" in argv,
        "all": "--all" in argv,
        "events": events,
        "interval": interval,
        "until": _flag_value(argv, "--until"),
        "exit_on": exit_on,
        "notify": "--notify" in argv,
        "takeover": "--takeover" in argv,
    }


def _owner_session_id(conn, task_id: str) -> str | None:
    """Identity владельца задачи для `--mine` (AC-4): `session_id`
    ПОСЛЕДНЕЙ (по возрастанию id) записи `actor="lease"` (взят/перехвачен)
    этой задачи; такой записи нет ни одной — `session_id` записи
    `created`; нет и её — задача ничья (`None`)."""
    steps = store.task_steps(conn, task_id)
    for row in reversed(steps):
        if row["actor"] == "lease" and row["action"] in (
                "lease взят", "lease перехвачен"):
            return row["session_id"]
    for row in steps:
        if row["action"] == "created":
            return row["session_id"]
    return None


def _select_tasks(conn, opts: dict, session_id: str) -> list:
    if opts["observation"] is not None:
        return store.observation_tasks(conn, opts["observation"])
    if opts["tasks"] is not None:
        return list(opts["tasks"])
    if opts["mine"]:
        return [row["id"] for row in store.all_tasks(conn)
                if _owner_session_id(conn, row["id"]) == session_id]
    return [row["id"] for row in store.all_tasks(conn)
            if row["state"] not in _TERMINAL_STATES]


def _print_state(row) -> None:
    """Строка смены состояния `STATE=…`; у задачи, перешедшей в
    `awaiting_human`, — ещё строка со ссылкой на MR из БД (SPEC
    01M5XZ9Z68V75VXF5Z66C708T4, требование 16)."""
    print(f"STATE={row['state']}", flush=True)
    if row["state"] == fsm.AWAITING_HUMAN:
        mr = store.mr_link_text(row) or "ссылки на MR в БД нет"
        print(f"{safe_text(row['id'])}  {fsm.AWAITING_HUMAN} — ждёт людей "
              f"проекта: {safe_text(mr)}", flush=True)


def _matches_class(action: str, detail: str, events: set) -> bool:
    if "transitions" in events and action.startswith("state -> "):
        return True
    # Смена итога сверки MR задачи в `awaiting_human` (SPEC
    # 01M6AB4VE2R0Q2V5D4MMJGNGH7, требование 6) — событие класса `gates`:
    # повтор того же итога записью смены не бывает.
    # Вход в ожидание ручной проверки (SPEC 01M6F3DKM3KB2JYMD0J50YRBPE,
    # требование 2) — тоже ожидание Оператора: одна запись на визит и голову.
    if "gates" in events and (action in _GATE_ACTIONS
                              or action == mr_sync.OUTCOME_CHANGED_ACTION
                              or action == verify.WAIT_ACTION
                              or action in {"пересмотр открыт", "пересмотр решён"}):
        return True
    if ("refusals" in events and action.startswith(store.REFUSAL_ACTION_PREFIX)
            and action not in _PRE_ADVANCE_REFUSAL_ACTIONS):
        return True
    if "steps" in events and action.startswith("agent run"):
        return True
    if "budget" in events and action.startswith("бюджет"):
        return True
    if "stops" in events and action == _AUTO_STOP_ACTION:
        return True
    if ("ci" in events and action.startswith(_CI_STATUS_ACTION_PREFIX)
            and ci.verifying_is_red(detail)):
        return True
    if "pytest" in events and action in _TEST_RUN_ACTIONS:
        return True
    return False


def _print_line(ts: str, task_id: str, actor: str, action: str,
                detail: str) -> None:
    """Строка формата `log` (ts, actor, action, `| detail`) плюс
    идентификатор задачи (AC-2) — общий вид для строк `steps` и `alerts`
    (для алертов `task_id`=`target`, `actor`=`source`, `action`=
    `alert:<kind>`, `detail`=`message`)."""
    line = f"{safe_text(ts)}  {safe_text(task_id)}  {safe_text(actor)}  {safe_text(action)}"
    if detail:
        line += f"  | {safe_text(_review_event_message(action, detail))}"
    print(line, flush=True)


def safe_text(value: str) -> str:
    """Make untrusted event fields inert in a terminal and one line long."""
    return "".join((f"\\x{ord(ch):02x}" if ord(ch) <= 255
                    else f"\\u{ord(ch):04x}")
                   if unicodedata.category(ch) in {"Cc", "Cf", "Zl", "Zp"}
                   else ch for ch in str(value))


def _review_event_message(action, detail):
    """Снимок события неизменен, даже когда задача получила новый пересмотр."""
    import json
    if action == _AUTO_STOP_ACTION:
        message = _review_stop_message(detail)
        if message is not None:
            return message
    if action in {"пересмотр открыт", "пересмотр решён"}:
        try:
            return json.loads(detail).get("message", detail)
        except (ValueError, AttributeError):
            pass
    return detail


def _review_stop_message(detail: str) -> str | None:
    """Только типизированный отказ открытого пересмотра, не поиск ID в тексте."""
    import json
    try:
        event = json.loads(detail)
    except (ValueError, TypeError):
        return None
    if (isinstance(event, dict) and event.get("kind") == "review_checkpoint"
            and isinstance(event.get("checkpoint_id"), str) and event["checkpoint_id"]
            and isinstance(event.get("message"), str)):
        return event["message"]
    return None


def _notify(message: str) -> None:
    message = message.replace("\x00", "\\0")
    if sys.platform != "darwin":
        print(f"уведомление: {safe_text(message)}", flush=True)
        return
    script = ('on run argv\n'
              'set noticeText to item 1 of argv\n'
              'set noticeText to text 2 thru -1 of noticeText\n'
              'display notification noticeText with title "Артель"\nend run')
    try:
        subprocess.run(["osascript", "-e", script, "x" + message],
                       capture_output=True, check=True,
                       timeout=_NOTIFY_TIMEOUT_SEC)
    except (OSError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as exc:
        print(f"уведомление недоступно: {safe_text(str(exc))}", flush=True)


def _significant(action: str, detail: str = "") -> bool:
    if action == _AUTO_STOP_ACTION and _review_stop_message(detail) is not None:
        return False
    return (action in _GATE_ACTIONS or action == _AUTO_STOP_ACTION or
            action in {"пересмотр открыт", "пересмотр решён"} or
            action == mr_sync.OUTCOME_CHANGED_ACTION or
            action == verify.WAIT_ACTION or
            (action.startswith(store.REFUSAL_ACTION_PREFIX) and
             action not in _PRE_ADVANCE_REFUSAL_ACTIONS))


def _observation_events(conn, row, start_step: int, start_alert: int,
                        events: set, notify: bool = False,
                        budget=None) -> tuple[int, int]:
    """Read one globally ordered step stream and advance past filtered rows.

    The returned pair is the journal maximum taken before the reads, not the
    last row of the observed tasks: while the observed tasks stay quiet the
    position must still follow the journal, otherwise a task added later by
    `observe add` would surface its whole history. Rows written after the
    maximum was taken stay above the pair and come with the next read."""
    top_step, top_alert = store.journal_maxima(conn)
    steps = store.observation_steps_since(conn, row["id"], start_step, top_step)
    task_ids = set(store.observation_tasks(conn, row["id"]))
    # Надзор эпика (SPEC 01M5TBF7JRZ6FGRR4K53KPAJDS, требование 10): его
    # записи (`task_id` = id эпика) и алерты по эпику доходят, если в
    # наборе есть задача этого эпика; записи надзора — без фильтра классов.
    epic_ids = {epic_id for epic_id in (store.task_epic_id(conn, t)
                                        for t in task_ids) if epic_id}
    supervisor_steps = store.epic_supervisor_steps_since(
        conn, epic_ids, start_step, top_step)
    if supervisor_steps:
        steps = sorted([*steps, *supervisor_steps], key=lambda item: item["id"])
    next_step = max(start_step, top_step)
    for item in steps:
        action, detail = item["action"], item["detail"] or ""
        if (item["task_id"] in epic_ids
                or _matches_class(action, detail, events)):
            if (budget is not None
                    and action in _TEST_RUN_ACTIONS
                    and not budget.take(item["task_id"])):
                continue
            _print_line(item["ts"], item["task_id"], item["actor"],
                        action, detail)
            if notify and _significant(action, detail):
                _notify(f"{item['task_id']}: {action} {_review_event_message(action, detail)}")
    alerts = store.alerts_since(conn, start_alert, top_alert)
    next_alert = max(start_alert, top_alert)
    if "alerts" in events:
        # Наблюдение ведёт задачи разных проектов (SPEC
        # 01M563E1SH9SB63S2MW4A9B82N, требование 3): алерт виден по id
        # задачи набора, проекту любой её задачи, проекту наблюдения — даже
        # если задач этого проекта в наборе не осталось, — и проекту
        # артели, на который заводятся алерты уровня пульта. Алерт с
        # `target` NULL — уровня пульта без проекта (SPEC
        # 01M57PMBHWK5EGQ8HPA5TQX72H, требования 4-5): виден каждому
        # наблюдению, поле проекта — `-`, как в секции триггеров `status`.
        # «Оповещено» — позиция самого наблюдения (`next_alert`), так что
        # отметка одного наблюдения доставку другому не снимает.
        targets = (task_ids | {store.task_target(conn, t) for t in task_ids}
                   | {row["target"], config.DEFAULT_TARGET, None} | epic_ids)
        for item in alerts:
            if item["target"] in targets:
                _print_line(item["ts"], item["target"] or "-", item["source"],
                            f"alert:{item['kind']}", item["message"])
    return next_step, next_alert


def observation_age(row) -> float | None:
    """Возраст связи наблюдения в секундах; None — связи ещё не было.

    Единственный разбор `last_seen_at` в пульте (SPEC
    01M5MHVM25KH83WGZ5K256WN9Q): пустая строка — та же «связи нет», что и
    None, а не `ValueError` из `fromisoformat`.
    """
    if not row["last_seen_at"]:
        return None
    return (datetime.now(timezone.utc) -
            datetime.fromisoformat(row["last_seen_at"])).total_seconds()


def observation_link_fresh(row) -> bool:
    age = observation_age(row)
    return age is not None and age <= config.OBSERVATION_STALE_SECONDS


def observation_process_state(row) -> str:
    if row["pid"] is None:
        if not row["last_seen_at"]:
            return "unstarted"
        return "fresh" if observation_link_fresh(row) else "stale"
    if row["hostname"] != socket.gethostname():
        return "remote"
    try:
        os.kill(row["pid"], 0)
    except ProcessLookupError:
        return "dead"
    except PermissionError:
        return "alive"
    return "alive"


def _pin_head() -> str | None:
    try:
        git_dir = config.ROOT / ".git"
        if git_dir.is_file():
            marker = git_dir.read_text(encoding="utf-8").strip()
            git_dir = (config.ROOT / marker.removeprefix("gitdir: ")).resolve()
        common_file = git_dir / "commondir"
        common_dir = ((git_dir / common_file.read_text(encoding="utf-8").strip()).resolve()
                      if common_file.is_file() else git_dir)
        head = (git_dir / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref: "):
            ref = head[5:]
            for root in (git_dir, common_dir):
                loose = root / ref
                if loose.is_file():
                    return loose.read_text(encoding="utf-8").strip()
            packed = common_dir / "packed-refs"
            if packed.is_file():
                for line in packed.read_text(encoding="utf-8").splitlines():
                    if line.endswith(" " + ref):
                        return line.split(" ", 1)[0]
            return None
        return head
    except OSError:
        return None


def _watch_observation(opts: dict, conn, observed) -> None:
    observation_id = observed["id"]
    pid, host = os.getpid(), socket.gethostname()
    started_at = datetime.now(timezone.utc).isoformat()
    try:
        previous = store.claim_observation(conn, observation_id, pid, host,
                                           started_at, opts["takeover"],
                                           opts["notify"])
    except ValueError as exc:
        sys.exit(f"watch: {exc}")
    if previous[0] is not None:
        print(f"дозор перехватил {previous[0]}@{safe_text(previous[1])}", flush=True)
    if not opts["notify"]:
        print("предупреждение: дозор запущен без уведомлений", flush=True)
    pin = _pin_head()
    known_state: dict = {}
    live_steps: dict = {}
    budget = _LineBudget()
    try:
        while True:
            conn = store.db()
            row = store.observation(conn, observation_id)
            if row["state"] != "active":
                return
            if row["pid"] != pid or row["started_at"] != started_at:
                print(f"дозор перехвачен: {row['pid']}@{safe_text(row['hostname'])}", flush=True)
                return
            current_pin = _pin_head()
            if pin and current_pin and current_pin != pin:
                print("предупреждение: пин главной копии сменился; перезапустите дозор", flush=True)
                pin = current_pin
            tasks_by_id = {task["id"]: task for task in store.all_tasks(conn)}
            task_rows = [tasks_by_id[task_id] for task_id
                         in store.observation_tasks(conn, observation_id)
                         if task_id in tasks_by_id]
            # Первое появление задачи в наборе (старт дозора, `observe add`)
            # только запоминает состояние — как прежний цикл `watch`.
            for task in task_rows:
                previous_state = known_state.get(task["id"])
                if previous_state is not None and previous_state != task["state"]:
                    _print_state(task)
                known_state[task["id"]] = task["state"]
            step_id, alert_id = _observation_events(
                conn, row, row["notified_step_id"], row["notified_alert_id"],
                opts["events"], opts["notify"], budget)
            live_rows = store.observation_live_steps(
                conn, observation_id, _STEP_START_ACTION, _STEP_END_ACTIONS)
            for task in task_rows:
                _emit_live_step_progress(task, live_rows.get(task["id"]),
                                         live_steps, budget)
            if not store.advance_notified(conn, observation_id, step_id,
                                          alert_id, pid, started_at):
                return
            if not store.touch_claimed_observation(conn, observation_id,
                                                    pid, started_at):
                return
            time.sleep(opts["interval"])
    finally:
        store.release_observation(store.db(), observation_id, pid, started_at)


class _EpicWarnings:
    """Память сессии `watch` о конвертах эпиков (SPEC
    01M5TBCY7WTN121S136XP2C6SR, требование 4): «потрачено до события» —
    `budget.epic_spent` при предыдущем событии начисления того же эпика в
    этой сессии; строка — при пересечении порога 80 %, один раз на эпик.
    Первое событие эпика в сессии предыдущего не имеет и строки не даёт.
    Только чтение БД."""

    def __init__(self):
        self.previous: dict = {}
        self.warned: set = set()

    def observe(self, conn, task_id: str, action: str) -> None:
        if action not in _CHARGE_ACTIONS:
            return
        # Отложенно: `budget` тянет граф модулей через `runner`.
        from . import budget
        epic_id = store.task_epic_id(conn, task_id)
        epic = store.get_epic(conn, epic_id) if epic_id else None
        if epic is None or epic["envelope_usd"] is None:
            return
        envelope = epic["envelope_usd"]
        after = budget.epic_spent(conn, epic_id)
        before = self.previous.get(epic_id)
        self.previous[epic_id] = after
        if (before is None or epic_id in self.warned
                or budget.epic_envelope_warning(before, envelope)
                or not budget.epic_envelope_warning(after, envelope)):
            return
        self.warned.add(epic_id)
        _print_line(datetime.now(timezone.utc).strftime(_TS_FORMAT), task_id,
                    _WATCH_ACTOR, _WARNING_ACTION,
                    f"{budget.epic_warning_text(epic_id, after, envelope)} "
                    f"(«{epic['title']}»)")


def _emit_steps(conn, task_id: str, events: set, known_step_id: dict,
                exit_on: set | None, budget=None, epic_warnings=None) -> bool:
    """Печатает новые строки `steps` этой задачи; `True` — среди них была
    строка класса из `exit_on` (SPEC 01M290PP4KBTG1KYS1PWKQJH6T, требование
    4) и вызывающий обязан остановиться НЕМЕДЛЕННО, той же итерацией, не
    дожидаясь `time.sleep(interval)` (AC-7).

    Отбор новых записей — фильтром `id > known` в SQL (SPEC
    01M3GKJFN90ATK2KECNDZXPPP6, требование 4): дозор опрашивает БД каждые
    `--interval` секунд, и прежнее чтение всей истории задачи ради её
    хвоста было тем же дефектом CR-2026-09-26-2, что и в `report`.

    `budget` — граница строк хода шага (`_LineBudget`, SPEC
    01M446X1B7FB8JDMYFP5APWTVE, требование 7): строка класса `pytest`
    сверх неё не печатается и `exit_on` не срабатывает — её как будто не
    было в потоке; журнал не меняется."""
    new_rows = store.task_steps_since(conn, task_id, known_step_id[task_id])
    if not new_rows:
        return False
    known_step_id[task_id] = new_rows[-1]["id"]
    for row in new_rows:
        if epic_warnings is not None:
            epic_warnings.observe(conn, task_id, row["action"])
        if _matches_class(row["action"], row["detail"], events):
            if (budget is not None
                    and row["action"] in _TEST_RUN_ACTIONS
                    and not budget.take(task_id)):
                continue
            _print_line(row["ts"], task_id, row["actor"], row["action"],
                       row["detail"])
            if exit_on is not None and _matches_class(
                    row["action"], row["detail"], exit_on):
                return True
    return False


def _emit_alerts(conn, known_ids: set, known_alert_id: int,
                 exit_on: set | None) -> tuple:
    """Новые alerts, чей `target` совпадает с id ЛЮБОЙ когда-либо
    наблюдаемой задачи (AC-3, `kind` не фильтруется) — `known_ids`
    несёт объединение текущей выборки и уже известных задач, тем же
    приёмом, что цикл `cmd_watch` уже применяет для `steps`/`STATE`
    (`watch.py:209`): задача, покинувшая динамическую `--mine`/`--all`
    выборку (стала терминальной либо сменила владельца), обязана
    продолжать наблюдаться — иначе её алерт, возникший после выхода из
    выборки, пропадёт из потока навсегда (REVIEW.md R1-F1).

    Возвращает (новый `known_alert_id`, `exit_on` сработал ли — тот же
    смысл, что и у `_emit_steps`). Класс `alerts` не различается
    `_matches_class` (это уже сделал сам вызов — печатается ЛЮБОЙ alert,
    без фильтра по `kind`, см. докстринг выше), поэтому здесь `exit_on`
    сверяется напрямую по имени класса, не через `_matches_class`."""
    rows = store.alerts_since(conn, known_alert_id)
    if not rows:
        return known_alert_id, False
    for row in rows:
        if row["target"] in known_ids:
            _print_line(row["ts"], row["target"], row["source"],
                       f"alert:{row['kind']}", row["message"])
            if exit_on is not None and "alerts" in exit_on:
                return row["id"], True
    return rows[-1]["id"], False


class _LineBudget:
    """Граница строк хода шага на задачу за скользящие 60 минут (SPEC
    01M446X1B7FB8JDMYFP5APWTVE, требование 7): класс `pytest`, сводки и
    предупреждения — один счётчик, иначе граница не держала бы общий
    поток строк задачи."""

    def __init__(self):
        self.printed: dict = {}

    def take(self, task_id: str) -> bool:
        """`True` — строку печатать, она учтена; `False` — граница
        исчерпана."""
        now = time.monotonic()
        stamps = self.printed.setdefault(task_id, deque())
        while stamps and now - stamps[0] >= _LINES_WINDOW_SEC:
            stamps.popleft()
        if len(stamps) >= config.WATCH_PROGRESS_LINES_PER_HOUR:
            return False
        stamps.append(now)
        return True


class _LiveStep:
    """Что дозор помнит о живом шаге задачи между итерациями опроса:
    выданные отметки сводки и виды предупреждений — по одному разу на
    шаг, поэтому состояние заводится заново на каждую новую «agent run
    started»."""

    def __init__(self, row):
        self.step_id = row["id"]
        self.role = row["actor"]
        self.started = datetime.strptime(row["ts"], _TS_FORMAT).replace(
            tzinfo=timezone.utc)
        match = _STEP_LOG_RE.search(row["detail"] or "")
        self.log_path = Path(match.group(1).strip()) if match else None
        self.last_mark = 0
        self.warned: set = set()
        self.cost_log_size = None

    def elapsed_sec(self) -> float:
        return (datetime.now(timezone.utc) - self.started).total_seconds()


def _live_step_row(conn, task_id: str):
    """Запись «agent run started» живого шага задачи; `None` — живого
    шага нет (SPEC 01M446X1B7FB8JDMYFP5APWTVE, требование 4)."""
    started = store.last_task_step_of(conn, task_id, (_STEP_START_ACTION,))
    if started is None:
        return None
    ended = store.last_task_step_of(conn, task_id, _STEP_END_ACTIONS)
    if ended is not None and ended["id"] > started["id"]:
        return None
    return started


def _shorten(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit - 1] + "…"


def _last_tool_calls(log_path: Path | None) -> list:
    """Последние вызовы инструментов из хвоста лога шага — строки
    «· <Tool> <аргумент>» отрисовки провайдера, каждая не длиннее
    `_CALL_CHARS`; лог не прочитан — пустой список."""
    if log_path is None:
        return []
    try:
        with open(log_path, "rb") as log:
            log.seek(0, 2)
            size = log.tell()
            log.seek(max(0, size - _LOG_TAIL_BYTES))
            tail = log.read().decode("utf-8", errors="replace")
    except OSError:
        return []
    calls = [line[len(TOOL_CALL_LINE_PREFIX):] for line in tail.splitlines()
             if line.startswith(TOOL_CALL_LINE_PREFIX)]
    return [_shorten(call, _CALL_CHARS) for call in calls[-_LAST_CALLS:]]


def _changed_files(task_id: str) -> str:
    """Число изменённых файлов рабочей копии задачи строкой; «?» — копии
    нет или git не ответил."""
    path = workspace.path(task_id)
    if not path.is_dir():
        return "?"
    res = gitcmd.in_repo(path, "status", "--porcelain",
                         "--untracked-files=all")
    if res is None or res.returncode != 0:
        return "?"
    return str(len([line for line in res.stdout.splitlines() if line.strip()]))


def _has_commit_since(task_row, started: datetime) -> bool | None:
    """Есть ли у ветки задачи коммит новее начала шага; `None` — git не
    ответил (тогда и предупреждать не о чем: «не знаю» не «нет»)."""
    branch = task_row["branch"]
    if not branch:
        return None
    res = gitcmd.in_repo(workspace.task_repo(task_row["id"]), "log", "-1",
                         "--format=%ct", f"--since=@{int(started.timestamp())}",
                         branch, "--")
    if res is None or res.returncode != 0:
        return None
    return bool(res.stdout.strip())


def _step_provider(task_row, role: str):
    """Провайдер шага — тот же, что выбрал раннер (набор задачи, иначе
    роль): лог шага Codex разбирается парсером Codex. Провайдер не
    разрешился — `None`, провайдер по умолчанию: дозор не останавливается
    из-за карты исполнителей, её отказ называет сам шаг."""
    from . import runner  # runner тянет за собой FSM; нужен лишь здесь
    try:
        return runner._step_provider(task_row, role)
    except Exception:  # noqa: BLE001 — деградация к разбору по умолчанию
        return None


def _step_cost_usd(step: _LiveStep, task_row) -> float | None:
    """Стоимость шага по usage, уже лёгшему в лог шага; `None` — usage не
    видели или тариф роли не разрешился."""
    if step.log_path is None:
        return None
    tokens, saw = spend.partial_tokens_from_log(
        step.log_path, _step_provider(task_row, step.role))
    if not saw:
        return None
    return spend.partial_cost_usd(step.role, tokens, task_row)


def _emit_progress_line(task_id: str, action: str, detail: str,
                        budget: _LineBudget) -> None:
    if not budget.take(task_id):
        return
    ts = store.now()
    prefix = f"{ts}  {task_id}  {_WATCH_ACTOR}  {action}  | "
    room = _PROGRESS_LINE_CHARS - len(prefix)
    _print_line(ts, task_id, _WATCH_ACTOR, action, _shorten(detail, room))


def _emit_progress(conn, task_row, live_steps: dict,
                   budget: _LineBudget) -> None:
    """Сводка по таймеру и ранние предупреждения живого шага задачи (SPEC
    01M446X1B7FB8JDMYFP5APWTVE, требования 3-7). Отметка k·N, пропущенная
    до запуска дозора, задним числом не печатается: на первой итерации
    выдаётся только текущая. Строка, не напечатанная из-за границы,
    считается выданной."""
    _emit_live_step_progress(task_row, _live_step_row(conn, task_row["id"]),
                             live_steps, budget)


def _emit_live_step_progress(task_row, row, live_steps: dict,
                             budget: _LineBudget) -> None:
    """Тело `_emit_progress` для уже найденной записи живого шага `row`
    (`None` — живого шага нет): дозор `--observation` находит живые шаги
    всего набора одним запросом."""
    task_id = task_row["id"]
    if row is None:
        live_steps.pop(task_id, None)
        return
    step = live_steps.get(task_id)
    if step is None or step.step_id != row["id"]:
        step = live_steps[task_id] = _LiveStep(row)
    elapsed = step.elapsed_sec()

    mark = int(elapsed // (config.WATCH_PROGRESS_PERIOD_MIN * 60))
    if mark >= 1 and mark > step.last_mark:
        step.last_mark = mark
        calls = _last_tool_calls(step.log_path)
        detail = (f"{int(elapsed // 60)}/{config.AGENT_TIMEOUT_SEC // 60} мин, "
                  f"изменено файлов: {_changed_files(task_id)}, "
                  f"вызовы: {'; '.join(calls) if calls else '—'}")
        _emit_progress_line(task_id, _PROGRESS_ACTION, detail, budget)

    if ("нет коммитов" not in step.warned
            and elapsed >= config.WATCH_NO_COMMIT_WARN_SEC):
        committed = _has_commit_since(task_row, step.started)
        if committed is not None:
            step.warned.add("нет коммитов")
        if committed is False:
            _emit_progress_line(
                task_id, _WARNING_ACTION,
                f"нет коммитов: шаг идёт {int(elapsed // 60)}/"
                f"{config.AGENT_TIMEOUT_SEC // 60} мин, у ветки "
                f"{task_row['branch']} нет коммитов новее начала шага", budget)

    if "стоимость шага" not in step.warned and step.log_path is not None:
        # Лог перечитывается только когда вырос: между итерациями опроса
        # usage в нём не прибавляется, если не прибавилось строк.
        try:
            size = step.log_path.stat().st_size
        except OSError:
            size = None
        if size is not None and size != step.cost_log_size:
            step.cost_log_size = size
            cost = _step_cost_usd(step, task_row)
            if cost is not None and cost > config.WATCH_STEP_COST_WARN_USD:
                step.warned.add("стоимость шага")
                _emit_progress_line(
                    task_id, _WARNING_ACTION,
                    f"стоимость шага: ${cost:.2f} по usage лога — больше "
                    f"порога ${config.WATCH_STEP_COST_WARN_USD:.2f}", budget)


def _should_stop(opts: dict, selection: list, tasks_by_id: dict) -> bool:
    if opts["until"] is not None:
        row = tasks_by_id.get(selection[0])
        return row is not None and row["state"] == opts["until"]
    return all(
        tasks_by_id.get(task_id) is None
        or tasks_by_id[task_id]["state"] in _TERMINAL_STATES
        for task_id in selection)


def _empty_mine_refusal(conn, session_id: str) -> str:
    """Текст отказа пустой выборки `--mine` (SPEC 01M290PP4KBTG1KYS1PWKQJH6T,
    требование 3, AC-6) — «другая identity» это держатели lease ВСЕХ
    нетерминальных задач БД, кроме самой вызывающей сессии и кроме
    ничьих (`_owner_session_id` вернул `None`)."""
    others = set()
    for row in store.all_tasks(conn):
        if row["state"] in _TERMINAL_STATES:
            continue
        owner = _owner_session_id(conn, row["id"])
        if owner is not None and owner != session_id:
            others.add(owner)
    return (f"watch --mine: у сессии {session_id} нет живых задач "
           f"(lease взят другой identity: {', '.join(sorted(others))})")


def cmd_watch(argv: list) -> None:
    opts = _parse_args(argv)
    conn = store.db()
    session_id = session.resolve_session_id(None)
    if opts["observation"] is not None:
        observed = store.observation(conn, opts["observation"])
        if observed is None or observed["state"] != "active":
            sys.exit("watch: наблюдение не найдено или прекращено")
        if observed["session_id"] != session_id:
            sys.exit("watch: наблюдение принадлежит другой сессии")
        _watch_observation(opts, conn, observed)
        return
    selection = _select_tasks(conn, opts, session_id)

    if opts["until"] is not None and len(selection) != 1:
        sys.exit(
            "watch: --until требует ровно одну задачу в выборке (сейчас "
            f"{len(selection)}: {', '.join(sorted(selection)) or '—'})")

    if opts["tasks"] is not None:
        # Неизвестный `--tasks` id — именованный отказ, не бесконечный
        # пустой цикл и не молчаливое завершение (SPEC требование 3, AC-6).
        known_ids = {row["id"] for row in store.all_tasks(conn)}
        missing = sorted(t for t in selection if t not in known_ids)
        if missing:
            sys.exit(f"watch --tasks: неизвестный id — {', '.join(missing)}")

    if opts["mine"] and not selection:
        sys.exit(_empty_mine_refusal(conn, session_id))

    # `--until` следит за ОДНОЙ конкретной задачей — динамический
    # пересчёт `--mine`/`--all` (AC-5) здесь не идёт: список из одного
    # id, уже проверенный выше, остаётся тем же самым всю жизнь команды
    # (см. PLAN.md, «Подход», пункт 4).
    dynamic = (opts["mine"] or opts["all"] or opts["observation"] is not None) and opts["until"] is None

    exit_on = opts["exit_on"]
    known_step_id: dict = {}
    known_state: dict = {}
    known_alert_id = None
    live_steps: dict = {}
    budget = _LineBudget()
    epic_warnings = _EpicWarnings()

    while True:
        conn = store.db()  # свежее чтение на каждой итерации (AC-8)
        if opts["observation"] is not None:
            if not store.touch_observation(conn, opts["observation"]):
                return
        if dynamic:
            selection = _select_tasks(conn, opts, session_id)
        tasks_by_id = {row["id"]: row for row in store.all_tasks(conn)}

        if "alerts" in opts["events"] and known_alert_id is None:
            known_alert_id = store.max_alert_id(conn)

        # Объединение с уже известными задачами, не только текущей
        # `selection`: `--all` перестаёт включать задачу, как только она
        # становится терминальной — без объединения её последний переход
        # в `done`/`killed` не попал бы в `STATE=` (AC-7 требует печати
        # смены состояния независимо от `--events`, не «пока задача ещё
        # в выборке»).
        for task_id in sorted(set(selection) | set(known_step_id)):
            row = tasks_by_id.get(task_id)
            if row is None:
                continue
            if task_id not in known_step_id:
                steps = store.task_steps(conn, task_id)
                known_step_id[task_id] = steps[-1]["id"] if steps else 0
                known_state[task_id] = row["state"]
                continue
            if row["state"] != known_state[task_id]:
                known_state[task_id] = row["state"]
                _print_state(row)
            if _emit_steps(conn, task_id, opts["events"], known_step_id,
                          exit_on, budget, epic_warnings):
                return
            _emit_progress(conn, row, live_steps, budget)

        if "alerts" in opts["events"]:
            known_alert_id, stop = _emit_alerts(
                conn, set(selection) | set(known_step_id), known_alert_id,
                exit_on)
            if stop:
                return

        if _should_stop(opts, selection, tasks_by_id):
            return

        time.sleep(opts["interval"])
