---
task: 01M91HJWSKEQRK9F21A8Q7N3ZY
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/merge_ci.py, orchestrator/store.py, orchestrator/schema.py, orchestrator/fsm_merge_gate.py, orchestrator/auto.py, tests/test_merge_ci.py
budget_usd: 55
---

# SPEC: окончательный цвет CI main после слияния — таблица наблюдения sha слияния, доведение циклом `auto` и надзором эпика, алерт `merge.main_ci`

## Контекст
После слияния задачи пульта гейт мержа один раз читает цвет CI main
(`orchestrator/fsm_merge_gate.py:761`, `_await_main_ci`) и пишет запись
«CI main после мержа»; ждать исхода внутри `approve` нельзя (ADR-0031 п.6,
`docs/adr/0031-test-runs-strategy.md:39`; держат тесты
`tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:282` и `:475`). За
29.11–04.12 все 61 такая запись — «идёт — цвет сверит следующий мерж»:
окончательного цвета пульт не записал ни разу, а красный main 29.11
заметило только следующее слияние через 24 мин. Задача заводит таблицу
наблюдения за sha слияния и доводит его до окончательного цвета вне
`approve` — в цикле `auto` и в надзоре эпика. Частота чтений ограничена на
весь пульт через базу. Исход пишется в журнал задачи, на не зелёном
поднимается алерт `incident` источника `merge.main_ci`.

## Требования

1. `orchestrator/schema.py`: константа `MERGE_CI_WATCH_DDL` —
   `CREATE TABLE IF NOT EXISTS merge_ci_watch (sha TEXT PRIMARY KEY, task_id TEXT NOT NULL, recorded_at TEXT NOT NULL, last_read_at TEXT NOT NULL DEFAULT '', late_reads INTEGER NOT NULL DEFAULT 0, outcome TEXT NOT NULL DEFAULT '')`;
   тот же литерал входит и в `SCHEMA`, и в `migrate` (образец —
   `SUITE_COSTS_DDL`, `orchestrator/schema.py:201`, `:269`, `:597`).
2. `orchestrator/store.py` (единственное место SQL, ADR-0003 3ж) — четыре
   функции. Общее для всех: если у соединения есть незавершённая
   транзакция (`conn.in_transaction`), перед `BEGIN IMMEDIATE` — `conn.commit()`;
   запись в `steps` внутри транзакции — своей вставкой колонками
   `task_id, target, ts, actor, action, detail, session_id` (`target` — из
   строки задачи, `session_id` — `session.resolve_session_id(None)`, `ts` —
   `now()`), без вызова `journal` и без промежуточного `commit`.
   Исключение внутри транзакции любой из четырёх функций откатывает её
   целиком (`conn.rollback()`) и уходит наружу. После него соединение не в
   транзакции (`conn.in_transaction` ложно), и ни одна запись этой
   транзакции не попадает в базу, даже если позже на соединении
   зафиксирует чужую запись `commit` (например, `store.insert_alert` в
   ветке `warning` требования 7). Без исключения фиксируются все записи
   транзакции (решение Оператора на гейте SPEC, 05.12.2026, второе, п. 5):
   - `merge_ci_watch_add(conn, task_id, sha, actor, action, detail)` — одной
     транзакцией `BEGIN IMMEDIATE`: строка таблицы с `recorded_at = now()`
     и запись журнала задачи. Повтор sha (строка уже есть) — не меняется
     ни таблица, ни журнал: запись журнала пишется только вместе с новой
     строкой, у задачи она одна на sha;
   - `merge_ci_due(conn, now_ts, recorded_before, read_before)` — в транзакции
     `BEGIN IMMEDIATE`: выбирает строки с пустым `outcome`,
     `recorded_at <= recorded_before` и (`last_read_at` пусто либо
     `last_read_at <= read_before`); каждой выбранной ставит
     `last_read_at = now_ts`; `commit`; возвращает выбранные строки (поля
     таблицы по именам). Нет выбранных строк — ни одна строка базы не
     изменена. Выбор и отметка `last_read_at` — в одной транзакции; эту
     атомарность критерий не проверяет, её проверяет ревью по коду
     (решение Оператора на гейте SPEC, 05.12.2026, п. 5);
   - `merge_ci_late(conn, sha)` — в транзакции `BEGIN IMMEDIATE` увеличивает
     `late_reads` строки и возвращает новое значение;
   - `merge_ci_finish(conn, sha, outcome, actor, action, detail)` — в
     транзакции `BEGIN IMMEDIATE`: если `outcome` строки уже непуст —
     откат и `False`; иначе пишет `outcome` и запись журнала задачи строки,
     `commit` и `True`.
3. Новый модуль `orchestrator/merge_ci.py`, открытые константы:
   `PENDING_ACTION` = «CI main после мержа: ждёт окончательного цвета»;
   `GREEN_ACTION` = «CI main после мержа: зелёный»; `NOT_GREEN_ACTION` =
   «CI main после мержа: не зелёный»; `ACTOR` = «orchestrator»;
   `ALERT_SOURCE` = «merge.main_ci»; `ALERT_MESSAGE` = «CI main после слияния
   не зелёный или не окончательный — разбор по записи «CI main после мержа:
   не зелёный» в журнале задачи; подтверди alert-ack с решением»;
   `FAILURE_MESSAGE` = «доведение цвета CI main после слияния не выполнено —
   разбор по журналу процесса; ожидающие строки merge_ci_watch не
   читаются»; `MIN_AGE_SEC` = 300; `READ_INTERVAL_SEC` = 90;
   `FINAL_LIMIT_SEC` = 1800; `LATE_READS` = 2. Сравнения с
   `config.DEFAULT_TARGET` в модуле нет, кроме проекта алерта.
4. Чистые функции модуля (без базы, git и сети):
   - `verdict(kind, age_sec, late_reads)` — «green» при `ci.MAIN_GREEN`;
     «red» при `ci.MAIN_RED`; при ином исходе: `None`, если
     `age_sec < FINAL_LIMIT_SEC`; «timeout», если `late_reads + 1 >= LATE_READS`;
     иначе «late»;
   - `final_detail(sha, verdict, note)` — «<sha>: <note>» при «green»;
     «<sha>: красный — <note>» при «red»; «<sha>: не окончательный за 30 мин
     после двух чтений — <note>» при «timeout»; `note` — заметка
     `main_line_status`. Число минут — `FINAL_LIMIT_SEC // 60`, значение
     константы модуля берётся в момент вызова (при 1800 — «30 мин»).
