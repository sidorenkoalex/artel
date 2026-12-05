---
task: 01M938J20P198YJKQBR5NMM36D
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/zone_lock.py, tests/test_mandate.py, tests/test_config.py, tests/test_zone_lock.py
budget_usd: 40
---

# SPEC: перенос тестами по итогам волны 1 — сверка ссылок «Чем покрыто после» с мандатом, период метки живости, подпись `zone-release`

## Контекст
Перенос — правило кругов гейта SPEC (`docs/operator-gates.md`, «Круги гейта SPEC»,
решение Оператора 21.10.2026): ошибочная реализация, которую на приёмке не поймал ни
один тест задачи, становится тестом следующей задачи. Независимые проверки приёмки
волны 1 (05.12.2026) нашли такие места: четыре мутации сверки ссылок «Чем покрыто
после» с мандатом ослабления (`orchestrator/advance_gates/mandate.py:917`
`coverage_refusals`, задача 01M91E2C2JAW3XZK81F2XK1NAY) и мутация периода метки
живости блокировки (`orchestrator/config.py:489` `LEASE_HEARTBEAT_PERIOD_SEC = 300`,
задача 01M91H9WMPXB3WZBS5F82010E1) выжили — код в этих местах верен, тестов нет.
Кроме того, `orchestrator/zone_lock.py:729`
`cmd_zone_release(task_id: str, reason: str | None = None)` сохранил значение по
умолчанию у основания, хотя требование 6 задачи 01M92NG6FTM7C8RTYMY12TZZMH делает
основание обязательным; вызов без второго аргумента молча доходит до отказа «нет
основания» (`SystemExit`), а не до ошибки вызова. Задача снимает это значение по
умолчанию и закрепляет тестами уже верное поведение.

## Требования

1. В `orchestrator/zone_lock.py` у `cmd_zone_release` снимается значение по
   умолчанию у `reason`: подпись `cmd_zone_release(task_id: str, reason: str | None) -> None`.
   Поведение при основании `None`, пустом, пробельном и начинающемся с `--` не
   меняется: отказ первым действием, без записи в журнал.
2. Прочее поведение пульта не меняется; задача закрепляет тестами уже верное
   поведение сверки ссылок «Чем покрыто после» с мандатом
   (`mandate.coverage_refusals`) и значение `config.LEASE_HEARTBEAT_PERIOD_SEC`.
3. Существующие тесты не меняются.
4. Размещение новых тестов (ADR-0033 пп. 7–8 и А7в):
   - новые функции дописываются в существующие файлы `tests/test_mandate.py`,
     `tests/test_config.py`, `tests/test_zone_lock.py`, каждая — отдельная, без
     правки параметров существующих параметризованных тестов
     (`tests/test_mandate.py:283` `test_ac4_reference_in_weakened_refused`,
     `tests/test_mandate.py:440` `test_ac7_component_profile_references`);
   - докстринг модуля, импорты и константы уровня модуля этих файлов не трогаются;
     маркер «Зелёный с рождения:» в файл не пишется. Нужное уже есть:
     `TEST_A`, `WEB`, `BY_ID`, помощники `answer` и `refused` в
     `tests/test_mandate.py`; `inspect` импортируется внутри метода, как в
     `tests/test_zone_lock.py:772`;
   - в докстринге каждой новой функции — строка «Группа: долгоживущий» и строка
     «Ловит мутацию: …»;
   - имена новых функций не совпадают с именами существующих функций файла;
   - критерии AC-1…AC-5 перечислены в разделе «Зелёный с рождения» ниже; AC-6 —
     единственный долгоживущий сценарий задачи (метод класса `ZoneLockTest` с
     песочницей), он назван в разделе «Долгоживущие сценарии» ниже (ADR-0033, А2).

## Критерии приёмки

Долгоживущие тесты: `tests/test_mandate.py` (AC-1…AC-4, функции уровня модуля в
стиле pytest), `tests/test_config.py` (AC-5, функция в стиле pytest),
`tests/test_zone_lock.py` (AC-6, метод в существующем классе `ZoneLockTest` — файл в
стиле unittest). Входы — литералы, без git, без базы пульта (кроме песочницы класса
`ZoneLockTest` у AC-6), без записей проектов, без сети. AC-1…AC-5 на коде базы
проходят (раздел «Зелёный с рождения»); мутация каждого доказывается при приёмке
исполненной правкой места мутации, названного в критерии (ADR-0033, А7в).

Поверхность AC-1…AC-4 — функция `coverage_refusals` модуля
`orchestrator/advance_gates/mandate.py`. Модуль вне зон задачи: ТЗ называет его
«только чтение — источник проверяемого поведения», функция публичная и не меняется;
тест обращается к ней как есть. Мандат во входе собирает помощник `answer` из строки
`<маркер> <элемент>`: маркер ослабления тестов — «Ослабление тестов разрешено:»,
маркер по идентификатору — `BY_ID` («Ослабление теста по идентификатору
разрешено:»). Ячейка «Чем покрыто после» — ссылка в обратных кавычках. Причину
проверяет помощник `refused` с номером строки данных.

