"""Состояние задач: БД, журнал шагов, смена состояния, запросы по областям.

Единственный модуль, который пишет SQL (ADR-0003 3ж) вместе с
`orchestrator/schema.py` — туда вынесены DDL (`SCHEMA`) и `migrate`
(roadmap §3, фаза R, пункт R6): раньше они жили вперемешку с запросами
по задачам, журналу, lease, алертам, канарейке, зонам в одном файле, и
каждая новая колонка правила его целиком, что регулярно конфликтовало
на подтяжке. `create_schema`/`migrate`/`add_column`/`table_columns`
здесь — реэкспорт объектов `schema.py` под прежними именами: вызовы и
тестовые подмены (`mock.patch.object(store, "migrate", ...)`) продолжают
работать без изменений.

Остальные модули зовут здешние функции по имени. Смысл не в слое ради
слоя, а в том, что смена движка (Postgres — по триггеру «второй
писатель», не по эпохе) правит два файла, а не семь.

БД одна на все target'ы: кошелёк Оператора один, суммарные лимиты
и тренды считаются одним запросом. Принадлежность строки проекту
хранит колонка `target` и у задач, и у записей журнала.
"""
import json
import re
import sqlite3
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import config, session
from .schema import SCHEMA, add_column, create_schema, migrate, table_columns
from .schema import (CLOSED_AS_DIVIDED, CLOSED_AS_MERGED_UPSTREAM,  # noqa: F401
                     CLOSED_AS_MERGED_UPSTREAM_OTHER, DIVIDED_DETAIL_PREFIX)

TASK_ID = re.compile(r"\AT(\d+)\Z")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def register_observation(conn, target: str, client: str, chat: str,
                         session_id: str, task_ids: list[str]) -> str:
    observation_id = uuid.uuid4().hex
    with conn:
        conn.execute(
            "INSERT INTO observations(id, target, client, chat, session_id, state, "
            "last_seen_at, created_at, notified_step_id, notified_alert_id, "
            "acknowledged_step_id, acknowledged_alert_id, acknowledged_at) VALUES "
            "(?, ?, ?, ?, ?, 'active', NULL, ?, "
            "(SELECT COALESCE(MAX(id), 0) FROM steps), "
            "(SELECT COALESCE(MAX(id), 0) FROM alerts), "
            "(SELECT COALESCE(MAX(id), 0) FROM steps), "
            "(SELECT COALESCE(MAX(id), 0) FROM alerts), ?)",
            (observation_id, target, client, chat, session_id, now(),
             datetime.now(timezone.utc).isoformat()))
        conn.executemany("INSERT INTO observation_tasks(observation_id, task_id) VALUES (?, ?)",
                         [(observation_id, task_id) for task_id in task_ids])
    return observation_id


def observation(conn, observation_id: str):
    return conn.execute("SELECT * FROM observations WHERE id=?", (observation_id,)).fetchone()


def observation_tasks(conn, observation_id: str) -> list[str]:
    return [r[0] for r in conn.execute(
        "SELECT task_id FROM observation_tasks WHERE observation_id=? AND enabled=1 ORDER BY task_id",
        (observation_id,))]


def observed_runs(conn, observation_id: str):
    return conn.execute(
        "SELECT task_id, pid, log FROM observed_runs WHERE observation_id=? ORDER BY id",
        (observation_id,)).fetchall()


def stop_observation(conn, observation_id: str) -> None:
    with conn:
        conn.execute("UPDATE observations SET state='stopped' WHERE id=?",
                     (observation_id,))


def add_observation_tasks(conn, observation_id: str, task_ids: list[str]) -> None:
    with conn:
        conn.executemany(
            "INSERT INTO observation_tasks(observation_id, task_id, enabled) VALUES (?, ?, 1) "
            "ON CONFLICT(observation_id, task_id) DO UPDATE SET enabled=1",
            [(observation_id, task_id) for task_id in task_ids])


def remove_observation_tasks(conn, observation_id: str, task_ids: list[str]) -> None:
    with conn:
        conn.executemany(
            "DELETE FROM observation_tasks WHERE observation_id=? AND task_id=?",
            [(observation_id, task_id) for task_id in task_ids])


def disable_task_observation(conn, task_id: str) -> None:
    with conn:
        conn.execute("UPDATE observation_tasks SET enabled=0 WHERE task_id=?",
                     (task_id,))


def touch_observation(conn, observation_id: str) -> bool:
    timestamp = datetime.now(timezone.utc).isoformat()
    with conn:
        cursor = conn.execute(
            "UPDATE observations SET last_seen_at=? WHERE id=? AND state='active'",
            (timestamp, observation_id))
    return cursor.rowcount == 1


def journal_maxima(conn) -> tuple[int, int]:
    """Current `MAX(steps.id)` and `MAX(alerts.id)`; 0 for an empty table."""
    top_step = conn.execute("SELECT COALESCE(MAX(id), 0) FROM steps").fetchone()[0]
    return top_step, max_alert_id(conn)


def observation_steps_since(conn, observation_id: str, since_id: int,
                            through_id: int) -> list:
    """One ordered journal query for the complete enabled task set."""
    return conn.execute(
        f"SELECT {_BULK_STEP_COLUMNS} FROM steps WHERE id>? AND id<=? AND task_id IN "
        "(SELECT task_id FROM observation_tasks WHERE observation_id=? AND enabled=1) "
        "ORDER BY id", (since_id, through_id, observation_id)).fetchall()


def advance_notified(conn, observation_id: str, step_id: int, alert_id: int,
                     pid: int, started_at: str) -> bool:
    with conn:
        changed = conn.execute(
            "UPDATE observations SET notified_step_id=MAX(notified_step_id, ?), "
            "notified_alert_id=MAX(notified_alert_id, ?) WHERE id=? AND "
            "state='active' AND pid=? AND started_at=?",
            (step_id, alert_id, observation_id, pid, started_at))
    return changed.rowcount == 1


def touch_claimed_observation(conn, observation_id: str, pid: int,
                              started_at: str) -> bool:
    with conn:
        changed = conn.execute(
            "UPDATE observations SET last_seen_at=? WHERE id=? AND "
            "state='active' AND pid=? AND started_at=?",
            (datetime.now(timezone.utc).isoformat(), observation_id,
             pid, started_at))
    return changed.rowcount == 1


def acknowledge_observation(conn, observation_id: str, step_id: int,
                            alert_id: int, client: str | None,
                            chat: str | None):
    """Confirm both positions under one SQLite write lock."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = observation(conn, observation_id)
        if row is None:
            raise ValueError("наблюдение не найдено")
        top_step, top_alert = journal_maxima(conn)
        if step_id > top_step or alert_id > top_alert:
            raise ValueError(f"пара выше текущих максимумов {top_step},{top_alert}")
        new_step = max(row["acknowledged_step_id"], step_id)
        new_alert = max(row["acknowledged_alert_id"], alert_id)
        advanced = (new_step, new_alert) != (row["acknowledged_step_id"],
                                               row["acknowledged_alert_id"])
        if advanced:
            conn.execute(
                "UPDATE observations SET acknowledged_step_id=?, "
                "acknowledged_alert_id=?, acknowledged_at=?, "
                "acknowledged_client=?, acknowledged_chat=? WHERE id=?",
                (new_step, new_alert, datetime.now(timezone.utc).isoformat(),
                 client, chat, observation_id))
        conn.commit()
        return advanced, observation(conn, observation_id)
    except BaseException:
        conn.rollback()
        raise


def claim_observation(conn, observation_id: str, pid: int, host: str,
                      started_at: str, takeover: bool,
                      notify: bool = False) -> tuple:
    """Atomically take an observation after checking the previous owner."""
    import os
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = observation(conn, observation_id)
        if row is None or row["state"] != "active":
            raise ValueError("наблюдение не найдено или прекращено")
        previous = (row["pid"], row["hostname"])
        # Совпавший PID — свой, только если совпал и хост: тот же номер
        # процесса на другой машине — чужой дозор.
        own = row["pid"] == pid and row["hostname"] == host
        if row["pid"] and not takeover and not own:
            if row["hostname"] != host:
                raise ValueError(f"дозор {row['pid']}@{row['hostname']} на другом хосте; используйте --takeover")
            try:
                os.kill(row["pid"], 0)
            except ProcessLookupError:
                pass
            except PermissionError:
                raise ValueError(f"дозор {row['pid']}@{host} уже работает; используйте --takeover")
            else:
                raise ValueError(f"дозор {row['pid']}@{host} уже работает; используйте --takeover")
        changed = conn.execute(
            "UPDATE observations SET pid=?, hostname=?, started_at=?, "
            "last_seen_at=?, notify=? WHERE id=? AND pid IS ?",
            (pid, host, started_at, started_at, int(notify),
             observation_id, previous[0]))
        if changed.rowcount != 1:
            raise ValueError("владелец наблюдения изменился при захвате")
        conn.commit()
        return previous
    except BaseException:
        conn.rollback()
        raise


def release_observation(conn, observation_id: str, pid: int,
                        started_at: str) -> None:
    with conn:
        conn.execute("UPDATE observations SET pid=NULL WHERE id=? AND pid=? "
                     "AND started_at=?", (observation_id, pid, started_at))


def matching_observation(conn, task_id: str, target: str, session_id: str):
    """Наблюдение отсоединённого запуска без `--observation` (SPEC
    01M4FZ6QYPPKYQZFEX14QH8XT6, требование 1): самое свежее активное
    наблюдение сессии и проекта с включённой задачей, при равной свежести —
    созданное позже. Пара клиент/чат в выборе не участвует."""
    rows = conn.execute(
        "SELECT o.* FROM observations o JOIN observation_tasks ot ON ot.observation_id=o.id "
        "WHERE o.target=? AND o.session_id=? AND o.state='active' "
        "AND ot.task_id=? AND ot.enabled=1 "
        "ORDER BY o.last_seen_at DESC, o.created_at DESC, o.rowid DESC",
        (target, session_id, task_id)).fetchall()
    return rows[0] if rows else None


def session_observations(conn, task_id: str, target: str, session_id: str):
    """Активные наблюдения сессии и проекта с признаком `task_enabled` задачи.

    Порядок — тот, которым подсказка запуска выбирает наблюдение (SPEC
    01M3XTFJCC5TG63FHW907GQM4D, требование 5): сначала те, где задача
    включена, внутри — самая свежая связь, как у `matching_observation`.
    """
    return conn.execute(
        "SELECT o.*, COALESCE(ot.enabled, 0) AS task_enabled FROM observations o "
        "LEFT JOIN observation_tasks ot ON ot.observation_id=o.id AND ot.task_id=? "
        "WHERE o.target=? AND o.session_id=? AND o.state='active' "
        "ORDER BY task_enabled DESC, o.last_seen_at DESC, o.created_at DESC, o.rowid DESC",
        (task_id, target, session_id)).fetchall()


def record_observed_run(conn, observation_id: str, task_id: str,
                        pid: int, log: str) -> None:
    with conn:
        conn.execute("INSERT INTO observed_runs(observation_id, task_id, pid, log, started_at) "
                     "VALUES (?, ?, ?, ?, ?)", (observation_id, task_id, pid, log, now()))


class _AutoClosingConnection(sqlite3.Connection):
    """Соединение `db()`, брошенное без явного `close()`, закрывается пультом.

    `db()` зовётся сотнями мест кодовой базы инлайн (`store.get_task(
    store.db(), ...)`), без переменной, которую вызывающий код мог бы
    закрыть явно (tasks/T090/SPEC.md, требование 1) — переписывать каждое
    такое место несоразмерно требованию. Соединение `sqlite3` в CPython
    3.11+ сидит в цикле ссылок (кэш выражений держит само соединение), и
    счётчик ссылок его не освобождает: без сборки циклов брошенные
    соединения копили дескрипторы БД и WAL сотнями (SPEC
    01M5G6PDQA7AYDYDPA7DD5JD4S). Поэтому брошенные соединения закрывает
    учёт `db()` (`_TRACKED`): каждый вызов `db()` просматривает его и
    закрывает соединение, на которое кроме учёта и собственного цикла
    никто не ссылается (`_close_abandoned`). Явный `close()` вызывающего
    кода выводит соединение из учёта сам: закрытое соединение разрывает
    свой цикл, число ссылок падает ниже эталона, и просмотр его бы уже не
    узнал — учёт рос бы без предела.

    `__del__` остаётся для соединений, вышедших из учёта (закрытие из
    чужого потока не удалось), — их добивает сборка циклов. Он закрывает
    БД раньше, чем её увидит С-уровневый деаллокатор `sqlite3.Connection`
    — именно он печатает `ResourceWarning: unclosed database`, если объект
    уничтожается незакрытым.

    Финализация из потока, отличного от создавшего соединение (сборщик
    мусора добивает объект там, куда его занесла последняя ссылка), —
    штатный случай: sqlite3 запрещает `close()` не из своего потока и
    поднимает `ProgrammingError`, соединение всё равно безопасно
    освобождается интерпретатором. Перехват узкий — только этот класс
    исключения — чтобы не скрыть настоящую ошибку `close()` (CR-2).
    """

    def close(self):
        super().close()
        with _TRACKED_LOCK:
            _TRACKED.pop(id(self), None)

    def __del__(self):
        # Мимо `close()` этого класса: финализатор может сработать при
        # сборке циклов внутри `_close_abandoned`, где `_TRACKED_LOCK` уже
        # взят, а финализируемого соединения в учёте нет (учёт держит
        # сильные ссылки).
        try:
            sqlite3.Connection.close(self)
        except sqlite3.ProgrammingError:
            pass


#: Файлы БД пульта относительно корня дерева: `config.DB` (`.artel/state.db`
#: корня, из которого импортирован пакет) и его спутники SQLite (SPEC
#: 01M4FYTB8QWJNHYCP35K8QC4E3). В рабочей копии задачи их быть не должно:
#: тест, импортировавший пакет из неё, читает такой файл как БД пульта.
TREE_DB_FILES = tuple(f".artel/state.db{suffix}"
                      for suffix in ("", "-wal", "-shm", "-journal"))


def tree_db_files(root) -> list[str]:
    """Файлы БД пульта (`TREE_DB_FILES`), лежащие в дереве `root`. Дерево —
    сам корень пульта (его `.artel/state.db` и есть `config.DB`): файлы на
    месте, но это действующая БД, а не лишняя копия — список пуст."""
    if (Path(root) / TREE_DB_FILES[0]).resolve() == config.DB.resolve():
        return []
    return [rel for rel in TREE_DB_FILES if (Path(root) / rel).is_file()]


def db_readonly(path: Path | None = None, *,
                rows: bool = True) -> sqlite3.Connection:
    """Соединение с БД `path` только на чтение (`mode=ro`); `None` —
    `config.DB` на момент вызова (SPEC 01M5MHVFQ9SC6EDRH34F8THNQ3).

    Единственное место такого открытия: файл не создаётся, `db()` не
    зовётся, режим журнала не меняется. Существование файла и исключения
    `sqlite3` — забота вызывающего: тексты отказов у читателей разные."""
    if path is None:
        path = config.DB
    conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    if rows:
        conn.row_factory = sqlite3.Row
    return conn


def db_usable() -> bool:
    """БД пульта пригодна для чтения: файл `config.DB` есть и несёт таблицу
    `tasks` (SPEC 01M4FYTB8QWJNHYCP35K8QC4E3, требование 1).

    Пустой файл, SQLite без схемы и чужой файл — «не пригодна», как и
    отсутствие файла: читатели, проверявшие только `exists()`, падали на
    таком файле `no such table: tasks` (09.10). Проверка открывает файл
    только на чтение (`mode=ro`) и `store.db()` не зовёт — ни файл, ни его
    режим журнала чтение не меняет (требование 2)."""
    if not config.DB.is_file():
        return False
    try:
        conn = db_readonly(rows=False)
    except sqlite3.Error:
        return False
    try:
        row = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                           "AND name='tasks'").fetchone()
    except sqlite3.Error:
        return False
    finally:
        conn.close()
    return row is not None


#: Учёт выданных `db()` соединений (SPEC 01M5G6PDQA7AYDYDPA7DD5JD4S,
#: требование 1): `id` -> соединение, сильные ссылки. Эталон числа ссылок
#: брошенного соединения — атрибут `abandoned_refs` самого соединения.
_TRACKED: dict = {}
_TRACKED_LOCK = threading.Lock()


def db_tracked_count() -> int:
    """Число соединений в учёте `db()` сейчас."""
    with _TRACKED_LOCK:
        return len(_TRACKED)


def _close_abandoned() -> None:
    """Закрывает соединения учёта, на которые никто, кроме учёта и их
    собственного цикла ссылок, не ссылается. Вызывается под `_TRACKED_LOCK`.

    Число ссылок замеряется в тех же условиях, что эталон в `db()`: на
    соединение ссылаются учёт, его цикл и одна локальная переменная `conn`.
    Любая внешняя ссылка (переменная, курсор, связанный метод, `closing`)
    добавляет к счётчику хотя бы единицу — такое соединение не трогается.
    Соединение чужого потока `close()` отвергает `ProgrammingError`: оно
    выходит из учёта, и дальше его освобождает сборка циклов (`__del__`).
    """
    for key in list(_TRACKED):
        conn = _TRACKED[key]
        if sys.getrefcount(conn) - 1 != conn.abandoned_refs:
            continue
        del _TRACKED[key]
        try:
            # Мимо `close()` класса: блокировка учёта уже взята.
            sqlite3.Connection.close(conn)
        except sqlite3.ProgrammingError:
            pass


def db() -> sqlite3.Connection:
    config.DB.parent.mkdir(exist_ok=True)
    with _TRACKED_LOCK:
        _close_abandoned()
    conn = sqlite3.connect(config.DB, factory=_AutoClosingConnection)
    conn.row_factory = sqlite3.Row
    enable_wal(conn)
    migrate(conn)
    restore_review_checkpoint_history(conn)
    with _TRACKED_LOCK:
        _TRACKED[id(conn)] = conn
        # Эталон — замер, а не число: внутренних ссылок цикла у соединения
        # столько, сколько их заводит данная версия CPython. Минус один —
        # ссылка локальной переменной `conn`.
        conn.abandoned_refs = sys.getrefcount(conn) - 1
    return conn


def enable_wal(conn: sqlite3.Connection) -> str:
    """Включает WAL и возвращает фактический режим журнала БД.

    Читатель перестаёт блокировать писателя — это подготовка к панели
    и поллеру, которые читают ту же БД (ADR-0003 3ж). Режим хранится
    в файле БД, так что включение идемпотентно.

    Файловая система без поддержки WAL (сетевая шара) оставляет прежний
    режим — и это не повод не запускать CLI: сообщать «журнал БД
    остался в режиме X» есть кому (doctor, A3), а падать здесь незачем.
    """
    try:
        row = conn.execute("PRAGMA journal_mode=WAL").fetchone()
    except sqlite3.Error:
        return "unknown"
    return row[0] if row else "unknown"


# ===== Задачи и переходы =====


def task_number(task_id: str) -> int:
    """Номер задачи из идентификатора; 0 — идентификатор не нумерованный."""
    match = TASK_ID.match(task_id or "")
    return int(match.group(1)) if match else 0


def seed_task_counters(conn: sqlite3.Connection) -> None:
    """Заводит счётчик номеров каждому target'у, у которого его ещё нет.

    Начальное значение — за МАКСИМАЛЬНЫМ существующим номером задач
    target'а, а не за их количеством: строка, ушедшая в архив, номер
    не освобождает (ADR-0003 3ж). Засев идёт на миграции, то есть до
    любой архивации, которую сделает уже новый код.

    Источник максимума — не только строки `tasks` (БД может быть пуста
    или вовсе не существовать, холодный старт), но и наблюдаемый мир:
    `coldstart.observed_max_task_number` (SPEC T049, требование 1–2,
    ADR-0005 п.5) — каталоги задач, ветки `task/*`, RETRO, история main.
    Множество target'ов для посева — не только те, что засветились
    строками `tasks` (у только что подключённого/потерявшего БД target'а
    таких строк нет вовсе), но и все, объявленные `targets.yaml`
    (REVIEW T049 итерации 1, замечание major): именно этой декларации
    соответствуют каталоги `.artel/projects/<target>/tasks/`, которые
    `coldstart` и сканирует для «прочих target». Невалидный
    `targets.yaml` не должен ронять посев счётчиков — используется
    best-effort (пусто при `TargetsError`, ту же проверку файла отдельно
    делает `doctor`). Дорогой скан (FS + git-подпроцессы) платится РОВНО
    ОДИН РАЗ на target — только пока у него ещё нет строки счётчика
    (`target not in known`); эта функция зовётся на КАЖДОМ `store.db()`
    (внутри `migrate`), так что после первого успешного посева следующие
    вызовы его не трогают. Отложенный импорт `coldstart`/`targets` — тем
    же приёмом, что `record_fixation` лениво зовёт `fixation`: `store.py`
    остаётся листом графа импортов на момент загрузки модуля.
    """
    from . import coldstart, targets
    known = {r["target"] for r in
             conn.execute("SELECT target FROM task_counters")}
    top: dict = {config.DEFAULT_TARGET: 0}
    for row in conn.execute("SELECT id, target FROM tasks"):
        target = row["target"] or config.DEFAULT_TARGET
        top[target] = max(top.get(target, 0), task_number(row["id"]))
    try:
        declared = targets.load()
    except targets.TargetsError:
        declared = {}
    for name in declared:
        top.setdefault(name, 0)
    for target, number in top.items():
        if target not in known:
            observed = coldstart.observed_max_task_number(target)
            top[target] = max(number, observed)
    for target, number in top.items():
        if target not in known:
            conn.execute(
                "INSERT INTO task_counters (target, next_number) VALUES (?,?)",
                (target, number + 1))
    conn.commit()


def counter_targets(conn: sqlite3.Connection) -> set:
    """Target'ы, у которых уже есть строка счётчика номеров (doctor A3,
    SPEC T049, требование 3)."""
    return {r["target"] for r in conn.execute("SELECT target FROM task_counters")}


def task_exists(conn: sqlite3.Connection, task_id: str) -> bool:
    """Есть ли строка задачи с этим id — без исключения `get_task` при
    отсутствии (SPEC T049: синтетическая строка пересева расхода
    проверяется на существование перед `insert_task`)."""
    return conn.execute("SELECT 1 FROM tasks WHERE id=?",
                        (task_id,)).fetchone() is not None


def task_state(conn: sqlite3.Connection, task_id: str) -> str | None:
    """Состояние задачи; `None` — строки нет. Без отказа `get_task`:
    зависимости `merge_after` (SPEC 01M44EP0D47F498TEE08MNGBYT) читаются
    по одной, и пропавшая из БД зависимость — данные, а не конец команды."""
    row = conn.execute("SELECT state FROM tasks WHERE id=?",
                       (task_id,)).fetchone()
    return row["state"] if row is not None else None


def peek_task_number(conn: sqlite3.Connection, target: str) -> int:
    """Номер следующей задачи БЕЗ расхода счётчика.

    `cmd_new` (SPEC T048, требование 1) обязан проверить коллизию ветки
    ДО решения расходовать номер — отказ не имеет права стоить задаче
    номера. Читает то же самое, что и первый шаг `next_task_number`, но
    без транзакции и без записи: сам расход остаётся только за
    `next_task_number`.
    """
    row = conn.execute(
        "SELECT next_number FROM task_counters WHERE target=?",
        (target,)).fetchone()
    return row["next_number"] if row is not None else 1


def next_task_number(conn: sqlite3.Connection, target: str) -> int:
    """Номер следующей задачи target'а; счётчик сдвигается тем же вызовом.

    Номера не переиспользуются: счётчик не смотрит на строки задач вовсе,
    поэтому ни удаление строки, ни её уход в архив номер не возвращают.

    Чтение и сдвиг счётчика — одна транзакция на запись, взятая до чтения
    (`BEGIN IMMEDIATE`). Без неё SELECT остаётся вне транзакции — python
    открывает её только на UPDATE, — и два одновременных `new` читают один
    и тот же номер: второй `insert_task` падает IntegrityError. WAL
    (требование 5) заводится ровно ради второго процесса на этой БД, так
    что гонка перестаёт быть теоретической. Синтаксис у транзакции
    диалектный, схема — нет: переносимость схемы (ADR-0003 3ж) это
    не трогает, у Postgres роль `BEGIN IMMEDIATE` играет `SELECT ... FOR
    UPDATE`.
    """
    conn.commit()  # чужая незакрытая транзакция не даст взять свою
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute(
            "SELECT next_number FROM task_counters WHERE target=?",
            (target,)).fetchone()
        number = row["next_number"] if row is not None else 1
        if row is None:
            conn.execute(
                "INSERT INTO task_counters (target, next_number) VALUES (?,?)",
                (target, number + 1))
        else:
            conn.execute(
                "UPDATE task_counters SET next_number=? WHERE target=?",
                (number + 1, target))
    except BaseException:
        conn.rollback()
        raise
    conn.commit()
    return number


def insert_task(conn: sqlite3.Connection, task_id: str, title: str,
                state: str, branch: str, target: str,
                budget_usd: float, *, is_canary: bool = False,
                model_set: str | None = None,
                model_set_members: str | None = None,
                epic_id: str | None = None) -> None:
    """Заводит строку задачи (команда `new`).

    `epic_id` — эпик задачи (`new --epic`, часть деления; SPEC
    01M5TBBDFS6DWQY6MS263T1KPY, требование 4): тем же INSERT, что и строка, —
    в транзакции привязки, которую открыл вызывающий.

    `is_canary` — keyword-only, дефолт `False` не меняет поведение
    существующих вызывателей (tasks/T065/SPEC.md, требование 6):
    единственный, кто передаёт `True`, — `catalog.cmd_new(..., canary=True)`
    из команды `canary`.

    `model_set`/`model_set_members` — набор моделей задачи и его состав
    (JSON) с `new --set` (SPEC 01M3YCHS4F08VTV6XX10VF92H3, требование 1):
    пишутся тем же INSERT, что и строка, — задачи «без набора на миг»
    между двумя запросами не бывает.
    """
    stamp = now()
    conn.execute(
        "INSERT INTO tasks (id,title,state,branch,target,budget_usd,"
        "is_canary,model_set,model_set_members,epic_id,created_at,updated_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (task_id, title, state, branch, target, budget_usd,
         int(is_canary), model_set, model_set_members, epic_id, stamp, stamp))
    conn.commit()


# ===== Эпики (SPEC 01M5TBBDFS6DWQY6MS263T1KPY) =====
#
# Помощники записи ниже НЕ делают `commit`: команды эпика и привязка
# исполняются одной транзакцией `begin_immediate` (требование 4), а
# закрывает её запись журнала — последней (требование 14).


def begin_immediate(conn: sqlite3.Connection) -> None:
    """Открывает транзакцию записи до первого чтения: проверки команды
    видят состояние, которое никто не изменит до её `commit`."""
    conn.commit()  # чужая незакрытая транзакция не даст взять свою
    conn.execute("BEGIN IMMEDIATE")


def get_epic(conn: sqlite3.Connection, epic_id: str) -> sqlite3.Row | None:
    """Строка эпика; `None` — эпика нет."""
    return conn.execute("SELECT * FROM epics WHERE id=?",
                        (epic_id,)).fetchone()


def insert_epic(conn: sqlite3.Connection, epic_id: str, project: str,
                title: str, goal: str, envelope_usd: float | None) -> None:
    conn.execute(
        "INSERT INTO epics (id, project, title, goal, envelope_usd, state,"
        " created_at) VALUES (?,?,?,?,?,'open',?)",
        (epic_id, project, title, goal, envelope_usd, now()))


def update_epic(conn: sqlite3.Connection, epic_id: str, **fields) -> None:
    """Правит поля строки эпика; имена полей сверяются со схемой, как у
    `update_task`."""
    if not fields:
        return
    unknown = fields.keys() - table_columns(conn, "epics")
    if unknown:
        raise ValueError(f"epics: нет колонок {', '.join(sorted(unknown))}")
    assignments = ", ".join(f"{name}=?" for name in fields)
    conn.execute(f"UPDATE epics SET {assignments} WHERE id=?",
                 (*fields.values(), epic_id))


def set_task_epic(conn: sqlite3.Connection, task_id: str,
                  epic_id: str | None) -> None:
    conn.execute("UPDATE tasks SET epic_id=?, updated_at=? WHERE id=?",
                 (epic_id, now(), task_id))


def task_epic_id(conn: sqlite3.Connection, task_id: str) -> str | None:
    """Эпик задачи; `None` — задачи нет или она без эпика. Без отказа
    `get_task`: алерт конверта после начисления (SPEC
    01M5TBCY7WTN121S136XP2C6SR) не завершает шаг из-за пропавшей строки."""
    row = conn.execute("SELECT epic_id FROM tasks WHERE id=?",
                       (task_id,)).fetchone()
    return row["epic_id"] if row is not None else None


def epic_tasks(conn: sqlite3.Connection, epic_id: str) -> list:
    """Задачи эпика по возрастанию id."""
    return conn.execute("SELECT * FROM tasks WHERE epic_id=? ORDER BY id",
                        (epic_id,)).fetchall()


def project_epics(conn: sqlite3.Connection, project: str) -> list:
    """Эпики проекта по возрастанию id."""
    return conn.execute("SELECT * FROM epics WHERE project=? ORDER BY id",
                        (project,)).fetchall()


def project_tasks(conn: sqlite3.Connection, project: str) -> list:
    """Задачи проекта по возрастанию id; строка без `target` — артели,
    как у `task_target`."""
    return conn.execute(
        "SELECT * FROM tasks WHERE COALESCE(target, ?)=? ORDER BY id",
        (config.DEFAULT_TARGET, project)).fetchall()


def project_branch_tasks(conn: sqlite3.Connection, project: str,
                         names: list) -> list:
    """Задачи проекта в любом состоянии, чья ветка — одно из имён `names`
    (занятость имени ветки при шаблоне не по умолчанию, SPEC
    01M5WDB7F14SQ30QVWJY2XYBG2, требование 2)."""
    marks = ",".join("?" * len(names))
    return conn.execute(
        f"SELECT id, branch, state FROM tasks WHERE COALESCE(target, ?)=? "
        f"AND branch IN ({marks})",
        (config.DEFAULT_TARGET, project, *names)).fetchall()


# ===== Внешние ссылки задач и эпиков (SPEC 01M5TBFH5VZ7GSRXX7VNKHFCCQ) =====

REF_KIND_TASK = "task"
REF_KIND_EPIC = "epic"
REF_KINDS = (REF_KIND_TASK, REF_KIND_EPIC)
# Порядок ссылок объекта — время записи (требование 8); копия части
# деления несёт время родителя, поэтому за ним — порядок вставки.
_REFS_ORDER = "ORDER BY created_at, id"


def insert_external_ref(conn: sqlite3.Connection, kind: str, object_id: str,
                        system: str, key: str, url: str | None, by: str,
                        at: str | None = None) -> bool:
    """Ссылка объекта; `False` — такая (объект, система, ключ) уже есть и
    вторая строка не записана (требование 7)."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO external_refs (kind, object_id, system, key,"
        " url, created_by, created_at) VALUES (?,?,?,?,?,?,?)",
        (kind, object_id, system, key, url, by, at or now()))
    conn.commit()
    return cur.rowcount > 0