5. `merge_ci.read_colour(sha)` — единственная точка чтения цвета модулем:
   возвращает `ci.main_line_status(sha)` (клон артели, `ci.MainLineStatus`
   с полями `kind` и `note`). Исключение класса `Exception` превращается в
   исход с `kind` = `ci.MAIN_UNKNOWN` и текстом исключения в `note`.
   Исключения вне `Exception` (`KeyboardInterrupt`, `SystemExit`) не
   перехватываются: это прерывание процесса, а не сбой чтения.
6. `merge_ci.record_merge(conn, task_id, sha)` — `store.merge_ci_watch_add`
   с действием `PENDING_ACTION`, актором `ACTOR` и деталью — полным sha.
   Пустой sha — запись журнала задачи `NOT_GREEN_ACTION` с деталью «голова
   main после мержа не определена» и алерт требования 7
   (`alerts.raise_alert(conn, config.DEFAULT_TARGET, "incident", ALERT_SOURCE, ALERT_MESSAGE)`);
   строки таблицы нет.
7. `merge_ci.settle(conn)` — доведение. Возвращает перечень исходов,
   записанных этим вызовом, строками «<task_id> <действие>» в порядке
   записи; поздних чтений («late») и строк, исход которых записал не этот
   вызов, в перечне нет. Ничего не печатает (stdout и stderr пусты) и не
   бросает исключений класса `Exception`. Порядок: `store.merge_ci_due` с
   `now_ts` = `store.now()`, `recorded_before` = сейчас минус `MIN_AGE_SEC` и
   `read_before` = сейчас минус `READ_INTERVAL_SEC` (строки времени в
   формате `store.now`); нет строк — возврат пустого перечня без чтения
   цвета и без записи; для каждой строки — `read_colour(sha)`, возраст =
   сейчас минус `recorded_at` в секундах, `verdict(kind, age, late_reads)`:
   `None` — ничего; «late» — `store.merge_ci_late`; «green» —
   `store.merge_ci_finish` с `GREEN_ACTION` и деталью `final_detail`; «red» и
   «timeout» — `store.merge_ci_finish` с `NOT_GREEN_ACTION` и деталью
   `final_detail`, и только если она вернула `True` —
   `alerts.raise_alert(conn, config.DEFAULT_TARGET, "incident", ALERT_SOURCE, ALERT_MESSAGE)`.
   Исключение класса `Exception` внутри перехватывается: строка остаётся
   без исхода и будет прочитана в следующий интервал; поднимается
   `alerts.raise_alert(conn, config.DEFAULT_TARGET, "warning", ALERT_SOURCE, FAILURE_MESSAGE + ": " + <имя класса исключения>)`;
   исключение самого `raise_alert` (класса `Exception`) глушится.
   Исключения вне `Exception` (`KeyboardInterrupt`, `SystemExit`) уходят
   наружу без алерта: Ctrl-C в `auto` останавливает цикл. Граница
   требования: `warning` поднимается и на переходной занятости базы
   (`sqlite3.OperationalError: database is locked` от соседнего процесса) —
   буква ТЗ «любое исключение», отличать переходную занятость от
   постоянного сбоя задача не берётся; открытый `warning` снимает
   `alert-ack`. Состояния уровня модуля у функции нет: частоту держит
   таблица.
8. `orchestrator/fsm_merge_gate.py`: в `_await_main_ci`, только у проекта
   пульта, после прежней записи «CI main после мержа» —
   `merge_ci.record_merge(conn, task_id, head)` при любом исходе первого
   чтения: пустая голова (`head` = ""), `ci.MAIN_GREEN`, `ci.MAIN_RED`,
   `ci.MAIN_UNKNOWN` и «идёт» (ответ Оператора ANSWER-1, вопрос 1,
   вариант A). Прежнее чтение, прежняя запись и вывод не
   меняются; нового чтения цвета, паузы и вызова `settle` в `approve` нет ни
   в одном месте.
9. `orchestrator/auto.py`: `merge_ci.settle(conn)` — в начале каждого
   прохода цикла шагов `_auto_cycle`, до ветви `verifying` (проход в
   состоянии `verifying` — тоже проход цикла), перед его финальной
   остановкой (после цикла `while`) и в начале каждого опроса надзора эпика
   в `_supervise` — до проверки запроса остановки `_epic_stop_requested`,
   то есть и перед `_epic_sleep` этого опроса. Без строк, годных к чтению,
   вызов — один запрос к базе без изменения строк.
10. Ничего существующего не ослабляется: `_refuse_if_main_red`,
    `pin-update`, строка `doctor` `main-ci`, стоп-кран волны не меняются;
    алерт `merge.main_ci` слияний не останавливает; `record_merge` зовётся
    только у проекта пульта.

## Критерии приёмки

Долгоживущие тесты AC-1–AC-3 — функции pytest в новом файле модуля
`tests/test_merge_ci.py` (ADR-0033 пп.7–8): входы — литералы теста, без
`parametrize`, без сети, без настоящего git и дочерних процессов, без
модуля `random`; только открытые имена. Модуль `orchestrator.merge_ci`
импортируется внутри теста. Первое утверждение каждого теста, до
импорта, — `importlib.util.find_spec("orchestrator.merge_ci") is not None`.
Сразу после импорта — `hasattr` модуля на проверяемое имя
(`PENDING_ACTION` либо проверяемую функцию). Так тест на коде базы
падает провалом проверки, а не ошибкой импорта. Каждый тест несёт строку
«Ловит мутацию: …».

Разовые тесты AC-4, AC-5 и AC-7 лежат в документах задачи. Состояния
каждого из этих критериев собраны в одну тестовую функцию, поэтому на коде
базы ни одна функция не проходит. Первое утверждение функции проверяет
наличие нового имени: у AC-4 и AC-5 —
`importlib.util.find_spec("orchestrator.merge_ci") is not None`, у AC-7 —
`hasattr(schema, "MERGE_CI_WATCH_DDL")`. До кода тест падает провалом
проверки (`AssertionError`), а не `ModuleNotFoundError` или
`AttributeError`; на коде задачи он проходит (решение Оператора на гейте
SPEC, 05.12.2026, второе, п. 3). Время в примерах — строки формата `store.now`
(«2026-12-05 10:00:00Z»), ниже сокращены до «10:00:00».

