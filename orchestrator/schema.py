"""Схема БД и миграции: DDL, `migrate(conn)`, `add_column`/`table_columns`.

Выделено из `orchestrator/store.py` (roadmap §3, фаза R, пункт R6):
создание схемы и её догон жили вперемешку с запросами по задачам,
журналу, lease, алертам, канарейке, зонам — каждая новая колонка
правила один и тот же файл, что регулярно конфликтовало на подтяжке.
`store.py` импортирует отсюда `SCHEMA`/`migrate`/`add_column`/
`table_columns` и реэкспортирует `create_schema`/`migrate` под теми же
именами, что и раньше (обратная совместимость вызовов и тестовых
подмен `mock.patch.object(store, ...)`).
"""
import sqlite3

from . import config

# Схема БД. `target` в обеих таблицах: журнал не должен уметь разойтись
# с каталогом задач по принадлежности проекту. `task_counters` — нумерация
# задач per-target: персистентный счётчик, а не COUNT(*) (ADR-0003 3ж).
#
# DEFAULT колонки `target` — тот же литерал, что и в `migrate()`
# (`add_column(..., "target", f"TEXT DEFAULT '{config.DEFAULT_TARGET}'")`):
# свежая БД (эта схема) и БД, догнанная миграцией со старой версии, обязаны
# давать одну и ту же схему колонки (SPEC T034, требование 6, ревью T019).
#
# История тарифов моделей (SPEC 01M300A14KRHCFB0DQXVCBJEKF, требование 5):
# модель, четыре цены за миллион токенов в порядке `models.PRICE_KINDS`,
# дата действующего тарифа (`valid_from` — `calibrated_at` переопределения
# либо `price_date` каталога) и источник. Строку добавляет только пульт,
# разрешая тариф (`store.record_model_tariff` из `spend.record_tariff`):
# команды записи нет, руками таблица не правится.
#
# DDL вынесен отдельным литералом и подставляется И в `SCHEMA` ниже, И в
# `migrate()` — паритет свежей БД и догнанной миграцией здесь обеспечен
# одним текстом, а не двумя копиями, которые и расходятся (AC-7, тот же
# класс, что сторожит `tests/test_store_schema_migration_parity.py`).
REVIEW_CHECKPOINT_DDL = """
CREATE TABLE IF NOT EXISTS review_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
  iteration INTEGER NOT NULL, status TEXT NOT NULL, source TEXT NOT NULL,
  code_sha TEXT, docs_sha TEXT, spec_sha TEXT, ts TEXT NOT NULL,
  question TEXT, step_id INTEGER,
  UNIQUE(task_id, iteration, status)
);
CREATE TABLE IF NOT EXISTS review_stops (
  task_id TEXT PRIMARY KEY, checkpoint_id TEXT NOT NULL, route TEXT NOT NULL,
  reasons TEXT NOT NULL, code_sha TEXT, docs_sha TEXT, spec_sha TEXT,
  ts TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review_transitions (
  step_id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS review_answer_publications (
  task_id TEXT NOT NULL, checkpoint_id TEXT NOT NULL, commit_sha TEXT NOT NULL,
  parent_sha TEXT, path TEXT NOT NULL, step_id INTEGER NOT NULL,
  PRIMARY KEY(task_id, commit_sha)
);
"""

MODEL_TARIFFS_DDL = """
CREATE TABLE IF NOT EXISTS model_tariffs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, model TEXT,
  input_usd_per_mtok REAL, output_usd_per_mtok REAL,
  cache_write_usd_per_mtok REAL, cache_read_usd_per_mtok REAL,
  valid_from TEXT, source TEXT, recorded_at TEXT
);
"""

OBSERVATIONS_DDL = """
CREATE TABLE IF NOT EXISTS observations (
  id TEXT PRIMARY KEY, target TEXT NOT NULL, client TEXT NOT NULL,
  chat TEXT NOT NULL, session_id TEXT NOT NULL, state TEXT NOT NULL,
  last_seen_at TEXT, created_at TEXT NOT NULL,
  notified_step_id INTEGER, notified_alert_id INTEGER,
  acknowledged_step_id INTEGER, acknowledged_alert_id INTEGER,
  acknowledged_at TEXT, acknowledged_client TEXT, acknowledged_chat TEXT,
  notify INTEGER NOT NULL DEFAULT 0, pid INTEGER, hostname TEXT,
  started_at TEXT
);
CREATE TABLE IF NOT EXISTS observation_tasks (
  observation_id TEXT NOT NULL, task_id TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (observation_id, task_id)
);
CREATE TABLE IF NOT EXISTS observed_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, observation_id TEXT NOT NULL,
  task_id TEXT NOT NULL, pid INTEGER NOT NULL, log TEXT NOT NULL,
  started_at TEXT NOT NULL
);
"""