def insert_verify_mark(conn: sqlite3.Connection, task_id: str, name: str,
                       sha: str, summary: str, visit_step_id: int,
                       by: str) -> None:
    """Отметка ручной проверки `verify-ok` (SPEC 01M6F3DKM3KB2JYMD0J50YRBPE,
    требование 3): проверка `name` задачи по голове `sha` в визите
    `verifying`, начатом записью журнала `visit_step_id`."""
    conn.execute(
        "INSERT INTO verify_marks (task_id, name, sha, summary, visit_step_id,"
        " created_by, created_at) VALUES (?,?,?,?,?,?,?)",
        (task_id, name, sha, summary, visit_step_id, by, now()))
    conn.commit()


def verify_marked_names(conn: sqlite3.Connection, task_id: str, sha: str,
                        visit_step_id: int) -> set:
    """Имена проверок, отмеченных по голове `sha` в визите `visit_step_id`."""
    return {row["name"] for row in conn.execute(
        "SELECT name FROM verify_marks WHERE task_id=? AND sha=? "
        "AND visit_step_id=?", (task_id, sha, visit_step_id))}


def insert_suite_cost(conn: sqlite3.Connection, target: str, sha: str,
                      summary: str, reason: str) -> bool:
    """Сводка цены набора тестов коммита `sha` проекта (SPEC
    01M6Y44ZPXPQCNYDXQG6FMZPK5, требование 5); `False` — сводка этого sha
    уже есть, она не меняется."""
    cur = conn.execute(
        "INSERT OR IGNORE INTO suite_costs (target, sha, recorded_at, summary,"
        " reason) VALUES (?,?,?,?,?)", (target, sha, now(), summary, reason))
    conn.commit()
    return cur.rowcount == 1


def suite_costs(conn: sqlite3.Connection, target: str) -> list:
    """Сводки цены набора проекта — позже записанные первыми."""
    return conn.execute(
        "SELECT * FROM suite_costs WHERE target=? "
        "ORDER BY recorded_at DESC, rowid DESC", (target,)).fetchall()


def suite_cost_targets(conn: sqlite3.Connection) -> list:
    """Проекты, у которых есть сводка цены набора."""
    return [row["target"] for row in conn.execute(
        "SELECT DISTINCT target FROM suite_costs ORDER BY target")]


# ===== Наблюдение за sha слияния (SPEC 01M91HJWSKEQRK9F21A8Q7N3ZY) =====
#
# Каждая функция — одна транзакция `BEGIN IMMEDIATE` (требование 2): запись
# журнала задачи — своей вставкой без `journal`, чей промежуточный `commit`
# разорвал бы транзакцию; исключение внутри откатывает её целиком, иначе
# соединение осталось бы в транзакции, и чужой `commit` зафиксировал бы
# половину записей.


def _merge_ci_journal(conn: sqlite3.Connection, task_id: str, actor: str,
                      action: str, detail: str) -> None:
    conn.execute(
        "INSERT INTO steps (task_id, target, ts, actor, action, detail,"
        " session_id) VALUES (?,?,?,?,?,?,?)",
        (task_id, task_target(conn, task_id), now(), actor, action, detail,
         session.resolve_session_id(None)))


def _merge_ci_transaction(conn: sqlite3.Connection, body):
    if conn.in_transaction:
        conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        result = body()
    except BaseException:
        conn.rollback()
        raise
    if result is False:
        conn.rollback()
    else:
        conn.commit()
    return result


def merge_ci_watch_add(conn: sqlite3.Connection, task_id: str, sha: str,
                       actor: str, action: str, detail: str) -> bool:
    """Строка наблюдения за `sha` и запись журнала задачи; `False` — строка
    этого sha уже есть, ни таблица, ни журнал не меняются."""
    def body():
        cur = conn.execute(
            "INSERT OR IGNORE INTO merge_ci_watch (sha, task_id, recorded_at)"
            " VALUES (?,?,?)", (sha, task_id, now()))
        if cur.rowcount != 1:
            return False
        _merge_ci_journal(conn, task_id, actor, action, detail)
        return True
    return _merge_ci_transaction(conn, body)


def merge_ci_due(conn: sqlite3.Connection, now_ts: str, recorded_before: str,
                 read_before: str) -> list:
    """Строки без исхода, записанные не позже `recorded_before` и не
    читанные позже `read_before`; выбор и отметка `last_read_at = now_ts` —
    одной транзакцией, так что два процесса не прочитают строку дважды."""
    def body():
        rows = conn.execute(
            "SELECT * FROM merge_ci_watch WHERE outcome='' AND recorded_at<=?"
            " AND (last_read_at='' OR last_read_at<=?)"
            " ORDER BY recorded_at, sha",
            (recorded_before, read_before)).fetchall()
        for row in rows:
            conn.execute("UPDATE merge_ci_watch SET last_read_at=? WHERE sha=?",
                         (now_ts, row["sha"]))
        return rows
    return _merge_ci_transaction(conn, body)


def merge_ci_late(conn: sqlite3.Connection, sha: str) -> int:
    """Ещё одно позднее чтение строки `sha`; новое значение `late_reads`."""
    def body():
        conn.execute("UPDATE merge_ci_watch SET late_reads=late_reads+1"
                     " WHERE sha=?", (sha,))
        row = conn.execute("SELECT late_reads FROM merge_ci_watch WHERE sha=?",
                           (sha,)).fetchone()
        return row["late_reads"] if row is not None else 0
    return _merge_ci_transaction(conn, body)


def merge_ci_finish(conn: sqlite3.Connection, sha: str, outcome: str,
                    actor: str, action: str, detail: str) -> bool:
    """Исход строки `sha` и запись журнала её задачи; `False` — исход уже
    записан (или строки нет), ничего не меняется."""
    def body():
        row = conn.execute("SELECT task_id, outcome FROM merge_ci_watch"
                           " WHERE sha=?", (sha,)).fetchone()
        if row is None or row["outcome"]:
            return False
        conn.execute("UPDATE merge_ci_watch SET outcome=? WHERE sha=?",
                     (outcome, sha))
        _merge_ci_journal(conn, row["task_id"], actor, action, detail)
        return True
    return _merge_ci_transaction(conn, body)


def delete_external_ref(conn: sqlite3.Connection, kind: str, object_id: str,
                        system: str, key: str) -> bool:
    """Снимает ссылку; `False` — её не было."""
    cur = conn.execute(
        "DELETE FROM external_refs WHERE kind=? AND object_id=? AND system=?"
        " AND key=?", (kind, object_id, system, key))
    conn.commit()
    return cur.rowcount > 0