AC-1. Константы и `merge_ci.verdict` (требования 3, 4). Константы равны
литералам требования 3: `MIN_AGE_SEC == 300`, `READ_INTERVAL_SEC == 90`,
`FINAL_LIMIT_SEC == 1800`, `LATE_READS == 2`, `PENDING_ACTION`,
`GREEN_ACTION`, `NOT_GREEN_ACTION`, `ACTOR`, `ALERT_SOURCE`, `ALERT_MESSAGE`,
`FAILURE_MESSAGE` — дословно их тексты. `verdict`:
(`ci.MAIN_GREEN`, 0, 0) → «green»; (`ci.MAIN_RED`, 0, 0) → «red»;
(`ci.MAIN_RUNNING`, 1799, 0) → `None`; (`ci.MAIN_RUNNING`, 1800, 0) → «late»;
(`ci.MAIN_RUNNING`, 1800, 1) → «timeout»; (`ci.MAIN_UNKNOWN`, 10, 5) → `None`;
(`ci.MAIN_UNKNOWN`, 4000, 0) → «late». Тест малый, без базы и песочницы.
Поверхность решения: orchestrator.merge_ci.verdict(kind: str, age_sec: int, late_reads: int) -> str | None
Ловит мутацию: неизвестный цвет принят зелёным (вход `MAIN_UNKNOWN`, 4000, 0);
строгое сравнение с пределом (вход 1800 против 1799); «не окончательный»
после одного чтения (вход 1800, 0 → «late», а не «timeout»); красный ждёт
предела (вход `MAIN_RED`, 0, 0); интервал чтения не 90 с или иной предел
(равенство констант).

AC-2. `merge_ci.final_detail` и `merge_ci.read_colour` (требования 4, 5).
`final_detail` (sha `s` = "a" * 40, заметка `n` = «Часть полного набора
2/4=failure»), детали сравниваются целиком:
- `final_detail(s, "green", n)` == `s + ": " + n`;
- `final_detail(s, "red", n)` == `s + ": красный — " + n`;
- `final_detail(s, "timeout", n)` ==
  `s + ": не окончательный за 30 мин после двух чтений — " + n`;
- при `merge_ci.FINAL_LIMIT_SEC`, подменённой на 3600 (`monkeypatch`),
  деталь «timeout» содержит «60 мин» и не содержит «30 мин».

`read_colour`, `ci.main_line_status` подменён (`monkeypatch`) функцией с
сигнатурой `(sha, repo=None)`:
- функция отвечает литеральным `ci.MainLineStatus` с `kind ==
  ci.MAIN_GREEN` и заметкой «зелёный, проверок 2» только на аргумент
  "b" * 40, на любой иной — бросает `RuntimeError("не тот sha")`.
  `read_colour("b" * 40)` возвращает `kind == ci.MAIN_GREEN` и ту же
  заметку;
- функция бросает `RuntimeError("сбой gh")`: `read_colour("a" * 40)`
  возвращает исход с `kind == ci.MAIN_UNKNOWN` и «сбой gh» в `note`;
- функция бросает `KeyboardInterrupt`: `read_colour` пропускает
  `KeyboardInterrupt` наружу.

Тест малый, без базы и песочницы.
Поверхность решения: orchestrator.merge_ci.final_detail(sha: str, verdict: str, note: str) -> str
Поверхность решения: orchestrator.merge_ci.read_colour(sha: str) -> ci.MainLineStatus
Ловит мутацию: в детали 8 знаков sha вместо полного (сравнение целиком);
предел литералом «30 мин», а не из `FINAL_LIMIT_SEC` (подмена на 3600 —
«60 мин»); «красный» в зелёной детали или иная форма любой из трёх
деталей (сравнение целиком); `read_colour` читает не тот sha — короткий,
голову `origin/main` или иной (заглушка отвечает зелёным только на свой
sha, на чужой исход — `MAIN_UNKNOWN`); исключение чтения уходит наружу
вместо `MAIN_UNKNOWN`; `except BaseException` глотает `KeyboardInterrupt`.

AC-3. Сценарий «запись — частота — исход — алерт — сбой» (требования 1–2,
5–7) на фикстуре `initialized_tmp_root` (`tests/fixtures.py`); задачи пульта
«A», «B», «C», «D», «E», «F», «G» заведены `store.insert_task`; `store.now`
подменён часами теста; `merge_ci.read_colour` подменён (`monkeypatch`)
функцией с литеральными ответами по sha (`ci.MainLineStatus`), которая
записывает каждый прочитанный sha; состояние между тестами держит только
база песочницы. sha — 40 одинаковых знаков (`a…` = "a" * 40 и т.д.). Перед
каждым вызовом `settle` вывод сбрасывается (`capsys.readouterr()`), после —
stdout и stderr пусты. «Алерты источника» ниже — неподтверждённые алерты
(`alerts.open_alerts`) с источником «merge.main_ci». Шаги и ожидания:

(а) Запись и частота:
- `record_merge` A (`a…`) в 10:00:00; повторный `record_merge` A в 10:00:30 —
  в таблице одна строка `a…` с `recorded_at` 10:00:00, запись журнала
  `PENDING_ACTION` у A одна, с полным sha в детали. Колонки этой записи
  в `steps` (своя вставка `merge_ci_watch_add`): `target` ==
  `config.DEFAULT_TARGET` (из строки задачи A), `session_id` ==
  `session.resolve_session_id(None)`, `ts` == «…10:00:00Z» (часы теста),
  `actor` == `ACTOR`. `record_merge` B (`b…`)
  в 10:03:00, C (`c…`) в 10:03:30. Цвет: `a…`, `b…` — `ci.MAIN_RUNNING`,
  `c…` — `ci.MAIN_GREEN`.
- 10:04:59 `settle` — ничего не прочитано, возврат `[]`; `conn.total_changes`
  и число записей журнала всех задач не изменились (пустой вызов строк не
  меняет).
- 10:05:00 `settle` — прочитан ровно `a…` (возраст ровно `MIN_AGE_SEC`:
  граница `<=`); возврат `[]`; у строки `a…` `last_read_at` = 10:05:00.
- 10:06:29 `settle` через новое соединение `store.db()` — ничего не
  прочитано (89 с после чтения).
- «Другой процесс»: прямой `store.merge_ci_due(store.db(), "…10:06:30Z",
  "…10:01:30Z", "…10:05:00Z")` возвращает ровно строку `a…` (граница `<=` у
  `read_before`); затем 10:06:30 `settle` на прежнем соединении — ничего не
  прочитано (частоту держит таблица, а не процесс, соединение или модуль).
