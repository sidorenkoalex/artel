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
наблюдения за sha слияния, доводит его до окончательного цвета вне
`approve` — в цикле `auto` и в надзоре эпика, с частотой чтений,
ограниченной на весь пульт через базу, — пишет исход в журнал задачи и
на не зелёном поднимает алерт `incident` источника `merge.main_ci`.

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
   `now()`), без вызова `journal` и без промежуточного `commit`:
   - `merge_ci_watch_add(conn, task_id, sha, actor, action, detail)` — одной
     транзакцией `BEGIN IMMEDIATE`: строка таблицы (повтор sha — без
     изменений таблицы) и запись журнала задачи;
   - `merge_ci_due(conn, now_ts, recorded_before, read_before)` — в транзакции
     `BEGIN IMMEDIATE`: выбирает строки с пустым `outcome`,
     `recorded_at <= recorded_before` и (`last_read_at` пусто либо
     `<= read_before`); каждой выбранной ставит `last_read_at = now_ts`;
     `commit`; возвращает выбранные строки;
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
     после двух чтений — <note>» при «timeout» (минуты — из
     `FINAL_LIMIT_SEC`); `note` — заметка `main_line_status`.
5. `merge_ci.read_colour(sha)` — единственная точка чтения цвета модулем:
   `ci.main_line_status(sha)` (клон артели); исключение превращается в
   исход `ci.MAIN_UNKNOWN` с текстом исключения в заметке.
6. `merge_ci.record_merge(conn, task_id, sha)` — `store.merge_ci_watch_add`
   с действием `PENDING_ACTION`, актором `ACTOR` и деталью — полным sha.
   Пустой sha — запись журнала `NOT_GREEN_ACTION` с деталью «голова main
   после мержа не определена» и алерт требования 7 (`incident`,
   `ALERT_SOURCE`, `ALERT_MESSAGE`); строки таблицы нет.
7. `merge_ci.settle(conn)` — доведение; возвращает перечень записанных
   исходов строками «<task_id> <действие>», ничего не печатает и не
   бросает. Порядок: `store.merge_ci_due` с `recorded_before` = сейчас минус
   `MIN_AGE_SEC` и `read_before` = сейчас минус `READ_INTERVAL_SEC` (время —
   `store.now`); нет строк — возврат без чтения цвета и без записи; для
   каждой строки — `read_colour(sha)`, возраст = сейчас минус `recorded_at`,
   `verdict(kind, age, late_reads)`: `None` — ничего; «late» —
   `store.merge_ci_late`; «green» — `store.merge_ci_finish` с `GREEN_ACTION` и
   деталью `final_detail`; «red» и «timeout» — `store.merge_ci_finish` с
   `NOT_GREEN_ACTION` и деталью `final_detail`, и только если она вернула
   `True` — `alerts.raise_alert(conn, config.DEFAULT_TARGET, "incident", ALERT_SOURCE, ALERT_MESSAGE)`.
   Любое исключение внутри перехватывается: строка остаётся без исхода; и
   поднимается `alerts.raise_alert(conn, config.DEFAULT_TARGET, "warning", ALERT_SOURCE, FAILURE_MESSAGE + ": " + <имя класса исключения>)`;
   исключение самого `raise_alert` глушится. Состояния уровня модуля у
   функции нет: частоту держит таблица.
8. `orchestrator/fsm_merge_gate.py`: в `_await_main_ci`, только у проекта
   пульта, после прежней записи «CI main после мержа» —
   `merge_ci.record_merge(conn, task_id, head)`. Прежнее чтение, прежняя
   запись и вывод не меняются; нового чтения цвета, паузы и вызова
   `settle` в `approve` нет ни в одном месте.
9. `orchestrator/auto.py`: `merge_ci.settle(conn)` — в начале каждого
   прохода цикла шагов `_auto_cycle`, перед его финальной остановкой и на
   каждом опросе надзора эпика в `_supervise` перед `_epic_sleep`.
10. Ничего существующего не ослабляется: `_refuse_if_main_red`,
    `pin-update`, строка `doctor` `main-ci`, стоп-кран волны не меняются;
    алерт `merge.main_ci` слияний не останавливает; `record_merge` зовётся
    только у проекта пульта.

## Критерии приёмки