def external_refs(conn: sqlite3.Connection, kind: str, object_id: str) -> list:
    """Ссылки объекта в порядке записи."""
    return conn.execute(
        f"SELECT * FROM external_refs WHERE kind=? AND object_id=? {_REFS_ORDER}",
        (kind, object_id)).fetchall()


def project_external_refs(conn: sqlite3.Connection, kind: str,
                          project: str) -> list:
    """Ссылки задач (`kind='task'`) или эпиков проекта одним запросом, в
    порядке записи — модель доски не читает ссылки на каждую карточку."""
    owners = ("SELECT id FROM tasks WHERE COALESCE(target, ?)=?"
              if kind == REF_KIND_TASK else
              "SELECT id FROM epics WHERE project=?")
    params = ((config.DEFAULT_TARGET, project) if kind == REF_KIND_TASK
              else (project,))
    return conn.execute(
        f"SELECT * FROM external_refs WHERE kind=? AND object_id IN ({owners})"
        f" {_REFS_ORDER}", (kind, *params)).fetchall()


def copy_external_refs(conn: sqlite3.Connection, source_id: str,
                       target_id: str) -> None:
    """Ссылки задачи `source_id` — задаче `target_id` с прежними автором и
    временем записи (часть деления, требование 11)."""
    conn.execute(
        "INSERT OR IGNORE INTO external_refs (kind, object_id, system, key,"
        " url, created_by, created_at) SELECT kind, ?, system, key, url,"
        " created_by, created_at FROM external_refs WHERE kind=? AND"
        f" object_id=? {_REFS_ORDER}", (target_id, REF_KIND_TASK, source_id))
    conn.commit()


# ===== Надзор эпика `auto --epic` (SPEC 01M5TBF7JRZ6FGRR4K53KPAJDS) =====

# Автор записей журнала надзирающего процесса эпика: по нему `watch`
# доставляет их в сессию (требование 10) — без фильтра классов событий.
EPIC_SUPERVISOR_ACTOR = "epic-supervisor"


def epic_supervisor_row(conn, epic_id: str) -> sqlite3.Row | None:
    """Строка блокировки надзора эпика; `None` — блокировки нет."""
    return conn.execute("SELECT * FROM epic_supervisors WHERE epic_id=?",
                        (epic_id,)).fetchone()


def insert_epic_supervisor(conn, epic_id: str, pid: int, host: str,
                           started_at: str, session_id: str) -> None:
    """Без `commit`: блокировку берут внутри `begin_immediate`."""
    conn.execute("INSERT INTO epic_supervisors (epic_id, pid, host, "
                 "started_at, session_id) VALUES (?,?,?,?,?)",
                 (epic_id, pid, host, started_at, session_id))


def delete_epic_supervisor(conn, epic_id: str, pid: int | None = None) -> bool:
    """Снимает блокировку надзора эпика — при `pid` только строку этого
    процесса; `True` — строка была. Без `commit`, как `insert`."""
    if pid is None:
        cursor = conn.execute("DELETE FROM epic_supervisors WHERE epic_id=?",
                              (epic_id,))
    else:
        cursor = conn.execute("DELETE FROM epic_supervisors WHERE epic_id=? "
                              "AND pid=?", (epic_id, pid))
    return cursor.rowcount > 0


def insert_epic_child(conn, epic_id: str, task_id: str, pid: int, host: str,
                      started_at: str, step_id: int) -> None:
    with conn:
        conn.execute("INSERT INTO epic_children (epic_id, task_id, pid, host, "
                     "started_at, step_id) VALUES (?,?,?,?,?,?)",
                     (epic_id, task_id, pid, host, started_at, step_id))


def last_epic_children(conn, epic_id: str) -> dict:
    """{id задачи: строка последнего дочернего `auto` надзора эпика}."""
    rows = conn.execute(
        "SELECT * FROM epic_children WHERE id IN (SELECT MAX(id) FROM "
        "epic_children WHERE epic_id=? GROUP BY task_id)", (epic_id,)).fetchall()
    return {row["task_id"]: row for row in rows}


def session_active_observations(conn, session_id: str,
                                target: str | None = None) -> list:
    """Активные наблюдения сессии (при `target` — только этого проекта),
    свежие первыми — порядок `matching_observation`."""
    sql = "SELECT * FROM observations WHERE session_id=? AND state='active'"
    params: tuple = (session_id,)
    if target is not None:
        sql += " AND target=?"
        params += (target,)
    sql += " ORDER BY last_seen_at DESC, created_at DESC, rowid DESC"
    return conn.execute(sql, params).fetchall()


def epic_supervisor_steps_since(conn, epic_ids: set, since_id: int,
                                through_id: int) -> list:
    """Записи журнала надзора эпиков `epic_ids` в окне `(since_id,
    through_id]` по возрастанию `id` (требование 10)."""
    if not epic_ids:
        return []
    marks = ", ".join("?" for _ in epic_ids)
    return conn.execute(
        f"SELECT {_BULK_STEP_COLUMNS} FROM steps WHERE id>? AND id<=? "
        f"AND actor=? AND task_id IN ({marks}) ORDER BY id",
        (since_id, through_id, EPIC_SUPERVISOR_ACTOR, *sorted(epic_ids))).fetchall()


# ===== Черновики и решения эпика (SPEC 01M5TBFCVFNN95BHH0E9C6KBKB) =====

# Таблицы эпика, которые воссоздаёт `epic restore`, и их ключ строки.
EPIC_ROW_KEYS = {"epics": ("id",), "epic_drafts": ("epic_id", "number"),
                 "epic_decisions": ("epic_id", "number")}


def _next_epic_number(conn: sqlite3.Connection, table: str,
                      epic_id: str) -> int:
    """Наибольший номер эпика в `table` плюс один: номер отброшенного
    черновика не переиспользуется (требование 2)."""
    row = conn.execute(f"SELECT MAX(number) AS n FROM {table} WHERE epic_id=?",
                       (epic_id,)).fetchone()
    return (row["n"] or 0) + 1


def insert_draft(conn: sqlite3.Connection, epic_id: str, title: str, tz: str,
                 budget_usd: float | None, start_after: str | None,
                 merge_after: str | None) -> int:
    """Заводит черновик `draft` со следующим номером эпика; номер — ответ.
    Зовётся в транзакции `BEGIN IMMEDIATE`: номер и вставка не разойдутся."""
    number = _next_epic_number(conn, "epic_drafts", epic_id)
    conn.execute(
        "INSERT INTO epic_drafts (epic_id, number, title, tz, budget_usd, "
        "start_after, merge_after, state) VALUES (?,?,?,?,?,?,?,'draft')",
        (epic_id, number, title, tz, budget_usd, start_after, merge_after))
    return number


def get_draft(conn: sqlite3.Connection, epic_id: str,
              number: int) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM epic_drafts WHERE epic_id=? AND number=?",
        (epic_id, number)).fetchone()


def epic_drafts(conn: sqlite3.Connection, epic_id: str) -> list:
    """Черновики эпика по возрастанию номера."""
    return conn.execute(
        "SELECT * FROM epic_drafts WHERE epic_id=? ORDER BY number",
        (epic_id,)).fetchall()


def update_draft(conn: sqlite3.Connection, epic_id: str, number: int,
                 **fields) -> None:
    if not fields:
        return
    unknown = fields.keys() - table_columns(conn, "epic_drafts")
    if unknown:
        raise ValueError(f"epic_drafts: нет колонок {', '.join(sorted(unknown))}")
    assignments = ", ".join(f"{name}=?" for name in fields)
    conn.execute(f"UPDATE epic_drafts SET {assignments} WHERE epic_id=? "
                 f"AND number=?", (*fields.values(), epic_id, number))


def insert_decision(conn: sqlite3.Connection, epic_id: str, text: str,
                    for_kind: str, for_ref: str | None) -> int:
    """Строка решения эпика с текстом как есть; номер — ответ."""
    number = _next_epic_number(conn, "epic_decisions", epic_id)
    conn.execute(
        "INSERT INTO epic_decisions (epic_id, number, created_at, text, "
        "for_kind, for_ref) VALUES (?,?,?,?,?,?)",
        (epic_id, number, now(), text, for_kind, for_ref))
    return number


def epic_decisions(conn: sqlite3.Connection, epic_id: str) -> list:
    """Решения эпика по возрастанию номера."""
    return conn.execute(
        "SELECT * FROM epic_decisions WHERE epic_id=? ORDER BY number",
        (epic_id,)).fetchall()


def insert_epic_row(conn: sqlite3.Connection, table: str, row: dict) -> None:
    """Строка `epics`/`epic_drafts`/`epic_decisions` со всеми полями как есть
    (`epic restore`); имена полей сверяются со схемой."""
    if table not in EPIC_ROW_KEYS:
        raise ValueError(f"insert_epic_row: таблица {table} не таблица эпика")
    unknown = row.keys() - table_columns(conn, table)
    if unknown:
        raise ValueError(f"{table}: нет колонок {', '.join(sorted(unknown))}")
    names = ", ".join(row)
    marks = ", ".join("?" for _ in row)
    conn.execute(f"INSERT INTO {table} ({names}) VALUES ({marks})",
                 tuple(row.values()))


def any_task_in_epic(conn: sqlite3.Connection) -> bool:
    return conn.execute(
        "SELECT 1 FROM tasks WHERE epic_id IS NOT NULL LIMIT 1").fetchone() is not None


def last_step_times(conn: sqlite3.Connection, project: str) -> dict:
    """{id задачи: время последней записи её журнала} по задачам проекта."""
    rows = conn.execute(
        "SELECT task_id, ts FROM steps WHERE id IN (SELECT MAX(id) FROM steps"
        " WHERE task_id IN (SELECT id FROM tasks WHERE COALESCE(target, ?)=?)"
        " GROUP BY task_id)", (config.DEFAULT_TARGET, project)).fetchall()
    return {r["task_id"]: r["ts"] for r in rows}


def update_task(conn: sqlite3.Connection, task_id: str, **fields) -> None:
    """Правит поля строки задачи: единственная точка UPDATE tasks.

    Имена полей сверяются со схемой: запрос собирается подстановкой, и
    точка сборки не должна становиться точкой инъекции. Значения уходят
    параметрами, как везде.

    `updated_at` вызывающий передаёт явно там, где он его двигал и
    раньше: у счётчиков итераций своя семантика — они правку задачи
    не отмечают.
    """
    if not fields:
        return
    columns = table_columns(conn, "tasks")
    unknown = fields.keys() - columns
    if unknown:
        raise ValueError(f"tasks: нет колонок {', '.join(sorted(unknown))}")
    assignments = ", ".join(f"{name}=?" for name in fields)
    conn.execute(f"UPDATE tasks SET {assignments} WHERE id=?",
                 (*fields.values(), task_id))
    conn.commit()
    if "spent_usd" in fields:
        _canary_charge_snapshot(conn, task_id)


def set_mr_link(conn: sqlite3.Connection, task_id: str, iid: int | None,
                url: str | None) -> None:
    """Пишет ссылку на MR задачи — номер `mr_iid` и адрес `mr_url` (SPEC
    01M5XZ9Z68V75VXF5Z66C708T4, требование 16)."""
    update_task(conn, task_id, mr_iid=iid, mr_url=url)


def mr_link(row) -> tuple[int | None, str | None]:
    """(номер, адрес) MR из строки задачи; (None, None) — ссылки нет или
    строка из БД без столбцов ссылки."""
    keys = row.keys()
    return (row["mr_iid"] if "mr_iid" in keys else None,
            row["mr_url"] if "mr_url" in keys else None)


def mr_link_text(row) -> str:
    """Ссылка на MR задачи для показа: «MR !<номер> <адрес>»; пусто — MR
    нет."""
    iid, url = mr_link(row)
    if not url and iid is None:
        return ""
    return " ".join(part for part in (
        f"MR !{iid}" if iid is not None else "MR", url or "") if part)


def charge(conn: sqlite3.Connection, task_id: str, usd: float) -> None:
    """Прибавляет стоимость шага к израсходованному задачей."""
    conn.execute("UPDATE tasks SET spent_usd=spent_usd+?, updated_at=? "
                 "WHERE id=?", (usd, now(), task_id))
    _charge_review_attempt(conn, task_id, usd)
    conn.commit()
    _canary_charge_snapshot(conn, task_id)


def _canary_charge_snapshot(conn, task_id):
    from .canary_interruption import ACTIVE
    owner = ACTIVE.get()
    if owner is not None and owner.identity["task_id"] == task_id:
        owner.snapshot()


def charge_estimate(conn: sqlite3.Connection, task_id: str, usd: float) -> None:
    """Прибавляет верхнюю оценку неучтённой стоимости шага к
    `spent_estimate_usd` (SPEC 01M1NWCM3TDY0YABEKE8DYQA1C, требование 3) —
    накопительно и отдельно от `charge`/`spent_usd`: оценка не заменяет
    точную сумму, а называет то, что тариф модели посчитать не смог."""
    conn.execute("UPDATE tasks SET spent_estimate_usd=spent_estimate_usd+?, "
                 "updated_at=? WHERE id=?", (usd, now(), task_id))
    _charge_review_attempt(conn, task_id, usd)
    conn.commit()


# Колонки цен `model_tariffs` в порядке `models.PRICE_KINDS` (input,
# output, cache_write, cache_read) — тот же порядок, в котором приходит
# кортеж `prices` ниже. `store.py` намеренно не импортирует
# `orchestrator/models.py`: здесь живут запросы, а не знание о каталоге
# моделей, — порядок назван словами в докстроке и сверяется тестом.
_MODEL_TARIFF_PRICE_COLUMNS = ("input_usd_per_mtok", "output_usd_per_mtok",
                               "cache_write_usd_per_mtok",
                               "cache_read_usd_per_mtok")


def last_model_tariff(conn: sqlite3.Connection, model_id: str):
    """Последняя запись истории тарифов этой модели; `None` — записей нет
    (SPEC 01M300A14KRHCFB0DQXVCBJEKF, требование 6)."""
    return conn.execute(
        "SELECT * FROM model_tariffs WHERE model=? ORDER BY id DESC LIMIT 1",
        (model_id,)).fetchone()


def record_model_tariff(conn: sqlite3.Connection, model_id: str,
                        prices: tuple, valid_from: str, source: str) -> bool:
    """Добавляет строку истории тарифов, если действующий тариф модели
    отличается от последней её записи; `True` — строка добавлена (SPEC
    01M300A14KRHCFB0DQXVCBJEKF, требование 6, AC-8).

    `prices` — четыре цены за миллион токенов в порядке
    `models.PRICE_KINDS`. Сравнение и вставка живут вместе: иначе
    вызывающий держал бы у себя знание о составе колонок, а SQL обязан
    оставаться здесь (ADR-0003 3ж).

    Совпадение — по всем полям записи сразу (цены, дата, источник): смена
    только даты калибровки при тех же ценах — тоже смена тарифа, её
    Оператор делает осознанно (пересверил цену с фактом CLI), и история
    обязана её запомнить.
    """
    last = last_model_tariff(conn, model_id)
    current = (*(float(price) for price in prices), valid_from, source)
    if last is not None:
        previous = (*(last[column] for column in _MODEL_TARIFF_PRICE_COLUMNS),
                    last["valid_from"], last["source"])
        if previous == current:
            return False
    columns = ", ".join(("model", *_MODEL_TARIFF_PRICE_COLUMNS,
                         "valid_from", "source", "recorded_at"))
    conn.execute(f"INSERT INTO model_tariffs ({columns}) "
                 f"VALUES (?,?,?,?,?,?,?,?)", (model_id, *current, now()))
    conn.commit()
    return True


# --- Вердикты и приостановки пар набора (SPEC 01M3YCHVVEK14SK8GT4R0H7M2C) ---
# Решения — в `orchestrator/models.py`; здесь только запросы. Таблицы
# заводят `SCHEMA`/`migrate()` (`db()`), запросы DDL не исполняют: неявный
# COMMIT `executescript` на чтении закрыл бы транзакцию вызывающего.


def insert_pair_verdict(conn: sqlite3.Connection, role: str, model: str,
                        task_id: str, verdict: str) -> int:
    result = _insert_pair_verdict(conn, role, model, task_id, verdict)
    conn.commit()
    return result


def _insert_pair_verdict(conn: sqlite3.Connection, role: str, model: str,
                        task_id: str, verdict: str) -> int:
    """Вердикт ревью задачи на паре «роль → модель»; возвращает `id`."""
    cur = conn.execute(
        "INSERT INTO pair_verdicts (role, model, task_id, verdict, ts) "
        "VALUES (?,?,?,?,?)", (role, model, task_id, verdict, now()))
    return cur.lastrowid


def pair_verdicts_after(conn: sqlite3.Connection, role: str, model: str,
                        after_id: int) -> list:
    """Вердикты пары с `id > after_id` по порядку записи."""
    return conn.execute(
        "SELECT * FROM pair_verdicts WHERE role=? AND model=? AND id>? "
        "ORDER BY id", (role, model, after_id)).fetchall()


def max_pair_verdict_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT MAX(id) AS top FROM pair_verdicts").fetchone()
    return row["top"] or 0


def active_pair_suspension(conn: sqlite3.Connection, role: str, model: str):
    """Действующая (не снятая) приостановка пары; `None` — её нет."""
    return conn.execute(
        "SELECT * FROM pair_suspensions WHERE role=? AND model=? "
        "AND resumed_ts IS NULL ORDER BY id DESC LIMIT 1",
        (role, model)).fetchone()


def last_pair_resume_mark(conn: sqlite3.Connection, role: str,
                          model: str) -> int:
    """`resumed_after_verdict` последнего снятия приостановки пары; 0 —
    пару ни разу не снимали."""
    row = conn.execute(
        "SELECT MAX(resumed_after_verdict) AS mark FROM pair_suspensions "
        "WHERE role=? AND model=? AND resumed_ts IS NOT NULL",
        (role, model)).fetchone()
    return row["mark"] or 0


def insert_pair_suspension(conn: sqlite3.Connection, role: str, model: str,
                           set_name: str, task_id: str, reason: str) -> int:
    result = _insert_pair_suspension(conn, role, model, set_name, task_id, reason)
    conn.commit()
    return result


def _insert_pair_suspension(conn: sqlite3.Connection, role: str, model: str,
                           set_name: str, task_id: str, reason: str) -> int:
    cur = conn.execute(
        "INSERT INTO pair_suspensions (role, model, set_name, task_id, "
        "reason, ts) VALUES (?,?,?,?,?,?)",
        (role, model, set_name, task_id, reason, now()))
    return cur.lastrowid


def resume_pair_suspension(conn: sqlite3.Connection, suspension_id: int,
                           decision: str) -> None:
    """Снимает приостановку: метка, решение Оператора и отметка вердиктов,
    после которой «подряд» считается заново."""
    conn.execute(
        "UPDATE pair_suspensions SET resumed_ts=?, resume_decision=?, "
        "resumed_after_verdict=? WHERE id=?",
        (now(), decision, max_pair_verdict_id(conn), suspension_id))
    conn.commit()


