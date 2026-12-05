"""Занятость зоны на старте кода — предусловие перед первым шагом роли
developer, снятие ожидания Оператором, порядок очереди (SPEC
01M1P9QAG65GVF69YJEV0V18D9, требования 1-2, 6-9; часть 2 «Механика зон»,
родитель 01M1NKVPD2A79PQ6K0JVV1B2Q1, часть 1 которого вводит поле `zones`
и `config.COMMON_ZONES`, читаемые здесь).

Занятость — не новое состояние FSM (требование 1, инварианты 1/18/32):
предусловие перед стартом шага, по образцу `budget.budget_block`/
`parallel_limit.refusal`. Диапазон занимающих фаз (`BLOCKING_STATES`) —
`in_dev`…`merge_gate` буквально (SPEC требование 1), не «любая фаза,
кроме done/killed» — задача до `in_dev` (`tests_writing`) или уже закрытая
(`done`) зону не держит.

«Занимает зону» (требования 1-2, SPEC 01M1REVJ8AJDKAMK5VTKES5J6D) —
признак, который эта задача применяет к КАЖДОМУ кандидату цикла
`blocking_conflict`, не только к самой проверяемой задаче (части 1-3
проверяли только её): без этого условия любая задача диапазона
`BLOCKING_STATES` с пересекающейся зоной считалась бы занявшей её, даже
сама ни разу не начав код (факты «а»/«б» SPEC, «Контекст» — ждущая
зону задача блокировала пять других). Граница признака — не последний
визит `in_dev` буквально (`review -> in_dev` сдвигал бы её на каждый
возврат, факт «б»), а начало ТЕКУЩЕГО непрерывного пребывания в
диапазоне `in_dev`…`merge_gate`: id последней записи `"state ->
tests_writing"` этой задачи (`_stay_since_id`) — `tests_writing`
проходится ровно один раз за пребывание (предыдущая фаза диапазона), в
отличие от `in_dev`, куда пребывание заходит повторно. Сам факт «занимает»
(`_occupies`) — запись `"agent run started"` роли developer (её
журналирует `runner.run_agent_once`) либо `RELEASE_ACTION` (см. ниже)
ПОСЛЕ этой границы; без неё задача только ждёт — зон не держит ни для
себя (как и в частях 1-3), ни (новое здесь) для остальных кандидатов,
что её сканируют. Синтетика песочниц, заводящая задачи прямой правкой
строки в обход `set_state` (`tests/test_invariants.py::FsmTest.
set_state`), не пишет маркер `"state -> tests_writing"` вовсе — граница
остаётся `0` (весь журнал задачи), что для одного непрерывного тестового
сценария поведенчески то же самое: маркеров «занимает»/«снято
Оператором» в свежей задаче до первого вызова всё равно нет.

Оператор может снять ожидание явной командой (требование 6, AC-7) даже
БЕЗ того, чтобы занявшая зону задача куда-то делась — иначе команда была
бы неотличима от естественного снятия (требование 5, AC-6) и не давала бы
никакого recourse (SPEC, «Оценка объёма и деление»). Снятие — тем же
маркерным приёмом: запись `RELEASE_ACTION` после границы текущего
пребывания считается для него равнозначной «занимает зону» — обе записи
одного семейства «это пребывание больше не в режиме ожидания»; граница не
сдвигается промежуточными визитами `in_dev` (`review -> in_dev`), поэтому
снятое ожидание не нужно снимать заново после возврата из ревью (AC-3).

Очередь (требования 7-9, AC-8/AC-9) — чистая функция от переданных id, не
от факта блокировки (это уже AC-1..AC-3): порядок по возрастанию
времени approve, если Оператор явно не переставил её `cmd_zone_reorder`
— тогда позиция, записанная им, решает раньше времени approve (колонка
`zone_queue_position`, `NULL` — переставлено не было). С SPEC
01M4JC5B3TYFCVY51RKZ1AM1VF очередь решает старт: свободную зону получает
первая по очереди ожидающая задача, которая может стартовать
(`_start_conflict`), зависимость `merge_after` идёт раньше зависящей.

Источник времени approve (R1-F2, REVIEW.md итерация 1) — id записи
журнала `"state -> {X}"`, первой ПОСЛЕ последней `"state -> spec_gate"`
этой задачи (тот же приём границы, что и выше): `set_state` пишет её
буквально в момент `cmd_approve` на гейте SPEC, независимо от того, в
какое состояние ведёт переход (штатно `tests_writing`) — в отличие от
`tasks.updated_at`, которую двигает и следующий переход `tests_writing
-> in_dev`, никак не привязанный к моменту approve. `steps.id` — общий
монотонный счётчик по ВСЕМ задачам одной БД (докстринг `store.py`: «БД
одна на все target'ы»), так что порядок этих id между задачами и есть
порядок approve во времени, без коллизий secondной точности `steps.ts`.
Задача, заведённая в обход `set_state` (приёмочная песочница `_sandbox.
ZoneSandbox.seed_task`, докстринг «Допущения интерфейса»: обе задачи
входят в `in_dev` НАПРЯМУЮ, без `state -> spec_gate` вовсе) — такой
записи не несёт; `queue_order` в этом случае деградирует к
`tasks.updated_at`, тот же фолбэк, что приёмочные тесты AC-8/AC-9 уже
фиксируют для этого случая буквально.

Проверка конфликта и запись занятости — атомарно (SPEC
01M28NWPS3PJHJAT4APXRY7MF7, требования 1-2): раньше `runner._cmd_run`
проверял `blocking_conflict`, а занятость появлялась в журнале только
глубоко внутри `runner.run_agent_once` (`"agent run started"`, после
сборки промпта/брифа/скилов/окружения) — секунды разнесения, в которые
два параллельных `cmd_run` успевали оба пройти проверку. `claim()`
закрывает это окно: проверка и запись `CLAIM_ACTION` — в одной
транзакции SQLite (`BEGIN IMMEDIATE`), тем же приёмом, что уже применяют
`store.next_task_number`/CAS `store.set_state` к своим гонкам. `_occupies`
считает `CLAIM_ACTION` наравне с `"agent run started"`/`RELEASE_ACTION`
(латест-wins по id журнала — снимающий маркер `"zone claim released"`,
`release_claim`, откатывает занятость, если `runner._cmd_run` решит не
продолжать шаг после захвата)."""
import sys
from datetime import datetime
from typing import NamedTuple