Долгоживущие тесты AC-1–AC-3 — функции pytest в новом файле модуля
`tests/test_merge_ci.py` (ADR-0033 пп.7–8): входы — литералы теста, без
`parametrize`, без сети, без настоящего git и дочерних процессов, без
модуля `random`; только открытые имена. Модуль `orchestrator.merge_ci`
импортируется внутри теста; первое утверждение каждого теста — `hasattr`
модуля на проверяемое имя (`PENDING_ACTION` либо проверяемую функцию),
чтобы тест падал на базе провалом проверки. Каждый тест несёт строку
«Ловит мутацию: …».

AC-1. `merge_ci.verdict` (требование 4): (`ci.MAIN_GREEN`, 0, 0) → «green»;
(`ci.MAIN_RED`, 0, 0) → «red»; (`ci.MAIN_RUNNING`, 1799, 0) → `None`;
(`ci.MAIN_RUNNING`, 1800, 0) → «late»; (`ci.MAIN_RUNNING`, 1800, 1) →
«timeout»; (`ci.MAIN_UNKNOWN`, 10, 5) → `None`; (`ci.MAIN_UNKNOWN`, 4000, 0) →
«late». Тест малый, без базы и песочницы.
Поверхность решения: orchestrator.merge_ci.verdict(kind: str, age_sec: int, late_reads: int) -> str | None
Ловит мутацию: неизвестный цвет принят зелёным (вход `MAIN_UNKNOWN`, 4000, 0);
строгое сравнение с пределом (вход 1800 против 1799); «не окончательный»
после одного чтения (вход 1800, 0 → «late», а не «timeout»); красный ждёт
предела (вход `MAIN_RED`, 0, 0).

AC-2. `merge_ci.final_detail` (требование 4): «green» с полным 40-знаковым
sha — строка начинается полным sha и не содержит «красный»; «red» с
заметкой «Часть полного набора 2/4=failure» — содержит полный sha,
«красный» и заметку; «timeout» — содержит «30 мин» и «двух чтений». Тест
малый, без базы и песочницы.
Поверхность решения: orchestrator.merge_ci.final_detail(sha: str, verdict: str, note: str) -> str
Ловит мутацию: в детали 8 знаков sha вместо полного (полный 40-знаковый
sha в утверждении); предел в тексте не из константы («30 мин»); «красный»
в зелёной детали.

AC-3. Сценарий «запись — частота — исход — алерт» (требования 1–2, 5–7) на
фикстуре `initialized_tmp_root` (`tests/fixtures.py`); задачи пульта «A»,
«B», «C», «D», «E» заведены `store.insert_task`; `store.now` подменён часами
теста, `merge_ci.read_colour` — литеральными ответами по sha (через
`monkeypatch`); состояние между тестами держит только база песочницы.
Шаги и ожидания:
- `record_merge` для A (sha `a…`, 40 знаков) в 10:00, B (`b…`) в 10:01, C
  (`c…`) в 10:02; повторный `record_merge` A — в таблице одна строка `a…`,
  запись журнала `PENDING_ACTION` у A одна, с полным sha в детали.
- Цвет: `a…`, `b…` — `ci.MAIN_RUNNING`, `c…` — `ci.MAIN_GREEN`. В 10:04
  `settle` — `read_colour` не звана (моложе `MIN_AGE_SEC`).
- В 10:08 `settle` — прочитаны все три sha; у C запись `GREEN_ACTION` с
  полным sha `c…` в детали; у A и B записей исхода нет.
- В 10:08:30 `settle` через новое соединение `store.db()` — `read_colour` не
  звана (интервал держит таблица, а не процесс или соединение).
- `b…` становится `ci.MAIN_RED`; в 10:10 `settle` — у B запись
  `NOT_GREEN_ACTION` с «красный» в детали; открыт ровно один алерт
  `incident` источника «merge.main_ci» с текстом `ALERT_MESSAGE` (текст без
  sha и чисел); в 10:12 `settle` — новых записей у B нет, `b…` не прочитан.
- `a…` по-прежнему `ci.MAIN_RUNNING`: в 10:31 `settle` — записей исхода у A
  нет (первое чтение после предела); в 10:33 — у A запись
  `NOT_GREEN_ACTION` с «не окончательный» в детали; открытый алерт
  `incident` источника «merge.main_ci» по-прежнему один.