def total_spent(conn: sqlite3.Connection) -> float:
    """Суммарный расход по всем задачам всех target'ов (roadmap §5)."""
    row = conn.execute("SELECT SUM(spent_usd) AS total FROM tasks").fetchone()
    return row["total"] or 0.0


def total_estimate(conn: sqlite3.Connection) -> float:
    """Суммарная верхняя оценка неучтённой стоимости по всем задачам всех
    target'ов (SPEC 01M1NWCM3TDY0YABEKE8DYQA1C, требование 6) — тот же
    приём агрегации, что и `total_spent`, отдельная колонка."""
    row = conn.execute(
        "SELECT SUM(spent_estimate_usd) AS total FROM tasks").fetchone()
    return row["total"] or 0.0


def all_tasks(conn: sqlite3.Connection) -> list:
    """Все задачи по возрастанию идентификатора (команда `status`)."""
    return conn.execute("SELECT * FROM tasks ORDER BY id").fetchall()


def task_target(conn: sqlite3.Connection, task_id: str) -> str:
    """Target задачи; для строки без него — target догфуда."""
    row = conn.execute("SELECT target FROM tasks WHERE id=?",
                       (task_id,)).fetchone()
    if row is None:
        return config.DEFAULT_TARGET
    return row["target"] or config.DEFAULT_TARGET


def task_branch(conn: sqlite3.Connection, task_id: str) -> str:
    """Ветка задачи; пустая строка — задачи нет в БД.

    Та же деградация, что у `task_target`: читатели вроде
    `brief.developer_brief` (SPEC T031) зовутся и до `insert_task`
    (юнит-тесты компонентов брифа без заведённой задачи) — `get_task`
    там бы упал `sys.exit`, а тут есть с чем сравнить чекаут дальше.
    """
    row = conn.execute("SELECT branch FROM tasks WHERE id=?",
                       (task_id,)).fetchone()
    return (row["branch"] or "") if row is not None else ""


REFUSAL_ACTION_PREFIX = "переход отклонён"


def refusal_history(conn, task_id: str, state: str, limit: int) -> list:
    """Последние `limit` записей `"переход отклонён..."` этой задачи,
    принадлежащие ТЕКУЩЕМУ визиту состояния `state` (SPEC T078,
    требования 1, 3, 4).

    Скоуп без новой колонки: нижняя граница — id последней записи
    `"state -> {state}"` этой задачи, которую `set_state` журналирует на
    каждом переходе. Отказ advance не меняет состояние, так что всё,
    что журналируется после входа в `state` и до следующего перехода,
    по построению происходит, пока задача в нём — включая повторный
    визит того же состояния позже (новая запись `state -> {state}`
    сдвигает границу вперёд и отсекает отказы прошлого визита).

    Первое состояние задачи (`spec_writing`) в него не входит через
    `set_state` — задача рождается там напрямую (`insert_task`), такой
    записи нет никогда, граница 0: в выборку идут все отказы задачи,
    что верно — раньше первого состояния задачи не существовало.
    """
    steps = task_steps(conn, task_id)
    marker = f"state -> {state}"
    since_id = 0
    for row in reversed(steps):
        if row["action"] == marker:
            since_id = row["id"]
            break
    matches = [row for row in steps
              if row["id"] > since_id
              and row["action"].startswith(REFUSAL_ACTION_PREFIX)]
    return matches[-limit:]


class CasConflict(Exception):
    """Проигрыш CAS-перехода `set_state`: строка уже в другом состоянии
    (SPEC T050, требования 3-4).

    `actual` — состояние, реально прочитанное из БД сразу после проигрыша:
    `kill` (единственный вызыватель, которому SPEC разрешает повторять,
    требование 6) берёт его как `expected_state` следующей попытки без
    лишнего `get_task`.
    """

    def __init__(self, task_id: str, expected: str, actual: str) -> None:
        self.task_id = task_id
        self.expected = expected
        self.actual = actual
        super().__init__(f"[{task_id}] CAS-переход отклонён: ожидалось "
                         f"{expected}, в БД {actual}")


def unsynced_kill_refusal(state: str, docs_unsynced: bool) -> str | None:
    """Допуск признака «ссылка документов не совпадает с `origin`» в
    переходе (SPEC 01M8MJWNEHMJXQ8GK74QWF2NDB, требование 4): признак
    снимает паспорт и перефиксацию, поэтому принимается только переходом
    в `killed` — иначе он стал бы обходом паспорта для любого перехода.
    None — переход допустим; строка — текст отказа."""
    if not docs_unsynced or state == "killed":
        return None
    return (f"переход в {state} с признаком «ссылка документов не совпадает "
            f"с origin» отклонён: признак допускает только переход в killed")


def set_state(conn, task_id: str, state: str, actor: str, *,
              expected_state: str, detail: str = "",
              docs_unsynced: bool = False, review_return: bool = False,
              review_event: dict | None = None, review_fields: dict | None = None,
              review_grant: dict | None = None, review_resume: bool = False) -> None:
    """Атомарный переход `tasks.state` — единственная точка его мутации.

    CAS (SPEC T050, требования 1-4): `expected_state` обязателен и
    keyword-only — молчаливый дефолт («не проверять») свёл бы сверку на
    нет для любого пропущенного вызова. Вызыватель обязан передать
    состояние, которое сам прочитал и на основании которого принял
    решение о переходе (требование 5) — не перечитывать его прямо перед
    этим вызовом ради успеха сверки: тогда CAS перестаёт отличать
    «решение было верным» от «проиграли гонку и подстроились под неё».

    Проигрыш (строка уже не в `expected_state` — конкурентная сессия
    успела перейти первой) не пишет ни в `journal`, ни хэш-фиксацию
    (обе строки ниже проверки `rowcount`, требования 2-3, AC-2) и
    бросает `CasConflict` с фактическим состоянием (требование 3, AC-3).
    Не `sys.exit` — `store.py` остаётся листом графа импортов, а
    `sys.exit` сделал бы проигрыш неперехватываемым даже для `kill`,
    которому требование 6 прямо предписывает перехват и повтор.

    `updated_at` — с точностью до микросекунд, не через `now()`
    (секундная): переход и предшествующая ему запись строки (`insert_task`/
    `update_task`) регулярно попадают в одну и ту же секунду в тестах и
    под нагрузкой, а AC-4 требует, чтобы именно `updated_at` менялся
    вместе со `state` при каждом успешном CAS. `now()` (секундная
    точность) остаётся общим форматом для `leases.heartbeat_ts`/
    `steps.ts` — его строго парсит `strptime` за пределами этого файла
    (`liveness._age_seconds` и приёмочный тест tasks/T044); `tasks.updated_at`
    обратно не парсится нигде в кодовой базе, так что более точный формат
    именно здесь ничего не ломает.

    Перед переходом голова ссылки документов сверяется с `fixed_sha`
    (`fixation.ref_drift`, SPEC 01M41AB597B330P2RCXCMVRZPE): переход не
    перефиксирует голову, сдвинутую мимо пульта. Сдвиг мимо пульта —
    инцидент целостности: переход в `escalated`/`killed` идёт без паспорта
    и фиксации, любой другой переход вместо себя уводит задачу в
    `escalated` (уже эскалированная остаётся на месте) и бросает
    `DocsRefIncident`. Голова не прочитана — переход идёт, но фиксация
    остаётся прежней: сверка на старте шага откажет fail-closed.

    `docs_unsynced` — признак `kill` при ссылке документов, не совпадающей
    с `origin` (SPEC 01M8MJWNEHMJXQ8GK74QWF2NDB, требование 4): переход в
    `killed` с несдвинутой головой идёт без паспорта и перефиксации — его
    коммит сдвинул бы ссылку, которую `kill` обязан сохранить, и потребовал
    бы второй отправки. Проверяется первым, до сверки головы: с любым
    другим целевым состоянием — `ValueError`, состояние не меняется.
    """
    refusal = unsynced_kill_refusal(state, docs_unsynced)
    if refusal is not None:
        raise ValueError(f"[{task_id}] {refusal}")
    if (review_checkpoint_facts(conn, task_id)["checkpoint"]
            and state not in ("escalated", "killed") and review_grant is None):
        refuse_review_checkpoint(conn, task_id, "переход")
    from . import fixation
    drift = fixation.ref_drift(conn, task_id)
    if drift is not None and drift.moved and state not in ("escalated", "killed"):
        _escalate_on_moved_ref(conn, task_id, state, actor, expected_state,
                               drift)
    review_return = _review_transition_return(
        conn, task_id, expected_state, state, review_return,
        review_grant is not None or review_resume)
    if (review_return or review_event is not None or review_grant is not None
            or review_resume or review_fields):
        state = _checkpoint_return(conn, task_id, state, actor, expected_state, detail,
                                   review_return, review_event, review_fields, review_grant,
                                   review_resume)
    else:
        _cas_state(conn, task_id, state, actor, expected_state, detail)
    if drift is None:
        if not docs_unsynced:
            # Паспорт — ДО фиксации: его коммит сдвигает голову ссылки
            # документов, а фиксация перехода обязана указывать на
            # итоговую голову (ADR-0021 п.3, инвариант 25), иначе
            # следующая сверка увидела бы собственную строку паспорта
            # расхождением.
            from . import artifact_branch
            before_passport = artifact_branch.ref_head(task_id)
            checkpoint = review_checkpoint_facts(conn, task_id)["checkpoint"]
            # Закрытие не меняет основание пересмотра: после ANSWER его
            # docs_sha уже не является родителем штатного паспорта killed.
            if checkpoint and state != "killed":
                before_passport = checkpoint["docs_sha"]
                passport_sha = _review_passport_commit(conn, task_id, state, actor,
                                                       before_passport)
                _checkpoint_passport(conn, task_id, before_passport, passport_sha)
            else:
                _append_passport_line(conn, task_id, state, actor)
                record_fixation(conn, task_id)
    else:
        fixation.journal_drift(conn, task_id, drift, actor,
                               f"переход в {state} без паспорта и фиксации")
    _close_attention_alert(conn, task_id)
    if review_event is None:
        _record_review_verdict(conn, task_id, expected_state, state)


class DocsRefIncident(SystemExit):
    """Переход отменён инцидентом целостности: голова ссылки документов
    сдвинута мимо пульта (`set_state`). `SystemExit` — как именованный
    отказ команды: вызыватель, не ждущий его, кончается текстом отказа, а
    не продолжает так, будто переход состоялся."""


def _cas_state(conn, task_id: str, state: str, actor: str,
               expected_state: str, detail: str) -> None:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%fZ")
    cur = conn.execute(
        "UPDATE tasks SET state=?, updated_at=? WHERE id=? AND state=?",
        (state, stamp, task_id, expected_state))
    conn.commit()
    if cur.rowcount == 0:
        actual = get_task(conn, task_id)["state"]
        raise CasConflict(task_id, expected_state, actual)
    journal(conn, task_id, actor, f"state -> {state}", detail)
    print(f"[{task_id}] -> {state}" + (f"  ({detail})" if detail else ""))


def _escalate_on_moved_ref(conn, task_id: str, state: str, actor: str,
                           expected_state: str, drift) -> None:
    """Инцидент вместо перехода в `state`: эскалация без паспорта и
    фиксации (из `escalated` — без смены состояния), запись журнала с
    обоими sha и `DocsRefIncident`."""
    from . import fixation
    what = f"переход {expected_state} -> {state}"
    if expected_state == "escalated":
        fixation.journal_drift(conn, task_id, drift, actor, f"{what} не выполнен")
    else:
        update_task(conn, task_id, escalated_from=expected_state)
        _cas_state(conn, task_id, "escalated", actor, expected_state,
                   f"{fixation.DOCS_REF_INCIDENT_ACTION}: {what} не выполнен")
        fixation.journal_drift(conn, task_id, drift, actor,
                               f"{what} не выполнен, задача в escalated без "
                               f"паспорта и фиксации")
        _close_attention_alert(conn, task_id)
    raise DocsRefIncident(fixation.incident_refusal(task_id, drift, what))


#: Переходы из `review`, которые и есть вердикт ревьювера: возврат
#: (`changes_requested`) и одобрение.
_REVIEW_VERDICT_TRANSITIONS = {("review", "in_dev"): "return",
                               ("review", "acceptance"): "approved"}


def _record_review_verdict(conn, task_id: str, expected_state: str,
                           state: str) -> None:
    """Вердикт ревью — паре набора задачи (SPEC 01M3YCHVVEK14SK8GT4R0H7M2C,
    требование 3). Хук здесь, а не в обработчике `review`: `set_state` —
    единственная точка любого перехода, тот же приём, что
    `_close_attention_alert`. Отложенный импорт — `store.py` остаётся
    листом графа импортов при загрузке."""
    verdict = _REVIEW_VERDICT_TRANSITIONS.get((expected_state, state))
    if verdict is None:
        return
    from . import models
    models.record_review_verdict(conn, task_id, verdict)


def _append_passport_line(conn, task_id: str, state: str, actor: str) -> None:
    """Паспорт живой задачи (SPEC T094, требование 11, AC-12): на каждом
    переходе FSM — строка в ссылку документов `refs/artifacts/<id>`,
    «только для глаз» (не входит в автоматические решения). Паспорт
    ведётся у задачи любого проекта, включая артель (SPEC
    01M484RNV3QBDY3B0M16J916ZP, строка 14).

    Тот же хук — повтор отправки ссылки в `origin` (ADR-0021 п.3: отказ
    push досылается на следующем переходе): коммит паспорта отправляет
    ссылку сам.

    Отложенный импорт: `artifact_branch` не читает `store` на уровне
    модуля, но `store.py` остаётся листом графа импортов при загрузке
    (тот же приём, что `record_fixation` уже применяет к `fixation`).
    """
    from . import artifact_branch
    artifact_branch.append_passport_line(task_id, state, actor)


def _close_attention_alert(conn, task_id: str) -> None:
    """Закрывает открытый alert `kind=attention` этой задачи (SPEC
    01M1KCSTBYF1CRJBSY4P6VYQEA, требование 4; ANSWER-1, вопрос 1,
    вариант B): `set_state` — единственная точка, через которую проходит
    ЛЮБОЙ переход FSM (auto, ручной advance, approve, reject) — хук здесь
    закрывает алерт буксования независимо от того, кто перевёл задачу
    дальше, вместо того чтобы ждать следующий вызов `auto` (при варианте
    A алерт после ручного `approve` Оператора висел бы ложно до тех пор —
    довод ANSWER-1 против него).

    Отложенный импорт (тот же приём, что и `record_fixation`/
    `_append_passport_line` выше): `alerts` сама читает `store` — прямой
    импорт на уровне модуля дал бы цикл.
    """
    from . import alerts
    alerts.close_attention_alerts(conn, task_id)


def record_fixation(conn, task_id: str) -> None:
    """Хэш-фиксация артефактов: на каждом переходе FSM и на WIP-чекпоинте.

    `set_state` — единственная функция, через которую проходит любой
    переход FSM (advance, approve, эскалация, kill): хук здесь даёт
    «на каждом переходе» по построению, а не по дисциплине расстановки
    вызовов по десятку мест пакета.

    Второй, не-транзиционный вызывающий — `runner.commit_timeout_checkpoint`
    (tasks/T041): WIP-чекпоинт при таймауте шага легитимно сдвигает HEAD
    ветки задачи мимо `set_state`, и без повторной фиксации следующий
    `check_integrity` увидел бы этот сдвиг как расхождение sha, а не как
    ожидаемое состояние после чекпоинта.

    Отложенный импорт: `fixation` сама читает `store` (`get_task`,
    `task_target`) для сверки при старте шага, поэтому подключается
    только здесь, во время вызова, а не при загрузке `store.py` — иначе
    модуль перестал бы быть независимым листом пакета (ADR-0003 3ж:
    «остальные зовут здешние функции по имени», не наоборот).
    """
    from . import fixation
    target = task_target(conn, task_id)
    sha, clean = fixation.fix(task_id, target)
    update_task(conn, task_id, fixed_sha=sha or None)
    # Одна запись для задачи любого проекта (SPEC
    # 01M484RNV3QBDY3B0M16J916ZP, строка 15): `код=` — голова кодовой ветки
    # задачи в клоне её проекта, база инкрементального diff
    # (`review.previous_verdict_sha` читает именно его); `артефакты=` —
    # голова ссылки документов `refs/artifacts/<id>` — та же, что `sha`
    # фиксации: второе чтение головы ничего не добавляло (SPEC
    # 01M8WSW1GDQ83175PH1JEKVTGJ, требование 6).
    code_sha = fixation.default_code_sha(conn, task_id)
    artifact_sha = sha
    detail = (f"target={target}, sha={sha or '—'}, чисто={clean}, "
              f"код={code_sha or '—'}, артефакты={artifact_sha or '—'}")
    journal(conn, task_id, "fsm", "sha зафиксирован", detail)


def resolve_task_id(conn, task_id: str) -> str:
    """Разрешает уникальный префикс `task_id` в полный id (SPEC T094,
    требование 3, AC-3) — БЕЗ предположений о формате/длине id (AC-2):
    точное совпадение проверяется первым (легаси `Tnnn` и ULID обоих
    видов совпадают с собой буквально), иначе — поиск по префиксу через
    `LIKE` со всеми существующими id.

    Точного совпадения и ровно одного префиксного совпадения нет — id
    возвращается как есть: вызывающий код (`get_task`) сам отказывает
    «не найдена», сохраняя прежнее сообщение для опечатки. Больше одного
    префиксного совпадения — явный отказ ЗДЕСЬ, с перечислением всех
    совпавших id (AC-3): не тот же текст, что «не найдена», иначе
    неоднозначность неотличима от отсутствия задачи.
    """
    if not task_id:
        return task_id
    matches = task_id_matches(conn, task_id)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        sys.exit(f"Префикс {task_id!r} неоднозначен — совпадает с "
                 f"{len(matches)} задачами: {', '.join(sorted(matches))}")
    return task_id


def task_id_matches(conn, task_id: str) -> list[str]:
    """Id задач, в которые разрешается `task_id`: точное совпадение —
    ровно оно, иначе все id с этим префиксом. Узел разрешения
    `resolve_task_id`, вынесенный для вызывающих, которым отказ процессом
    не годится: проверка `merge_after` (SPEC 01M44EP0D47F498TEE08MNGBYT,
    требование 2б) называет неоднозначный элемент причиной мягкого
    отказа гейта, а не завершает `approve`."""
    if not task_id:
        return []
    if conn.execute("SELECT 1 FROM tasks WHERE id=?", (task_id,)).fetchone():
        return [task_id]
    escaped = task_id.replace("%", r"\%").replace("_", r"\_")
    return [r["id"] for r in conn.execute(
        "SELECT id FROM tasks WHERE id LIKE ? ESCAPE '\\'", (f"{escaped}%",))]


def get_task(conn, task_id: str) -> sqlite3.Row:
    task_id = resolve_task_id(conn, task_id)
    row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
    if row is None:
        sys.exit(f"Задача {task_id} не найдена. `status` покажет существующие.")
    return row