- 10:08:00 `settle` — прочитаны ровно `a…` и `b…` (`b…` — ровно
  `MIN_AGE_SEC`, `a…` — ровно `READ_INTERVAL_SEC` после 10:06:30; `c…` ещё
  моложе); возврат `[]`.
- 10:08:30 `settle` — прочитан ровно `c…`; возврат
  `["C " + GREEN_ACTION]`; у C одна запись `GREEN_ACTION`, деталь начинается
  полным sha `c…`; колонки этой записи (своя вставка `merge_ci_finish`):
  `target` == `config.DEFAULT_TARGET`, `session_id` ==
  `session.resolve_session_id(None)`, `ts` == «…10:08:30Z»; алертов
  источника нет (зелёный исход алерта не поднимает).

(б) Исходы и алерты:
- `b…` становится `ci.MAIN_RED`; 10:09:30 `settle` — прочитаны `a…` и `b…`;
  возврат `["B " + NOT_GREEN_ACTION]`; у B запись `NOT_GREEN_ACTION` с
  «красный» и полным sha в детали; алерт источника ровно один, вид
  `incident`, текст `ALERT_MESSAGE`. 10:11:00 `settle` — `b…` не прочитан,
  новых записей у B нет. Алерт подтверждается `alerts.ack`.
- `a…` по-прежнему `ci.MAIN_RUNNING`: 10:30:00 `settle` — возврат `[]`, у A
  нет записи исхода, алертов источника нет (первое чтение после предела);
  10:31:29 — `a…` не прочитан; 10:31:30 `settle` — возврат
  `["A " + NOT_GREEN_ACTION]`, у A запись `NOT_GREEN_ACTION` с «не
  окончательный» в детали; алерт источника ровно один, `incident`,
  `ALERT_MESSAGE`. Алерт подтверждается `alerts.ack`.
- Гонка D: `record_merge` D (`d…`) в 10:40:00; ответ `read_colour` для `d…`
  сначала пишет исход «другим процессом» — прямой
  `store.merge_ci_finish(store.db(), d…, "green", ACTOR, GREEN_ACTION, "d…: другой процесс")`
  (возвращает `True`), затем возвращает `ci.MAIN_RED`. 10:45:00 `settle` —
  `d…` прочитан, возврат `[]`; у D ровно одна запись исхода, и это
  `GREEN_ACTION`; алертов источника нет. Повторный прямой
  `store.merge_ci_finish(conn, d…, "red", ACTOR, NOT_GREEN_ACTION, "x")`
  возвращает `False` и записи журнала не добавляет. 10:47:00 `settle` — `d…`
  не прочитан.
- `record_merge(conn, "F", "")` — у F запись `NOT_GREEN_ACTION` с деталью
  «голова main после мержа не определена», строки таблицы с пустым sha
  нет; алерт источника ровно один, `incident`, `ALERT_MESSAGE`. Алерт
  подтверждается `alerts.ack`.

(в) Сбои:
- E (`e…`) записана в 10:50:00; ответ для `e…` — вызов исходной
  `merge_ci.read_colour` (сохранённой до подмены) при `ci.main_line_status`,
  бросающем `RuntimeError("сбой gh")`. 10:55:00 `settle` — без исключения,
  возврат `[]`, у E нет записи исхода, алертов источника нет (сбой чтения —
  исход «неизвестен», требование 5).
- Временная подмена `store.merge_ci_due` функцией, бросающей
  `sqlite3.OperationalError("database is locked")`: два вызова `settle` — без
  исключения, возврат `[]`; алерт источника ровно один, вид `warning`, текст
  `FAILURE_MESSAGE + ": OperationalError"`.
- Временная подмена и `store.merge_ci_due`, и `alerts.raise_alert`
  функциями, бросающими `sqlite3.OperationalError`: `settle` — без
  исключения.
- Временная подмена `store.merge_ci_due` функцией, бросающей
  `KeyboardInterrupt`: `settle` пропускает `KeyboardInterrupt` наружу;
  алертов источника вида `warning` не прибавилось.

(г) Открытая транзакция — у каждой из четырёх функций, открывающих
`BEGIN IMMEDIATE` (требование 2). Перед каждым вызовом ниже на прежнем
соединении выполняется `conn.execute("BEGIN")` (`conn.in_transaction` —
истина); каждый вызов — без исключения, его след виден через новое
соединение `store.db()` (закоммичен):
- 11:00:00 `record_merge` G (`f…` = "f" * 40) (`store.merge_ci_watch_add`) —
  видны строка `f…` и запись `PENDING_ACTION` у G;
- `store.merge_ci_late(conn, f…)` возвращает 1 — видно `late_reads` = 1 у
  `f…`;
- `store.merge_ci_due(conn, "…11:10:00Z", "…11:05:00Z", "…10:54:00Z")`
  возвращает ровно строку `f…` (`e…` прочитана в 10:55:00 — позже
  `read_before`) — видно `last_read_at` = 11:10:00 у `f…`;
- `store.merge_ci_finish(conn, f…, "green", ACTOR, GREEN_ACTION, "f…: g")`
  возвращает `True` — видны `outcome` «green» у `f…` и запись
  `GREEN_ACTION` у G.

(д) Откат при исключении внутри транзакции (требование 2). Сбой
задаётся триггером SQLite в базе песочницы (`CREATE TRIGGER` через
`store.db()`), после шага триггер удаляется (`DROP TRIGGER`). У каждого
вызова: исключение класса `sqlite3.DatabaseError` уходит наружу
(`pytest.raises`); сразу после него `conn.in_transaction` ложно; затем на
том же соединении `conn.commit()`, и новое соединение `store.db()` не видит
ни одной записи вызова. Задача пульта «H».
- Триггер `BEFORE INSERT ON steps … SELECT RAISE(ABORT, 'сбой журнала')`:
  - 11:20:00 `store.merge_ci_watch_add(conn, "H", "1" * 40, ACTOR, PENDING_ACTION, "1" * 40)` —
    строки `1…` нет, записей журнала у H нет;
  - `store.merge_ci_finish(conn, e…, "green", ACTOR, GREEN_ACTION, "e…: g")` —
    `outcome` у `e…` пуст, записи `GREEN_ACTION` у E нет.
- Триггер снят. 11:20:00 `store.merge_ci_watch_add(conn, "H", "1" * 40, ACTOR, PENDING_ACTION, "1" * 40)`
  без сбоя — строка `1…` и запись у H видны.