- Строка D (`d…`, запись в 10:00): исход записан напрямую
  `store.merge_ci_finish` с `GREEN_ACTION` (вернула `True`); повторный прямой
  `store.merge_ci_finish` по `d…` с `NOT_GREEN_ACTION` возвращает `False` и
  записи журнала не добавляет; затем `settle` в 10:20 с цветом
  `ci.MAIN_RED` для `d…` — у D одна запись исхода, `d…` не прочитан, алерта
  по D не прибавилось.
- Строка E (`e…`): подменённый `ci.main_line_status` бросает исключение,
  `read_colour` не подменён (требование 5 превращает исключение в
  `ci.MAIN_UNKNOWN`), возраст E меньше `FINAL_LIMIT_SEC` — `settle`
  возвращается без исключения, у E нет исхода, алерта `warning` источника
  «merge.main_ci» нет.
- `store.merge_ci_due`, подменённая функцией, бросающей
  `sqlite3.OperationalError`, — два вызова `settle` без исключения; открыт
  ровно один алерт вида `warning` источника «merge.main_ci» с
  «OperationalError» в тексте.
- Соединение с открытой транзакцией (`conn.execute("BEGIN")` перед
  `record_merge`) — строка таблицы и запись журнала появляются.
- `record_merge` с пустым sha — запись `NOT_GREEN_ACTION` с деталью «голова
  main после мержа не определена», строки таблицы нет.
Поверхности решения у критерия нет: это последовательность действий с
базой (выбор строк, отметка чтения, запись исхода и алерта), решение
«исход по цвету» держит AC-1.
Ловит мутацию: чтение раньше `MIN_AGE_SEC` (шаг 10:04); частота держится
переменной процесса, а не таблицей (новое соединение в 10:08:30); исход
относится к голове, а не к sha строки (разные цвета `a…`/`b…`/`c…`);
второй алерт на второе слияние (текст с sha; шаг 10:33); «не окончательный»
после одного чтения (шаг 10:31); исход пишется повторно поверх уже
записанного (прямой повторный `merge_ci_finish` по D); исключение чтения
роняет `settle` или поднимает `warning` (E); постоянный сбой базы проходит
без следа или плодит алерты (два вызова с `OperationalError`);
`BEGIN IMMEDIATE` на соединении с открытой транзакцией роняет запись.

AC-4. Подключение в гейте мержа (требование 8) — разовый тест в
документах задачи (проверяет закрытую `_await_main_ci`, которую
долгоживущему файлу звать нельзя). В песочнице `initialized_tmp_root` задача
пульта; `_await_main_ci(conn, task_id, sha, ctx)` с контекстом проекта
пульта и цветом `ci.MAIN_RUNNING` — прежняя запись «CI main после мержа» с
«идёт — цвет сверит следующий мерж», следом запись `PENDING_ACTION` с полным
sha, строка таблицы `merge_ci_watch`, `ci.main_line_status` прочитан ровно
один раз; с контекстом внешнего проекта — ни записи `PENDING_ACTION`, ни
строки таблицы. Критерий подключения: решения в нём нет, поверхности нет.
Ловит мутацию: `record_merge` у внешнего проекта; лишнее чтение цвета в
`approve`; запись перед прежней, а не после неё; 8 знаков sha вместо
полного.

AC-5. Подключение в `auto` (требование 9) — разовый тест в документах
задачи. С `merge_ci.settle`, подменённым записывающей заглушкой, цикл
`auto` задачи, проходящей два шага роли и встающей на гейт SPEC, зовёт её
не меньше трёх раз; надзор эпика с одним опросом зовёт её один раз; вывод и
журнал задачи совпадают с прогоном без подмены. Критерий подключения:
решения в нём нет, поверхности нет.
Ловит мутацию: `settle` только в одном из трёх мест (перед финальной
остановкой или в надзоре эпика пропущен); `settle` печатает или пишет
журнал задачи.