def latest_fixed_sha(conn, target: str) -> sqlite3.Row:
    """Последняя (по updated_at) задача target'а с непустым fixed_sha.

    Читатель — doctor.recovery_check (A3): точка сравнения для sha головы
    артефактного репо против того, что реально зафиксировал последний
    переход FSM этого target'а.
    """
    return conn.execute(
        "SELECT id, fixed_sha FROM tasks WHERE target=? AND fixed_sha IS NOT NULL "
        "ORDER BY updated_at DESC, id DESC LIMIT 1", (target,)).fetchone()


# ===== Журнал steps =====

# Колонки журнала, нужные читателям «много записей разом» (SPEC
# 01M3GKJFN90ATK2KECNDZXPPP6, требование 3): `session_id` и `target` в этот
# список не входят — ни `report`, ни `watch._emit_steps` их не читают, а на
# 38 тысячах записей `SELECT *` тащит из БД два лишних поля на каждую.
# `task_steps` ниже остаётся на `SELECT *`: её зовёт десяток читателей,
# часть которых (`watch._owner_session_id`, `catalog.cmd_log`) читает
# именно `session_id`.
_BULK_STEP_COLUMNS = "id, task_id, ts, actor, action, detail"


def task_steps(conn: sqlite3.Connection, task_id: str) -> list:
    """Журнал шагов задачи по порядку записи (команда `log`)."""
    return conn.execute("SELECT * FROM steps WHERE task_id=? ORDER BY id",
                        (task_id,)).fetchall()


def all_steps(conn: sqlite3.Connection) -> list:
    """Журнал ВСЕГО пульта одной выборкой, по возрастанию `id`.

    Читатель — `report._all_steps`/`report._map_size_entries` (SPEC
    01M3GKJFN90ATK2KECNDZXPPP6, требование 3): отчёт строится по журналу
    всех задач разом, и выборка на каждую задачу делала число запросов
    пропорциональным числу задач. `id` — сквозной autoincrement через все
    задачи, поэтому `ORDER BY id` здесь и есть хронология журнала: склейка
    и сортировка в Python на стороне читателя больше не нужны.

    Отбор по задаче/target остаётся за читателем: `report` фильтрует по
    задачам, которые сам уже прочитал (`all_tasks`), а не по колонке
    `steps.target` — иначе запись, чей `target` разошёлся с каталогом
    задач, попадала бы в отчёт не того target'а.
    """
    return conn.execute(
        f"SELECT {_BULK_STEP_COLUMNS} FROM steps ORDER BY id").fetchall()


def steps_of_action(conn: sqlite3.Connection, action: str) -> list:
    """Записи журнала ОДНОГО действия по всему пульту, по возрастанию `id`.

    Читатель — `report._map_size_entries` (REVIEW.md итерации 1, R1-F2):
    ряд «карта: размер» строится тремя вызовами на КАЖДЫЙ target, и одна
    выборка всего журнала (`all_steps`) на каждый такой вызов
    материализовала бы `3 × T` полных журналов на отчёт — на шести
    target'ах это восемнадцать проходов по 39 тысячам записей там, где
    нужны десятки. Отбор по `action` в SQL оставляет от журнала только
    нужные записи, и число их не зависит ни от числа задач, ни от числа
    target'ов.

    Отбор по задаче/target, как и у `all_steps`, остаётся за читателем —
    по каталогу задач, не по колонке `steps.target`.
    """
    return conn.execute(
        f"SELECT {_BULK_STEP_COLUMNS} FROM steps WHERE action=? ORDER BY id",
        (action,)).fetchall()


def task_steps_since(conn: sqlite3.Connection, task_id: str,
                     since_id: int) -> list:
    """Записи журнала задачи НОВЕЕ `since_id`, по возрастанию `id`.

    Читатель — `watch._emit_steps` (SPEC 01M3GKJFN90ATK2KECNDZXPPP6,
    требование 4): дозор опрашивает БД каждые `--interval` секунд и на
    каждом опросе читал всю историю задачи, чтобы отбросить в Python всё,
    кроме хвоста. Граница строгая (`id > ?`, не `>=`): `since_id` — id
    записи, УЖЕ показанной Оператору.
    """
    return conn.execute(
        f"SELECT {_BULK_STEP_COLUMNS} FROM steps WHERE task_id=? AND id>? "
        "ORDER BY id", (task_id, since_id)).fetchall()


def observation_live_steps(conn: sqlite3.Connection, observation_id: str,
                           start_action: str, end_actions: tuple) -> dict:
    """Последняя запись `start_action` каждой задачи набора наблюдения, после
    которой нет записи из `end_actions`, — по задаче. Одним запросом на весь
    набор: дозор `--observation` (SPEC 01M4C954HBJWEGD3AZS7Q3EHA4, требование
    2) не читает журнал по задачам."""
    marks = ", ".join("?" for _ in end_actions)
    rows = conn.execute(
        f"SELECT {_BULK_STEP_COLUMNS} FROM steps AS started WHERE id IN "
        "(SELECT MAX(id) FROM steps WHERE action=? AND task_id IN "
        "(SELECT task_id FROM observation_tasks WHERE observation_id=? "
        "AND enabled=1) GROUP BY task_id) "
        "AND NOT EXISTS (SELECT 1 FROM steps AS ended WHERE "
        f"ended.task_id=started.task_id AND ended.action IN ({marks}) "
        "AND ended.id>started.id)",
        (start_action, observation_id, *end_actions)).fetchall()
    return {row["task_id"]: row for row in rows}


def last_task_step_of(conn: sqlite3.Connection, task_id: str,
                      actions: tuple) -> sqlite3.Row | None:
    """Последняя запись журнала задачи с действием из `actions`; `None` —
    такой нет.

    Читатель — `watch` (SPEC 01M446X1B7FB8JDMYFP5APWTVE, требование 4):
    живой шаг опрашивается каждые `--interval` секунд, и отбор в SQL
    оставляет от журнала задачи одну запись, а не всю историю."""
    marks = ", ".join("?" for _ in actions)
    return conn.execute(
        f"SELECT {_BULK_STEP_COLUMNS} FROM steps WHERE task_id=? "
        f"AND action IN ({marks}) ORDER BY id DESC LIMIT 1",
        (task_id, *actions)).fetchone()


def journal_action_exists(conn: sqlite3.Connection, task_id: str,
                          action: str, detail: str) -> bool:
    """Есть ли в журнале задачи запись `action` с тем же `detail`.

    Читатель — `workspace._note_unresolved_wrapper` (SPEC
    01M5T19041XE2KB6A52F0AT0NF): `ensure` зовут каждый шаг и гейт, и
    одинаковая пометка пишется в журнал один раз."""
    return conn.execute(
        "SELECT 1 FROM steps WHERE task_id = ? AND action = ? AND detail = ?"
        " LIMIT 1", (task_id, action, detail)).fetchone() is not None


def journal(conn, task_id: str, actor: str, action: str, detail: str = "",
           *, session_id: str | None = None,
           target: str | None = None) -> None:
    """Пишет запись журнала `steps` — каждая новая запись несёт identity
    сессии, её записавшей (SPEC 01M1G..., требование 1-2, AC-1/AC-2).

    `session_id` — keyword-only, `None` по умолчанию: тогда identity
    резолвится ЗДЕСЬ, тем же источником, что и `lease.resolve_session_id`
    (`session.resolve_session_id`) — identity ТЕКУЩЕГО процесса. Это и
    есть единая точка требования 1: подавляющее большинство ~70
    вызывающих мест `journal()` по всей кодовой базе сами не имеют дела с
    чужой identity и не передают параметр вовсе — они уже исполняются
    внутри одного и того же процесса CLI-вызова, чей `ARTEL_SESSION_ID`/
    ppid не меняется по его ходу, так что дефолтный резолв здесь даёт ТУ
    ЖЕ identity, что дала бы явная прокидка через десяток модулей.

    Явный параметр — только для мест, уже владеющих ЧУЖОЙ или иначе
    полученной identity, отличной от «резолвящейся из окружения этого же
    процесса прямо сейчас» (`lease.acquire`: identity, взявшая/перехватившая
    lease, — уже готовый аргумент функции, не обязана совпадать с тем, что
    резолвил бы повторный вызов `resolve_session_id` в контексте теста).

    `target` — проект задачи, если место вызова его уже прочитало; `None`
    — читается здесь из строки задачи.
    """
    if action in {"agent cost UNKNOWN", "agent cost UNCHARGED", "agent cost LOST"}:
        _charge_review_attempt(conn, task_id, None)
    _journal_insert(conn, task_id, actor, action, detail,
                    session_id=session_id, target=target)
    conn.commit()


def _journal_insert(conn, task_id, actor, action, detail="", *,
                    session_id=None, target=None):
    """Запись журнала внутри транзакции вызывающего без частичного commit."""
    if session_id is None:
        session_id = session.resolve_session_id(None)
    if target is None:
        target = task_target(conn, task_id)
    conn.execute(
        "INSERT INTO steps (task_id, target, ts, actor, action, detail,"
        " session_id) VALUES (?,?,?,?,?,?,?)",
        (task_id, target, now(), actor, action, detail, session_id),
    )


# ===== Lease =====


def lease_row(conn, task_id: str) -> sqlite3.Row | None:
    """Строка lease задачи; None — свободна (SPEC T044, требование 1)."""
    return conn.execute("SELECT * FROM leases WHERE task_id=?",
                        (task_id,)).fetchone()


def insert_lease(conn, task_id: str, session_id: str, pid: int,
                 hostname: str, heartbeat_ts: str) -> None:
    """Заводит lease задачи, до этого свободной (`lease.acquire`)."""
    conn.execute(
        "INSERT INTO leases (task_id, session_id, pid, hostname,"
        " heartbeat_ts) VALUES (?,?,?,?,?)",
        (task_id, session_id, pid, hostname, heartbeat_ts))
    conn.commit()


def update_lease(conn, task_id: str, session_id: str, pid: int,
                 hostname: str, heartbeat_ts: str) -> None:
    """Продление своего lease либо перехват чужого протухшего — обе ветки
    переписывают все поля строки (`lease.acquire`, требования 3, 5)."""
    conn.execute(
        "UPDATE leases SET session_id=?, pid=?, hostname=?, heartbeat_ts=? "
        "WHERE task_id=?", (session_id, pid, hostname, heartbeat_ts, task_id))
    conn.commit()


def update_lease_pgid(conn, task_id: str, pgid: int) -> None:
    """Записывает pgid спавненного агентного процесса шага (SPEC
    01M1PNBSHR2PMFECMP7C204MF1, AC-2) в уже существующую строку lease,
    не трогая остальные поля (`pid` держателя lease обязан остаться
    прежним — AC-2, `_sandbox.AgentStepSandbox.assert_lease_pid_unchanged`).
    Лизы может не быть вовсе (шаг запущен в обход `lease.acquire`,
    например тестами) — тогда `UPDATE` тихо не меняет ни одной строки."""
    conn.execute("UPDATE leases SET pgid=? WHERE task_id=?", (pgid, task_id))
    conn.commit()


def touch_lease_heartbeat(conn, task_id: str, pid: int, hostname: str,
                          heartbeat_ts: str) -> bool:
    """Продлевает heartbeat lease задачи, только если её держатель — `pid`
    на машине `hostname` (SPEC 01M91H9WMPXB3WZBS5F82010E1, требование 2).

    Сверка держателя и запись — одна команда: чтение строки перед записью
    оставило бы окно, в котором перехват чужой сессией «воскрешался» бы
    отметкой вытесненного держателя (та же гонка — `merge_lock.acquire`).
    Прочие поля не трогаются; строки нет — ничего не заводится. `True` —
    строка изменена."""
    cur = conn.execute(
        "UPDATE leases SET heartbeat_ts=? WHERE task_id=? AND pid=? "
        "AND hostname=?", (heartbeat_ts, task_id, pid, hostname))
    conn.commit()
    return cur.rowcount > 0


def release_lease(conn, task_id: str, session_id: str) -> bool:
    """Снимает lease задачи, если он всё ещё принадлежит этой сессии.

    Возвращает `True`, только если строка реально была удалена — строка
    могла уже сменить держателя между чтением вызывающим кодом и этим
    вызовом (перехват чужим `lease.acquire`), тогда `DELETE` сносит 0
    строк и вызывающий код обязан не журналировать/не печатать успех как
    свершившийся факт (REVIEW T062, итерация 1, Замечание 1)."""
    cur = conn.execute("DELETE FROM leases WHERE task_id=? AND session_id=?",
                       (task_id, session_id))
    conn.commit()
    return cur.rowcount > 0


def all_leases(conn) -> list:
    """Все lease (команда `doctor`, требование 11)."""
    return conn.execute("SELECT * FROM leases").fetchall()


def merge_lock_row(conn) -> sqlite3.Row | None:
    """Первая по вставке строка мьютекса merge-окна; None — ни один проект
    его не держит (SPEC T053, требование 1-2). С разделением мьютекса по
    проекту (SPEC 01M57PM7NBFX34319TR0F9CB4F) строк может быть несколько —
    держателя проекта даёт `project_merge_lock_row`, все строки —
    `merge_lock_rows`; эта функция оставлена читателям одного проекта."""
    return conn.execute(
        "SELECT * FROM merge_locks ORDER BY rowid").fetchone()


# Проект строки мьютекса/очереди — `target` её задачи с той же
# нормализацией, что у `task_target`: пустой, NULL или нет строки задачи —
# артель (SPEC 01M57PM7NBFX34319TR0F9CB4F, требование 13). Колонки
# `target` в самих таблицах нет — схема не меняется.
_ROW_TARGET_SQL = "COALESCE(NULLIF(t.target, ''), ?) AS target"


def merge_lock_rows(conn) -> list:
    """Все строки мьютекса merge-окна по порядку вставки, каждая — с
    `rowid` и проектом `target` её задачи (SPEC 01M57PM7NBFX34319TR0F9CB4F,
    требование 7): мьютекс держится по проекту, строк — не больше одной на
    проект."""
    return conn.execute(
        "SELECT m.rowid AS rowid, m.task_id, m.session_id, m.pid,"
        " m.hostname, m.heartbeat_ts, " + _ROW_TARGET_SQL +
        " FROM merge_locks m LEFT JOIN tasks t ON t.id = m.task_id"
        " ORDER BY m.rowid", (config.DEFAULT_TARGET,)).fetchall()


def project_merge_lock_row(conn, target: str) -> sqlite3.Row | None:
    """Строка мьютекса merge-окна проекта `target`; None — у проекта
    держателя нет (держатели других проектов не в счёт)."""
    return next((row for row in merge_lock_rows(conn)
                 if row["target"] == target), None)


def touch_merge_lock_heartbeat(conn, rowids: list, heartbeat_ts: str) -> None:
    """Продлевает heartbeat строк мьютекса `rowids` одним коммитом — прочие
    поля и остальные строки не меняются (`merge_lock.touch_heartbeat`)."""
    conn.executemany("UPDATE merge_locks SET heartbeat_ts=? WHERE rowid=?",
                     [(heartbeat_ts, rowid) for rowid in rowids])
    conn.commit()


def set_merge_lock(conn, task_id: str, session_id: str, pid: int,
                   hostname: str, heartbeat_ts: str) -> None:
    """Заводит мьютекс merge-окна проекта задачи `task_id` либо
    переписывает его держателя (свежий вход, продление своего или
    перехват протухшего чужого — все три ветки `merge_lock.acquire`).
    Проект несёт не более одной строки, поэтому запись идёт через снос
    прежней строки ЭТОГО проекта — строки других проектов не трогаются
    (SPEC 01M57PM7NBFX34319TR0F9CB4F, требование 7). Не `INSERT`/`UPDATE`
    порознь, как у `leases`: там раздельные ветки нужны только ради
    различения «взято с нуля» (`lease.acquire` требование, из которого
    `auto` решает, снимать ли за собой чужой lease); мьютекс merge живёт
    ровно одну операцию окна, и это различие ему не нужно
    (`orchestrator/merge_lock.py`)."""
    target = task_target(conn, task_id)
    for row in merge_lock_rows(conn):
        if row["target"] == target:
            conn.execute("DELETE FROM merge_locks WHERE rowid=?",
                         (row["rowid"],))
    conn.execute(
        "INSERT INTO merge_locks (task_id, session_id, pid, hostname,"
        " heartbeat_ts) VALUES (?,?,?,?,?)",
        (task_id, session_id, pid, hostname, heartbeat_ts))
    conn.commit()


def release_merge_lock(conn, session_id: str, pid: int) -> None:
    """Снимает мьютекс merge-окна, если он всё ещё принадлежит этому
    ПРОЦЕССУ — паре (session_id, pid), не любой строке той же сессии
    (SPEC T053, требование 3; SPEC 01M2XFSE8G3MBRHHQR38H53J1M, требование
    4): все процессы одной рабочей копии пульта несут один session_id
    (`session.resolve_session_id`), и снятие по нему одному отпускало бы
    окно из-под живого держателя-соседа."""
    conn.execute("DELETE FROM merge_locks WHERE session_id=? AND pid=?",
                 (session_id, pid))
    conn.commit()


def merge_queue_rows(conn) -> list:
    """Все ожидающие мьютекса merge-окна, FIFO по времени входа в очередь
    (SPEC 01M291EPQ2VFGCHZTXXC81616V, требования 2-3) — `rowid` явно в
    выборке ради точечного удаления мёртвой записи (`delete_merge_queue_
    row`), таблица без собственного первичного ключа."""
    return conn.execute(
        "SELECT rowid, task_id, session_id, pid, hostname, enqueued_ts,"
        " heartbeat_ts FROM merge_queue ORDER BY enqueued_ts, rowid").fetchall()


def project_merge_queue_rows(conn, target: str) -> list:
    """Ожидающие мьютекса merge-окна проекта `target`, тем же порядком FIFO,
    что `merge_queue_rows` (SPEC 01M57PM7NBFX34319TR0F9CB4F, требование 4):
    записи других проектов в очередь проекта не входят."""
    return conn.execute(
        "SELECT q.rowid AS rowid, q.task_id, q.session_id, q.pid,"
        " q.hostname, q.enqueued_ts, q.heartbeat_ts FROM merge_queue q"
        " LEFT JOIN tasks t ON t.id = q.task_id"
        " WHERE COALESCE(NULLIF(t.target, ''), ?) = ?"
        " ORDER BY q.enqueued_ts, q.rowid",
        (config.DEFAULT_TARGET, target)).fetchall()


def enqueue_merge_wait(conn, task_id: str, session_id: str, pid: int,
                       hostname: str, ts: str) -> None:
    """Регистрирует ожидающего мьютекса merge-окна (требование 2)."""
    conn.execute(
        "INSERT INTO merge_queue (task_id, session_id, pid, hostname,"
        " enqueued_ts, heartbeat_ts) VALUES (?,?,?,?,?,?)",
        (task_id, session_id, pid, hostname, ts, ts))
    conn.commit()