AC-1. (М-1, требование 2) Мандат «Ослабление тестов разрешено: tests/test_a.py::K»
(класс `K`), покрытие ссылкой `` `tests/test_a.py:3` `` (строка 3 — внутри
`K::test_m`), `files = ["tests/test_a.py"]`, `read` возвращает `TEST_A`, без
профиля, `outcome_bounds` по умолчанию. Результат содержит причину строки данных 1 с
«входит в ослабляемые этим мандатом» и элементом «tests/test_a.py::K».
Поверхность решения: orchestrator.advance_gates.mandate.coverage_refusals(text: str, files: list[str], read: Callable[[str], str | None]) -> list[str]
Ловит мутацию: строка относится к функции, а ослабляемость сверяется равенством имени
этой функции с именем элемента без признания элемента-класса — в `_weakened_reason`
проверка `_within(found, name)` (`orchestrator/advance_gates/mandate.py:911`)
заменена на `found == name`; на этом входе функция по строке — `K::test_m`, элемент —
`K`, равенства нет, и мутант причины не даёт.

AC-2. (М-2, требование 2) Профиль `WEB`, `outcome_bounds=True`, мандат «Ослабление
теста по идентификатору разрешено: web:src/a.test.ts::блок > тест», покрытие файлом
`` `src/a.test.ts` `` без строки и имени, `files = ["src/a.test.ts"]`. Результат
содержит причину строки данных 1, в которой есть «в файле есть ослабляемый тест
«web:src/a.test.ts::блок > тест»» и «назовите покрывающий тест по имени».
Поверхность решения: orchestrator.advance_gates.mandate.coverage_refusals(text: str, files: list[str], read: Callable[[str], str | None], profile=WEB, outcome_bounds=True) -> list[str]
Ловит мутацию: ссылка-файл не `.py` без строки при мандате по идентификатору теста в
этом файле причины не даёт — в `_weakened_reason` ветка `ref.line is None`
(`orchestrator/advance_gates/mandate.py:906`) для пути не `.py` возвращает `None`;
вход отличает её путём `.ts` без строки.

AC-3. (М-3, требование 2) Профиль `WEB`, `outcome_bounds=True`, мандат «Ослабление
тестов разрешено: src/a.test.ts» (весь файл), покрытие идентификатором
`` `web:src/a.test.ts::тест` ``, `files = ["src/a.test.ts"]`. Результат содержит
причину строки данных 1 с «входит в ослабляемые этим мандатом» и элементом
«src/a.test.ts».
Поверхность решения: orchestrator.advance_gates.mandate.coverage_refusals(text: str, files: list[str], read: Callable[[str], str | None], profile=WEB, outcome_bounds=True) -> list[str]
Ловит мутацию: мандат на весь файл не учитывается для ссылки-идентификатора — условие
`if name is None:` (`orchestrator/advance_gates/mandate.py:900`) заменено на
`if name is None and ref.name is None:`; у ссылки есть имя «тест», у элемента имени
нет, и мутант уходит в сверку имён, которая не совпадает.

AC-4. (М-4, требование 2) Профиль `WEB`, `outcome_bounds=False`, файл `src/t_c.py`
в `files`, `read` возвращает для него `TEST_A` (11 строк). Две половины, каждая
утверждается отдельно:
- покрытие `` `src/t_c.py::test_missing` `` — причина «в файле нет теста
  «test_missing»»;
- покрытие `` `src/t_c.py:999` `` — причина «в файле 11 строк, строки 999 нет».

`outcome_bounds=False` взят по ТЗ (факт 3, М-4): при `True` ссылку со строкой ещё
раз выделяет правило путей файлов компонента, и её половина мутацию не убивает.
Поверхность решения: orchestrator.advance_gates.mandate.coverage_refusals(text: str, files: list[str], read: Callable[[str], str | None], profile=WEB, outcome_bounds=False) -> list[str]
Ловит мутацию: у путей `.py` профиля хвост `::имя` и `:N` не разбирается —
проверяется только наличие файла (`_PY_PATH_RE`, `orchestrator/advance_gates/mandate.py:484`,
`_REF_TAIL_RE`, `:740`, и проверка `_existence_reason`, `:870`); обе половины —
файл есть, а имени/строки в нём нет; мутация, ломающая только одну ветку хвоста,
ловится своей половиной.

AC-5. (требование 2) `config.LEASE_HEARTBEAT_PERIOD_SEC == 300`. Строки поверхности
нет: критерий — значение постоянной, решения в нём нет.
Ловит мутацию: значение периода не 300 (мутация приёмки — 301).

