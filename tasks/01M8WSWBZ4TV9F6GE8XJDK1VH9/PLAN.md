---
task: 01M8WSWBZ4TV9F6GE8XJDK1VH9
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: номер критерия записи — по имени без хвоста варианта

## Подход
В `record_criterion` (`orchestrator/advance_gates/acceptance.py`) полное
имя записи до разбиения по разделителю проходит через `node_test_name`
(хвост варианта с первой `[`) только при двух условиях вместе: файл без
метки (`not cfile.labelled`) и отчёт компонента не pult-vitest. У vitest
`[` — часть строки имени; у файла с меткой `AC-<n>: ` в `junit-xml` хвоста
варианта pytest нет — для них поведение прежнее (требования 1–2).
Тесты AC-1/AC-2 уже дописаны test_author в
`tests/test_advance_gates_acceptance.py`, AC-3 — планка задачи; своих
тестов не добавляю (свойства покрыты долгоживущими тестами задачи).

## Шаги
1. Правка `record_criterion`: флаг `vitest`, снятие хвоста
   `node_test_name(name)` при `not cfile.labelled and not vitest`, докстринг
   объясняет почему. Регенерация `docs/codebase-map.md`.
   Проверка: `python3 -m pytest tests/test_advance_gates_acceptance.py` —
   8 passed; `plank-run` — 1 passed; тесты вызывающих
   (`test_01m6mzaeg0m8q2gpbx4rsak71z_junit_hidden_dir.py`,
   `test_01m8rmm649bjkfcaq894xbyfw5_targets_texts.py`,
   `test_outcome_components_module.py`, `test_guard_plank_bans.py`) —
   49 passed.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 (тесты test_author, прогнаны зелёными) |

## Влияние на систему
Гейт тестов критериев на ветке (`branch_criterion_problems`) и гейт выхода
из `tests_writing` (`tests_writing.py`) получают номер критерия и у
вариантов pytest с `::` в хвосте — гейт становится строже (закрыта
лазейка: красный вариант больше не выпадает из суждения). Для файлов с
меткой и vitest вычисление не меняется. Вызывающие не тронуты. Откат —
revert одной строки-условия в `record_criterion`.

## Риски
Имя pytest без метки, где `[` встречается вне хвоста варианта, —
невозможно: имена класса и функции Python `[` не содержат.

## Предложения системе