def touch_merge_queue_heartbeat(conn, session_id: str, pid: int,
                                ts: str) -> None:
    """Продлевает heartbeat записи ожидающего на каждом опросе — тот же
    признак «участник ещё жив», что уже несут lease/мьютекс merge
    (требование 5: протухший heartbeat — один из двух признаков мёртвого
    участника очереди). Запись адресуется процессом (session_id, pid), не
    одной сессией (SPEC 01M2XFSE8G3MBRHHQR38H53J1M, требование 5): два
    процесса одной рабочей копии стоят в очереди двумя записями, и опрос
    одного не имеет права «оживлять» запись другого."""
    conn.execute(
        "UPDATE merge_queue SET heartbeat_ts=? WHERE session_id=? AND pid=?",
        (ts, session_id, pid))
    conn.commit()


def dequeue_merge_wait(conn, session_id: str, pid: int) -> None:
    """Снимает регистрацию ожидающего — своё окно получено, либо истёк
    потолок ожидания (требования 1, 3). Только СВОЮ запись (session_id,
    pid) — та же причина, что у `touch_merge_queue_heartbeat`."""
    conn.execute("DELETE FROM merge_queue WHERE session_id=? AND pid=?",
                 (session_id, pid))
    conn.commit()


def delete_merge_queue_row(conn, rowid: int) -> None:
    """Удаляет конкретную запись очереди мёртвого участника по `rowid`
    (требование 5)."""
    conn.execute("DELETE FROM merge_queue WHERE rowid=?", (rowid,))
    conn.commit()


# ===== Алерты =====


def get_alert(conn, alert_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM alerts WHERE id=?",
                        (alert_id,)).fetchone()


def alerts_older_than(conn, cutoff_ts: str) -> list:
    """Alerts (любой `kind`, вне зависимости от `ack`) старше `cutoff_ts` —
    кандидаты архивации `prune` (tasks/T073/SPEC.md, требование 3, AC-6).

    `ts` — тот же формат, что и `now()` (`%Y-%m-%d %H:%M:%SZ`), фиксированной
    ширины: лексикографическое сравнение строк совпадает с хронологическим.
    """
    return conn.execute(
        "SELECT * FROM alerts WHERE ts < ? ORDER BY id", (cutoff_ts,)).fetchall()


def archive_alert(conn, alert_id: int) -> None:
    """Переносит alert в `alerts_archive`: перенос, не дублирование
    (tasks/T073/SPEC.md, требование 3, AC-6) — строка покидает `alerts`
    ровно туда, куда попадает в `alerts_archive`, с тем же `id`."""
    row = get_alert(conn, alert_id)
    if row is None:
        return
    conn.execute(
        "INSERT INTO alerts_archive (id, target, kind, source, message, ts,"
        " ack_ts, ack_by, ack_resolution, archived_ts)"
        " VALUES (?,?,?,?,?,?,?,?,?,?)",
        (row["id"], row["target"], row["kind"], row["source"], row["message"],
         row["ts"], row["ack_ts"], row["ack_by"], row["ack_resolution"], now()))
    conn.execute("DELETE FROM alerts WHERE id=?", (alert_id,))
    conn.commit()


def ack_alert(conn, alert_id: int, actor: str, resolution: str) -> None:
    conn.execute(
        "UPDATE alerts SET ack_ts=?, ack_by=?, ack_resolution=? WHERE id=?",
        (now(), actor, resolution, alert_id))
    conn.commit()


def open_alert_exists(conn, target: str | None, kind: str, source: str,
                      message: str) -> bool:
    """Есть ли уже НЕподтверждённый алерт с тем же ключом (дедуп alerts.raise_alert)."""
    row = conn.execute(
        "SELECT 1 FROM alerts WHERE target IS ? AND kind=? AND source=? "
        "AND message=? AND ack_ts IS NULL",
        (target, kind, source, message)).fetchone()
    return row is not None


def insert_alert(conn, target: str | None, kind: str, source: str,
                 message: str) -> None:
    conn.execute(
        "INSERT INTO alerts (target, kind, source, message, ts) "
        "VALUES (?,?,?,?,?)",
        (target, kind, source, message, now()))
    conn.commit()


def record_rounds_alert(conn, task_id: str, message: str, detail: str, *,
                        kind: str, source: str, action: str) -> bool:
    """Фиксирует сигнал rounds и отметку доставки вместе; ошибка откатывает пару."""
    begin_immediate(conn)
    try:
        # Предварительное чтение rounds могло устареть до захвата записи.
        if conn.execute("SELECT 1 FROM steps WHERE task_id=? AND action=? LIMIT 1",
                        (task_id, action)).fetchone() is not None:
            conn.commit()
            return False
        target = task_target(conn, task_id)
        if not open_alert_exists(conn, target, kind, source, message):
            # insert_alert фиксирует сразу; здесь commit принадлежит журналу.
            conn.execute(
                "INSERT INTO alerts (target, kind, source, message, ts) "
                "VALUES (?,?,?,?,?)",
                (target, kind, source, message, now()))
        journal(conn, task_id, "fsm", action, detail, target=target)
    except BaseException:
        conn.rollback()
        raise
    return True


def open_alerts(conn, kind: str | None = None) -> list:
    """Неподтверждённые алерты, свежие сверху; kind — фильтр по типу."""
    if kind is None:
        return conn.execute(
            "SELECT * FROM alerts WHERE ack_ts IS NULL "
            "ORDER BY id DESC").fetchall()
    return conn.execute(
        "SELECT * FROM alerts WHERE ack_ts IS NULL AND kind=? "
        "ORDER BY id DESC", (kind,)).fetchall()


def max_alert_id(conn) -> int:
    """Наибольший id таблицы `alerts`; 0 — таблица пуста.

    Базовый снимок наблюдателя `watch` (SPEC 01M1VBEKRN0GA029J98S0K2DAQ,
    AC-3/AC-8) перед первым чтением: без него не отличить «алерт уже
    существовал до старта» от «появился только что» — `open_alerts`
    (фильтр `ack_ts IS NULL`) для этого не годится, подтверждённый за
    время работы `watch` алерт должен остаться в потоке.
    """
    row = conn.execute("SELECT MAX(id) AS m FROM alerts").fetchone()
    return row["m"] or 0


def alerts_since(conn, min_id: int, max_id: int | None = None) -> list:
    """Алерты с `id > min_id`, по возрастанию `id` — независимо от
    `ack_ts`/`kind` (наблюдатель `watch`, SPEC 01M1VBEKRN0GA029J98S0K2DAQ,
    AC-3: `kind` не фильтруется, подтверждение алерта не убирает его из
    потока новых записей). `max_id` — верхняя граница включительно: дозор
    наблюдения читает до снятого заранее максимума журнала."""
    if max_id is None:
        return conn.execute(
            "SELECT * FROM alerts WHERE id > ? ORDER BY id", (min_id,)).fetchall()
    return conn.execute(
        "SELECT * FROM alerts WHERE id > ? AND id <= ? ORDER BY id",
        (min_id, max_id)).fetchall()


# ===== Канарейка =====


def _ensure_canary_tables(conn) -> None:
    """Таблицы метрик канарейки v2 — заведены ЛЕНИВО, при первом реальном
    использовании, не в универсальной `SCHEMA`/`migrate()` (SPEC
    01M1NEEWH5K1XPFRDGRMPYSBXJ, требование 5, AC-5): пульт, который ни
    разу не гонял канарейку, не несёт этих таблиц вовсе — метрики
    физически ОТДЕЛЬНЫ от журнала живых задач (`tasks`/`steps`, те
    обязаны оставаться пустыми после прогона, AC-3), но не более того:
    таблица, присутствующая в БД С РОЖДЕНИЯ пульта, неотличима от
    «появилась после прогона» той же проверкой, которой AC-5 ловит
    противоположную мутацию (буквальный перенос v1 — метрики только в
    JSON на диске, `.artel/canary/*.json`, вовсе без таблицы БД).
    `canary_baseline` ключуется ПАРОЙ (`title`, `set_name`) — стабильным
    именем шаблона пула МЕЖДУ прогонами и именем набора ролей, которым
    прогон шёл (SPEC 01M3FQ2Z2PY0E9T5F5WQ207NP5, требование 7), не
    `task_id` (свежий ULID каждый прогон): бейзлайн per-task, не суммой по
    набору шаблонов, и свой у каждого набора ролей — прогон на другом
    наборе моделей сравнивался бы с бейзлайном прежнего набора и
    переписывал бы его."""
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS canary_runs ("
        "  id INTEGER PRIMARY KEY AUTOINCREMENT, run_stamp TEXT, title TEXT,"
        "  task_id TEXT, steps INTEGER, cost_usd REAL, review_iterations INTEGER,"
        "  escalations INTEGER, outcome TEXT, expected_escalation TEXT,"
        "  actual_escalation INTEGER, marker_mismatch INTEGER, created_at TEXT,"
        "  main_sha TEXT, verdict TEXT, set_name TEXT, models_summary TEXT,"
        "  acceptance_route TEXT, autogate_refusal TEXT,"
        "  escalation_roles TEXT);"
        "CREATE TABLE IF NOT EXISTS canary_baseline ("
        "  title TEXT, set_name TEXT, steps INTEGER, cost_usd REAL,"
        "  review_iterations INTEGER, updated_at TEXT,"
        "  PRIMARY KEY (title, set_name));")
    # Привязка пина к зелёной канарейке (tasks/01M1NGFK3N6MRMYGCC09H975V3/
    # SPEC.md, ANSWER-1 п.2): `main_sha` — HEAD `config.ROOT` на момент
    # прогона, `verdict` — 'green'/'red' задачи-канарейки. `add_column`
    # держит миграцию идемпотентной для БД, заведших `canary_runs` до этой
    # задачи (как и прочие миграции store — см. `migrate()`); отдельная
    # табличная схема этой задачи не входит, потому что таблица уже
    # заведена лениво, не универсальной SCHEMA/`migrate()` (см. докстринг
    # функции выше). Те же четыре колонки стоят и в `CREATE TABLE` выше:
    # на свежей БД `add_column` не доходит до `ALTER TABLE` вовсе — иначе
    # сверка «есть/нет колонки» гонялась бы с самим `ALTER TABLE` при
    # параллельных `store.db()` (класс дефекта
    # tests/test_store_schema_migration_parity.py).
    add_column(conn, "canary_runs", "main_sha", "TEXT")
    add_column(conn, "canary_runs", "verdict", "TEXT")
    # Набор ролей прогона и сводка «роль -> модель», по которой он шёл
    # (требование 7): сам набор — файл ВНЕ git, его правка следа не
    # оставляет, поэтому по строке прогона должно быть видно не только имя
    # набора, но и модели за ним НА ТОТ прогон.
    add_column(conn, "canary_runs", "set_name", "TEXT")
    add_column(conn, "canary_runs", "models_summary", "TEXT")
    add_column(conn, "canary_runs", "acceptance_route", "TEXT")
    add_column(conn, "canary_runs", "autogate_refusal", "TEXT")
    # Роли эскалаций прогона (SPEC 01M4VC31NFCS6JZ0VE8HNJ7FYM, требование
    # 1): без значения по умолчанию — у строк до этой задачи остаётся
    # `NULL` («данных о ролях нет»), пустая строка значила бы «эскалаций не
    # было» и перекрасила бы их вердикт чистоты задним числом (требование 4).
    add_column(conn, "canary_runs", "escalation_roles", "TEXT")
    # Строки, заведённые до этой задачи, принадлежат набору по умолчанию
    # (требование 7, AC-8): `NULL` означал бы «прогон ничьего набора», и
    # `green_canary_runs` — вход гейта сдвига пина — перестал бы их видеть.
    conn.execute("UPDATE canary_runs SET set_name=? WHERE set_name IS NULL",
                 (config.CANARY_DEFAULT_SET,))
    _migrate_canary_baseline_to_set_key(conn)
    conn.commit()


def _migrate_canary_baseline_to_set_key(conn) -> None:
    """Перевод `canary_baseline` на ключ-пару (`title`, `set_name`) —
    сменой самой таблицы, потому что PRIMARY KEY в sqlite не меняется
    `ALTER TABLE` (SPEC 01M3FQ2Z2PY0E9T5F5WQ207NP5, требование 7, AC-8).

    Строки ПЕРЕНОСЯТСЯ, а не пересоздаются: бейзлайны сняты на живых
    прогонах (шаблон `canary-version-json` — 13.09, $6.54) и являются
    единственной точкой сравнения следующих прогонов; `DROP TABLE` +
    `CREATE TABLE` потерял бы их, и первый прогон после мержа завёл бы их
    заново уже по другой цене.

    Таблица уже с новым ключом (в том числе свежесозданная `CREATE TABLE`
    выше) — выход первой строкой: миграция идемпотентна, как и остальные
    в `migrate()`.
    """
    if "set_name" in table_columns(conn, "canary_baseline"):
        return
    conn.executescript(
        "ALTER TABLE canary_baseline RENAME TO canary_baseline_pre_set;"
        "CREATE TABLE canary_baseline ("
        "  title TEXT, set_name TEXT, steps INTEGER, cost_usd REAL,"
        "  review_iterations INTEGER, updated_at TEXT,"
        "  PRIMARY KEY (title, set_name));")
    conn.execute(
        "INSERT INTO canary_baseline (title, set_name, steps, cost_usd,"
        " review_iterations, updated_at)"
        " SELECT title, ?, steps, cost_usd, review_iterations, updated_at"
        " FROM canary_baseline_pre_set", (config.CANARY_DEFAULT_SET,))
    conn.execute("DROP TABLE canary_baseline_pre_set")
    conn.commit()


def insert_canary_run(conn, run_stamp: str, title: str, task_id: str,
                      steps: int, cost_usd: float, review_iterations: int,
                      escalations: int, outcome: str,
                      expected_escalation: str | None,
                      actual_escalation: bool, marker_mismatch: bool,
                      main_sha: str | None = None,
                      verdict: str | None = None,
                      set_name: str = config.CANARY_DEFAULT_SET,
                      models_summary: str | None = None,
                      acceptance_route: str | None = None,
                      autogate_refusal: str | None = None,
                      escalation_roles: list[str] | None = None) -> None:
    """Строка метрик одной канареечной задачи одного прогона (SPEC
    01M1NEEWH5K1XPFRDGRMPYSBXJ, требование 5, AC-5) — читатель:
    `canary._run_one_task`.

    `main_sha`/`verdict` (ANSWER-1 01M1NGFK3N6MRMYGCC09H975V3 п.2) —
    привязка пина к зелёной канарейке: `None` по умолчанию сохраняет
    сигнатуру для вызывающих кода до этой задачи.

    `set_name`/`models_summary` (SPEC 01M3FQ2Z2PY0E9T5F5WQ207NP5,
    требование 7) — набор ролей прогона и сводка «роль -> модель», по
    которой он шёл; значение по умолчанию — набор по умолчанию, тем же
    приёмом совместимости, что `main_sha`/`verdict` выше.

    `escalation_roles` (SPEC 01M4VC31NFCS6JZ0VE8HNJ7FYM, требование 1) —
    роли эскалаций по порядку, в колонку — через запятую без пробелов;
    `[]` — пустая строка (эскалаций не было), `None` — `NULL` (данных о
    ролях нет: прогон без результата клона)."""
    _ensure_canary_tables(conn)
    roles_text = None if escalation_roles is None else ",".join(escalation_roles)
    conn.execute(
        "INSERT INTO canary_runs (run_stamp, title, task_id, steps, cost_usd,"
        " review_iterations, escalations, outcome, expected_escalation,"
        " actual_escalation, marker_mismatch, main_sha, verdict, set_name,"
        " models_summary, acceptance_route, autogate_refusal,"
        " escalation_roles, created_at)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (run_stamp, title, task_id, steps, cost_usd, review_iterations,
         escalations, outcome, expected_escalation, int(actual_escalation),
         int(marker_mismatch), main_sha, verdict, set_name, models_summary,
         acceptance_route, autogate_refusal, roles_text, now()))
    conn.commit()


def finalize_canary_run(conn, identity, started, candidate):
    """Однократная запись задания под одним блокированием SQLite."""
    from . import canary_interruption as interruption

    if conn.in_transaction:
        raise ValueError("finalize_canary_run требует соединения без транзакции")
    _ensure_canary_tables(conn)
    conn.execute("BEGIN IMMEDIATE")
    try:
        existing, row_id = None, None
        for raw in conn.execute("SELECT * FROM canary_runs ORDER BY id"):
            view = interruption.history_view([raw])["rows"][0]
            if interruption.same_job(identity, view["identity"]):
                existing = {"identity": view["identity"], "row": view["row"],
                            "expense": {"known_usd": view["known_usd"],
                                        "complete": view["complete"]}}
                row_id = raw["id"]
                break
        decision = interruption.result_decision(identity, started, existing, candidate)
        if decision["action"] == "insert":
            row = interruption.history_row(decision["result"])
            # Колонки приходят из публичного договора, SQL-имена не из сообщения.
            columns = ("run_stamp", "title", "task_id", "steps", "cost_usd",
                       "review_iterations", "escalations", "outcome", "expected_escalation",
                       "actual_escalation", "marker_mismatch", "created_at", "main_sha",
                       "verdict", "set_name", "models_summary", "acceptance_route",
                       "autogate_refusal", "escalation_roles")
            cursor = conn.execute("INSERT INTO canary_runs (" + ",".join(columns)
                                  + ") VALUES (" + ",".join("?" for _ in columns) + ")",
                                  [row.get(key) for key in columns])
            row_id = cursor.lastrowid
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    return {**decision, "row_id": row_id}


def canary_expense_snapshot(conn, identity):
    """Снимок именно tasks.spent_usd, включая начисление незавершённого шага."""
    try:
        task = get_task(conn, identity["task_id"])
        return {"identity": dict(identity), "spent_usd": task["spent_usd"], "read_ok": True}
    except (sqlite3.Error, KeyError, TypeError, SystemExit):
        return {"identity": dict(identity), "spent_usd": None, "read_ok": False}


def green_canary_runs(conn, set_name: str = config.CANARY_DEFAULT_SET) -> list:
    """Зелёные прогоны канарейки НАБОРА `set_name`, самые свежие первыми по
    `created_at` (ANSWER-1 01M1NGFK3N6MRMYGCC09H975V3 п.2/п.5) — общий
    источник и для guard'а привязки пина
    (`canary.merges_since_last_green_run`, AC-1/AC-3/AC-4), и для отката
    пина по умолчанию (`pin.cmd_pin_to`, AC-6: первая строка результата —
    самый свежий).

    Фильтр по набору (SPEC 01M3FQ2Z2PY0E9T5F5WQ207NP5, требование 10) —
    машинная половина правила «канарейка на наборе, отличном от набора по
    умолчанию, зелёной канарейкой для сдвига пина не считается»
    (docs/operator-session.md): пин двигает только прогон ТОГО конвейера,
    которым пульт работает, а прогон по требованию на чужих моделях — нет.
    Значение по умолчанию оставляет ответ функции для сегодняшней БД
    прежним: строки, заведённые до этой задачи, миграция размечает
    набором по умолчанию."""
    _ensure_canary_tables(conn)
    return conn.execute(
        "SELECT * FROM canary_runs WHERE verdict='green' AND set_name=? "
        "ORDER BY created_at DESC, id DESC", (set_name,)).fetchall()