# Индекс журнала по задаче (SPEC 01M3GKJFN90ATK2KECNDZXPPP6, требования
# 1-2; находка ревизии CR-2026-09-26-2): до него `steps` не имел ни одного
# индекса, и каждое чтение журнала ОДНОЙ задачи шло планом SCAN по всей
# таблице — на 268 задачах и 38 тысячах записей это 0.63 с из 0.72 с
# профиля `status`.
#
# Индекс ОДНОКОЛОНОЧНЫЙ, составного `steps(task_id, id)` здесь нет
# намеренно: `id` объявлен `INTEGER PRIMARY KEY AUTOINCREMENT`, то есть
# алиас rowid, а SQLite дописывает rowid хвостовым ключом каждой записи
# индекса rowid-таблицы — записи этого индекса уже упорядочены по
# `(task_id, id)` и обслуживают и `ORDER BY id`, и диапазон `id > ?` без
# отдельной сортировки (проверяется планом запроса, AC-3, а не
# рассуждением).
#
# Тем же литералом, что и в `SCHEMA` ниже, и в `migrate()` (см.
# комментарий у `MODEL_TARIFFS_DDL`): свежая БД и догнанная миграцией
# обязаны нести один и тот же набор индексов `steps` (AC-2).
STEPS_TASK_ID_INDEX_DDL = """
CREATE INDEX IF NOT EXISTS idx_steps_task_id ON steps(task_id);
"""

# Пробный период и приостановка пары набора (SPEC
# 01M3YCHVVEK14SK8GT4R0H7M2C, требования 3-6): вердикты ревью настоящих
# задач на паре набора по роли developer и автоматические приостановки
# пар — в БД пульта, не в `model_sets.yaml` (решения Оператора). Порядок
# вердиктов — по `id`, не по секундной метке: «подряд» различает события
# одной секунды. `resumed_after_verdict` — наибольший `pair_verdicts.id` на
# момент `pair-resume`: вердикты не новее него в «подряд» не засчитываются.
# Тем же литералом в `SCHEMA` и `migrate()` (см. `MODEL_TARIFFS_DDL`).
PAIR_SUSPENSION_DDL = """
CREATE TABLE IF NOT EXISTS pair_verdicts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL,
  model TEXT NOT NULL, task_id TEXT NOT NULL, verdict TEXT NOT NULL, ts TEXT
);
CREATE TABLE IF NOT EXISTS pair_suspensions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL,
  model TEXT NOT NULL, set_name TEXT, task_id TEXT, reason TEXT, ts TEXT,
  resumed_ts TEXT, resume_decision TEXT, resumed_after_verdict INTEGER
);
"""

# Эпик — сущность пульта, объединяющая задачи одного проекта общей целью
# (SPEC 01M5TBBDFS6DWQY6MS263T1KPY, требование 1; ADR-0028). Тем же
# литералом в `SCHEMA` и в миграции `_migrate_epics` (см.
# `MODEL_TARIFFS_DDL`). Индекс — по колонке `tasks.epic_id`, которую
# миграция заводит в той же транзакции, поэтому он стоит отдельно.
EPICS_DDL = """
CREATE TABLE IF NOT EXISTS epics (
  id TEXT PRIMARY KEY, project TEXT NOT NULL, title TEXT, goal TEXT,
  envelope_usd REAL, state TEXT NOT NULL DEFAULT 'open', outcome TEXT,
  created_at TEXT, closed_at TEXT, parallel INTEGER
);
"""
TASKS_EPIC_INDEX_DDL = """
CREATE INDEX IF NOT EXISTS idx_tasks_epic_id ON tasks(epic_id);
"""
EPICS_MIGRATED_ACTION = "схема догнана: таблица epics и tasks.epic_id"

# Черновики и решения эпика (SPEC 01M5TBFCVFNN95BHH0E9C6KBKB, требования
# 1-2, 9; ADR-0028 уровень 3, п. 11). Ключ обеих — номер в эпике: адрес
# черновика `<id эпика>/<n>`, а у решения он — естественный ключ, по
# которому `epic restore` сверяет строку со ссылкой и не дублирует её.
# `start_after`/`merge_after` черновика — элементы через запятую: полные id
# задач и адреса черновиков. `for_kind` решения — `epic` | `draft` |
# `task` | `envelope`, `for_ref` — адрес черновика или id задачи. Тем же
# литералом в `SCHEMA` и `migrate()` (см. `MODEL_TARIFFS_DDL`).
EPIC_DRAFTS_DDL = """
CREATE TABLE IF NOT EXISTS epic_drafts (
  epic_id TEXT NOT NULL, number INTEGER NOT NULL, title TEXT NOT NULL,
  tz TEXT NOT NULL, budget_usd REAL, start_after TEXT, merge_after TEXT,
  state TEXT NOT NULL DEFAULT 'draft', task_id TEXT,
  PRIMARY KEY (epic_id, number)
);
CREATE TABLE IF NOT EXISTS epic_decisions (
  epic_id TEXT NOT NULL, number INTEGER NOT NULL, created_at TEXT NOT NULL,
  text TEXT NOT NULL, for_kind TEXT NOT NULL, for_ref TEXT,
  PRIMARY KEY (epic_id, number)
);
"""