from . import config, store, targets

# SPEC требование 1: диапазон фаз FSM, в которых занятость зоны другой
# задачи блокирует первый шаг developer этой — `in_dev`…`merge_gate`
# буквально (тот же порядок состояний, что `report.STATE_ORDER`).
#
# `escalated` (SPEC 01M1VBEAWZW4EBZHKMGNBBK648, требование 5, AC-7/
# AC-8в): та же занимающая природа, что и остальные состояния диапазона
# — эскалация (бюджет, вопрос, конфликт подтяжки) не заканчивает код,
# уже начатый в текущем пребывании, она его временно прерывает. Без
# `escalated` здесь `_occupies` для эскалированного держателя никогда не
# проверяется вовсе (`blocking_conflict` отсеивает его раньше, по
# `row["state"] not in BLOCKING_STATES`) — задача, уже написавшая код,
# молча отпускала зону на время эскалации (SPEC «Контекст», факт «а»:
# 06.09, конфликт подтяжки main двух пар задач по `doctor.py`). Фильтр
# `_occupies` (старт developer ПОСЛЕ `_stay_since_id`) применяется к
# `escalated`-кандидату ТАК ЖЕ, как и к остальным — держит зону, только
# если код уже начат в текущем пребывании; эскалация ДО первого шага
# developer зону не держит и здесь (AC-7 второй сценарий).
#
# `awaiting_human` (SPEC 01M5XZ9Z68V75VXF5Z66C708T4, требование 7; ADR-0029
# п. 2): код задачи ждёт людей проекта и ещё может вернуться в работу —
# зона держится, пока `policy.awaiting_holds_zones` записи проекта не
# `false` (`_holds_zones`).
BLOCKING_STATES = ("in_dev", "review", "verifying", "acceptance",
                   "merge_gate", "awaiting_human", "escalated")

# Состояния, которые зону ещё НЕ занимают, но займут позже (SPEC
# 01M3GKJ84XM5QPC6TK5EE307Q9, требование 1): задача, чей SPEC пишется или
# проходит аудит (`spec_audit`, SPEC 01M4MQAGRWMWR0GFDM9086P3TD) или чья
# планка приёмки пишется, до `in_dev` ещё не дошла — но дойдёт, и
# пересечение её зоны с чужой видно уже сейчас. `done`/`killed` в набор
# не входят: они не займут зону никогда.
LATER_STATES = ("spec_writing", "spec_audit", "spec_gate", "tests_writing")

# Набор состояний ПРОГНОЗА очереди зон (требование 1): занимающие плюс
# те, что займут позже. Прогноз — не отказ: `_occupies` (старт шага
# разработчика) к кандидатам этого набора НЕ применяется, членства в
# состоянии достаточно. Отказ на входе в `in_dev` считает
# `blocking_conflict` по-прежнему своим, более строгим признаком.
FORECAST_STATES = BLOCKING_STATES + LATER_STATES

# Actor/action журнала отказа `run`/`auto` по занятости зоны (требования
# 2-3): `auto._run_zone_wait_refusal` ищет это действие буквально, тем же
# приёмом, что `auto._run_paused_refusal` ищет `pause.REFUSAL_ACTION` —
# отличить эту причину остановки цикла от прочих отказов `run`.
REFUSAL_ACTION = "run отклонён: ждёт зоны"

# Маркер операторского снятия ожидания (требование 6, AC-7): текст,
# буквально несущий «осознанный риск» — Оператор должен увидеть в журнале,
# что решение сознательное, а не автоматическое снятие по AC-6.
RELEASE_ACTION = "ждёт зоны — снято Оператором (осознанный риск)"

# Маркеры входа/выхода цикла ожидания зоны внутри `auto` (SPEC
# 01M1VBEAWZW4EBZHKMGNBBK648, требования 1-2, 4; AC-1..AC-4, AC-6,
# AC-8): живут здесь, не в `auto.py` — `wait_minutes`/`catalog.
# cmd_status` (требование 4) читают их как самостоятельный снимок,
# независимый от того, крутится ли `auto` прямо сейчас (тот же довод,
# что уже развёл REFUSAL_ACTION/RELEASE_ACTION по этому модулю).
_WAIT_ENTER_PREFIX = "ждёт зоны "
_WAIT_EXIT_PREFIX = "зона свободна через"
# Выход из ожидания без освобождения зоны (stop, потолок, потеря lease;
# SPEC 01M5FGHNB29QA254FM07QR55AB, требование 1): не начинается ни с
# входа, ни с «зона свободна через» — по тексту видно, что зона не
# освободилась.
_WAIT_INTERRUPTED_PREFIX = "ожидание зоны прервано:"

# Записи цикла `auto` (требование 2): `auto.py` пишет их через эти
# константы, `wait_minutes` считает каждую закрытием ожидания — цикл,
# стартовавший заново, остановленный или оборванный, уже не ждёт зону
# прежним входом.
AUTO_START_ACTION = "auto старт"
AUTO_STOPPED_ACTION = "auto остановлен"
CYCLE_ABORTED_ACTION = "цикл оборван"


def wait_enter_action(path: str, occupier_id: str, occupier_state: str) -> str:
    """Текст входа в ожидание (требование 2, AC-2), буквально."""
    return f"{_WAIT_ENTER_PREFIX}{path}: держит {occupier_id} ({occupier_state})"


def wait_exit_action(occupier_id: str, minutes: int) -> str:
    """Текст выхода из ожидания (требование 2, AC-3), буквально."""
    return f"{_WAIT_EXIT_PREFIX} {minutes} мин, держал {occupier_id}"