def all_canary_runs(conn) -> list:
    """Все строки `canary_runs` по порядку записи, без фильтра набора и
    вердикта — вход допуска пары и набора `models.py` (SPEC
    01M3YCHP14179R32SFJVKQB32G, требования 3-4)."""
    _ensure_canary_tables(conn)
    return conn.execute("SELECT * FROM canary_runs ORDER BY id").fetchall()


def latest_green_canary_run(conn, set_name: str = config.CANARY_DEFAULT_SET):
    """Самый свежий зелёный прогон канарейки набора `set_name`; `None` —
    журнал не несёт ни одного (`pin.cmd_pin_to`, AC-6)."""
    rows = green_canary_runs(conn, set_name)
    return rows[0] if rows else None


def canary_baseline(conn, title: str,
                    set_name: str = config.CANARY_DEFAULT_SET) -> sqlite3.Row | None:
    """Бейзлайн канарейки по паре (имя шаблона, имя набора ролей); None —
    прогона этого набора по этому шаблону ещё не было (SPEC
    01M1NEEWH5K1XPFRDGRMPYSBXJ, требование 9-10; SPEC
    01M3FQ2Z2PY0E9T5F5WQ207NP5, требование 7)."""
    _ensure_canary_tables(conn)
    return conn.execute(
        "SELECT * FROM canary_baseline WHERE title=? AND set_name=?",
        (title, set_name)).fetchone()


def set_canary_baseline(conn, title: str, steps: int, cost_usd: float,
                        review_iterations: int,
                        set_name: str = config.CANARY_DEFAULT_SET) -> None:
    """Заводит либо перезаписывает бейзлайн пары (шаблон, набор ролей)
    (первый прогон заводит его сам, требование 10 — не отдельная команда,
    как у v1 `--rewrite-baseline`: v2 бейзлайн per-task не редактируется
    руками отдельным флагом, только рождается на первом прогоне шаблона).

    Перезапись — по той же ПАРЕ: прогон набора A по тому же шаблону
    бейзлайн набора B не затирает (SPEC 01M3FQ2Z2PY0E9T5F5WQ207NP5,
    требование 7, AC-7)."""
    _ensure_canary_tables(conn)
    conn.execute(
        "INSERT INTO canary_baseline (title, set_name, steps, cost_usd,"
        " review_iterations, updated_at) VALUES (?,?,?,?,?,?)"
        " ON CONFLICT(title, set_name) DO UPDATE SET steps=excluded.steps,"
        " cost_usd=excluded.cost_usd,"
        " review_iterations=excluded.review_iterations,"
        " updated_at=excluded.updated_at",
        (title, set_name, steps, cost_usd, review_iterations, now()))
    conn.commit()


# ===== Зоны и очередь =====

# Зоны (`zones`/`zones_extension`/`zone_queue_position`) и позиция в
# очереди ожидания живут колонками `tasks` (см. `SCHEMA` в
# `orchestrator/schema.py`) — читаются и пишутся уже объявленными выше
# универсальными функциями группы «Задачи и переходы» (`get_task`/
# `all_tasks`/`update_task`), собственных SQL-запросов область не несёт;
# логика зонного гейта и очереди — `orchestrator/zone_lock.py`.


def restore_review_checkpoint_history(conn) -> None:
    """Восстановить старые принятые переходы по зафиксированным REVIEW.

    Выполняется при открытии БД, а не в проекции читателя. Снимок
    сохраняется один раз; отсутствие доказательства оставляет верхнюю
    границу, которую следующий вердикт не сможет стереть.
    """
    from . import artifact_branch, fsm, gitcmd, review_checkpoint, yamlmini
    import re

    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='tasks'").fetchone():
        return
    terminal_slots = ", ".join("?" for _ in fsm.TERMINAL_STATES)
    rows = conn.execute(
        "SELECT t.* FROM tasks t LEFT JOIN review_checkpoint_state r ON r.task_id=t.id "
        "WHERE r.task_id IS NULL AND t.reviewed_iter>0 "
        f"AND t.state NOT IN ({terminal_slots})", fsm.TERMINAL_STATES).fetchall()
    for row in rows:
        task_id = row["id"]
        events = []
        pending = None
        previous_state = None
        uncertain = False
        repo = artifact_branch.repo_for_target(row["target"])
        for step in task_steps(conn, task_id):
            action, detail = step["action"], step["detail"] or ""
            if action.startswith("state -> "):
                if pending:
                    uncertain = True
                state = action.removeprefix("state -> ")
                pending = None
                if previous_state == "review" and step["actor"] == "fsm":
                    if state == "acceptance" and detail == "ревью пройдено — вход в приёмку":
                        pending = "approved"
                    elif state == "in_dev" and detail.startswith("замечания ревью, итерация "):
                        pending = "changes_requested"
                    elif state == "escalated" and detail.startswith("лимит ревью "):
                        pending = "changes_requested"
                    elif state == "escalated" and detail == "эскалация от ревьювера":
                        pending = "escalate"
                previous_state = state
            elif action == "sha зафиксирован" and pending:
                version = re.search(r"артефакты=([0-9a-f]{40})(?:,|\s|$)", detail)
                code = re.search(r"код=([0-9a-f]{40})(?:,|\s|$)", detail)
                text = None
                if version and code:
                    text, _ = gitcmd.show(version[1], f"tasks/{task_id}/REVIEW.md", repo=repo)
                meta = yamlmini.frontmatter(text) if text else {}
                meta = meta or {}
                iteration = meta.get("iteration")
                if (meta.get("task") == task_id and meta.get("status") == pending
                        and meta.get("type") == "review" and meta.get("author_role") == "reviewer"
                        and isinstance(iteration, int) and not isinstance(iteration, bool)
                        and 0 < iteration <= row["reviewed_iter"]
                        and iteration > max((e["iteration"] for e in events), default=0)):
                    events.append(dict(kind="review", task_id=task_id,
                                       iteration=iteration, status=pending,
                                       code_sha=code[1], docs_sha=version[1],
                                       fresh=True, prechecked=True))
                else:
                    uncertain = True
                pending = None
        history = review_checkpoint.restore(events, events, dict(
            task_id=task_id, reviewed_iter=row["reviewed_iter"]))
        if uncertain or pending:
            history.update(incomplete=True, possible_count=max(
                row["reviewed_iter"], history["count"]))
        # Не затирать историю, которую другой процесс успел записать
        # во время чтения Git; обновление номера также делает снимок старым.
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO review_checkpoint_state(task_id, history) "
                "SELECT id, ? FROM tasks WHERE id=? AND reviewed_iter=? "
                f"AND state NOT IN ({terminal_slots})",
                (json.dumps(history, ensure_ascii=False), task_id, row["reviewed_iter"],
                 *fsm.TERMINAL_STATES))


def review_checkpoint_facts(conn, task_id: str) -> dict:
    """Проекция сохранённого учёта без изменения транзакции читателя."""
    row = conn.execute(
        "SELECT t.*, r.history AS checkpoint_history, r.checkpoint, r.attempt "
        "FROM tasks t LEFT JOIN review_checkpoint_state r ON r.task_id=t.id "
        "WHERE t.id=?", (task_id,)).fetchone()
    if row is None:
        raise KeyError(task_id)
    history = row["checkpoint_history"]
    if history is None:
        # До первого нового события старый номер — лишь верхняя граница.
        last = row["reviewed_iter"] or 0
        history = dict(events=[], count=0, last_iteration=last,
                       incomplete=bool(last), possible_count=last)
    else:
        history = json.loads(history)
    unknown = conn.execute(
        "SELECT 1 FROM steps WHERE task_id=? AND action IN "
        "('agent cost UNKNOWN', 'agent cost UNCHARGED', 'agent cost LOST') LIMIT 1",
        (task_id,)).fetchone() is not None
    return dict(task_id=task_id, state=row["state"], history=history,
                review_iters=row["review_iters"], accept_rejects=row["accept_rejects"],
                spent_usd=row["spent_usd"], budget_usd=row["budget_usd"],
                spent_estimate_usd=row["spent_estimate_usd"] or 0,
                cost_unknown=unknown,
                checkpoint=json.loads(row["checkpoint"]) if row["checkpoint"] else None,
                attempt=json.loads(row["attempt"]) if row["attempt"] else None)


def record_review_checkpoint_verdict(conn, task_id: str, event: dict) -> None:
    """Зафиксировать принятый вердикт и его номер одной транзакцией.

    Проверки формата, свежести и полномочий остаются у вызывающего.
    Повторное событие не меняет ни историю, ни номер. Незавершённую
    транзакцию чужого владельца функция не подтверждает.
    """
    from . import review_checkpoint
    if conn.in_transaction:
        raise RuntimeError("учёт вердикта требует собственной транзакции")
    conn.execute("BEGIN IMMEDIATE")
    try:
        facts = review_checkpoint_facts(conn, task_id)
        history = review_checkpoint.record(facts["history"], event)
        if history != facts["history"]:
            conn.execute(
                "INSERT INTO review_checkpoint_state(task_id, history) VALUES (?, ?) "
                "ON CONFLICT(task_id) DO UPDATE SET history=excluded.history",
                (task_id, json.dumps(history, ensure_ascii=False)))
            conn.execute("UPDATE tasks SET reviewed_iter=? WHERE id=?",
                         (history["last_iteration"], task_id))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def _review_transition_return(conn, task_id, before, after, explicit, authorized):
    """Общий смысл перехода: новая правка, а не первая выдача или повтор шага."""
    if authorized:
        return False
    if explicit:
        return True
    checking = {"review", "verifying", "acceptance", "merge_gate", "awaiting_human"}
    if before in checking and after == "in_dev":
        return True
    if before == "escalated" and after == "in_dev":
        # Технический сбой developer возвращает тот же незавершённый шаг.
        # Эскалация проверок с последующим возвратом к коду — новый цикл.
        source = None
        escalation_source = None
        for step in task_steps(conn, task_id):
            action = step["action"]
            if action == "state -> escalated":
                escalation_source = source
            if action.startswith("state -> "):
                source = action.removeprefix("state -> ")
        return escalation_source in checking
    return False


def _approved_spec_sha(conn, task_id):
    """Опора — фиксация согласования SPEC, не очередной вход в tests_writing."""
    import re
    from .advance_gates.tests_writing import SPEC_GATE_PASSED_DETAIL
    pending = False
    previous_state = None
    for step in task_steps(conn, task_id):
        action, detail = step["action"], step["detail"] or ""
        if action.startswith("state -> "):
            pending = (step["actor"] in {"operator", "fsm"} and (
                action == "state -> tests_writing" and detail == SPEC_GATE_PASSED_DETAIL
                or action == "state -> in_dev" and previous_state == "spec_gate"
                and (detail.startswith("тесты пропущены (skip_tests): ")
                     or detail.startswith("SPEC schema_version "))))
            previous_state = action.removeprefix("state -> ")
        elif pending and action == "sha зафиксирован":
            match = re.search(r"артефакты=([0-9a-f]{40})(?:,|\s|$)", detail)
            return match[1] if match else None
    return None


def _checkpoint_return(conn, task_id, state, actor, expected_state, detail,
                       review_return=True, event=None, fields=None, grant=None,
                       resume=False):
    """Публиковать содержательный возврат и его блокировку совместно."""
    from . import review_checkpoint, fixation, artifact_branch
    from uuid import uuid4

    if conn.in_transaction:
        raise RuntimeError("возврат требует собственной транзакции")
    code_sha = fixation.default_code_sha(conn, task_id)
    docs_sha = artifact_branch.ref_head(task_id)
    spec_sha = _approved_spec_sha(conn, task_id)
    return_reason = detail
    if expected_state == "escalated" and review_return:
        previous = next((s for s in reversed(task_steps(conn, task_id))
                         if s["action"] == "state -> escalated"), None)
        if previous is not None:
            return_reason = previous["detail"] or detail
    conn.execute("BEGIN IMMEDIATE")
    opened = False
    pair_notice = None
    try:
        facts = review_checkpoint_facts(conn, task_id)
        if facts["state"] != expected_state:
            raise CasConflict(task_id, expected_state, facts["state"])
        if resume:
            permit = facts["attempt"]
            if (grant is not None or facts["checkpoint"] or expected_state != "escalated"
                    or state != "in_dev" or actor != "operator" or not permit
                    or permit["stage"] != "developer" or not permit.get("pending_result")):
                raise RuntimeError("нет ожидающего ответа результата доработки")
            result = review_checkpoint.attempt(
                facts, dict(kind="resume", role=permit["stage"]))
            if not result["decision"]["allow"]:
                raise RuntimeError(result["decision"]["reason"])
            permit = result["attempt"]
            permit.pop("pending_result")
            permit["answered_question"] = permit.pop("question_digest", None)
            conn.execute("UPDATE review_checkpoint_state SET attempt=? WHERE task_id=?",
                         (json.dumps(permit, ensure_ascii=False), task_id))
            conn.execute("UPDATE tasks SET escalated_from=NULL, answer_baseline=NULL WHERE id=?", (task_id,))
        if grant is not None:
            cp = facts["checkpoint"]
            if (expected_state != "escalated" or not cp or facts["attempt"]
                    or cp != grant["basis"] or docs_sha != grant["docs_sha"]
                    or code_sha != cp["code_sha"]
                    or artifact_branch.ref_head(task_id) != docs_sha
                    or review_answer_source(conn, task_id) is None):
                raise RuntimeError("основание согласования пересмотра изменилось")
            permit = dict(checkpoint_id=cp["id"], stage="developer", started=False,
                          spent_usd=0, limit_usd=grant["limit_usd"],
                          basis=cp, answer_sha=docs_sha)
            conn.execute("UPDATE review_checkpoint_state SET checkpoint=NULL, attempt=? WHERE task_id=?",
                         (json.dumps(permit, ensure_ascii=False), task_id))
            conn.execute("UPDATE tasks SET escalated_from=NULL, answer_baseline=NULL WHERE id=?", (task_id,))
        if event is not None:
            history = review_checkpoint.record(facts["history"], event)
            conn.execute(
                "INSERT INTO review_checkpoint_state(task_id, history) VALUES (?, ?) "
                "ON CONFLICT(task_id) DO UPDATE SET history=excluded.history",
                (task_id, json.dumps(history, ensure_ascii=False)))
            conn.execute("UPDATE tasks SET reviewed_iter=? WHERE id=?",
                         (history["last_iteration"], task_id))
            if history["count"] > facts["history"]["count"]:
                from . import models
                verdict = {"changes_requested": models.VERDICT_RETURN,
                           "approved": "approved"}.get(event.get("status"))
                if verdict is not None:
                    pair_notice = models.record_review_verdict(
                        conn, task_id, verdict, transactional=True)
            facts["history"] = history
        for field, value in (fields or {}).items():
            if field not in {"review_iters", "answer_baseline", "accept_rejects", "verify_fails"}:
                raise ValueError(f"поле возврата не разрешено: {field}")
            conn.execute(f"UPDATE tasks SET {field}=? WHERE id=?", (value, task_id))
        result = (review_checkpoint.attempt(facts, dict(kind="return", reason=detail))
                  if review_return else None)
        if result is not None:
            conn.execute("UPDATE review_checkpoint_state SET attempt=? WHERE task_id=?",
                         (json.dumps(result["attempt"], ensure_ascii=False)
                          if result["attempt"] is not None else None, task_id))
        if result is not None and result["decision"]["review_required"]:
            state = "escalated"
            checkpoint = facts["checkpoint"]
            if checkpoint is None:
                checkpoint = dict(id=uuid4().hex, reason=return_reason, code_sha=code_sha,
                                  docs_sha=docs_sha, spec_sha=spec_sha)
                if facts["attempt"]:
                    checkpoint["previous_attempt"] = {
                        key: facts["attempt"][key]
                        for key in ("checkpoint_id", "spent_usd", "limit_usd")}
                opened = True
            conn.execute(
                "INSERT INTO review_checkpoint_state(task_id, history, checkpoint) "
                "VALUES (?, ?, ?) ON CONFLICT(task_id) DO UPDATE SET "
                "checkpoint=excluded.checkpoint",
                (task_id, json.dumps(facts["history"], ensure_ascii=False),
                 json.dumps(checkpoint, ensure_ascii=False)))
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%fZ")
        cur = conn.execute(
            "UPDATE tasks SET state=?, updated_at=? WHERE id=? AND state=?",
            (state, stamp, task_id, expected_state))
        if cur.rowcount != 1:
            raise CasConflict(task_id, expected_state, get_task(conn, task_id)["state"])
        _journal_insert(conn, task_id, actor, f"state -> {state}", detail)
        if grant is not None:
            _journal_insert(conn, task_id, actor, "пересмотр решён",
                            _review_event_detail(conn, task_id, grant, "resolved"))
        if opened:
            _journal_insert(conn, task_id, actor, "пересмотр открыт",
                            _review_event_detail(conn, task_id, checkpoint, "opened"))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    if pair_notice:
        print(pair_notice)
    print(f"[{task_id}] -> {state}  ({detail})")
    return state


def _review_event_detail(conn, task_id, data, kind):
    from . import review_checkpoint
    facts = review_checkpoint_facts(conn, task_id)
    basis = dict(data.get("basis", data), kind=kind, action=data.get("action"))
    message = review_checkpoint.presentation(facts, [basis], [])["notifications"][0]["message"]
    return json.dumps(dict(data, message=message), ensure_ascii=False)


def _review_passport_commit(conn, task_id, state, actor, before):
    """Получить SHA собственного коммита из пишущего API, не из головы."""
    from . import artifact_branch, gitcmd
    if not before:
        return ""
    repo = artifact_branch.task_repo(task_id)
    rel = artifact_branch.PASSPORT_REL_TMPL.format(task_id=task_id)
    prior, error = gitcmd.show(before, rel, repo=repo)
    if prior is None:
        # Не путать ошибку чтения существующего основания с пустым паспортом.
        return ""
    return artifact_branch.commit_files(
        task_id, {rel: prior + f"{now()}  {state}  actor={actor}\n"},
        f"{task_id}: паспорт — {state}", expected_parent=before,
        prepared=lambda parent, sha: _prepare_checkpoint_passport(
            conn, task_id, parent, sha))