# Надзор эпика `auto --epic` (SPEC 01M5TBF7JRZ6FGRR4K53KPAJDS, требования
# 2, 7; ADR-0028 уровень 2, п. 10). `epic_supervisors` — блокировка надзора,
# своя, не `leases`: строка на эпик, `session_id` — сессия надзора.
# `epic_children` — дочерние `auto`, запущенные надзором: pid и время
# запуска для сверки живости по pid, `step_id` — максимум журнала перед
# запуском (записи задачи после него — исход этого запуска). Тем же
# литералом в `SCHEMA` и `migrate()` (см. `MODEL_TARIFFS_DDL`).
EPIC_SUPERVISION_DDL = """
CREATE TABLE IF NOT EXISTS epic_supervisors (
  epic_id TEXT PRIMARY KEY, pid INTEGER NOT NULL, host TEXT NOT NULL,
  started_at TEXT NOT NULL, session_id TEXT
);
CREATE TABLE IF NOT EXISTS epic_children (
  id INTEGER PRIMARY KEY AUTOINCREMENT, epic_id TEXT NOT NULL,
  task_id TEXT NOT NULL, pid INTEGER NOT NULL, host TEXT NOT NULL,
  started_at TEXT NOT NULL, step_id INTEGER NOT NULL
);
"""

# Внешние ссылки задач и эпиков — ключ во внешнем трекере (SPEC
# 01M5TBFH5VZ7GSRXX7VNKHFCCQ, требования 5-8; ADR-0028 п. 14). `kind` —
# `task` | `epic`, `object_id` — id задачи или эпика; уникальность
# (объект, система, ключ) — повторный `link` дубля не создаёт. Тем же
# литералом в `SCHEMA` и `migrate()` (см. `MODEL_TARIFFS_DDL`): догон на
# старой БД записей журнала не пишет.
EXTERNAL_REFS_DDL = """
CREATE TABLE IF NOT EXISTS external_refs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
  object_id TEXT NOT NULL, system TEXT NOT NULL, key TEXT NOT NULL,
  url TEXT, created_by TEXT NOT NULL, created_at TEXT NOT NULL,
  UNIQUE (kind, object_id, system, key)
);
"""

# Отметки ручных проверок `human:<имя>` этапа `verifying` (SPEC
# 01M6F3DKM3KB2JYMD0J50YRBPE, требование 3): команда Оператора `verify-ok`
# пишет строку на проверку, голову и визит — `visit_step_id` — id записи
# журнала входа задачи в `verifying`, после которой отметка поставлена:
# отметка прошлого визита или другой головы не действует. Тем же литералом
# в `SCHEMA` и `migrate()` (см. `MODEL_TARIFFS_DDL`).
VERIFY_MARKS_DDL = """
CREATE TABLE IF NOT EXISTS verify_marks (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
  name TEXT NOT NULL, sha TEXT NOT NULL, summary TEXT NOT NULL,
  visit_step_id INTEGER NOT NULL, created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""

# Сводки цены набора тестов по отчёту junit CI `main` (SPEC
# 01M6Y44ZPXPQCNYDXQG6FMZPK5, требование 5): одна строка на пару «проект,
# sha» — повтор записи её не меняет; `summary` — JSON вывода
# `suite_cost.summarize`, `reason` — причина отсутствия отчёта. Тем же
# литералом в `SCHEMA` и `migrate()` (см. `MODEL_TARIFFS_DDL`).
SUITE_COSTS_DDL = """
CREATE TABLE IF NOT EXISTS suite_costs (
  target TEXT NOT NULL, sha TEXT NOT NULL, recorded_at TEXT NOT NULL,
  summary TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (target, sha)
);
"""

# Наблюдение за sha слияния до окончательного цвета CI main (SPEC
# 01M91HJWSKEQRK9F21A8Q7N3ZY, требование 1): строка на sha; `last_read_at`
# держит частоту чтений на весь пульт, `outcome` непуст — исход записан.
# Тем же литералом в `SCHEMA` и `migrate()` (см. `SUITE_COSTS_DDL`).
MERGE_CI_WATCH_DDL = """
CREATE TABLE IF NOT EXISTS merge_ci_watch (
  sha TEXT PRIMARY KEY, task_id TEXT NOT NULL, recorded_at TEXT NOT NULL,
  last_read_at TEXT NOT NULL DEFAULT '', late_reads INTEGER NOT NULL DEFAULT 0,
  outcome TEXT NOT NULL DEFAULT ''
);
"""

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY, title TEXT, state TEXT, branch TEXT,
  review_iters INTEGER DEFAULT 0, accept_rejects INTEGER DEFAULT 0,
  reviewed_iter INTEGER DEFAULT 0, escalated_from TEXT,
  budget_usd REAL, spent_usd REAL DEFAULT 0, spent_estimate_usd REAL DEFAULT 0,
  budget_source TEXT,
  target TEXT DEFAULT '{config.DEFAULT_TARGET}', fixed_sha TEXT,
  tests_locked_sha TEXT, is_canary INTEGER DEFAULT 0, paused INTEGER DEFAULT 0,
  answer_baseline INTEGER, verifying_attempts INTEGER DEFAULT 0,
  draft_mr_created INTEGER DEFAULT 0,
  diff_bytes INTEGER, split_assessment TEXT, zones TEXT,
  zones_extension TEXT,
  materialized_artifact_sha TEXT, zone_queue_position INTEGER,
  parent_task_id TEXT, model_set TEXT, model_set_members TEXT,
  merge_after TEXT, closed_as TEXT, epic_id TEXT, start_after TEXT,
  mr_iid INTEGER, mr_url TEXT,
  fork_point TEXT, mr_sync_outcome TEXT, mr_sync_at TEXT,
  verify_fails INTEGER DEFAULT 0,
  created_at TEXT, updated_at TEXT
);
{EPICS_DDL}
{TASKS_EPIC_INDEX_DDL}
{EPIC_DRAFTS_DDL}
{EPIC_SUPERVISION_DDL}
{EXTERNAL_REFS_DDL}
{VERIFY_MARKS_DDL}
CREATE TABLE IF NOT EXISTS steps (
  id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT,
  target TEXT DEFAULT '{config.DEFAULT_TARGET}', ts TEXT,
  actor TEXT, action TEXT, detail TEXT, session_id TEXT
);
{STEPS_TASK_ID_INDEX_DDL}
CREATE TABLE IF NOT EXISTS task_counters (
  target TEXT PRIMARY KEY, next_number INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, target TEXT, kind TEXT, source TEXT,
  message TEXT, ts TEXT, ack_ts TEXT, ack_by TEXT, ack_resolution TEXT
);
CREATE TABLE IF NOT EXISTS alerts_archive (
  id INTEGER PRIMARY KEY, target TEXT, kind TEXT, source TEXT,
  message TEXT, ts TEXT, ack_ts TEXT, ack_by TEXT, ack_resolution TEXT,
  archived_ts TEXT
);
CREATE TABLE IF NOT EXISTS leases (
  task_id TEXT PRIMARY KEY, session_id TEXT, pid INTEGER, hostname TEXT,
  heartbeat_ts TEXT, pgid INTEGER
);
CREATE TABLE IF NOT EXISTS merge_locks (
  task_id TEXT, session_id TEXT, pid INTEGER, hostname TEXT,
  heartbeat_ts TEXT
);
CREATE TABLE IF NOT EXISTS merge_queue (
  task_id TEXT, session_id TEXT, pid INTEGER, hostname TEXT,
  enqueued_ts TEXT, heartbeat_ts TEXT
);
{REVIEW_CHECKPOINT_DDL}
{MODEL_TARIFFS_DDL}
{OBSERVATIONS_DDL}
{PAIR_SUSPENSION_DDL}
{SUITE_COSTS_DDL}
{MERGE_CI_WATCH_DDL}
"""


