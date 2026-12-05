---
task: 01M938J20P198YJKQBR5NMM36D
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/zone_lock.py, tests/test_mandate.py, tests/test_config.py, tests/test_zone_lock.py
budget_usd: 30
---

# SPEC: перенос тестами по итогам волны 1 — сверка ссылок «Чем покрыто после» с мандатом, период метки живости, подпись `zone-release`

## Контекст
Правило кругов гейта SPEC (`docs/operator-gates.md`, «Круги гейта SPEC»,
решение Оператора 21.10.2026): ошибочная реализация, которую на приёмке не
поймал ни один тест задачи, становится тестом следующей задачи. Независимые
проверки приёмки волны 1 (05.12.2026) нашли такие места: четыре мутации
сверки ссылок «Чем покрыто после» с мандатом ослабления
(`orchestrator/advance_gates/mandate.py:917` `coverage_refusals`, задача
01M91E2C2JAW3XZK81F2XK1NAY) и смена периода метки живости
(`orchestrator/config.py:489` `LEASE_HEARTBEAT_PERIOD_SEC = 300`, задача
01M91H9WMPXB3WZBS5F82010E1) не ловятся тестами; код в этих местах верен.
Кроме того, `orchestrator/zone_lock.py:729` `cmd_zone_release` хранит
значение по умолчанию `reason=None`, хотя основание обязательно (SPEC
01M92NG6FTM7C8RTYMY12TZZMH, требование 6): вызов без второго аргумента
доходит до отказа «нет основания» (`SystemExit`), а не до ошибки вызова.

## Требования

1. В `orchestrator/zone_lock.py` у `cmd_zone_release` снимается значение
   по умолчанию: подпись `cmd_zone_release(task_id: str, reason: str | None) -> None`.
   Поведение при `None`, пустом, пробельном и начинающемся с `--`
   основании не меняется: отказ первым действием, без записи в журнал.
2. Прочее поведение пульта не меняется; задача закрепляет тестами уже
   верное поведение `coverage_refusals` (мутации М-1…М-4 ТЗ) и значение
   `config.LEASE_HEARTBEAT_PERIOD_SEC`.
3. Существующие тесты не меняются.
4. Размещение новых тестов (ADR-0033 пп.7–8 и А7в):
   - новые функции дописываются в существующие файлы `tests/test_mandate.py`
     (AC-1…AC-4), `tests/test_config.py` (AC-5) и `tests/test_zone_lock.py`
     (AC-6 — методом существующего класса `ZoneLockTest`, файл в стиле
     unittest); каждая — отдельная функция, без правки параметров
     существующих параметризованных тестов
     (`tests/test_mandate.py::test_ac4_reference_in_weakened_refused`,
     `tests/test_mandate.py::test_ac7_component_profile_references`);
   - докстринг модуля, импорты и константы уровня модуля этих файлов не
     трогаются; маркер «Зелёный с рождения:» в файлы не пишется; нужное уже
     есть (`TEST_A`, `WEB`, помощники `answer` и `refused` в
     `tests/test_mandate.py`), `inspect` импортируется внутри метода, как в
     `tests/test_zone_lock.py:772`;
   - в докстринге каждой новой функции — строка «Группа: долгоживущий» и
     строка «Ловит мутацию: …»;
   - имена новых функций не совпадают с именами существующих функций
     своего файла;
   - входы — литералы, без git, без базы пульта (кроме песочницы класса
     `ZoneLockTest` в AC-6), без записей проектов, без сети.

## Критерии приёмки

AC-1. (М-1) Мандат «Ослабление тестов разрешено» на класс `K` файла
`tests/test_a.py` (элемент `tests/test_a.py::K`), столбец «Чем покрыто
после» — ссылка на строку 3 этого файла (внутри `K::test_m`), текст
`TEST_A` файла `tests/test_a.py` есть в `files` и отдаётся `read`:
`coverage_refusals` возвращает для этой строки матрицы причину «входит в
ослабляемые этим мандатом (элемент «tests/test_a.py::K»)». Ловит мутацию:
строка относится к функции, а ослабляемость сверяется равенством имени
функции с именем элемента (`found == name` вместо `_within(found, name)`,
`mandate.py:911`) — на элементе-классе `K` и функции `test_m` ошибочная
реализация причины не даёт.
Поверхность решения: orchestrator.advance_gates.mandate.coverage_refusals(text, files, read) -> list
(функция существует и не меняется — модуль только для чтения по ТЗ,
поведение держится кодом базы.)

AC-2. (М-2) Профиль `WEB`, `outcome_bounds=True`, мандат «Ослабление
теста по идентификатору разрешено: web:src/a.test.ts::блок > тест»,
столбец «Чем покрыто после» — файл `src/a.test.ts` в обратных кавычках без
имени и строки, файл есть в `files`: `coverage_refusals` возвращает причину,
содержащую «назовите покрывающий тест по имени» (полный текст — «в файле
есть ослабляемый тест «web:src/a.test.ts::блок > тест» — назовите
покрывающий тест по имени»). Ловит мутацию: ветка `ref.line is None`
(`mandate.py:906`) для пути не `.py` возвращает `None` — ссылка-файл при
мандате по идентификатору теста в нём проходит без причины.
Поверхность решения: orchestrator.advance_gates.mandate.coverage_refusals(text, files, read, profile, outcome_bounds) -> list

AC-3. (М-3) Профиль `WEB`, `outcome_bounds=True`, мандат «Ослабление
тестов разрешено: src/a.test.ts», столбец «Чем покрыто после» —
идентификатор `web:src/a.test.ts::тест` в обратных кавычках, файл есть в
`files`: `coverage_refusals` возвращает причину «входит в ослабляемые этим
мандатом (элемент «src/a.test.ts»)». Ловит мутацию: условие
`if name is None:` (`mandate.py:900`) заменено на
`if name is None and ref.name is None:` — мандат на весь файл не
учитывается для ссылки с именем теста.
Поверхность решения: orchestrator.advance_gates.mandate.coverage_refusals(text, files, read, profile, outcome_bounds) -> list