- Триггер `BEFORE UPDATE ON merge_ci_watch WHEN EXISTS (SELECT 1 FROM merge_ci_watch WHERE last_read_at = NEW.last_read_at) … RAISE(ABORT, …)`
  (сбой на второй отметке чтения, первая уже записана):
  `store.merge_ci_due(conn, "…11:40:00Z", "…11:35:00Z", "…11:38:30Z")`
  (годны ровно `e…` и `1…`) — `last_read_at` у `e…` по-прежнему
  «…10:55:00Z», у `1…` пуст.
- Триггер `BEFORE UPDATE ON merge_ci_watch … RAISE(ABORT, …)`:
  `store.merge_ci_late(conn, "1" * 40)` — `late_reads` у `1…` равен 0.

Поверхности решения у критерия нет: это последовательность действий с
базой (выбор строк, отметка чтения, запись исхода и алерта), решение
«исход по цвету» держит AC-1.
Ловит мутацию: чтение раньше `MIN_AGE_SEC` (10:04:59); `<` вместо `<=` у
`recorded_before` (10:05:00, 10:08:00) и у `read_before` (прямой
`merge_ci_due` в 10:06:30, 10:08:00); интервал не 90 с (10:06:29 против
10:08:00); частота держится переменной процесса, модуля или соединения
(новое соединение, «другой процесс»); исход относится к голове, а не к sha
строки (разные цвета `a…`/`b…`/`c…`); алерт на зелёном исходе (10:08:30);
timeout без алерта (10:31:30 после `ack`); пустой sha без алерта (F после
`ack`); алерт без проверки «`merge_ci_finish` вернула `True`» и чужой исход в
перечне (гонка D); исход пишется повторно поверх записанного (прямой
повторный `merge_ci_finish`); «не окончательный» после одного чтения
(10:30:00); `settle` печатает или отдаёт неверный перечень (вывод и возврат
на каждом шаге); пустой вызов пишет в базу (10:04:59); исключение чтения
роняет `settle` или поднимает `warning` (E); постоянный сбой базы проходит
без следа или плодит алерты (два вызова с `OperationalError`); исключение
`raise_alert` не глушится; `KeyboardInterrupt` проглочен; повторный
`record_merge` пишет вторую запись журнала (повтор A в 10:00:30). Ловит
мутацию: нет commit перед BEGIN IMMEDIATE — в любой из четырёх функций
(`merge_ci_watch_add`, `merge_ci_late`, `merge_ci_due`, `merge_ci_finish`:
каждый вызов (г) на соединении с открытой транзакцией роняет вызов или
оставляет след незакоммиченным). Ловит мутацию: своя вставка в `steps`
без `target`, `session_id` или `ts` либо с чужими значениями (колонки
записей A и C). Ловит мутацию: нет отката при исключении внутри
транзакции в любой из четырёх функций — соединение остаётся в
транзакции, и `commit` фиксирует первую запись (раздел (д): строка `1…`
без записи журнала, `outcome` `e…` без записи журнала, первая отметка
чтения, открытая транзакция `merge_ci_late`).

AC-4. Подключение в гейте мержа (требование 8) — разовый тест в
документах задачи (проверяет закрытую `_await_main_ci`, которую
долгоживущему файлу звать нельзя). Все состояния — в одной функции,
первое утверждение — `find_spec` (вводная часть критериев).

Прямые вызовы `_await_main_ci(conn, task_id, head, ctx)`: в песочнице
`initialized_tmp_root` у каждого состояния своя задача пульта и свой sha;
`ci.main_line_status` подменён функцией, которая записывает каждый
переданный sha и отвечает литеральным `ci.MainLineStatus` заданного вида.
Пять состояний с контекстом проекта пульта — по одному на каждую ветку
первого чтения (`orchestrator/fsm_merge_gate.py:773-785`):
- цвет `ci.MAIN_RUNNING` — прежняя запись «CI main после мержа» с «идёт —
  цвет сверит следующий мерж»;
- цвет `ci.MAIN_GREEN`;
- цвет `ci.MAIN_RED` — прежняя запись с «красный»;
- цвет `ci.MAIN_UNKNOWN` — прежняя запись с «не дождался»;
- в каждом из этих четырёх: следом за прежней записью «CI main после
  мержа» — запись `PENDING_ACTION` с полным sha в детали; в
  `merge_ci_watch` строка с этим sha и пустым `outcome`;
  `ci.main_line_status` получил ровно один sha — этот;
- пустая голова (`head` = "") — прежняя запись «CI main после мержа» с
  «голова main после мержа не определена», следом запись `NOT_GREEN_ACTION`
  с той же деталью, открыт алерт `incident` источника «merge.main_ci»;
  строки таблицы нет; `ci.main_line_status` не вызван.
- Контекст внешнего проекта — ни записи `PENDING_ACTION`/`NOT_GREEN_ACTION`,
  ни строки таблицы, ни алерта источника «merge.main_ci».

Полный `approve` гейта мержа (решение Оператора на гейте SPEC, 05.12.2026,
второе, п. 1 (б): «сверка» — это сверка `_refuse_if_main_red`, ТЗ, факт 5).
Песочница с настоящим git по образцу
`tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:105-149`
(`MergeEnv.setup`: главная копия, bare `origin`, задача пульта на
`merge_gate`). `ci.main_line_status` подменён функцией, которая записывает
каждый переданный sha; прежняя голова `origin/main` — зелёная, новая —
«идёт». `merge_ci.settle` настоящий. До `approve` в `merge_ci_watch`
лежит строка, годная к чтению: sha "9" * 40, задача — та же задача,
`recorded_at` — на час раньше текущего `store.now()`, `last_read_at` пуст.
После `approve`: задача в `done`; `ci.main_line_status` получал только
sha прежней головы `origin/main` и sha новой головы, "9" * 40 среди них
нет; у строки "9" * 40 `last_read_at` пуст, `outcome` пуст; строка новой
головы есть.

Критерий подключения: решения в нём нет, поверхности нет.
Ловит мутацию: `record_merge` только в ветке «идёт» (состояния
`MAIN_GREEN`, `MAIN_RED`, `MAIN_UNKNOWN` без строки и записи);
`record_merge` у внешнего проекта; `record_merge` только при непустой
голове (`if head:`); лишнее чтение цвета в `_await_main_ci`; вызов `settle`
или иное чтение цвета в `approve` вне ожидания CI main — в теле гейта или
его внешнем цикле (строка "9" * 40 прочитана, `last_read_at` заполнен);
запись перед прежней, а не после неё; 8 знаков sha вместо полного.

