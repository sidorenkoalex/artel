---
task: 01MA7GDBPHA5AFBXNKGEHQ4E18
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Команда measure

## Подход
В orchestrator/measure.py добавлен слой команды поверх неизменённых правил и исполнителя. Чистые mutation_outcomes, mutations_diff и outcomes_text отвечают за исходы и форматы. _Measurement соединяет карту, контроль, выборку, прогоны и паспорт. Диспетчер orchestrator/artel.py регистрирует команду и передаёт её код завершения через sys.exit; белый список ролей не меняется.

Проверки формы, ревизии, карты, заявленных патчей, параметров и сумм выполняются до замка. Для declared используется частный индекс и каталог объектов git с чтением объектов клона: рабочая копия и ссылки клона не меняются. Перечень затронутых путей читается без распознавания переименований, чтобы проверить обе стороны переноса.

Карта с неизвестными id идёт через run_job, can_start и _save/_saved; задания известных id пакетируются по этапам и передаются run_queue после split_job. Рабочие копии создаются после взятия окна. guarded сохраняет ответственность за сигналы и уборку. Повтор читает план с проверкой суммы, восстанавливает типы пар функций и использует сохранённые результаты.

## Шаги
1. Выполнено: чистые функции форматов/исходов, проверка аргументов и регистрация CLI.
2. Выполнено: карта с повтором общего сбора, шесть контролей, медиана цен и объединение покрытия, механические/заявленные мутации, контроль прочих и повторы failed, продолжение.
3. Выполнено: паспорт JSON/Markdown, TSV, патчи и пять строк публикации, регенерация docs/codebase-map.md. Проверки приведены ниже.

## Покрытие требований
| Требование | Шаг и реализация |
|---|---|
| 1 | 1: cmd_measure, _measure_args, регистрация artel.py |
| 2 | 2: guarded, lock_windows, make_copies, split_job, run_queue |
| 3 | 2: _Measurement.collect_map и map_jobs |
| 4 | 2: full и build_plan, шесть контролей |
| 5 | 2: build_plan, существующие select_functions/mutation_sites/pick_mutations/functions_at |
| 6 | 2: mutations, execute_batch, mutation_outcomes |
| 7 | 2: parameters.json, суммы карты/плана, сохранённые итоги исполнителя |
| 8 | 3: _measure_report, outcomes_text, mutations_diff и cmd_measure |
| 9 | 2, 3: прежний исполнитель, отсутствие записи в origin, штатная уборка |

## Влияние на систему
Изменены orchestrator/measure.py, orchestrator/artel.py и генерируемая карта. Гейты, белый список ролей, лимиты и существующие исполнители сохраняются. Сверка AST существующих функций и классов measure.py с HEAD 9320c07569b61fa7164c9e8a770aa435dddced33: изменённых узлов нет. Откат — revert коммита задачи после штатного автокоммита пульта.

Закреплённые тесты не менялись и дополнительные проверки не добавлялись: новые поверхности уже покрыты четырьмя функциями test_ac1_measure_command_role_and_dispatch, test_ac2_measure_command_argument_boundaries, test_ac3_measure_command_output_formats, test_ac4_measure_command_mutation_outcomes в tests/test_measure.py. Соединение этапов держит закреплённая разовая планка AC-5–7. Поэтому отдельная выписка лока для дополнительных правок тестов не требовалась.

## Проверки
- python3 -m pytest tests/test_measure.py tests/test_measure_executor.py tests/test_measure_plug.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py -p no:cacheprovider -p timeout -o timeout=120 — 31 passed, 1.39 с.
- Штатный plank-run 01MA7GDBPHA5AFBXNKGEHQ4E18 на реализации с валидацией карты и передачей кода CLI — 17 passed, 39.44 с (сводка раннера 38.69 с).
- Первый прогон выявил восстановление списков вместо tuple при чтении плана и две недостаточные диагностики: исправлено. Пакетирование этапов сократило исполнение планки с 138 до 39 с. Отдельный повтор проверки параметров после исправления — 1 passed.
- После уточнения перечня путей declared через --no-renames: штатный plank-run test_measure_command.py::test_ac6_real_map_and_read_refusals — 1 passed, 19.73 с.
- scripts/codebase_map.py выполнен; git diff --check без замечаний. guard PLAN проверяется с итоговым status: ready.
- Полный набор tests/ не запускался, слияний и публикаций не было.

## Риски
AC-8 (живые окна, конкуренция и SIGTERM) по SPEC выполняет сессия Оператора на приёмке; разработчик не приписывает себе этот результат. AC-9 проверяет ревьювер. Локально проверены автоматизированные AC-1–7 и неизменность прежних узлов. Настоящий замер всего репозитория в объём задачи не входит.

## Предложения системе
