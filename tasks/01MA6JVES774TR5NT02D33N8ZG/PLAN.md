---
task: 01MA6JVES774TR5NT02D33N8ZG
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: С3.1. Проверка исполнимости требования до запуска

## Подход

Добавить в tz_check две чистые публичные функции: строгий разбор одной физической строки JSON и форматирование отдельной подсказки по готовым фактам и контексту. Ошибочный объект отбрасывается целиком; содержимое указанных строк не читается и не выводится. Сверки дерева и пина независимы, полномочия и полнота D1 остаются предметом ручной проверки.

В catalog сохранить SHA единственного результата tz_check.check отдельно от текста старой сводки. После прежних отказных проверок и готового plan_route вывести подсказку перед выдачей ID. Пин наблюдать по HEAD каталога исполняемого кода, без подстановки дерева проверки и без зашитого SHA. Отсутствие источника означает непроверенность.

## Шаги

1. Реализовать feasibility_facts и feasibility_lines в orchestrator/tz_check.py: валидация, условия вывода, независимые SHA, заявленные сведения и ручная сверка.
2. Подключить в orchestrator/catalog.py после существующих проверок до ID; переиспользовать отчёт и решение формы, сохранить прежний журнал и строгость.
3. Выполнить закреплённые малые тесты AC-1–AC-5, сценарии AC-6/7, планку и существующие проверки совместимости AC-8. Обновить карту кода и проверить артефакт guard.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 2, 3 |
| 2 | 1, 3 |
| 3 | 1, 2, 3 |
| 4 | 1, 3 |
| 5 | 2, 3 |
| 6 | 3 |

## Влияние на систему

Меняются только два модуля реализации и сгенерированная docs/codebase-map.md. Новых отказов, warnings/marks, изменений полномочий, гейтов, лимитов, схемы БД нет. Порядок прежних отказов и detail журнала сохраняются; планка и старые тесты не меняются. Откат — возврат двух модулей и регенерация карты.

Новые постоянные свойства уже удерживают пять методов HeaderTest и два метода CmdNewRefusesBeforeSideEffectsTest из SPEC. Дополнительных тестовых правок разработчика не требуется: дублирование запрещено требованием 6. Дополнительные проверки и код вне закреплённых методов не добавляются. HEAD начала шага: 2308d05ee09d441f952b3a739f019c73200a2782; исходная база SPEC: 0e78abe769842ee0c530d7d3bac72590e3b88217. Состояние in_dev подтверждено командой show до записи документов; REVIEW.md отсутствует.

## Риски

Истинный Report с пустыми находками не должен включать вывод, но обязан сохранить SHA для явного запроса. Исполняемый пин и дерево ТЗ могут различаться. Неизвестные сведения не должны становиться разрешением или установленным запретом. Эти границы проверяют закреплённые AC-2–AC-7.

## Предложения системе

## Проверки и свидетельство AC-8

Первая проверка сдаваемой реализации:
`python3 -m pytest tests/test_tz_check.py tests/test_catalog_tz_path_check.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short`
— **24 passed, 717 subtests passed in 2.86s**, выход 0. Закреплённые тесты не изменены, пять малых методов AC-1–5 и два сценария AC-6/7 зелёные.

Все восемь наблюдений ниже подтверждены без изменения тестов:
`python3 -m pytest tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py tests/test_analyst_role.py::CmdNewTzTest -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short`
— **23 passed, 19 subtests passed in 35.59s**, выход 0, без пропусков.

| Метод | Сохраняемое наблюдение |
|---|---|
| CallersTest::test_ac7_names_at_or_below_labels_are_not_candidates | Границы четырёх меток, отсутствие вывода |
| CallersTest::test_ac7_paths_in_backticks_are_neither_candidates_nor_near_names | Пути не кандидаты, пустой отчёт молчит |
| NoGitArtelTest::test_ac12_plain_tz_with_unavailable_artel_tree_is_silent | Обычный текст не открывает дерево |
| RefsTest::test_ac1_host_and_branch_texts_are_not_refs | Адреса без расширений не ссылки |
| RefsTest::test_ac3_bare_file_name_refs | Прежние исходы однозначности/отсутствия |
| RefsTest::test_ac4_name_near_ref_checked_in_window | Прежние окна и предупреждения |
| TreeTest::test_ac12_plain_tz_output_unchanged | Молчание обычного текста, дословный отказ пути |
| CmdNewTzTest::test_tz_flag_creates_a_guard_valid_artifact | stdout начинается с ID, прежний документ |

Первые семь методов — tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py, последний — tests/test_analyst_role.py. Дополнительные 11 методов AC-8 перечислены в закреплённой разовой планке test_ac8_existing_compatibility.py; штатный прогон подтвердил все 19 методов без изменения ожиданий:
`python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA6JVES774TR5NT02D33N8ZG`
— **1 passed in 7.88s**, выход pytest 0, все 19 вложенных проверок успешны и без пропусков. Выкладку планки выполнил и убрал пульт.

### Исходы D1, которые этот выборочный прогон не переопределяет

По доставленному SPEC опыт D1 на пине c37b4afaa47dd95b4943924555c338eccf22c758 имел три одинаковых падения на базе и пробе: tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py::ObservationRecordTest::test_ac1_helper_assertion_flag_is_not_applicable, OutcomeLocationTest::test_ac1_outcome_carries_relative_assertion_location, OutcomeLocationTest::test_ac1_relative_location_on_colliding_seed. Причина — ImportError вложенного сбора при заданном PYTHONPATH. Эти методы здесь не перезапускались; выборочное подтверждение совместимости не объявляется устранением средовых падений полного D1.

Пять пропусков на обеих версиях D1: DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc и PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc (tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py) требуют Linux /proc; tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both] и [ci] требуют хостинг без job_test_report; tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run требует настоящий Docker. Это исходы доставленного D1, не новые результаты текущего дерева и не доказанные этим шагом свойства.

Полный набор и полный D1 разработчиком не запускаются; штатные CI и приёмка проверяют сдаваемое дерево. Проверенные ниже исходы ограничены названными модулями и планкой.

### Сдаваемые изменения

Все три шага завершены. orchestrator/tz_check.py:83 — разбор фактов, :127 — чистая подсказка. orchestrator/catalog.py:256 — возврат сводки и SHA независимо от пустоты находок, :280 — наблюдение пина с ограничением ожидания git и обработкой недоступности, :1003 — вывод перед ID после готового решения формы. Входы не меняются; новый вывод не входит в Report и старую запись журнала.

`python3 scripts/codebase_map.py` выполнен, выход 0. В diff только два модуля реализации и карта; tests/ и документы закреплённой планки не менялись. `git diff --check` не обнаружил нарушений. Коммит и мерж разработчик не выполнял; реализация остаётся в worktree для штатного автокоммита пульта.

Содержимое проверенных модулей (SHA256; незакоммиченные изменения поверх HEAD начала шага):

- `orchestrator/catalog.py`: `d52e14eb63f65bfaf9dfc46f228fd6b3fb2f2b205c67506d4ab711524c50ef01`.
- `orchestrator/tz_check.py`: `85f7fe0ce71b615be1d5f8205bd906c7add1564fe12fe84de710deffa947f73d`.

Валидация артефакта: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA6JVES774TR5NT02D33N8ZG/PLAN.md` — GUARD: ок (1 файлов), выход 0.