AC-5. Подключение в `auto` (требование 9) — разовый тест в документах
задачи. `merge_ci.settle` подменён заглушкой, которая записывает при
каждом вызове состояние задачи (`store.get_task(conn, task_id)["state"]`)
и возвращает непустой перечень с уникальной меткой — строкой, которой нет
нигде в коде и данных песочницы (например, `"МЕТКА-SETTLE-7f3a"`).
Цикл `auto` задачи, проходящей два шага роли (`spec_writing`, `spec_audit`)
и встающей на гейт SPEC: заглушка вызвана не меньше трёх раз; среди
записанных состояний есть `spec_writing` и `spec_audit` (вызовы в начале
проходов); последний вызов — в состоянии `spec_gate` (вызов перед финальной
остановкой: после последнего шага роли цикл выходит по условию `while`,
вызова в начале прохода там нет). Метки нет в выводе `auto` (stdout и
stderr, `capsys`) и нет в полях `action` и `detail` ни одной записи
`steps` задачи: верное подключение возвращённый перечень не печатает и в
журнал не пишет (решение Оператора на гейте SPEC, 05.12.2026, третье,
решение 1). Сравнения вывода и журнала двух прогонов (с подменой и без)
в критерии нет: пропуск и лишний вызов `settle` ловят записи заглушки о
вызовах выше, а не сравнение прогонов. Все входы AC-5 — в
одной функции, первое утверждение — `find_spec` (вводная часть
критериев). Ещё два входа:
- проход `verifying`: задача пульта в состоянии `verifying` (не канарейка);
  `auto._advance_verifying_poll` подменён заглушкой, которая дописывает
  метку «опрос» в общий с заглушкой `settle` перечень и возвращает `True`
  (опрос сам завершил цикл). Цикл `auto` — заглушка `settle` вызвана ровно
  один раз, в состоянии `verifying`, и её метка в перечне стоит раньше
  метки «опрос»;
- надзор эпика, единственный опрос которого доходит до паузы: открытый
  эпик пульта без задач (опрос простаивает — надзор не завершается, а
  уходит в `_epic_sleep`); `auto._epic_sleep` подменён заглушкой, которая
  дописывает метку «пауза» в тот же перечень и ставит
  `auto._epic_stop_requested = True` (`monkeypatch`), так что надзор
  останавливается на верху следующего опроса. Вызов закрытой
  `auto._supervise` (разовый тест вправе, как в AC-4) — заглушка `settle`
  вызвана ровно два раза, перечень — «settle», «пауза», «settle»; «пауза» —
  ровно одна.
Критерий подключения: решения в нём нет, поверхности нет.
Ловит мутацию: `settle` пропущен в начале проходов (нет вызовов в
состояниях ролей), перед финальной остановкой (последний вызов не в
`spec_gate`) или в надзоре эпика (ноль вызовов). Ловит мутацию: сверка
после ветви verifying (на входе `verifying` ноль вызовов или метка
«settle» после «опрос»). Ловит мутацию: сверка перед паузой опроса (на
входе надзора один вызов вместо двух: опрос, остановленный на верху,
до паузы не доходит). Ловит мутацию: подключение печатает или пишет в
журнал перечень settle (метка в выводе или в `action`/`detail` записи
журнала задачи).

AC-6. Manual-критерий (требования 8–9): исполняет один раз независимый
проверяющий приёмки, вне планки и вне шага роли; итог — файл в документах
задачи и отметка Оператора `manual-check`. Разовым тестом не делается:
дочерний `pytest` по 38 тяжёлым файлам слияния и цикла не укладывается в
предел планки 300 с (`orchestrator/config.py:258`,
`ACCEPTANCE_TIMEOUT_SEC`). Порядок: подключаемый модуль
`merge_ci_read_counter.py` пишет автор тестов в документах задачи
(`tasks/01M91HJWSKEQRK9F21A8Q7N3ZY/merge_ci_read_counter.py`, рядом с
планкой; не в `tests/` и не в `acceptance_tests/`, чтобы планка его не
собирала); он в `pytest_configure` подменяет `orchestrator.merge_ci.read_colour`
функцией, которая дописывает строку в файл из переменной окружения
`MERGE_CI_READ_COUNT_FILE` и затем зовёт прежнюю. Проверяющий копирует его
во временный каталог и запускает
`PYTHONPATH=<каталог> MERGE_CI_READ_COUNT_FILE=<файл> timeout 3600 python -m pytest -p merge_ci_read_counter -p no:xdist -p no:cacheprovider <38 файлов перечня>`
в своей группе процессов на копии ветки, без признака роли (`ARTEL_ROLE` не
задан). Критерий выполнен, если все 38 файлов зелёные и файл счётчика
пуст. Отдельно — в той же копии подмена `subprocess.Popen` счётчиком
вокруг `settle` в песочнице со строкой, годной к чтению, при подменённом
`read_colour`: ноль дочерних процессов. Из-за этого критерия автогейт
приёмки к задаче не применится: приёмку проводит Оператор после отметки.
Поверхности нет: критерий — разовый факт задачи о существующих тестах.
Ловит мутацию: `settle` читает цвет в существующих тестах слияния и
`auto` (съедает ответ конечного перечня подмены или идёт в настоящий
`gh`); `settle` порождает дочерний процесс.

