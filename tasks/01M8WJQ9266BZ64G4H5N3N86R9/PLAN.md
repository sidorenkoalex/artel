---
task: 01M8WJQ9266BZ64G4H5N3N86R9
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: записи вариантов параметризованной функции засчитываются её узлу

## Подход
Новая открытая функция `acceptance.node_test_name(full_name)` возвращает
`full_name.split("[", 1)[0]` — хвост варианта снимается с первой `[` всего
полного имени (не сегмента по `::`), у имени без `[` строка возвращается
как есть. `file_records` сравнивает имя узла с
`f"{node.rel}::{node_test_name(where[2])}"` — сравнение остаётся точным
равенством строк, без сравнения по началу строки, поэтому `test_x_y` не
попадает к `test_x`, а `Класс::test_x` — к функции `test_x`. Раздача
`by_key` (файл целиком) не тронута.

## Шаги
1. `orchestrator/advance_gates/acceptance.py`: `node_test_name` перед
   `file_records`, вызов в сравнении узла; докстринг `file_records`
   дополнен про варианты. Карта `docs/codebase-map.md` регенерирована.
   Тесты — долгоживущие тесты задачи `tests/test_advance_gates_acceptance.py`
   (test_author, не правились).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1 |
| 6 | 1 |
| 7 | 1 (тесты test_author) |

## Влияние на систему
Меняется только отбор записей узлу функции в `file_records` — его зовут
гейт выхода из `tests_writing` и `branch_criterion_problems`. Для имён без
`[` поведение побайтно прежнее (функция возвращает вход). Тексты отказов,
`record_criterion`, `parse_test_id` не меняются; ни гейты, ни тесты не
ослабляются. Прогнаны: `tests/test_advance_gates_acceptance.py` (6 passed),
`test_01m58pg72pg64gs790xm2ews61_doctor_components.py`,
`test_01m58fnwbv25ff26e7az9q9912_components.py`,
`test_01m6mzaeg0m8q2gpbx4rsak71z_junit_hidden_dir.py` (35 passed),
`test_outcome_components_module.py`,
`test_01m8rmm649bjkfcaq894xbyfw5_targets_texts.py` (33 passed). Откат —
revert merge-коммита.

## Риски
Известный предел (решение Оператора 2): `record_criterion` у варианта с
`::` в хвосте метку не видит — вне задачи.

## Предложения системе