AC-6. Manual-критерий (требования 8–9): исполняет один раз независимый
проверяющий приёмки, вне планки и вне шага роли; итог — файл в документах
задачи и отметка Оператора `manual-check`. Разовым тестом не делается:
дочерний `pytest` по 36 тяжёлым файлам слияния и цикла не укладывается в
предел планки 300 с (`orchestrator/config.py:258`,
`ACCEPTANCE_TIMEOUT_SEC`). Порядок: подключаемый модуль
`merge_ci_read_counter.py` пишет автор тестов в документах задачи
(`tasks/01M91HJWSKEQRK9F21A8Q7N3ZY/merge_ci_read_counter.py`, рядом с
планкой; не в `tests/` и не в `acceptance_tests/`, чтобы планка его не
собирала); он в `pytest_configure` подменяет `orchestrator.merge_ci.read_colour`
функцией, которая дописывает строку в файл из переменной окружения
`MERGE_CI_READ_COUNT_FILE` и затем зовёт прежнюю. Проверяющий копирует его
во временный каталог и запускает
`PYTHONPATH=<каталог> MERGE_CI_READ_COUNT_FILE=<файл> timeout 3600 python -m pytest -p merge_ci_read_counter -p no:xdist -p no:cacheprovider <12 файлов> <24 файла>`
в своей группе процессов на копии ветки, без признака роли (`ARTEL_ROLE` не
задан). 36 файлов — 24 файла `tests/`, подменяющих `main_line_status` и
зовущих `approve`, и 12 файлов `tests/`, где в одной песочнице и слияние
через `approve`, и цикл `auto` (перечень — `NOTES-main-ci-after-merge.md`
Оператора). Критерий выполнен, если все 36 файлов зелёные и файл счётчика
пуст. Отдельно — в той же копии подмена `subprocess.Popen` счётчиком
вокруг `settle` в песочнице со строкой, годной к чтению, при подменённом
`read_colour`: ноль дочерних процессов. Из-за этого критерия автогейт
приёмки к задаче не применится: приёмку проводит Оператор после отметки.
Поверхности нет: критерий — разовый факт задачи о существующих тестах.
Ловит мутацию: `settle` читает цвет в существующих тестах слияния и
`auto` (съедает ответ конечного перечня подмены или идёт в настоящий
`gh`); `settle` порождает дочерний процесс.

AC-7. Разовый тест в документах задачи (факт задачи, поверхности нет):
дифф ветки против базы не трогает ни одного существующего файла `tests/`
и ни одного файла `orchestrator/` и `scripts/`, кроме файлов зоны задачи;
литерал `MERGE_CI_WATCH_DDL` стоит и в `SCHEMA`, и в `migrate`; `sqlite_master`
свежей базы и базы, догнанной `migrate`, совпадают.
Ловит мутацию: таблица только в `SCHEMA` (старая база без таблицы) или
только в `migrate`; правка существующего теста под новое поведение.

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
- правка существующих тестов `tests/` — мандат не нужен, ожидания не
  меняются;
- зелёный полный набор `tests/` и зелёный CI ветки — их держит пульт.

Только чтение: `orchestrator/` (вне файлов зоны; в том числе
`orchestrator/ci.py`, `orchestrator/alerts.py`, `orchestrator/config.py`,
`orchestrator/session.py`), `scripts/`, `docs/adr/0031-test-runs-strategy.md`,
`tests/fixtures.py`.

## Материалы

- ТЗ: `tasks/01M91HJWSKEQRK9F21A8Q7N3ZY/TZ.md` (третья редакция, 05.12.2026);
  заметки Оператора `NOTES-main-ci-after-merge.md`, проверки
  `CHECK-main-ci-after-merge.md`, `CHECK2-main-ci-after-merge.md`.
- Чтение AC-3 ТЗ для строки E: ТЗ говорит «`read_colour`, бросающая
  исключение, — алерта `warning` нет (сбой чтения — исход «неизвестен»)».
  Подмена самой `read_colour` бросающей функцией по требованию 7 обязана
  поднять `warning` — это противоречит ожиданию. Совместное с требованиями
  5 и 7 чтение — исключение бросает `ci.main_line_status`, а `read_colour`
  превращает его в `ci.MAIN_UNKNOWN`; так записано в AC-3, и только так
  требование 5 получает проверку.
- Строка D в AC-3 дополнена прямым повторным `merge_ci_finish` → `False`:
  `merge_ci_due` отсеивает строки с исходом, и один `settle` в 10:20
  мутацию «исход пишется повторно» не отличает (следствие требования 2).
- Адреса кода сверены с веткой задачи: `orchestrator/fsm_merge_gate.py:64`,
  `:761`, `:1661`; `orchestrator/auto.py:1096`, `:1753`, `:1786`;
  `orchestrator/schema.py:201`, `:209`, `:364`; `orchestrator/store.py:37`,
  `:180`, `:577`, `:1662`; `orchestrator/ci.py:30`, `:1677`–`:1680`, `:1850`.