Перечень AC-6. Заметки Оператора `NOTES-main-ci-after-merge.md` с
перечнем 36 файлов в документах задачи нет. Перечень ниже собран на ветке
задачи (`bb55033f2`) воспроизводимым правилом по тексту файлов
`tests/test_*.py`: файл содержит слово `approve` и (`main_line_status` —
23 файла) либо (`cmd_auto`, `_auto_cycle` или `_supervise` — 16 файлов);
объединение — 38 файлов, в том числе оба файла с подменёнными часами из
факта 10 ТЗ (`verify_flow`, `mr_sync`). Оператор вправе дополнить перечень
файлами своих заметок на гейте SPEC.
- tests/test_01m3sx69e8p64d77j1xthmhe40_observation.py
- tests/test_01m3xtf1cebxt4j7p0ekg5j342_plan_escalation_marker.py
- tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py
- tests/test_01m443hv9sjyvyqthjsq87qv68_merge_gate_applied.py
- tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py
- tests/test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py
- tests/test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py
- tests/test_01m46c776szemypbqgpnjn1txy_appendix_gates.py
- tests/test_01m46d5t8sz9d6s34tzfx8s46v_full_suite_lock.py
- tests/test_01m484rnv3qbdy3b0m16j916zp_external_flow.py
- tests/test_01m48wre8bhfdy011q0hqgq91b_full_suite_limit_runs.py
- tests/test_01m4jd3srn66sd6bm63xaghb11_merge_gate_in_base.py
- tests/test_01m4jmmh70nwjg72g422bfy1kc_postmerge_map_interpreter.py
- tests/test_01m4kaymw2yrfb7g0442wfvsha_answer_in_dev_gate.py
- tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py
- tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py
- tests/test_01m5t19041xe2kb6a52f0at0nf_wrapper_gates.py
- tests/test_01m5wcxbm7wcmrwcbwnchmar3t_gitlab_forge.py
- tests/test_01m5wdb7jy0vjghvkcaba2qc5t_rewrite_flow.py
- tests/test_01m5xz9z68xe2ekpdhycak25kf_mr_delivery.py
- tests/test_01m6ab4ve2r0q2v5d4mmjgngh7_mr_sync.py
- tests/test_01m6f3dkm3kb2jymd0j50yrbpe_verify_flow.py
- tests/test_01m6hvpmyy2q56jz64kd28ftwk_epic_restart.py
- tests/test_01m6m1799ycy5hxmhhd71shjet_github_mr_gate.py
- tests/test_01m6n7cykdamakenx60cbk7vqx_people_flow.py
- tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py
- tests/test_01m8rja4kvbfvn2kktyk71zbm3_merge_route.py
- tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py
- tests/test_analyst_role.py
- tests/test_auto_cycle.py
- tests/test_auto_escalated_return_rework_gate.py
- tests/test_canary.py
- tests/test_fsm_merge_gate_remote_branch_cleanup.py
- tests/test_git_fixation.py
- tests/test_main_ci_line.py
- tests/test_merge_outcome_module.py
- tests/test_pull_conflict_marker_states.py
- tests/test_stall_alerts.py

AC-7. Разовый тест в документах задачи (факт задачи, поверхности нет);
обе части — в одной функции, первое утверждение —
`hasattr(schema, "MERGE_CI_WATCH_DDL")` (вводная часть критериев): дифф ветки против базы не трогает ни одного существующего файла `tests/`
и ни одного файла `orchestrator/` и `scripts/`, кроме файлов зоны задачи;
литерал `MERGE_CI_WATCH_DDL` стоит и в `SCHEMA`, и в `migrate`. Свежая база —
`schema.create_schema` на пустом файле во временном каталоге, без `migrate`;
догнанная — такая же база, из которой удалены таблица `merge_ci_watch` и
таблица из середины `SCHEMA` `verify_marks` (`DROP TABLE`; её литерал
`VERIFY_MARKS_DDL` тоже стоит в `migrate`), затем `schema.migrate`.
Сравнение схемы без зависимости от порядка строк: с каждой стороны берётся
перечень строк `sqlite_master` (`type`, `name`, `tbl_name`, `sql`),
упорядоченный одинаково — по `type` и `name`; перечни свежей и догнанной
базы равны и содержат `merge_ci_watch`. Порядок строк по `rowid` у двух
баз различается (таблицы, созданные `migrate`, встают в конец) — равенство
перечней в порядке `rowid` критерий не требует.
Ловит мутацию: таблица только в `SCHEMA` (догнанная база без таблицы) или
только в `migrate` (свежая без таблицы); правка существующего теста под
новое поведение. Сравнение схемы без зависимости от порядка строк:
сравнение в порядке `rowid` краснит верный код на догнанной базе, где
таблица удалена из середины схемы.

## Оценка объёма и деление

Сработавший сигнал: число файлов зоны — 6 (`orchestrator/merge_ci.py`,
`orchestrator/store.py`, `orchestrator/schema.py`,
`orchestrator/fsm_merge_gate.py`, `orchestrator/auto.py`,
`tests/test_merge_ci.py`) при пороге 5. Критериев приёмки 7 (порог 10),
`budget_usd` 55 (порог 60).

Предлагается монолит. Материал для решения Оператора:
- механика (таблица, четыре функции `store`, модуль `merge_ci`) без
  подключения — мёртвый код: исход не пишется ни разу, задача не
  закрывает ни одного факта ТЗ; подключение без механики не собирается;
- нарезка «механика / подключение» по границам зон возможна (часть 1 —
  `schema.py`, `store.py`, `merge_ci.py`, `tests/test_merge_ci.py`; часть 2 —
  `fsm_merge_gate.py`, `auto.py`), обе мержимы с зелёной планкой, но
  проверка безопасности подключения (AC-6) опирается на `read_colour`
  первой части и на подключение второй — во второй части её пришлось бы
  повторить целиком, а цена второго круга аналитика, аудита и manual-
  проверки выше всего объёма правки второй части (две строки в
  `_await_main_ci`, три вызова в `auto.py`);
- 4 из 6 файлов зоны правятся точечно (литерал DDL в двух местах, четыре
  функции, пять строк подключения); основной объём — новый модуль около
  110 строк и его тестовый файл.

## Не входит

- строка `doctor` об ожидающих и не зелёных слияниях — следующая задача
  (`orchestrator/doctor/cli.py` и `orchestrator/doctor/__init__.py` держит
  задача 01M91E2HJ8ZD6YMBJQRVQWZZN1);
- отвязанный процесс доведения, запускаемый `approve` после слияния;
- остановка слияний открытым алертом `merge.main_ci` и любая правка
  `_refuse_if_main_red` (в том числе пропуск неизвестного цвета);
- ожидание исхода внутри `approve` (ADR-0031 п.6);
- внешние проекты, в том числе `target-human`: их слияние — MR людям
  проекта, цвет CI — у их форджа;
- текст прежней записи «идёт — цвет сверит следующий мерж»;
- `gates.yaml`, автогейт гейта мержа, `pin-update`;
- авто-подтверждение алерта `merge.main_ci` при позеленевшем main;
- различение переходной занятости базы (`database is locked`) и
  постоянного сбоя в `settle` — оба поднимают один `warning` (требование 7);
- проверка критерием атомарности «выбор и отметка `last_read_at` в одной
  транзакции» `merge_ci_due` — её держит ревью по коду (решение Оператора
  05.12.2026);
- тест на мутацию «подключение `settle` в `auto` пишет запись о вызове
  постоянным текстом» — её проверяет ревью по коду (решение Оператора на
  гейте SPEC, 05.12.2026, третье, решение 1);
- правка существующих тестов `tests/` — мандат не нужен, ожидания не
  меняются;
- зелёный полный набор `tests/` и зелёный CI ветки — их держит пульт.

