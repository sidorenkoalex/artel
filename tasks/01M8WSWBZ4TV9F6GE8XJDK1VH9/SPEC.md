---
task: 01M8WSWBZ4TV9F6GE8XJDK1VH9
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/advance_gates/acceptance.py, tests/test_advance_gates_acceptance.py
budget_usd: 25
---

# SPEC: номер критерия записи — по имени без хвоста варианта

## Контекст
Задача 01M8WJQ9266BZ64G4H5N3N86R9 ввела `acceptance.node_test_name`
(`orchestrator/advance_gates/acceptance.py:611`): полное имя записи без
хвоста варианта `parametrize`, хвост — с первой `[` всего имени. Её зовёт
`file_records`, и узлу функции общего файла теперь достаются записи всех
вариантов. Номер критерия записи берёт `record_criterion`
(`orchestrator/advance_gates/acceptance.py:597`): последний сегмент полного
имени после разделителя (`_JUNIT_NAME_SEP` = `::` у pytest,
`_VITEST_NAME_SEP` = ` > ` у pult-vitest) сверяется с меткой `test_ac<n>_`
либо `AC-<n>: `; хвост варианта до разбиения не снимается. У варианта с
`::` в хвосте (`test_ac1_x[a::b]`) последний сегмент — `b]`, функция
возвращает `None`, и запись выпадает из суждения гейта тестов критериев на
ветке (`branch_criterion_problems`, `acceptance.py:683`) и гейта выхода из
написания тестов (`orchestrator/advance_gates/tests_writing.py:1319`). Если
соседний вариант той же функции прошёл, красный вариант с `::` в хвосте
проходит гейт ветки молча — лазейка открыта слиянием 01M8WJQ9.

## Требования
1. `record_criterion` для отчёта pytest (разделитель `_JUNIT_NAME_SEP`)
   снимает хвост варианта вызовом `node_test_name` до разбиения полного
   имени по разделителю; номер критерия ищется в последнем сегменте имени
   без хвоста.
2. Для отчёта pult-vitest (разделитель `_VITEST_NAME_SEP`) поведение не
   меняется: имя теста vitest — строка, `[` в ней не означает варианта.
3. Прочее поведение `record_criterion`, `file_records` и обоих гейтов,
   тексты находок и существующие тесты не меняются.
4. Тесты AC-1 и AC-2 дописываются функциями в файл тестов модуля
   `tests/test_advance_gates_acceptance.py` (ADR-0033 пп.7–8): стиль
   pytest, малые, фиксированные входы, без песочницы и без git, без
   `parametrize`, только открытые имена (`acceptance.record_criterion`,
   `acceptance.branch_criterion_problems`, `acceptance.CriterionFile`,
   `CaseResult` из `orchestrator.reporters.outcome`). Тест AC-3 — разовый,
   в отдельном файле планки задачи с маркером «Зелёный с рождения:».

## Критерии приёмки
Тесты AC-1 и AC-2 на коде базы (пульт с задачей 01M8WJQ9, без этой правки)
падают провалом проверки на первом утверждении о поведении.

AC-1. `acceptance.record_criterion` на записи pytest узла файла модуля
(файл не с меткой, отчёт не pult-vitest) с полным именем `test_ac1_x[a::b]`
возвращает `1`; с полным именем `Класс::test_ac2_y[p::q]` — `2`; с полным
именем `test_x[a::test_ac3_z]` — `None` (метка только в хвосте варианта не
считается). Ловит мутации: хвост не снимается (`None` вместо `1`); хвост
снимается с последней `[`; метка ищется во всём имени, а не в последнем
сегменте имени без хвоста.
Поверхность решения: orchestrator.advance_gates.acceptance.record_criterion(record, cfile) -> int | None

AC-2. `acceptance.branch_criterion_problems` на узле функции
`tests/test_m.py::test_ac1_x` критерия 1 и двух записях прогона его
компонента — `test_ac1_x[a::b]` с исходом «упал» и `test_ac1_x[0]` с
исходом «прошёл» — возвращает находку, начинающуюся с
«AC-1 — тест критерия не прошёл на ветке», в которой назван идентификатор
красного варианта `test_ac1_x[a::b]`. Ловит мутацию: красный вариант с
`::` в хвосте выпадает из суждения (находок нет).
Поверхность решения: orchestrator.advance_gates.acceptance.branch_criterion_problems(files, runs) -> list[str]

AC-3. `acceptance.record_criterion` на записи файла с меткой отчёта
pult-vitest с полным именем `suite [x] > AC-4: тест` возвращает `4`
(поведение vitest прежнее). Ловит мутацию: хвост снимается и у vitest —
остаётся `suite ` без метки, `None`.
Поверхность решения: orchestrator.advance_gates.acceptance.record_criterion(record, cfile) -> int | None

## Зелёный с рождения
AC-3 — поведение vitest на коде базы уже верно: `record_criterion` разбивает имя по ` > ` без снятия хвоста, последний сегмент `AC-4: тест` несёт метку; тест разовый, в отдельном файле планки задачи с маркером «Зелёный с рождения:».

## Оценка объёма и деление
Прогноз диффа: 4 КиБ

Сработавший сигнал: зона `orchestrator/advance_gates/acceptance.py`
задевает механизм, на который опирается запись в `docs/invariants.md`
(гейт тестов критериев). Прочих сигналов нет: 2 файла зоны, 3 критерия.

Обоснование монолита: правка — одна строка в `record_criterion` (снятие
хвоста варианта до разбиения по `::`) и две тестовые функции в файле
тестов модуля. Разрезать нечего: код без тестов оставляет лазейку без
сторожа, тесты без кода красны на ветке. Решение утверждает Оператор на
гейте SPEC.

## Не входит
- Сравнение имён в `file_records` (исправлено задачей 01M8WJQ9266BZ64G4H5N3N86R9).
- Имена вариантов в текстах находок.
- Правка вызывающих `record_criterion` (`branch_criterion_problems`,
  `orchestrator/advance_gates/tests_writing.py`) и прочего `orchestrator/`
  вне файла зоны, `scripts/guard.py`, `tests/test_guard_plank_bans.py` —
  только чтение.
- Полный зелёный набор `tests/`, зелёный CI ветки, неизменность защищённых
  путей и непревышение бюджета — их держит пульт.

## Материалы
- ТЗ: `tasks/01M8WSWBZ4TV9F6GE8XJDK1VH9/TZ.md`.
- Рамка ТЗ — $20; `budget_usd` поставлен $25 — пол калибровки
  (`config.BUDGET_CALIBRATION_FLOOR_USD`, уровень «до 5 критериев и до 3
  файлов зоны»).
- Зона `orchestrator/advance_gates/acceptance.py` объявлена и у
  01M8W8S2RTQNM3BG6YGGKM585K (правка в другом месте файла); по ТЗ порядок
  согласуется с сессией ревизии — строки «Порядок: после …» в ТЗ нет,
  поле `merge_after` не заполнено. Условие старта ТЗ (слияние 01M8WJQ9)
  выполнено: коммит 97c8d1f3f в истории ветки.