AC-4. (М-4) Профиль `WEB`, `outcome_bounds=False`, файл `src/t_c.py` с
текстом `TEST_A` в `files` и в `read`: покрытие ссылкой на этот файл с
именем `test_missing` — причина «в файле нет теста «test_missing»»;
покрытие ссылкой на этот файл со строкой 999 — причина, содержащая «в файле
11 строк». Обе половины проверяются. Ловит мутацию: у путей `.py` профиля
хвост `::имя` и `:N` не разбирается, проверяется только наличие файла — обе
ссылки проходят без причины.
Поверхность решения: orchestrator.advance_gates.mandate.coverage_refusals(text, files, read, profile, outcome_bounds) -> list

AC-5. `config.LEASE_HEARTBEAT_PERIOD_SEC == 300`. Ловит мутацию: значение
периода не 300 (например, 301). Критерий без строки поверхности: предмет —
постоянное значение модуля, решения-правила в нём нет.

AC-6. Метод класса `ZoneLockTest` в `tests/test_zone_lock.py`: первым
утверждением —
`inspect.signature(zone_lock.cmd_zone_release).parameters["reason"].default is inspect.Parameter.empty`
(на коде базы падает именно этим утверждением); затем вызов
`zone_lock.cmd_zone_release(<задача песочницы>)` без второго аргумента
даёт `TypeError`, а журнал задачи не получает новых записей. Ловит
мутацию: значение по умолчанию у основания оставлено (`reason=None`) —
вызов доходит до `SystemExit` вместо `TypeError`. Критерий без строки
поверхности: предмет — подпись функции команды, а не решение-правило над
входом.

## Зелёный с рождения

AC-1 — `_weakened_reason` на базе признаёт строку внутри метода класса-элемента мандата (`_within`, `mandate.py:911`); проверено подачей входа в `coverage_refusals` на коде eaecdcb7 (ТЗ, факт 3).
AC-2 — ветка `ref.line is None` (`mandate.py:906`) на базе даёт причину «назовите покрывающий тест по имени» и для пути не `.py`; проверено тем же способом (ТЗ, факт 3).
AC-3 — условие `if name is None:` (`mandate.py:900`) на базе учитывает мандат на весь файл для ссылки с именем; проверено тем же способом (ТЗ, факт 3).
AC-4 — на базе хвост `::имя` и `:N` пути `.py` профиля разбирается (`_REF_TAIL_RE`, `_existence_reason`); проверено тем же способом (ТЗ, факт 3).
AC-5 — `orchestrator/config.py:489` на базе `LEASE_HEARTBEAT_PERIOD_SEC = 300`.

## Долгоживущие сценарии

- AC-6 — метод класса `ZoneLockTest` с песочницей задачи (`TaskSeededTmpRootTest`): журнал задачи проверяется на отсутствие новых записей после вызова без основания.

## Не входит

- Правка существующих параметризованных тестов `tests/test_mandate.py`
  (добавление вариантов в их списки — правка параметризации, мандат).
- Имя теста с нелатинскими буквами в ссылке «Чем покрыто после»
  (`_REF_TAIL_RE` обрезает его — отдельная задача).
- Приведение скилов `skills/test-authoring.md`, `skills/spec-authoring.md`
  к А7в — коммит Оператора.
- Закрытие соединений sqlite в тестах `tests/test_lease.py` и
  `tests/test_runner.py`.
- Литерал «budget.program_spend» в двух функциях
  `tests/test_doctor.py::ProgramThresholdAlertTest`.
- Долгоживущий тест подсказки отказа гейта технического задания в
  `orchestrator/fsm.py` и строки `check_zone_waits` (решение SPEC
  01M92NG6FT, «Не входит»).
- Перечень циклов после отката пина на явный sha (`orchestrator/pin.py`).
- Правка `orchestrator/advance_gates/mandate.py`,
  `orchestrator/advance_gates/tests_writing.py`, `orchestrator/fsm_advance.py`,
  `orchestrator/config.py`, `orchestrator/artel.py`, `orchestrator/lease.py`,
  `orchestrator/answer.py`, `orchestrator/appendix_tree.py`,
  `orchestrator/fsm_merge_gate.py`, `tests/test_lease.py`,
  `tests/test_runner.py`, `tests/test_artel.py`,
  `tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py`,
  `tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py`,
  `docs/operator-gates.md`, `docs/adr/0033-test-suite-rules.md` — только
  чтение по ТЗ.
- Прогон мутаций М-1…М-4 и «период 301» — на приёмке, вне шага роли.

## Материалы

- ТЗ: `tasks/01M938J20P198YJKQBR5NMM36D/TZ.md`; строка копилки о переносе — коммит 06db491f.
- `orchestrator/advance_gates/mandate.py:484` `_PY_PATH_RE`, `:740` `_REF_TAIL_RE`, `:841` `_weakened_elements`, `:870` `_existence_reason`, `:892` `_weakened_reason`, `:917` `coverage_refusals`.
- `tests/test_mandate.py:30` `TEST_A`, `:61` `WEB`, `:74` `answer`, `:99` `refused`.
- `orchestrator/zone_lock.py:729–756` `cmd_zone_release`; диспетчер `orchestrator/artel.py:2974`; образец проверки подписи `tests/test_zone_lock.py:772`.
- Раздел «Долгоживущие сценарии» — `orchestrator/advance_gates/scenario_limit.py:566` `spec_declaration` (ADR-0033, А2).