# Признак поделённого родителя `tasks.closed_as` (SPEC
# 01M5TB6VDVV6AM8DWPGVQE8CDW, требование 1) и текст перехода родителя в
# `killed`, по которому миграция узнаёт деления, сделанные до колонки.
CLOSED_AS_DIVIDED = "divided"
# Закрытие `done` по `mr-sync --confirm` (SPEC 01M6AB4VE2R0Q2V5D4MMJGNGH7,
# требование 4): правку влил MR задачи (признак (а)) — либо она в `base`
# иным путём (признаки (б)/(в)).
CLOSED_AS_MERGED_UPSTREAM = "merged_upstream"
CLOSED_AS_MERGED_UPSTREAM_OTHER = "merged_upstream_other"
DIVIDED_DETAIL_PREFIX = "поделена на:"
CLOSED_AS_MIGRATED_ACTION = "closed_as заполнен миграцией"


def create_schema(conn: sqlite3.Connection) -> None:
    """Создаёт схему БД (команда `init`); повторный вызов ничего не ломает."""
    conn.executescript(SCHEMA)
    conn.commit()


def table_columns(conn: sqlite3.Connection, table: str) -> set:
    """Имена колонок таблицы; пустое множество — таблицы нет."""
    return {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}


def add_column(conn: sqlite3.Connection, table: str, column: str,
               decl: str) -> None:
    """Добавляет колонку, если её нет. Нет таблицы — нечего догонять."""
    columns = table_columns(conn, table)
    if not columns or column in columns:
        return
    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
    conn.commit()


def _mark_past_divisions(conn: sqlite3.Connection) -> None:
    """`closed_as='divided'` каждой `killed`, чей переход в `killed` в
    журнале несёт «поделена на: …», с одной записью журнала на строку
    (SPEC 01M5TB6VDVV6AM8DWPGVQE8CDW, требование 2). Таблицы `steps` нет —
    сверять не с чем."""
    if not table_columns(conn, "steps"):
        return
    rows = conn.execute(
        "SELECT id FROM tasks WHERE state='killed' AND closed_as IS NULL "
        "AND EXISTS (SELECT 1 FROM steps WHERE steps.task_id=tasks.id "
        "AND steps.action='state -> killed' AND steps.detail LIKE ?) "
        "ORDER BY id", (f"{DIVIDED_DETAIL_PREFIX}%",)).fetchall()
    if not rows:
        return
    from . import store  # отложенно — см. комментарий в `migrate`
    for row in rows:
        store.update_task(conn, row["id"], closed_as=CLOSED_AS_DIVIDED)
        store.journal(conn, row["id"], "orchestrator", CLOSED_AS_MIGRATED_ACTION,
                      f"{CLOSED_AS_DIVIDED} — по записи перехода в killed "
                      f"«{DIVIDED_DETAIL_PREFIX} …»")