AC-6. (требование 1) Метод `test_ac6_…` в классе `ZoneLockTest`
(`tests/test_zone_lock.py`). Первое утверждение —
`inspect.signature(zone_lock.cmd_zone_release).parameters["reason"].default is inspect.Parameter.empty`
(на коде базы падает этим утверждением). Затем вызов
`zone_lock.cmd_zone_release(<задача песочницы>)` без второго аргумента даёт
`TypeError`, и число записей журнала задачи (`store.task_steps`) после вызова равно
числу до вызова.
Поверхность решения: orchestrator.zone_lock.cmd_zone_release(task_id: str, reason: str | None) -> None
Ловит мутацию: значение по умолчанию у основания оставлено — первое утверждение
(`default` равен `None`, а не `Parameter.empty`), и вызов без основания даёт
`SystemExit`, а не `TypeError`.

## Зелёный с рождения
AC-1 — сверка уже верна на базе (`_within`, `orchestrator/advance_gates/mandate.py:911`); вход подан в функцию на eaecdcb7, ответ совпал с критерием; мутация доказывается правкой М-1 при приёмке.
AC-2 — ветка `ref.line is None` (`mandate.py:906`) уже даёт причину на базе; ответ на eaecdcb7 совпал; мутация — правкой М-2 при приёмке.
AC-3 — условие `if name is None:` (`mandate.py:900`) уже верно на базе; ответ на eaecdcb7 совпал; мутация — правкой М-3 при приёмке.
AC-4 — хвост пути `.py` профиля уже разбирается на базе; обе причины на eaecdcb7 совпали; мутация — правкой М-4 при приёмке.
AC-5 — `orchestrator/config.py:489` уже `LEASE_HEARTBEAT_PERIOD_SEC = 300`; мутация — правкой «301» при приёмке.

## Долгоживущие сценарии
AC-6 — метод класса `ZoneLockTest` с песочницей `TaskSeededTmpRootTest`: вызов команды пишет и читает журнал задачи в базе песочницы.

## Оценка объёма и деление
Сработавший сигнал: `budget_usd` 40 ≥ $30 (уровень калибровки «до 10 критериев и до 4
файлов»: 6 критериев, 4 файла зоны; две итерации ревью). Рамка ТЗ — $30; уровень
выше рамки взят по калибровке `config.BUDGET_CALIBRATION_TABLE`, Оператор вправе
снизить его на гейте. Прочих сигналов нет: файлов зоны 4, критериев 6.

Обоснование монолита: задача — одна правка подписи и шесть малых независимых
тестов; деление по зонам дало бы части по 1–2 теста, каждая со своими шагами
аналитика, автора тестов, разработчика и ревью — цена кратно выше, а выигрыша в
мержимости нет: все части и так самостоятельны и зелены. Решение — за Оператором
на гейте SPEC.

## Не входит
- Правка существующих параметризованных тестов `tests/test_mandate.py`
  (добавление вариантов в их списки — правка параметризации, мандат).
- Имя теста с нелатинскими буквами в ссылке «Чем покрыто после» (`_REF_TAIL_RE`
  обрезает его — отдельная задача).
- Приведение скилов `skills/test-authoring.md`, `skills/spec-authoring.md` к А7в —
  коммит Оператора.
- Закрытие соединений sqlite в тестах `tests/test_lease.py` и `tests/test_runner.py`.
- Литерал «budget.program_spend» в двух функциях
  `tests/test_doctor.py::ProgramThresholdAlertTest`.
- Долгоживущий тест подсказки отказа гейта SPEC в `orchestrator/fsm.py` и строки
  `check_zone_waits` (решение SPEC 01M92NG6FT, «Не входит»).
- Перечень циклов после отката пина на явный sha (`orchestrator/pin.py`).
- Правка любых файлов, названных в ТЗ «только чтение»:
  `orchestrator/advance_gates/mandate.py`, `orchestrator/advance_gates/tests_writing.py`,
  `orchestrator/fsm_advance.py`, `orchestrator/config.py`, `orchestrator/artel.py`,
  `orchestrator/lease.py`, `orchestrator/answer.py`, `orchestrator/appendix_tree.py`,
  `orchestrator/fsm_merge_gate.py`, `tests/test_lease.py`, `tests/test_runner.py`,
  `tests/test_artel.py`, `tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py`,
  `tests/test_01m5fghnb29qa254fm07qr55ab_zone_wait_exit.py`,
  `skills/test-authoring.md`, `skills/spec-authoring.md`, `docs/operator-gates.md`,
  `docs/adr/0033-test-suite-rules.md`.
- Полный зелёный набор `tests/` (существующие вызовы `cmd_zone_release` передают
  основание — `tests/test_zone_lock.py:312`, `:785`; диспетчер — `orchestrator/artel.py:2974`)
  и зелёный CI ветки — их держит пульт.

## Материалы
- ТЗ: `tasks/01M938J20P198YJKQBR5NMM36D/TZ.md`; строка копилки о переносе — коммит 06db491f.
- Задачи-источники: 01M91E2C2JAW3XZK81F2XK1NAY (сверка мандата),
  01M91H9WMPXB3WZBS5F82010E1 (период метки живости), 01M92NG6FTM7C8RTYMY12TZZMH
  (основание `zone-release`, требование 6).
- ADR-0033 (пп. 7–8, А2, А7в), ADR-0032 (поверхность решения).