Только чтение: `orchestrator/` (вне файлов зоны; в том числе
`orchestrator/ci.py`, `orchestrator/alerts.py`, `orchestrator/config.py`,
`orchestrator/session.py`), `scripts/`, `docs/adr/0031-test-runs-strategy.md`,
`tests/` (существующие файлы, в том числе `tests/fixtures.py` и перечень
AC-6).

## Материалы

- ТЗ: `tasks/01M91HJWSKEQRK9F21A8Q7N3ZY/TZ.md` (третья редакция, 05.12.2026);
  заметки Оператора `NOTES-main-ci-after-merge.md`, проверки
  `CHECK-main-ci-after-merge.md`, `CHECK2-main-ci-after-merge.md` — в
  документах задачи их нет.
- Возврат с гейта SPEC 05.12.2026 (аудит 2, отклонения В1–В5, А1, А2):
  В1, В2 — AC-5 (входы `verifying` и надзора эпика с паузой; требование 9
  уточнено: сверка до ветви `verifying` и в начале опроса надзора); В3 —
  AC-3 (г) у всех четырёх функций; В4 — AC-7 (сравнение перечней по `type`
  и `name`, удаление `verify_marks` из середины схемы); В5 — атомарность
  `merge_ci_due` проверяет ревью по коду (требование 2); А2 — требование 2
  приведено к AC-3 (повтор sha журнал не меняет).
- Решения аналитика ниже Оператор принял на гейте SPEC 05.12.2026 (А1,
  решение 5):
  1. Строка E AC-3 ТЗ: «`read_colour`, бросающая исключение, — алерта
     `warning` нет (сбой чтения — исход «неизвестен», факт 6)». Подмена самой
     `read_colour` бросающей функцией по требованию 7 обязана поднять
     `warning`, то есть буква противоречит требованию 7. В SPEC исключение
     бросает подменённый `ci.main_line_status` внутри настоящей
     `read_colour`, которая по требованию 5 превращает его в
     `ci.MAIN_UNKNOWN` — это совпадает с пояснением ТЗ в скобках.
  2. «Любое исключение» требования 7 ТЗ прочитано как класс `Exception`:
     `KeyboardInterrupt`/`SystemExit` уходят наружу, иначе Ctrl-C в `auto`
     во время чтения `gh` превратился бы в `warning` вместо остановки
     (AC-2, AC-3 (в)).
  3. Переходная занятость базы (`database is locked`, подтверждена опытом
     аудитора) тоже поднимает `warning` до `alert-ack` — буква ТЗ; граница
     названа в требовании 7 и в «Не входит».
  4. Перечень AC-6 — 38 файлов по воспроизводимому правилу вместо 36 из
     недоступных заметок (см. «Перечень AC-6»).
- Второй возврат с гейта SPEC 05.12.2026 (аудит 3, отклонения О1–О7) и
  ответ Оператора ANSWER-1:
  - решение 1 (а) («`record_merge` только в ветке «идёт»») отменено
    ответом ANSWER-1 (вопрос 1, вариант A): вызов при любом исходе первого
    чтения — требование 8 и пять состояний AC-4 (О2);
  - решение 1 (б), О1 — состояние AC-4 с полным `approve` и строкой
    чужого sha, годной к чтению;
  - решение 2, О3, О4 — AC-2: детали сравниваются целиком, подмена
    `FINAL_LIMIT_SEC` на 3600 даёт «60 мин»; заглушка `main_line_status`
    отвечает зелёным только на свой sha; требование 4 называет
    `FINAL_LIMIT_SEC // 60` в момент вызова;
  - решение 3, О5 — красная фаза разовых AC-4, AC-5, AC-7: одна функция на
    критерий, первым — утверждение о новом имени (вводная часть
    критериев);
  - решение 4, О6 — AC-3: колонки `target`, `session_id`, `ts` своей
    вставки у записей A и C;
  - решение 5, О7 — требование 2 (откат на исключении) и AC-3 (д); поля
    сравнения журнала в AC-5 (сравнение снято третьим решением гейта,
    см. ниже). Опыт во временном каталоге (Python 3.13):
    после `RAISE(ABORT)` в триггере транзакция остаётся открытой, и
    `commit` без отката фиксирует первую запись. С `rollback` — ни одной.
    Триггер `WHEN EXISTS (… last_read_at = NEW.last_read_at)` срабатывает
    на второй отметке и при построчных `UPDATE`, и при одном `UPDATE` на
    все строки.
- Третий возврат с гейта SPEC 05.12.2026 (аудит 4, отклонение В1),
  решение 1: AC-5 — заглушка `settle` возвращает перечень с уникальной
  меткой, метки нет в выводе `auto` и в `action`/`detail` журнала задачи;
  буквальное сравнение вывода и журнала двух прогонов снято (путь лога и id
  задачи различаются между прогонами); мутация «запись о вызове
  постоянным текстом» — ревью по коду («Не входит»). В2 записан Оператором в
  чек-лист независимой проверки приёмки `ACCEPT-MUTATIONS-maincolour.md`.
- Проверка «только если `merge_ci_finish` вернула `True`» наблюдаема только
  гонкой: `merge_ci_due` отсеивает строки с исходом, поэтому в AC-3 исход D
  пишет «другой процесс» изнутри ответа `read_colour`.
- Алерты в AC-3 проверяются после `alerts.ack` прежнего: `raise_alert`
  дедупит по точному тексту среди неподтверждённых
  (`orchestrator/alerts.py:105`), и без подтверждения второй алерт того же
  текста не виден.
- Риски ТЗ (кратко): без живого `auto` или надзора эпика исход не
  пишется; `cancelled`/`timed_out` — красные; цвет от sha слияния включает
  коммиты под ним; предел 30 мин опирается на 21 прогон; алерт один на все
  слияния до `alert-ack`; будущий тест «слияние на подменённых часах +
  `auto`» начнёт читать цвет — ловит только AC-6 на момент приёмки; без
  автогейта приёмки задача ждёт Оператора.
- Адреса кода сверены с веткой задачи: `orchestrator/fsm_merge_gate.py:64`,
  `:761`, `:773`, `:1661`; `orchestrator/auto.py:1096`, `:1198`, `:1753`, `:1786`;
  `orchestrator/schema.py:201`, `:209`, `:364`; `orchestrator/store.py:37`,
  `:180`, `:577`, `:1662`; `orchestrator/ci.py:30`, `:1677`–`:1680`, `:1850`;
  `orchestrator/alerts.py:93`, `:290`.