def _migrate_epics(conn: sqlite3.Connection) -> None:
    """Таблица `epics` и колонка `tasks.epic_id` с одной записью журнала
    системной записью (SPEC 01M5TBBDFS6DWQY6MS263T1KPY, требование 1).

    Признак «догон нужен» — отсутствие колонки: догнанная БД заканчивает на
    нём, без блокировки записи (`migrate` идёт на каждом `store.db()`).
    Иначе проверка повторяется под `BEGIN IMMEDIATE` — второе соединение,
    дождавшись чужой транзакции миграции, видит уже догнанную схему и
    уходит без `ALTER` и без второй записи журнала (`add_column` проверку
    и `ALTER` в одну транзакцию не сводит). Запись журнала — последней:
    её `commit` и закрывает транзакцию. Без таблицы `steps` писать некуда —
    транзакция закрывается явным `commit`."""
    if "epic_id" in table_columns(conn, "tasks"):
        return
    conn.commit()
    conn.execute("BEGIN IMMEDIATE")
    try:
        if "epic_id" in table_columns(conn, "tasks"):
            conn.rollback()
            return
        conn.execute(EPICS_DDL)
        conn.execute("ALTER TABLE tasks ADD COLUMN epic_id TEXT")
        conn.execute(TASKS_EPIC_INDEX_DDL)
        if not table_columns(conn, "steps"):
            conn.commit()
            return
        from . import store  # отложенно — см. комментарий в `migrate`
        store.journal(conn, config.EPICS_MIGRATION_JOURNAL_TASK_ID,
                      "orchestrator", EPICS_MIGRATED_ACTION,
                      target=config.DEFAULT_TARGET)
    except BaseException:
        conn.rollback()
        raise