def wait_interrupted_action(reason: str, minutes: int, holder: str) -> str:
    """Текст выхода из ожидания без освобождения зоны (SPEC
    01M5FGHNB29QA254FM07QR55AB, требование 1): причина — `Stop.reason`
    этого выхода, `holder` — последний известный держатель."""
    return (f"{_WAIT_INTERRUPTED_PREFIX} {reason}; {minutes} мин, "
            f"держал {holder}")


def wait_minutes(conn, task_id: str) -> int | None:
    """Минуты, прошедшие с последнего незакрытого входа в ожидание зоны
    (требование 4, AC-6) — `catalog.cmd_status` добавляет их к уже
    показанному держателю. Снимок читает журнал заново на каждый вызов,
    тем же приёмом, что и `blocking_conflict`/`queue_position` — не кеш,
    не зависит от того, жив ли прямо сейчас процесс `auto`.

    `None` — последняя запись входа уже закрыта парной записью выхода
    (либо входа не было вовсе): задача не в цикле ожидания сейчас, даже
    если она заблокирована зоной. Так выглядит одиночный `run`:
    настройка `config.AUTO_WAIT_ZONE_DEFAULT` (включена решением
    Оператора 28.09.2026) его не затрагивает — он отказывает на занятой
    зоне немедленно и этой записи не оставляет. `auto` же ждёт любым
    вызовом, с флагом `--wait-zone` и без него.

    Закрывает вход любая из записей: «зона свободна через», прерванный
    выход (`wait_interrupted_action`), «auto старт», «auto остановлен»,
    «цикл оборван» (SPEC 01M5FGHNB29QA254FM07QR55AB, требование 2) — без
    последних трёх процесс, оборванный до записи выхода, оставлял бы
    ожидание открытым навсегда. `RELEASE_ACTION` начинается тем же
    «ждёт зоны», но входом не является."""
    last_enter_ts = None
    last_exit_id = -1
    last_enter_id = -1
    for row in store.task_steps(conn, task_id):
        action = row["action"]
        if action == RELEASE_ACTION:
            continue
        if action.startswith(_WAIT_ENTER_PREFIX):
            last_enter_ts = row["ts"]
            last_enter_id = row["id"]
        elif (action.startswith((_WAIT_EXIT_PREFIX, _WAIT_INTERRUPTED_PREFIX))
              or action in (AUTO_START_ACTION, AUTO_STOPPED_ACTION,
                            CYCLE_ABORTED_ACTION)):
            last_exit_id = row["id"]
    if last_enter_ts is None or last_enter_id < last_exit_id:
        return None
    started = datetime.strptime(last_enter_ts, "%Y-%m-%d %H:%M:%SZ")
    now = datetime.strptime(store.now(), "%Y-%m-%d %H:%M:%SZ")
    return max(0, int((now - started).total_seconds() // 60))


# Действие, которым `runner.run_agent_once` журналирует старт агента —
# используется здесь только как ЧТЕНИЕ (маркер «первый шаг уже был»), не
# журналируется этим модулем.
_AGENT_STARTED_ACTION = "agent run started"

# Атомарный захват зоны (SPEC 01M28NWPS3PJHJAT4APXRY7MF7, требование 1,
# AC-1) — единственное имя, которое SPEC называет буквально: журналируется
# `claim()` актором `developer`, ДО сборки промпта и спавна агента, в той
# же транзакции SQLite, что и проверка `blocking_conflict` — закрывает
# гонку между двумя параллельными `cmd_run`, раньше проверявшими конфликт
# секундами раньше фактической записи занятости (`"agent run started"`
# журналируется глубоко внутри `run_agent_once`, после сборки промпта).
CLAIM_ACTION = "zone claimed"

# Снятие атомарного захвата (требование 2, AC-3/AC-4) — SPEC называет его
# только буквальным текстом действия, без имени константы (приёмочные
# тесты сверяют журнал по этой литеральной строке напрямую); имя здесь —
# ради единственного места записи (`release_claim`), не публичный контракт.
_CLAIM_RELEASED_ACTION = "zone claim released"


def _paths_overlap(a: str, b: str) -> bool:
    """`a` и `b` пересекаются с учётом вложенности файл/каталог (R1-F1,
    REVIEW.md итерация 1): точное совпадение, либо одна из зон — каталог
    (оканчивается на `"/"`, конвенция `config.COMMON_ZONES`), под который
    попадает другая. Симметрично — порядок аргументов не важен."""
    if a == b:
        return True
    if a.endswith("/") and b.startswith(a):
        return True
    if b.endswith("/") and a.startswith(b):
        return True
    return False


def _narrower(a: str, b: str) -> str:
    """Более узкий (глубже вложенный) из пары пересекающихся `a`/`b` —
    конкретное место конфликта для сообщения, не всё дерево каталога,
    который его покрывает."""
    if a == b:
        return a
    if a.endswith("/") and b.startswith(a):
        return b
    if b.endswith("/") and a.startswith(b):
        return a
    return min(a, b)


def _covered_by(path: str, common: str) -> bool:
    """`path` целиком покрыт зоной `common`: точное совпадение, либо
    `common` — каталог (оканчивается на `"/"`), под который попадает
    `path`. НЕ симметрично (в отличие от `_paths_overlap`): своя зона-
    каталог, лишь СОДЕРЖАЩАЯ где-то внутри общий файл (`orchestrator/`
    содержит общий `orchestrator/config.py`), этим не «покрыта» — общей
    считается только зона, целиком лежащая ВНУТРИ общей."""
    if path == common:
        return True
    return common.endswith("/") and path.startswith(common)


def _is_common_zone(path: str) -> bool:
    """`path` покрыт общим списком зон (`config.COMMON_ZONES`, требование
    2) — с учётом вложенности (R1-F1): путь внутри общей директории
    (например, `tests/test_zone_lock.py` внутри общей `tests/`) тоже
    общий, даже если сам путь не встречается в `COMMON_ZONES` буквально."""
    return any(_covered_by(path, common) for common in config.COMMON_ZONES)


def _own_paths(zones: str | None) -> set[str]:
    """Список путей/масок `zones` (часть 1: строка через запятую) —
    множеством, без путей, покрытых общими зонами (`config.COMMON_ZONES`,
    требование 2) — с учётом вложенности файл/каталог (R1-F1)."""
    if not zones:
        return set()
    paths = {p.strip() for p in zones.split(",") if p.strip()}
    return {p for p in paths if not _is_common_zone(p)}


def _shared_zone(own: set[str], other: set[str]) -> str | None:
    """Первый (по алфавиту, для детерминизма) путь пересечения `own` и
    `other`, с учётом вложенности файл/каталог (R1-F1): для пары,
    пересекающейся через вложенность, сообщается более узкий путь — он
    и есть конкретное место конфликта."""
    matches = {_narrower(p, q) for p in own for q in other
              if _paths_overlap(p, q)}
    if not matches:
        return None
    return sorted(matches)[0]


def task_zone_paths(row) -> set[str]:
    """Зоны строки задачи — объединение `zones` и `zones_extension`
    (SPEC 01M3GKJ84XM5QPC6TK5EE307Q9, требование 1), без путей, покрытых
    `config.COMMON_ZONES`: тот же `_own_paths`, которым считает свои зоны
    `blocking_conflict` (он читает только `zones` — расширение зоны
    появляется уже ПОСЛЕ входа в `in_dev`, где его отказ неактуален, а
    прогноз обязан видеть и его)."""
    raw = ",".join(p for p in (row["zones"], row["zones_extension"]) if p)
    return _own_paths(raw)


def _project(row) -> str:
    """Проект задачи по её строке; пустая колонка — артель (умолчание
    колонки `target`)."""
    return row["target"] or config.DEFAULT_TARGET


def _holds_zones(row) -> bool:
    """Держит ли задача строки `row` зоны своим состоянием: задача в
    `awaiting_human` — по `policy.awaiting_holds_zones` записи её проекта
    (`targets.delivery_policy`; запись не читается — держит, как по
    умолчанию), прочие — да."""
    if row["state"] != "awaiting_human":
        return True
    try:
        entry = targets.target(_project(row))
    except targets.TargetsError:
        return True
    return targets.delivery_policy(entry)["awaiting_holds_zones"]


def forecast_overlaps(conn, own: set[str], *, exclude_task_id: str | None = None,
                      states=FORECAST_STATES,
                      target: str | None = None) -> list[tuple[str, str, str]]:
    """Список `(общий путь, id задачи, её состояние)` — пересечения `own` с
    зонами задач проекта `target` (не назван — артель), чьё состояние
    входит в `states` (SPEC 01M3GKJ84XM5QPC6TK5EE307Q9, требования 1 и 3).
    Задачи разных проектов зон не делят: у каждого проекта свой репозиторий
    (SPEC 01M484RNV3QBDY3B0M16J916ZP, строка 1). Отсортирован для
    детерминизма вывода и журнала.

    Это ПРОГНОЗ очереди, не отказ: `_occupies` (старт шага разработчика,
    граница текущего пребывания) здесь не применяется — задача, которая
    зону ещё не начала занимать, в прогноз всё равно попадает, потому что
    займёт её позже. Тем же прогноз отличается от `blocking_conflict`,
    отвечающего на вопрос «можно ли стартовать прямо сейчас».

    `states` — параметр, а не константа: `new` спрашивает про весь
    `FORECAST_STATES` (требование 1), а добавка `status` — только про
    `BLOCKING_STATES` (требование 3: «зона занята» обещает занявшего, не
    будущего конкурента).

    Способ сверки — тот же, что у отказа (`_own_paths`/`_shared_zone`/
    `_paths_overlap`): вложенность файл/каталог учитывается, пути,
    покрытые `config.COMMON_ZONES`, из сверки выпадают вместе с ними."""
    if not own:
        return []
    project = target or config.DEFAULT_TARGET
    matches = []
    for row in store.all_tasks(conn):
        if row["id"] == exclude_task_id:
            continue
        if _project(row) != project:
            continue
        if row["state"] not in states or not _holds_zones(row):
            continue
        shared = _shared_zone(own, task_zone_paths(row))
        if shared is not None:
            matches.append((shared, row["id"], row["state"]))
    return sorted(matches)


def _stay_since_id(conn, task_id: str) -> int:
    """Id последней записи `"state -> tests_writing"` этой задачи — начало
    ТЕКУЩЕГО непрерывного пребывания в диапазоне `in_dev`…`merge_gate`
    (SPEC 01M1REVJ8AJDKAMK5VTKES5J6D, требования 1-2): `tests_writing`
    предшествует всему диапазону и проходится ровно один раз за
    пребывание — в отличие от `_visit_since_id` частей 1-3 (последняя
    запись `"state -> in_dev"` буквально), эта граница НЕ сдвигается
    повторным визитом `in_dev` (`review -> in_dev`) внутри того же
    пребывания. `0` — задача заведена в обход `set_state` (нет ни одной
    записи `"state -> tests_writing"`) — весь журнал задачи считается
    текущим пребыванием, тот же фолбэк, что и в частях 1-3."""
    marker = "state -> tests_writing"
    for row in reversed(store.task_steps(conn, task_id)):
        if row["action"] == marker:
            return row["id"]
    return 0


def _occupies(conn, task_id: str) -> bool:
    """`task_id` занимает свои зоны в ТЕКУЩЕМ непрерывном пребывании
    (требования 1-2, SPEC 01M1RR1PZC926T13NB1JSZ7F8T требование 1;
    SPEC 01M28NWPS3PJHJAT4APXRY7MF7 требования 1-2, AC-2/AC-4): «последний
    по id маркер после `_stay_since_id` решает» (латест-wins) — однопроходный
    обсчёт журнала по возрастанию id вместо старого `OR` двух признаков,
    расширенного парой захват/снятие атомарного захвата.

    Маркеры, поднимающие occupied: `"agent run started"` ИМЕННО РОЛИ
    `developer` (эту же точку — `runner.run_agent_once` — журналирует
    прогон ЛЮБОЙ роли шага, в т.ч. `test_author` на стадии
    `tests_writing`; без сверки актора `_occupies` ложно считала занятой
    ещё не начатую developer'ом задачу, регрессия 01M1REVJ8AJ, коммит
    d617c148); `RELEASE_ACTION` (операторское снятие ЧУЖОГО ожидания,
    актора не сверяет — журналирует только `cmd_zone_release` актором
    `operator`); `CLAIM_ACTION` ИМЕННО актора `developer` (атомарный
    захват, требование 1 — та же регрессия класса, что и у «agent run
    started»: захват, ошибочно записанный не от его имени, не должен
    считаться занятием).

    Маркер, опускающий occupied: `_CLAIM_RELEASED_ACTION` (любым
    актором — журналирует `runner._cmd_run`/`release_claim` актором
    `fsm`, решение снять принимает оркестраторный код, не сам
    разработчик) — снимает занятость, установленную предшествующим
    `CLAIM_ACTION`, ТОЛЬКО если он не перекрыт более поздним (по id)
    `CLAIM_ACTION`/`"agent run started"` (AC-4: захват после старого
    снятия снова занимает).

    Без хотя бы одного поднимающего маркера ПОСЛЕ снимающего задача
    только ждёт — зон не держит ни для себя, ни (требование 1 SPEC
    01M1P9QAG65GVF69YJEV0V18D9) для остальных кандидатов
    `blocking_conflict`, что её сканируют как потенциального владельца."""
    since_id = _stay_since_id(conn, task_id)
    occupied = False
    for row in store.task_steps(conn, task_id):
        if row["id"] <= since_id:
            continue
        action = row["action"]
        if action == _CLAIM_RELEASED_ACTION:
            occupied = False
        elif action == RELEASE_ACTION:
            occupied = True
        elif action == CLAIM_ACTION and row["actor"] == "developer":
            occupied = True
        elif action == _AGENT_STARTED_ACTION and row["actor"] == "developer":
            occupied = True
    return occupied


def blocking_conflict(conn, task_id: str, t) -> tuple[str, str, str] | None:
    """(путь, id задачи, её состояние) — конфликт зоны, который
    блокирует первый шаг developer этой задачи прямо сейчас, либо `None`
    (нет конфликта: эта задача сама уже занимает свои зоны в текущем
    пребывании — требования 1-2, 5-6 — либо зону никто не занимает и
    очередь зоны пускает её первой). Названная задача — держатель зоны,
    либо на свободной зоне задача впереди в очереди или ждущая зону
    зависимость `merge_after` (SPEC 01M4JC5B3TYFCVY51RKZ1AM1VF, требования
    1, 3, 7: так отказ очереди доходит до `auto._wait_for_zone` той же
    тройкой); вид конфликта различают `claim`/`refusal`
    (`_start_conflict`).

    `t` — строка задачи, уже прочитанная вызывающим (`store.get_task`/
    `store.all_tasks`); функция не читает её сама — тот же приём, что
    `budget.budget_block(t)`. Задача не в `in_dev` — не в режиме
    ожидания зоны вовсе (требование 1 говорит буквально о ПЕРВОМ шаге
    developer): `catalog`/`doctor` уже сами ограничивают вызов состоянием
    `in_dev`, эта проверка — второй рубеж на случай прямого вызова.

    Замок зон действует для задачи любого проекта, а кандидаты-держатели —
    только задачи того же проекта: у каждого проекта свой репозиторий, и
    одинаковые пути зон разных проектов — разные файлы (SPEC
    01M484RNV3QBDY3B0M16J916ZP, строки 2-3).
    """
    conflict = _start_conflict(conn, task_id, t)
    if conflict is None:
        return None
    return conflict[1:]


# Виды конфликта старта (SPEC 01M4JC5B3TYFCVY51RKZ1AM1VF): зону держит
# другая задача; зона свободна, но впереди в очереди задача, которая может
# стартовать (требование 1); своя незавершённая зависимость `merge_after`
# ждёт ту же зону (требование 3).
_OCCUPIED = "occupied"
_QUEUE = "queue"
_DEPENDENCY = "dependency"


def _waiting(conn, task_id: str, t) -> set[str] | None:
    """Свои зоны задачи, которая ждёт зону: `in_dev`, зоны есть, сама в
    текущем пребывании их ещё не занимает; иначе `None`."""
    if t["state"] != "in_dev":
        return None
    own = _own_paths(t["zones"])
    if not own or _occupies(conn, task_id):
        return None
    return own


def _occupier(conn, task_id: str, t, own: set[str]) -> tuple[str, str, str] | None:
    """(путь, id, состояние) задачи того же проекта, которая занимает
    зону, пересекающуюся с `own` (прежнее правило `blocking_conflict`)."""
    project = _project(t)
    for row in store.all_tasks(conn):
        if row["id"] == task_id or _project(row) != project:
            continue
        if row["state"] not in BLOCKING_STATES or not _holds_zones(row):
            continue
        if not _occupies(conn, row["id"]):
            continue
        shared = _shared_zone(own, _own_paths(row["zones"]))
        if shared is not None:
            return shared, row["id"], row["state"]
    return None


def _queue_members(conn, task_id: str, t, own: set[str]) -> dict:
    """Состав очереди зоны задачи `task_id`, {id: строка задачи}: она сама
    и ожидающие задачи (`in_dev`, свои зоны ещё не занимают) того же
    проекта, чьи собственные зоны пересекаются с `own` с учётом
    вложенности. Задача в `escalated` — не `in_dev`, в состав не входит и
    очередь не держит (требование 4).

    Порядок вставки — порядок `store.all_tasks` и для самой задачи: при
    равных ключах `queue_order` (стабильная сортировка) у всех участников
    очереди тогда один и тот же порядок."""
    members = {}
    project = _project(t)
    for row in store.all_tasks(conn):
        if row["id"] == task_id:
            members[task_id] = t
            continue
        if row["state"] != "in_dev":
            continue
        if _project(row) != project:
            continue
        if _shared_zone(own, _own_paths(row["zones"])) is None:
            continue
        if _occupies(conn, row["id"]):
            continue
        members[row["id"]] = row
    return members


def _dependencies(row) -> list[str]:
    from . import merge_after  # merge_after -> scripts/guard -> zone_lock
    return merge_after.stored(row["merge_after"])


def _waiting_dependency(conn, t, own: set[str]) -> tuple[str, str, str] | None:
    """(путь, id, состояние) — незавершённая зависимость `merge_after`
    задачи, прямая или транзитивная, чьи зоны пересекаются с `own` (SPEC
    01M5JPEHY8HY70R5T5AQ0EDSH1, требование 1): в любом состоянии, кроме
    `done`/`killed`, а не только ждущая в составе очереди — иначе
    зависимость в `escalated`/`spec_*`/`tests_writing` пропускала
    последователя в зону, и тот держал её до мержа, который сам ждёт мержа
    зависимости. Зависимости нет в БД — старт не держит; `None` — такой
    нет."""
    # Завершённая зависимость (`fsm.TERMINAL_STATES`) старт последователя не
    # держит. `fsm` — отложенно: `scripts/guard` импортирует этот модуль, а
    # `fsm` — `scripts/guard`.
    from . import fsm
    deps = _ancestors(conn, t)
    if not deps:
        return None
    project = _project(t)
    for row in store.all_tasks(conn):
        if row["id"] not in deps or row["state"] in fsm.TERMINAL_STATES:
            continue
        if _project(row) != project:
            continue
        shared = _shared_zone(own, _own_paths(row["zones"]))
        if shared is not None:
            return shared, row["id"], row["state"]
    return None


def _holds_queue(conn, row) -> bool:
    """Ожидающая задача может стартовать и потому держит очередь
    (требование 4): идёт её цикл `run`/`auto` (живой lease), она не на
    паузе и не ждёт зону ради своей зависимости.

    Живость цикла — правило `lease.foreign_live_lease` (heartbeat свежий
    И pid адресуем на своём host), а не `lease.is_live`: тот смотрит
    только на возраст heartbeat, и задача с умершим процессом цикла ещё
    `LEASE_STALE_AFTER_SEC` держала бы свободную зону. `session_id=None`
    не совпадает ни с одной сессией — любой lease для правила «чужой»."""
    from . import lease  # lease -> runner -> zone_lock
    if row["paused"] or lease.foreign_live_lease(conn, row["id"], None) is None:
        return False
    return _waiting_dependency(conn, row, _own_paths(row["zones"])) is None


def _start_conflict(conn, task_id: str, t) -> tuple[str, str, str, str] | None:
    """(вид, путь, id, состояние) — почему первый шаг разработчика задачи
    не стартует прямо сейчас, либо `None`. Держатель пересекающейся зоны
    главнее всего (требование 5: при занятой зоне отказ называет его);
    на свободной зоне — своя ждущая зависимость (требование 3, до
    порядка: `zone-reorder` её не обходит), затем первая по `queue_order`
    задача, держащая очередь (требования 1-2, 4).

    Сама проверяемая задача считается держащей очередь: её спрашивает
    `run`/`auto`, которые держат lease; пауза отказывает дальше в
    `runner` своим отказом, и захват снимается (`release_claim`)."""
    own = _waiting(conn, task_id, t)
    if own is None:
        return None
    occupier = _occupier(conn, task_id, t, own)
    if occupier is not None:
        return (_OCCUPIED, *occupier)
    dep = _waiting_dependency(conn, t, own)
    if dep is not None:
        return (_DEPENDENCY, *dep)
    members = _queue_members(conn, task_id, t, own)
    for other in queue_order(conn, list(members)):
        if other == task_id:
            return None
        row = members[other]
        if _holds_queue(conn, row):
            return (_QUEUE, _shared_zone(own, _own_paths(row["zones"])),
                    other, row["state"])
    return None


def _reason(kind: str, other_id: str, other_state: str) -> str:
    """Причина ожидания — общая часть отказа и показа `status`/`doctor`."""
    if kind == _QUEUE:
        return f"ждёт очереди зоны: впереди {other_id}"
    if kind == _DEPENDENCY:
        return f"ждёт зону ради зависимости {other_id} ({other_state})"
    return f"занята {other_id} ({other_state})"


def _refusal_text(task_id: str, conflict: tuple[str, str, str, str]) -> str:
    """Текст именованного отказа (требование 2, AC-2) — общий для
    `refusal()` (обычный, не гоночный конфликт) и `claim()` (SPEC
    01M28NWPS3PJHJAT4APXRY7MF7, AC-1/AC-6: проигравший гонку получает то
    же наблюдаемое сообщение). Занятая зона — «зона <путь> занята задачей
    <id> (<состояние>)»; свободная — причина очереди или зависимости."""
    kind, path, other_id, other_state = conflict
    if kind == _OCCUPIED:
        return (f"[{task_id}] зона {path} занята задачей {other_id} "
                f"({other_state}) — ждёт зоны, первый шаг разработчика не "
                f"запускается")
    return (f"[{task_id}] зона {path} свободна, "
            f"{_reason(kind, other_id, other_state)} — первый шаг "
            f"разработчика не запускается")


def refusal(conn, task_id: str, t) -> str | None:
    """Именованный отказ старта (требование 2, AC-2), либо `None` —
    конфликта нет."""
    conflict = _start_conflict(conn, task_id, t)
    if conflict is None:
        return None
    return _refusal_text(task_id, conflict)


def claim(conn, task_id: str, t) -> tuple[str | None, bool]:
    """Атомарный захват зоны (SPEC 01M28NWPS3PJHJAT4APXRY7MF7, требование
    1, AC-1): проверка `blocking_conflict` и запись `CLAIM_ACTION` — в
    ОДНОЙ транзакции SQLite (`BEGIN IMMEDIATE`, тот же приём, что
    `store.next_task_number`/CAS `store.set_state`). `BEGIN IMMEDIATE`
    берёт эксклюзивную запись-блокировку сразу при входе — вторая
    параллельная `claim()` не может начать свою транзакцию, пока первая
    не закоммитит (или не откатит) свою, поэтому гарантированно видит уже
    записанный этой `CLAIM_ACTION` и получает отказ (закрывает гонку SPEC
    «Контекст»: два `cmd_run`, проверяющие конфликт до того, как хоть один
    записал что-либо о занятости).

    Возвращает `(отказ | None, записан_ли_новый_захват_этим_вызовом)`.
    Второй элемент — `False` и при отказе (снимать нечего), и когда
    задача УЖЕ занимает зону сама (`_occupies` до записи — новый маркер
    не изменил бы её, писать незачем: иначе `release_claim` при
    неудачном старте снял бы occupancy, реально установленную БОЛЕЕ
    РАННИМ стартом этого же пребывания). Вызывающий (`runner._cmd_run`)
    держит второй элемент и снимает захват, только если он записан
    ИМЕННО этим вызовом (`claimed_but_not_started`, требование 2, AC-2/
    AC-3)."""
    conn.commit()  # чужая незакрытая транзакция не даст взять свою
    conn.execute("BEGIN IMMEDIATE")
    try:
        if _occupies(conn, task_id):
            conn.rollback()
            return None, False
        conflict = _start_conflict(conn, task_id, t)
        if conflict is not None:
            conn.rollback()
            return _refusal_text(task_id, conflict), False
        store.journal(conn, task_id, "developer", CLAIM_ACTION,
                     "зона захвачена атомарно с проверкой конфликта — "
                     "закрывает гонку с параллельным cmd_run (AC-1)")
        return None, True
    except BaseException:
        conn.rollback()
        raise


def claimed_but_not_started(conn, task_id: str) -> bool:
    """Разработчик фактически не стартовал (`"agent run started"` актором
    `developer`) в ТЕКУЩЕМ пребывании — сигнал `runner._cmd_run`
    (требование 2, AC-2/AC-3), что захват (`claim`) можно/нужно снять,
    если шаг решил не продолжаться по ЛЮБОЙ причине (отказ бюджета,
    паузы, лимита параллельности, ошибка окружения — что угодно, из-за
    чего `_cmd_run` завершается раньше фактического запуска агента)."""
    since_id = _stay_since_id(conn, task_id)
    return not any(row["id"] > since_id
                  and row["action"] == _AGENT_STARTED_ACTION
                  and row["actor"] == "developer"
                  for row in store.task_steps(conn, task_id))


def release_claim(conn, task_id: str) -> None:
    """Снимает атомарный захват зоны (требование 2, AC-3): пишется
    актором `fsm` — решение снять принимает оркестраторный код
    `runner._cmd_run`, не сам разработчик; отличает эту запись от
    `RELEASE_ACTION` (`cmd_zone_release`, актор `operator`, другая
    семантика — осознанный риск снятия ЧУЖОГО ожидания)."""
    store.journal(conn, task_id, "fsm", _CLAIM_RELEASED_ACTION,
                 "шаг не стартовал после захвата зоны — снято автоматически")


def cmd_zone_release(task_id: str, reason: str | None = None) -> None:
    """Снимает ожидание зоны для `task_id` явной командой Оператора
    (требование 6, AC-7): следующий `run`/`auto` этой задачи проходит,
    даже если занявшая зону задача осталась в прежней фазе. Пишется в
    журнал задачи как осознанный риск — не пытается снять/выяснить
    занятость ещё раз, решение целиком на Операторе.

    `reason` — основание `zone-release <id> --reason "<основание>"` (SPEC
    01M92NG6FTM7C8RTYMY12TZZMH, требование 6): без годного основания
    (нет, пустое, пробельное, на `--`) — отказ первым действием, без
    записи и без снятия ожидания; основание пишется в ту же запись.

    Не проверяет, что для `task_id` СЕЙЧАС вообще есть активный конфликт
    зоны (минорное замечание REVIEW.md итерации 1) — вызов на
    незаблокированной задаче тихо пишет ту же запись «осознанный риск»;
    решение полностью на Операторе, как и остальная семантика этой
    команды."""
    if reason is None or not reason.strip() or reason.startswith("--"):
        sys.exit('zone-release: --reason требует основание следующим '
                 'аргументом: artel.py zone-release <id> --reason '
                 '"<основание>"')
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    store.journal(conn, task_id, "operator", RELEASE_ACTION,
                 "ожидание зоны снято явной командой — Оператор принимает "
                 "риск конфликта с занявшей зону задачей\n"
                 f"основание: {reason}")
    print(f"[{task_id}] ожидание зоны снято Оператором (осознанный риск)")


def _approve_marker_id(conn, task_id: str) -> int | None:
    """Id записи журнала — момент approve SPEC задачи (требование 7,
    R1-F2): первая запись `"state -> {X}"` ПОСЛЕ последней `"state ->
    spec_gate"` этой задачи — `set_state` пишет её буквально в момент
    `cmd_approve` на гейте SPEC, независимо от того, в какое состояние
    ведёт переход (штатно `tests_writing`).

    `None` — такой записи нет (задача заведена в обход `set_state`:
    приёмочная песочница `_sandbox.ZoneSandbox.seed_task` заводит обе
    сравниваемые задачи НАПРЯМУЮ в `in_dev`, без единой записи `"state ->
    ..."`) — `queue_order` в этом случае деградирует к `tasks.updated_at`
    (см. её докстринг)."""
    steps = store.task_steps(conn, task_id)
    since_id = 0
    for row in reversed(steps):
        if row["action"] == "state -> spec_gate":
            since_id = row["id"]
            break
    for row in steps:
        if row["id"] > since_id and row["action"].startswith("state -> "):
            return row["id"]
    return None


def queue_order(conn, task_ids: list[str]) -> list[str]:
    """`task_ids`, отсортированные по очереди ожидания зоны (требования
    7-9): задачи, чью позицию Оператор переставил явно
    (`cmd_zone_reorder`), — по этой позиции; остальные — по возрастанию
    момента approve их SPEC (`_approve_marker_id`, R1-F2), либо, если
    журнал не несёт маркера approve (задача заведена в обход `set_state`
    — приёмочная песочница этой задачи), по возрастанию `tasks.updated_at`
    — фолбэк, зафиксированный приёмочными тестами AC-8/AC-9 буквально для
    этого случая. Переставленные вперёд позиций естественного порядка —
    иначе `cmd_zone_reorder` был бы виден только пока НИ у одной задачи
    очереди нет естественного порядка вовсе.

    Без явной позиции зависимость стоит раньше зависящей задачи (SPEC
    01M4JC5B3TYFCVY51RKZ1AM1VF, требование 2): топологический порядок по
    `merge_after`, транзитивно — в том числе через задачи вне `task_ids`;
    среди задач, чьи зависимости из набора уже поставлены, первой идёт
    меньшая по прежнему ключу. Цикл зависимостей порядок не останавливает:
    оставшиеся тогда берутся по прежнему ключу."""
    rows = {task_id: store.get_task(conn, task_id) for task_id in task_ids}

    def sort_key(task_id: str):
        row = rows[task_id]
        position = row["zone_queue_position"]
        if position is not None:
            return (0, 0, position)
        marker = _approve_marker_id(conn, task_id)
        if marker is not None:
            return (1, 0, marker)
        return (1, 1, row["updated_at"])

    positioned = sorted((t for t in task_ids
                         if rows[t]["zone_queue_position"] is not None),
                        key=sort_key)
    rest = sorted((t for t in task_ids
                   if rows[t]["zone_queue_position"] is None), key=sort_key)
    blockers = {t: _ancestors(conn, rows[t]) & set(rest) for t in rest}
    ordered = []
    while rest:
        ready = [t for t in rest if not blockers[t] - set(ordered)]
        chosen = ready[0] if ready else rest[0]
        ordered.append(chosen)
        rest.remove(chosen)
    return positioned + ordered


def _ancestors(conn, row) -> set[str]:
    """Все задачи, от которых `row` зависит по `merge_after`, транзитивно.
    Id, которого нет в БД, дальше не раскрывается: `store.get_task` на нём
    завершает процесс, а такая зависимость ничего не держит (SPEC
    01M5JPEHY8HY70R5T5AQ0EDSH1, требование 1)."""
    seen: set[str] = set()
    stack = list(_dependencies(row))
    while stack:
        dep = stack.pop()
        if dep in seen or dep == row["id"]:
            continue
        seen.add(dep)
        if store.task_exists(conn, dep):
            stack.extend(_dependencies(store.get_task(conn, dep)))
    return seen


def queue_position(conn, task_id: str, path: str | None = None) -> tuple[int, int]:
    """(позиция, всего) — место `task_id` в очереди ожидающих зону: тот
    же состав (`_queue_members` — пересечение с учётом вложенности) и тот
    же порядок (`queue_order`), по которым `claim` решает старт (SPEC
    01M4JC5B3TYFCVY51RKZ1AM1VF, требование 5). Задача, которая очередь не
    держит (требование 4), из состава не выпадает. `path` сужает состав
    до задач, чьи зоны пересекают этот путь. Задача, которая сама не
    ждёт зону (не `in_dev` или уже занимает её), — позиция 0."""
    t = store.get_task(conn, task_id)
    own = _own_paths(t["zones"])
    members = _queue_members(conn, task_id, t, own)
    if path is not None:
        members = {m: row for m, row in members.items()
                   if m == task_id
                   or _shared_zone({path}, _own_paths(row["zones"])) is not None}
    if _waiting(conn, task_id, t) is None:
        members.pop(task_id)
    ordered = queue_order(conn, list(members))
    if task_id not in ordered:
        return 0, len(ordered)
    return ordered.index(task_id) + 1, len(ordered)


class QueueWait(NamedTuple):
    """Ожидание зоны для показа `status`/`doctor`: путь, причина (пусто —
    впереди никого, но задача сама очередь не держит), место в очереди и
    держит ли задача очередь (требование 4)."""
    path: str
    reason: str
    position: int
    total: int
    holds: bool


def queue_wait(conn, task_id: str, t) -> QueueWait | None:
    """Ожидание зоны задачей `task_id` — то же решение, что у `claim`
    (SPEC 01M4JC5B3TYFCVY51RKZ1AM1VF, требование 5), либо `None`: задача
    зону не ждёт или сама её получит."""
    own = _waiting(conn, task_id, t)
    if own is None:
        return None
    conflict = _start_conflict(conn, task_id, t)
    members = _queue_members(conn, task_id, t, own)
    ordered = queue_order(conn, list(members))
    holds = _holds_queue(conn, t)
    if conflict is None:
        if holds or len(ordered) == 1:
            return None
        path = sorted(filter(None, (_shared_zone(own, _own_paths(row["zones"]))
                                    for m, row in members.items()
                                    if m != task_id)))[0]
        reason = ""
    else:
        kind, path, other_id, other_state = conflict
        reason = _reason(kind, other_id, other_state)
    return QueueWait(path, reason, ordered.index(task_id) + 1, len(ordered),
                     holds)


def cmd_zone_reorder(task_ids_in_order: list[str]) -> None:
    """Явная операторская перестановка очереди ожидания зоны (требование
    9, AC-9): `task_ids_in_order` становится порядком `queue_order` для
    этого же множества id, независимо от времени approve их SPEC. Пустой
    перечень — отказ с подсказкой формы вызова (SPEC
    01M4JC5B3TYFCVY51RKZ1AM1VF, требование 6)."""
    if not task_ids_in_order:
        sys.exit("[очередь ожидания зоны] не названы задачи — форма вызова: "
                 "zone-reorder <id1> <id2> ...")
    conn = store.db()
    resolved = [store.resolve_task_id(conn, tid) for tid in task_ids_in_order]
    for position, task_id in enumerate(resolved):
        store.update_task(conn, task_id, zone_queue_position=position)
    print(f"[очередь ожидания зоны] переставлена Оператором: "
          f"{', '.join(resolved)}")