def _prepare_checkpoint_passport(conn, task_id, before, after):
    """Устойчивое намерение записывается до публикации Git."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        checkpoint = review_checkpoint_facts(conn, task_id)["checkpoint"]
        if (not checkpoint or checkpoint["docs_sha"] != before
                or get_task(conn, task_id)["fixed_sha"] != before
                or checkpoint.get("passport_pending")):
            raise DocsRefIncident(f"[{task_id}] основание подготовки паспорта изменилось")
        checkpoint["passport_pending"] = dict(parent=before, commit=after)
        conn.execute("UPDATE review_checkpoint_state SET checkpoint=? WHERE task_id=?",
                     (json.dumps(checkpoint, ensure_ascii=False), task_id))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def review_answer_write_refusal(task_id: str) -> str | None:
    """Не дать ответу занять место ещё не опубликованного паспорта.

    Проверка общего пишущего API не восстанавливает намерение: это делает
    команда advance под lease. Отсутствующая строка допустима при new.
    """
    conn = None
    reason = None
    try:
        conn = db()
        if not task_exists(conn, task_id):
            return None
        checkpoint = review_checkpoint_facts(conn, task_id)["checkpoint"]
        if checkpoint is not None:
            if (not isinstance(checkpoint, dict)
                    or not isinstance(checkpoint.get("docs_sha"), str)
                    or not re.fullmatch(r"[0-9a-f]{40}", checkpoint["docs_sha"])):
                reason = "основание пересмотра не установлено"
            elif "passport_pending" in checkpoint:
                reason = "публикация паспорта пересмотра не завершена"
    except (sqlite3.Error, OSError, ValueError, KeyError, TypeError):
        reason = "основание пересмотра не прочитано"
    finally:
        if conn is not None:
            conn.close()
    if reason is None:
        return None
    detail = (f"[{task_id}] запись ANSWER отклонена: {reason}. "
              f"Выполните artel.py advance {task_id} для восстановления, "
              "затем подготовьте актуальный ответ. Намерение сохранено.")
    # Если недоступна сама БД, отказ всё равно должен удержать Git-запись.
    conn = None
    try:
        conn = db()
        journal(conn, task_id, "orchestrator", "ANSWER отклонён: паспорт", detail)
    except (sqlite3.Error, OSError):
        detail += " Журнал недоступен."
    finally:
        if conn is not None:
            conn.close()
    return detail


def prepare_review_answer(task_id, before, after, paths):
    """Сохранить точные SHA пишущего узла; это ещё не решение Оператора."""
    conn = db()
    try:
        if not task_exists(conn, task_id):
            return
        cp = review_checkpoint_facts(conn, task_id)["checkpoint"]
        if not cp:
            return
        if cp.get("passport_pending"):
            raise RuntimeError("паспорт пересмотра не завершён")
        journal(conn, task_id, "orchestrator", "ANSWER пересмотра подготовлен",
                json.dumps(dict(task_id=task_id, checkpoint_id=cp["id"],
                                before_sha=before, after_sha=after, paths=paths),
                           ensure_ascii=False))
    finally:
        conn.close()


def review_answer_source(conn, task_id):
    """Прочитать последний ответ только по непрерывной удостоверенной цепочке.

    Подготовленный Git-объект не даёт полномочий: после него должна быть
    завершена штатная команда answer той же сессии. zones-extend такого
    события ожидания approve не пишет. Тексты и авторы коммитов не служат
    доказательством происхождения.
    """
    from . import artifact_branch, gitcmd, fixation
    facts = review_checkpoint_facts(conn, task_id)
    cp = facts["checkpoint"]
    if (not cp or not cp.get("spec_sha") or cp.get("passport_pending")
            or facts["state"] != "escalated"):
        return None
    head = artifact_branch.ref_head(task_id)
    if not head or get_task(conn, task_id)["fixed_sha"] != head:
        return None
    if fixation.default_code_sha(conn, task_id) != cp["code_sha"]:
        return None
    steps = task_steps(conn, task_id)
    repo = artifact_branch.task_repo(task_id)
    spec_path = f"tasks/{task_id}/SPEC.md"
    original_spec, original_error = gitcmd.show(cp["spec_sha"], spec_path, repo=repo)
    current_spec, current_error = gitcmd.show(head, spec_path, repo=repo)
    if (original_error or current_error or original_spec is None
            or current_spec != original_spec):
        return None
    cursor = cp["docs_sha"]
    chain = []
    last_command = -1
    seen = {cursor}
    while cursor != head:
        candidates = []
        for index, step in enumerate(steps):
            if (index <= last_command or step["actor"] != "orchestrator"
                    or step["action"] != "ANSWER пересмотра подготовлен"):
                continue
            try:
                item = json.loads(step["detail"])
            except (ValueError, TypeError):
                return None
            if not isinstance(item, dict):
                return None
            if (item.get("task_id") != task_id
                    or item.get("checkpoint_id") != cp["id"]
                    or item.get("before_sha") != cursor):
                continue
            paths = item.get("paths")
            after = item.get("after_sha")
            if (not isinstance(paths, list) or len(paths) != 1
                    or not isinstance(paths[0], str)
                    or not re.fullmatch(rf"tasks/{re.escape(task_id)}/ANSWER-[1-9][0-9]*\.md", paths[0])
                    or not isinstance(after, str)
                    or not re.fullmatch(r"[0-9a-f]{40}", after)):
                return None
            commands = [(i, entry) for i, entry in enumerate(steps[index + 1:], index + 1)
                        if entry["actor"] == "operator"
                        and entry["action"].startswith("ANSWER создан")
                        and entry["action"].endswith(", ждёт approve")
                        and entry["detail"] == paths[0]
                        and entry["session_id"] == step["session_id"]]
            if len(commands) != 1:
                continue
            parents = gitcmd.in_repo(repo, "rev-list", "--parents", "-n", "1", after)
            changed = gitcmd.in_repo(repo, "diff-tree", "--no-commit-id", "--name-status",
                                     "-r", "--no-renames", cursor, after)
            if (parents.returncode or parents.stdout.split() != [after, cursor]
                    or changed.returncode or changed.stdout.strip() != "A\t" + paths[0]):
                continue
            candidates.append((commands[0][0], dict(
                task_id=task_id, checkpoint_id=cp["id"], actor="operator",
                before_sha=cursor, after_sha=after, path=paths[0])))
        if len(candidates) != 1:
            return None
        last_command, entry = candidates[0]
        cursor = entry["after_sha"]
        if cursor in seen:
            return None
        seen.add(cursor)
        chain.append(entry)
    if not chain:
        return None
    source = dict(chain[-1], history=chain[:-1])
    text, error = gitcmd.show(head, source["path"], repo=repo)
    if error or text is None or artifact_branch.ref_head(task_id) != head:
        return None
    return source, text


def recover_review_passport(conn, task_id):
    """Под lease завершить только собственное сохранённое намерение.

    Ни состояние пересмотра, ни разрешение запуска восстановление не снимает.
    При неизвестной голове намерение сохраняется для диагностики.
    """
    from . import artifact_branch
    facts = review_checkpoint_facts(conn, task_id)
    from . import fsm

    if facts["state"] in fsm.TERMINAL_STATES:
        return
    checkpoint = facts["checkpoint"]
    pending = checkpoint.get("passport_pending") if checkpoint else None
    if not pending:
        return
    before, after = pending["parent"], pending["commit"]
    if (checkpoint["docs_sha"] != before
            or get_task(conn, task_id)["fixed_sha"] != before):
        raise DocsRefIncident(f"[{task_id}] основание восстановления паспорта изменилось")
    published = artifact_branch.publish_prepared(task_id, before, after)
    _checkpoint_passport(conn, task_id, before, published)


def _checkpoint_passport(conn, task_id, before, after):
    """Фиксировать точный собственный коммит, сохраняя внешний сдвиг отказом.

    Привязка checkpoint и общая фиксация публикуются одной транзакцией.
    Обрыв до неё восстанавливается только по сохранённому намерению.
    """
    from . import artifact_branch, fixation, gitcmd
    repo = artifact_branch.task_repo(task_id)
    parent = (gitcmd.in_repo(repo, "rev-parse", "--verify", f"{after}^")
              if after else None)
    current = artifact_branch.ref_head(task_id)
    if (not before or not after or parent is None or parent.returncode != 0
            or parent.stdout.strip() != before or current != after):
        drift = fixation.ref_drift(conn, task_id)
        if drift is not None:
            fixation.journal_drift(conn, task_id, drift, "fsm",
                                   "паспорт пересмотра не зафиксирован")
        journal(conn, task_id, "fsm", "паспорт пересмотра отклонён",
                f"основание={before}, собственный коммит={after}, голова={current}")
        raise DocsRefIncident(f"[{task_id}] происхождение паспорта не подтверждено; "
                              "фиксация сохранена, требуется диагностика Оператора")
    code_sha = fixation.default_code_sha(conn, task_id)
    target = task_target(conn, task_id)
    conn.execute("BEGIN IMMEDIATE")
    try:
        checkpoint = review_checkpoint_facts(conn, task_id)["checkpoint"]
        fixed = get_task(conn, task_id)["fixed_sha"]
        if (not checkpoint or checkpoint["docs_sha"] != before or fixed != before
                or checkpoint.get("passport_pending") != dict(parent=before, commit=after)):
            raise DocsRefIncident(f"[{task_id}] основание паспорта изменилось")
        del checkpoint["passport_pending"]
        checkpoint["docs_sha"] = after
        conn.execute("UPDATE review_checkpoint_state SET checkpoint=? WHERE task_id=?",
                     (json.dumps(checkpoint, ensure_ascii=False), task_id))
        conn.execute("UPDATE tasks SET fixed_sha=? WHERE id=?", (after, task_id))
        conn.execute(
            "INSERT INTO steps (task_id, target, ts, actor, action, detail, session_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (task_id, target, now(), "fsm", "sha зафиксирован",
             f"target={target}, sha={after}, чисто=True, "
             f"код={code_sha or '—'}, артефакты={after}",
             session.resolve_session_id(None)))
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def review_checkpoint_refusal(conn, task_id: str, role: str | None = None) -> str | None:
    """Актуальная причина удержания; чтение не снимает ни одного запрета."""
    from . import review_checkpoint, artifact_branch, budget
    facts = review_checkpoint_facts(conn, task_id)
    from . import fsm

    if facts["state"] in fsm.TERMINAL_STATES:
        return None
    checkpoint = facts["checkpoint"]
    if checkpoint is None and role not in {"developer", "reviewer"}:
        return None
    if checkpoint is None and not facts["attempt"] and not review_checkpoint._threshold(facts["history"]):
        return None
    facts["basis_current"] = review_attempt_basis_current(conn, task_id, facts)
    decision = review_checkpoint.launch_decision(facts, role)
    if decision["allow"]:
        return None
    history = facts["history"]
    detail = (f"[{task_id}] {decision['reason']}. Учтено {history['count']} ревью; "
              f"последняя iteration {history['last_iteration']}.")
    if history["incomplete"]:
        detail += " История неполна."
    independent = budget.budget_block(get_task(conn, task_id))
    if independent:
        detail += " " + independent
    if checkpoint:
        docs_sha = artifact_branch.ref_head(task_id)
        detail += (f" Пересмотр {checkpoint['id']}. "
                   f"Актуальная версия документов: {docs_sha}. "
                   "Подготовьте заключение и получите явный выбор Оператора. "
                   "ANSWER и обычный approve не разрешают попытку. "
                   "Пауза, разделение и пересмотр решения не дают права запуска.")
        if not checkpoint.get("spec_sha"):
            detail += (" Опора согласования SPEC не подтверждена журналом; "
                       "требуется восстановить доказательство.")
        if checkpoint.get("passport_pending"):
            detail += (f" Публикация паспорта не завершена; "
                       f"для восстановления выполните artel.py advance {task_id}.")
        source = review_answer_source(conn, task_id)
        if source is not None:
            answer, answer_text = source
            authorized_facts = dict(facts, answer=answer, basis_current=True,
                                    docs_sha=docs_sha, code_sha=checkpoint["code_sha"],
                                    spec_sha=checkpoint["spec_sha"])
            request = dict(actor="operator", task_id=task_id,
                           docs_sha=docs_sha, review_once=checkpoint["id"])
            if review_checkpoint.authorize(authorized_facts, answer_text, request)["allow"]:
                detail += (f" Полное актуальное заключение: после явного выбора Оператора "
                           f"artel.py approve {task_id} {docs_sha} "
                           f"--review-once {checkpoint['id']}.")
    elif facts["attempt"] and facts["attempt"].get("pending_result"):
        detail += f" Платный повтор удержан; artel.py advance {task_id}."
    else:
        detail += " Нужен пересмотр перед новым платным шагом."
    return detail


def refuse_review_checkpoint(conn, task_id: str, command: str,
                             role: str | None = None) -> None:
    """Под lease открыть недостающее основание старой задачи и удержать выдачу."""
    if command == "advance":
        recover_review_passport(conn, task_id)
    if command == "run" and role in {"developer", "reviewer"}:
        from . import review_checkpoint
        facts = review_checkpoint_facts(conn, task_id)
        if (facts["state"] in {"in_dev", "review"} and not facts["checkpoint"]
                and not facts["attempt"] and review_checkpoint._threshold(facts["history"])):
            reason = ("перед новой выдачей роли: история ревью неполна, порог возможен"
                      if facts["history"]["incomplete"] else
                      "перед новой выдачей роли после трёх принятых ревью")
            set_state(conn, task_id, "escalated", "fsm", expected_state=facts["state"],
                      detail=reason, review_return=True)
    detail = review_checkpoint_refusal(conn, task_id, role)
    if detail:
        journal(conn, task_id, "fsm", f"{command} отклонён: пересмотр", detail)
        raise SystemExit(detail)


def review_checkpoint_authorization(conn, task_id, sha, checkpoint_id):
    """Проверить явный запрос под lease до любых изменений фиксации."""
    from . import artifact_branch, review_checkpoint
    source = review_answer_source(conn, task_id)
    facts = review_checkpoint_facts(conn, task_id)
    cp = facts["checkpoint"]
    if source is None or cp is None:
        detail = "нет удостоверенного актуального ответа пересмотра"
    else:
        answer, text = source
        facts.update(answer=answer, basis_current=True,
                     docs_sha=artifact_branch.ref_head(task_id),
                     code_sha=cp["code_sha"], spec_sha=cp["spec_sha"])
        decision = review_checkpoint.authorize(facts, text, dict(
            actor="operator", task_id=task_id, docs_sha=sha, review_once=checkpoint_id))
        if decision["allow"]:
            return dict(basis=cp, docs_sha=sha, action="review_once",
                        limit_usd=decision["limit_usd"], spent_usd=0)
        detail = decision["reason"]
    journal(conn, task_id, "operator", "approve отклонён: пересмотр", detail)
    raise SystemExit(f"[{task_id}] {detail}")


def _charge_review_attempt(conn, task_id, usd):
    """Стоимость попытки фиксируется той же транзакцией, что расход задачи."""
    from . import review_checkpoint
    facts = review_checkpoint_facts(conn, task_id)
    permit = facts["attempt"]
    if permit and permit["started"]:
        permit = review_checkpoint.attempt(
            facts, dict(kind="retry", role=permit["stage"], cost_usd=usd))["attempt"]
        conn.execute("UPDATE review_checkpoint_state SET attempt=? WHERE task_id=?",
                     (json.dumps(permit, ensure_ascii=False), task_id))


def review_attempt_stage(conn, task_id, role, *, complete=False, restore=None,
                         finished_detail=None, pending_result=None,
                         result_digest=None, resolved_result=False, spawned=False):
    """Под lease отметить выдачу или успешное завершение текущей стадии."""
    from . import review_checkpoint
    with conn:
        conn.execute("BEGIN IMMEDIATE")
        if finished_detail is not None:
            _journal_insert(conn, task_id, role, "agent run finished", finished_detail)
        facts = review_checkpoint_facts(conn, task_id)
        permit = facts["attempt"]
        if permit is None or (finished_detail is not None and not complete and not pending_result):
            return
        if permit["stage"] != role:
            raise RuntimeError("стадия разрешённой попытки изменилась")
        if resolved_result:
            if permit.get("pending_result") != "unreadable":
                raise RuntimeError("нет результата, ожидающего повторного чтения")
            permit.pop("pending_result")
            _journal_insert(conn, task_id, role, "результат роли прочитан", pending_result)
        previous = dict(permit)
        if restore is not None:
            if restore["checkpoint_id"] != permit["checkpoint_id"]:
                raise RuntimeError("разрешение попытки изменилось")
            permit = review_checkpoint.attempt(
                facts, dict(kind="refused_before_start", role=role,
                            previous_attempt=restore))["attempt"]
        elif spawned:
            permit.pop("issuing", None)
        elif complete or pending_result:
            if not permit["started"]:
                raise RuntimeError("стадия попытки не начиналась")
            # Стоимость уже записана через charge/charge_estimate; здесь
            # только исход шага, поэтому повторного списания нет.
            result = review_checkpoint.attempt(
                facts, dict(kind="complete" if complete else "retry", role=role))
            if not result["decision"]["allow"]:
                raise RuntimeError(result["decision"]["reason"])
            permit = result["attempt"]
            if not complete and (pending_result in {"unreadable", "spawn_unknown"} or (
                    pending_result == "question" and result_digest != permit.get("answered_question"))):
                permit["pending_result"] = pending_result
                permit["question_digest"] = result_digest
        else:
            if permit.get("pending_result"):
                raise RuntimeError("результат роли ожидает бесплатной обработки")
            facts["basis_current"] = review_attempt_basis_current(conn, task_id, facts)
            result = review_checkpoint.attempt(facts, dict(kind="start", role=role))
            if not result["decision"]["allow"]:
                raise SystemExit(f"[{task_id}] {result['decision']['reason']}")
            permit = result["attempt"]
            permit["issuing"] = True
        conn.execute("UPDATE review_checkpoint_state SET attempt=? WHERE task_id=?",
                     (json.dumps(permit, ensure_ascii=False), task_id))

        return previous


def review_attempt_basis_current(conn, task_id, facts):
    """Обычная фиксация шага допускает его коммиты, но не дрейф документов."""
    from . import fixation, artifact_branch, gitcmd
    permit = facts["attempt"]
    if not permit:
        return True
    if fixation.check_integrity(conn, task_id) is not None:
        return False
    spec_path = f"tasks/{task_id}/SPEC.md"
    repo = artifact_branch.task_repo(task_id)
    original, error = gitcmd.show(permit["basis"]["spec_sha"], spec_path, repo=repo)
    current, current_error = gitcmd.show(artifact_branch.ref_head(task_id), spec_path, repo=repo)
    return not error and not current_error and original is not None and original == current


def _pair_suspension_notice(conn, task_id, action, source, detail):
    """Журнал и дедуп алерта в транзакции принятого вердикта."""
    from . import alerts
    kind = "incident"
    if kind not in alerts.KINDS:
        raise ValueError(f"alerts: kind '{kind}' — не {alerts.KINDS}")
    _journal_insert(conn, task_id, "fsm", action, detail)
    if not open_alert_exists(conn, task_id, kind, source, detail):
        conn.execute("INSERT INTO alerts (target, kind, source, message, ts) "
                     "VALUES (?,?,?,?,?)", (task_id, kind, source, detail, now()))