def migrate(conn: sqlite3.Connection) -> None:
    """Догоняет схему БД, созданной прошлой версией (Фаза 0: без alembic)."""
    if not table_columns(conn, "tasks"):
        return  # БД ещё не создана: схему ставит `init`
    add_column(conn, "tasks", "reviewed_iter", "INTEGER DEFAULT 0")
    add_column(conn, "tasks", "escalated_from", "TEXT")
    # NULL в старых строках — «потолок никем не задан», то есть дефолт:
    # значение из SPEC применится к ним на общих основаниях.
    add_column(conn, "tasks", "budget_source", "TEXT")
    # Строки, заведённые до мультитаргета, принадлежат догфуду. DEFAULT
    # проставляет им 'artel' самой ALTER TABLE — отдельный UPDATE не нужен,
    # и конструкция остаётся переносимой (ADR-0003 3ж).
    for table in ("tasks", "steps"):
        add_column(conn, table, "target",
                   f"TEXT DEFAULT '{config.DEFAULT_TARGET}'")
    # Identity сессии, записавшей запись журнала (SPEC 01M1G..., требование
    # 2): NULL в старых строках — записаны до этой задачи, «кем» неизвестно
    # и не восстановимо задним числом, читатели (`catalog.cmd_log`/
    # `cmd_status`) обязаны деградировать на этом молча.
    add_column(conn, "steps", "session_id", "TEXT")
    # NULL — фиксации ещё не было (строка старше T021 или задача ни разу
    # не переходила): approve/run читают это как «сверять не с чем»,
    # не как нарушение (tasks/T021 SPEC, требование 3).
    add_column(conn, "tasks", "fixed_sha", "TEXT")
    # sha, зафиксированный на выходе tests_writing -> in_dev (tasks/T023,
    # требование 5): NULL — задача tests_writing не проходила (skip_tests,
    # SPEC версии 1, либо строка старше T023) — лок acceptance_tests/
    # сверять не с чем, тот же вырожденный случай, что и у fixed_sha.
    add_column(conn, "tasks", "tests_locked_sha", "TEXT")
    # Пометка канареечной задачи (tasks/T065/SPEC.md, требование 6, правка
    # Оператора 28.08): ТОЛЬКО колонка БД — title её не несёт (роль видит
    # title в промпте, а канареечная задача обязана быть неотличимой от
    # продуктовой ДЛЯ РОЛЕЙ). DEFAULT 0 — строки старше T065 не канареечные.
    add_column(conn, "tasks", "is_canary", "INTEGER DEFAULT 0")
    # Пометка штатной паузы задачи (tasks/T070/SPEC.md, требование 4): БД,
    # не файл рабочего каталога — рабочих копий несколько, БД остаётся
    # единственным источником правды (та же логика, что и у lease/
    # merge-lock). DEFAULT 0 — строки старше T070 не на паузе.
    add_column(conn, "tasks", "paused", "INTEGER DEFAULT 0")
    # Снимок числа ANSWER-*.md на момент эскалации (tasks/T075, SPEC AC-3):
    # NULL — эскалация класса «лимит», ответа не требует (как до этой
    # задачи); не-NULL — approve из escalated обязан увидеть на ветке
    # больше файлов ANSWER-*.md, чем было тут зафиксировано, иначе
    # отказывает. Число, не булев флаг: гейт различает НОВЫЙ ответ от уже
    # существующего файла прошлого раунда эскалации той же задачи.
    add_column(conn, "tasks", "answer_baseline", "INTEGER")
    # Счётчик попыток advance в verifying без зелёного CI (SPEC T079,
    # требование 6) — потолок ожидания; сбрасывается на каждом входе в
    # verifying (fsm.py), растёт на каждом не-зелёном advance оттуда же.
    add_column(conn, "tasks", "verifying_attempts", "INTEGER DEFAULT 0")
    # Идемпотентность Draft MR (SPEC T079, требование 1): MR заводится
    # ровно один раз за жизненный цикл задачи — колонка, не запрос к
    # GitHub на каждый вход в in_dev (orchestrator/github_adapter.py).
    add_column(conn, "tasks", "draft_mr_created", "INTEGER DEFAULT 0")
    # sha головы артефактной ветки на момент последней материализации
    # `runner.role_cwd` (SPEC 01M1NKTF173WV5CPDZ1C3WW69K, AC-1/AC-6): NULL —
    # материализации ещё не было (строка старше этой задачи либо у задачи
    # нет артефактной ветки) — конфликт-гвард автокоммита сверять не с чем,
    # тот же вырожденный случай, что и у fixed_sha/tests_locked_sha.
    add_column(conn, "tasks", "materialized_artifact_sha", "TEXT")
    # Верхняя оценка неучтённой стоимости шага (SPEC
    # 01M1NWCM3TDY0YABEKE8DYQA1C, требование 1): накопительная, отдельная от
    # `spent_usd` — таймаут шага роли, чей тариф модели не разрешился,
    # прибавляет сюда именованную константу вместо точной суммы (требование
    # 3). DEFAULT 0 — строки старше этой задачи не несут неучтённой
    # стоимости задним числом (требование 9: пересчёт прошлых шагов не
    # производится).
    add_column(conn, "tasks", "spent_estimate_usd", "REAL DEFAULT 0")
    # Снимок объёма на входе в merge_gate (tasks/01M1KS8K9RXWHX2PW3ZKB0P903,
    # ANSWER-1/ANSWER-2): NULL — задача закрыта до появления колонки, либо
    # снимок не удался (сбой git — не блокирует переход) — `artel report`
    # читает `report._DASH` для обоих случаев одинаково.
    add_column(conn, "tasks", "diff_bytes", "INTEGER")
    add_column(conn, "tasks", "split_assessment", "TEXT")
    # Значение frontmatter-поля `zones:` SPEC, сохранённое при `approve`
    # на `spec_gate` (01M1NKVPD2A79PQ6K0JVV1B2Q1, AC-3) — то же поле,
    # что механика «Оценка объёма и деление» уже структурирует для
    # сигналов деления (SPEC, требование 1).
    add_column(conn, "tasks", "zones", "TEXT")
    # Расширение зон, одобренное мандатом Оператора при переходе
    # `in_dev -> review` (01M1P9QCHPHSCEA6TK13PV85SP, ANSWER-1, п.3):
    # список путей через запятую, тем же приёмом, что `zones` выше — NULL,
    # пока расширения не было. Гейт зон (`fsm_advance._zones_gate_refuses`)
    # считает зоной задачи объединение `zones` и `zones_extension`.
    add_column(conn, "tasks", "zones_extension", "TEXT")
    # Явная перестановка очереди ожидания зоны Оператором (SPEC
    # 01M1P9QAG65GVF69YJEV0V18D9, требование 9, AC-9): NULL — очередь не
    # переставлена, естественный порядок по времени approve (`updated_at`)
    # решает (`orchestrator/zone_lock.py::queue_order`).
    add_column(conn, "tasks", "zone_queue_position", "INTEGER")
    # Связь родитель -> подзадача деления (01M29284PTCJXGERV5262E9XMM,
    # требование 1): NULL — задача не подзадача деления. «Родитель
    # поделён» — колонка `closed_as` ниже (SPEC 01M5TB6VDVV6AM8DWPGVQE8CDW).
    add_column(conn, "tasks", "parent_task_id", "TEXT")
    # Набор моделей задачи (SPEC 01M3YCHS4F08VTV6XX10VF92H3, требование 1):
    # имя набора из `model_sets.yaml` и его состав «роль -> модель» (JSON)
    # на момент `new --set`/`set-models`. Состав хранится в строке, а не
    # перечитывается по имени: правка файла наборов модели задачи в работе
    # молча не меняет. NULL в обеих — задача без набора, как до этой задачи.
    add_column(conn, "tasks", "model_set", "TEXT")
    add_column(conn, "tasks", "model_set_members", "TEXT")
    # Зависимости мержа (SPEC 01M44EP0D47F498TEE08MNGBYT, требование 2):
    # полные id через запятую в порядке SPEC, записанные `approve` гейта
    # SPEC и каналами переписывания (`orchestrator/merge_after.py`). NULL —
    # зависимостей нет.
    add_column(conn, "tasks", "merge_after", "TEXT")
    # Признак поделённого родителя (SPEC 01M5TB6VDVV6AM8DWPGVQE8CDW,
    # требования 1-2): `divided` — задача ушла в `killed` делением на гейте
    # SPEC, а не ликвидацией `kill`; NULL — признака нет. Прежние деления
    # различимы только текстом перехода в журнале — их колонка получает
    # один раз, в тот проход миграции, который её заводит: дальше
    # `closed_as` пишет только само деление, и повторный проход ничего не
    # меняет.
    if "closed_as" not in table_columns(conn, "tasks"):
        add_column(conn, "tasks", "closed_as", "TEXT")
        _mark_past_divisions(conn)
    # Зависимость запуска (SPEC 01M5TBCY7WTN121S136XP2C6SR, требование 11):
    # тот же формат, что `merge_after`; NULL — зависимостей запуска нет.
    add_column(conn, "tasks", "start_after", "TEXT")
    # Ссылка на MR задачи (SPEC 01M5XZ9Z68V75VXF5Z66C708T4, требование 16):
    # номер и адрес MR в репозитории проекта — источник истины о MR; пишет
    # и читает `store.set_mr_link`/`store.mr_link`. NULL — MR нет.
    add_column(conn, "tasks", "mr_iid", "INTEGER")
    add_column(conn, "tasks", "mr_url", "TEXT")
    # Сверка MR людьми проекта (SPEC 01M6AB4VE2R0Q2V5D4MMJGNGH7, требования
    # 2-3): точка ответвления, записанная `approve` гейта мержа на переходе
    # в `awaiting_human`, и последний итог `mr-sync` со временем сверки.
    # NULL — точки нет / сверки не было.
    add_column(conn, "tasks", "fork_point", "TEXT")
    add_column(conn, "tasks", "mr_sync_outcome", "TEXT")
    add_column(conn, "tasks", "mr_sync_at", "TEXT")
    # Возвраты `verify-fail` задачи (SPEC 01M6F3DKM3KB2JYMD0J50YRBPE,
    # требование 4): свой счётчик, не `review_iters`; эскалацией не
    # сбрасывается (инвариант 3). DEFAULT 0 — возвратов ещё не было.
    add_column(conn, "tasks", "verify_fails", "INTEGER DEFAULT 0")
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS task_counters ("
        "  target TEXT PRIMARY KEY, next_number INTEGER NOT NULL);")
    # Отложенный импорт: `seed_task_counters` остаётся в `store.py` (не
    # «add_column/проверка версии» по существу, а заведение строк
    # task_counters по наблюдаемому миру, SPEC 01M1SD5NZ79MWCEJDJ9JP6EPWS,
    # требование 1) — `store.py` же импортирует `migrate` ОТСЮДА на уровне
    # модуля, так что прямой импорт `store` здесь, на уровне модуля,
    # закольцевал бы загрузку; вызов внутри функции откладывает его до
    # момента, когда оба модуля уже полностью загружены (тот же приём,
    # что и у `store.record_fixation`/`store._append_passport_line`).
    from . import store
    store.seed_task_counters(conn)
    # Носитель алертов (A3, tasks/T022/SPEC.md требование 7): БД прошлых
    # версий её не имеют — догоняется тем же приёмом, что и task_counters.
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS alerts ("
        "  id INTEGER PRIMARY KEY AUTOINCREMENT, target TEXT, kind TEXT,"
        "  source TEXT, message TEXT, ts TEXT, ack_ts TEXT, ack_by TEXT,"
        "  ack_resolution TEXT);")
    # Архивная таблица `prune` (tasks/T073/SPEC.md, требование 3): БД
    # прошлых версий её не имеют — догоняется тем же приёмом, что и alerts.
    # `id` без AUTOINCREMENT: `archive_alert` переносит исходный id
    # архивируемой строки alerts, не заводит новый.
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS alerts_archive ("
        "  id INTEGER PRIMARY KEY, target TEXT, kind TEXT, source TEXT,"
        "  message TEXT, ts TEXT, ack_ts TEXT, ack_by TEXT,"
        "  ack_resolution TEXT, archived_ts TEXT);")
    # Носитель advisory-lease задачи (SPEC T044, требование 1): БД прошлых
    # версий её не имеют — догоняется тем же приёмом, что и alerts/task_counters.
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS leases ("
        "  task_id TEXT PRIMARY KEY, session_id TEXT, pid INTEGER,"
        "  hostname TEXT, heartbeat_ts TEXT);")
    # pid группы (pgid) агентного шага (SPEC 01M1PNBSHR2PMFECMP7C204MF1,
    # AC-2) — рядом с существующим `pid` (представляющим держателя lease,
    # не спавненный агентный процесс): пути group-kill (timeout/kill/
    # pause --now/release, AC-3..AC-6) читают его отсюда. NULL — лиза
    # старше этой задачи либо шаг ещё не успел его записать.
    add_column(conn, "leases", "pgid", "INTEGER")
    # Мьютекс merge-окна (SPEC T053, требование 1): один держатель на весь
    # пульт, не per-task, как `leases` — `task_id` здесь не ключ, а поле
    # «какую задачу держит сессия», по конвенции не более одной строки.
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS merge_locks ("
        "  task_id TEXT, session_id TEXT, pid INTEGER,"
        "  hostname TEXT, heartbeat_ts TEXT);")
    # Очередь FIFO ожидания мьютекса merge-окна (SPEC
    # 01M291EPQ2VFGCHZTXXC81616V, требования 2-3): БД прошлых версий её не
    # имеют — догоняется тем же приёмом, что и merge_locks.
    conn.executescript(
        "CREATE TABLE IF NOT EXISTS merge_queue ("
        "  task_id TEXT, session_id TEXT, pid INTEGER, hostname TEXT,"
        "  enqueued_ts TEXT, heartbeat_ts TEXT);")
    # История тарифов моделей (SPEC 01M300A14KRHCFB0DQXVCBJEKF,
    # требование 5): БД прошлых версий её не имеют — догоняется тем же
    # приёмом, что и merge_queue выше, но ТЕМ ЖЕ литералом, что и `SCHEMA`
    # (см. комментарий у `MODEL_TARIFFS_DDL`), чтобы составы колонок не
    # разъехались между свежей БД и догнанной.
    conn.executescript(REVIEW_CHECKPOINT_DDL)
    conn.executescript(MODEL_TARIFFS_DDL)
    conn.executescript(OBSERVATIONS_DDL)
    for name, kind in (("notified_step_id", "INTEGER"),
                       ("notified_alert_id", "INTEGER"),
                       ("acknowledged_step_id", "INTEGER"),
                       ("acknowledged_alert_id", "INTEGER"),
                       ("acknowledged_at", "TEXT"),
                       ("acknowledged_client", "TEXT"),
                       ("acknowledged_chat", "TEXT"),
                       ("notify", "INTEGER NOT NULL DEFAULT 0"),
                       ("pid", "INTEGER"), ("hostname", "TEXT"),
                       ("started_at", "TEXT")):
        add_column(conn, "observations", name, kind)
    missing_position = conn.execute(
        "SELECT 1 FROM observations WHERE notified_step_id IS NULL "
        "OR acknowledged_step_id IS NULL OR notified_alert_id IS NULL "
        "OR acknowledged_alert_id IS NULL "
        "LIMIT 1").fetchone()
    if missing_position and all(conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (name,)).fetchone() for name in ("steps", "alerts")):
        conn.execute(
            "UPDATE observations SET notified_step_id=COALESCE(notified_step_id, "
            "(SELECT COALESCE(MAX(id), 0) FROM steps)), "
            "acknowledged_step_id=COALESCE(acknowledged_step_id, "
            "(SELECT COALESCE(MAX(id), 0) FROM steps)), "
            "notified_alert_id=COALESCE(notified_alert_id, "
            "(SELECT COALESCE(MAX(id), 0) FROM alerts)), "
            "acknowledged_alert_id=COALESCE(acknowledged_alert_id, "
            "(SELECT COALESCE(MAX(id), 0) FROM alerts)), "
            "acknowledged_at=COALESCE(acknowledged_at, strftime('%Y-%m-%dT%H:%M:%SZ', 'now')) "
            "WHERE notified_step_id IS NULL OR acknowledged_step_id IS NULL "
            "OR notified_alert_id IS NULL OR acknowledged_alert_id IS NULL")
    conn.executescript(PAIR_SUSPENSION_DDL)
    conn.executescript(EPIC_DRAFTS_DDL)
    conn.executescript(EPIC_SUPERVISION_DDL)
    conn.executescript(EXTERNAL_REFS_DDL)
    conn.executescript(VERIFY_MARKS_DDL)
    conn.executescript(SUITE_COSTS_DDL)
    conn.executescript(MERGE_CI_WATCH_DDL)
    # Индекс `steps(task_id)` (SPEC 01M3GKJFN90ATK2KECNDZXPPP6, требование
    # 1): БД прошлых версий его не имеют — догоняется тем же приёмом и ТЕМ
    # ЖЕ литералом, что `model_tariffs` выше. `IF NOT EXISTS` обязателен:
    # `migrate` идёт на КАЖДОМ `store.db()`, второй проход по живой БД
    # иначе падал бы `index … already exists`.
    #
    # Проверка наличия самой таблицы — тот же вырожденный случай, что у
    # `add_column` («нет таблицы — нечего догонять»): `steps` создаёт только
    # `create_schema`, миграция её не заводит, а БД, где есть `tasks` и нет
    # `steps`, встречается (минимальные БД прошлых версий в tests/
    # test_agent_failure.py, tests/test_review_freshness.py) — `CREATE INDEX`
    # на такой БД падал бы `no such table: main.steps` и ронял бы ВЕСЬ
    # `migrate`, то есть любое открытие БД.
    if table_columns(conn, "steps"):
        conn.executescript(STEPS_TASK_ID_INDEX_DDL)
    conn.commit()
    # Последним: запись журнала о миграции требует уже догнанных колонок
    # `steps` (`target`, `session_id`) выше.
    _migrate_epics(conn)
    # Лимит `epic parallel` (SPEC 01M5TBF7JRZ6FGRR4K53KPAJDS, требование 3)
    # — колонка, которой нет у `epics` БД прошлых версий; NULL — не задан.
    add_column(conn, "epics", "parallel", "INTEGER")
    conn.commit()
