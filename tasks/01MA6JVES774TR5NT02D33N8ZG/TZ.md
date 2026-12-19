---
task: 01MA6JVES774TR5NT02D33N8ZG
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: С3.1. Проверка исполнимости требования до запуска

# С3.1. Проверка исполнимости требования до запуска

Решение Оператора 18.12.2026. Дать видимую подсказку при заведении задачи artel до оплаты первого шага. Пин c37b4afaa47dd95b4943924555c338eccf22c758. Основание — регламент сверки технических требований и предварительного опыта, действующий маршрут С1. Диагностика дополняет существующий порядок. Она не даёт прав и не одобряет постановку.

1. В уже существующей проверке ТЗ при new обозначить проверенный источник и SHA, форму маршрута и основание, требование, исполнителя и полномочия, применимость предварительного опыта и актуальность предоставленного SHA доказательства. Отделять сведения от предмета ручной сверки. Определить в SPEC однозначный минимальный способ добровольно указать факты, включая ссылку на требование и доказательство. Не требовать заполнения от всех задач. Не определять смысл свободной прозы догадками, не читать произвольные файлы или внешние адреса и не исполнять данные. Не выводить секреты или содержимое ТЗ.
2. Для актуальности сопоставлять полные идентификаторы одного и того же вида. Отличать SHA дерева, проверяемого tz_check, и проверенный пин исполнения. Не заменять один другим. Само совпадение SHA не доказывает полномочий и полноты опыта. Показать устаревшее, непроверенное, явно неприменимое и требующее отдельного решения. Техническая возможность не подтверждает права аналитика на пробную правку. Если основание неизвестно, назвать конкретный предмет проверки. Сохранить работоспособность при отсутствии данных.
3. Переиспользовать результат проверки дерева и решение plan_route, разделить проверку текста и формы маршрута. Сохранить порядок и точные основания отказов. Если отказ уже произошёл, дополнительный вывод не требуется. Не превращать подсказки в warnings, marks или refusals, не менять старый журнал. Режим --strict-tz обязан отклонять все прежние предупреждения. Не открывать дерево дополнительно для ТЗ без ссылок и кандидатов. Сохранить прочие проекты, канарейки, отсутствие ТЗ, возврат и все прежние побочные эффекты. Не вводить новых гейтов и не менять полномочия.
4. Синтетически покрыть запрет прямой защищённой зоны, только приложение, смешанный допустимый случай, актуальный, устаревший и отсутствующий SHA, неизвестность либо отсутствие прав, неприменимость опыта, ошибки входа и оба режима строгости. Отказ до выдачи ID, записи в БД, создания ветки и ссылки на артефакты должен сохраняться. Изолированные имитации, без рабочих записей и вызовов моделей.

Зоны: orchestrator/tz_check.py, orchestrator/catalog.py, tests/test_tz_check.py, tests/test_catalog_tz_path_check.py
Только чтение: orchestrator/plan_route.py, docs/operator-session.md, orchestrator/artel.py, scripts/ci_suite_parts.py, tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py, tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py, tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py, tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py, tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py, tests/test_analyst_role.py

Проверка кода на пине. В catalog на строках 256–279 содержательная проверка может отказать до вычисления формы. На строках 974–990 проверка текста и формы раздельны и предшествуют выдаче ID. В tz_check на строках 223–249 результат иногда отсутствует, а SHA берётся из открытого дерева. В новых регрессиях единственный ответственный test_author. Для вывода и чистых примеров добавить методы существующего HeaderTest в tests/test_tz_check.py, для интеграции и отсутствия побочных эффектов добавить методы CmdNewRefusesBeforeSideEffectsTest в tests/test_catalog_tz_path_check.py с его изолированной базой. Импорты только внутри методов. Ранее закреплённое не трогать, неизменённые свойства подтверждать ссылкой. Разработчику только непокрытые свойства. Если потребуется иной маршрут или несовместимое изменение, вопрос Оператору.

Уточнение по результату опыта. В ТЗ без данных для текущей сверки и без новых явных полей сохранить молчание проверки, прежний вывод и отсутствие открытия дерева. Для непустой успешной сводки или явного запроса подсказки использовать отдельное обозначение «Исполнимость», не выдавать её за прежний результат проверки ТЗ. Отсутствие SHA при наличии других полей отличается от отсутствия всех сведений. Согласовать в SPEC минимальные различимые фрагменты вывода, включая привязку вида SHA к его статусу, и контрпример с переставленными статусами. Доказать совместимость с каждым названным ниже методом. Не менять эти тесты. В случае необходимости иных изменений остановиться и запросить решение. Использованный в пробе зашитый SHA — подстановка для модели, в реализации не допустим.

## D1. Доказательство до запуска, 19.12.2026

Исполнитель — сессия при Операторе по его явному разрешению. Общий путь — catalog.cmd_new после существующей проверки текста и формы, до выдачи ID. Два изолированных клона одного проверенного пина c37b4afaa47dd95b4943924555c338eccf22c758, локальные origin, временный HOME, без изменения рабочей БД. База без правок, проба с одним незакоммиченным диффом ниже. Состав git diff и ссылки сверены до и после частей. Проверялось влияние добавочного вывода и чтения добровольного SHA на существующие проверки. Проба не реализует всю задачу, не подтверждает полноту доказательства пользователя, не принимает решение о полномочиях.

Точный дифф пробы для git apply в изолированной копии
```diff
--- a/orchestrator/catalog.py
+++ b/orchestrator/catalog.py
@@ -985,6 +985,12 @@
             route_available=False)
         if decision["refusal"] is not None:
             sys.exit(decision["refusal"])
+        if target == "artel" and not canary:
+            proof = re.findall(r"(?m)^D1-SHA: ([0-9a-f]{40})$", tz_raw)
+            known = len(proof) == 1
+            current = known and proof[0] == "c37b4afaa47dd95b4943924555c338eccf22c758"
+            status = ("SHA совпадает" if current else "SHA устарел" if known else "не проверено")
+            print("проверка ТЗ", decision["form"], "права проверить вручную", status)
     task_id = idgen.new_task_id()
     # Имя ветки по шаблону — до ссылки документов и строки БД (SPEC
     # 01M5WDB7F14SQ30QVWJY2XYBG2, требование 2): отказ не оставляет следов.
```

Команды на обеих версиях. Python из venv проекта, PYTHONPATH=корень соответствующей копии, PYTHONDONTWRITEBYTECODE=1. Части i от 1 до 4 по спискам select(корень,i,4) из scripts/ci_suite_parts.py, по одному файлу на строку. До прогона python -m pytest -q -p no:cacheprovider --collect-only tests/ и сбор тем же способом @partI.txt для каждой части. Запуск каждой части последовательно через python orchestrator/artel.py suite-lock --reason «С3.1 версия и часть» -- с переходом в соответствующую копию и командой python -m pytest @partI.txt -q -n 8 --dist worksteal -p no:cacheprovider -p timeout -p xdist -o timeout=120 --junitxml=partI.xml. Сверены ID с кратностью между полным сбором, суммой частей и фактическими testcase JUnit для каждого дерева, затем между деревьями. Везде 12444 ID с кратностью, 2665 + 3406 + 3217 + 3156. Все части завершены. Иной порядок и взаимодействие тестов между частями в едином запуске не проверены.

База
Часть 1 — 2663 passed, 2 skipped, 1643 subtests passed in 246.54s (0:04:06)
Часть 2 — 3406 passed, 3479 subtests passed in 352.99s (0:05:52)
Часть 3 — 3 failed, 3212 passed, 2 skipped, 1565 subtests passed in 362.47s (0:06:02)
Часть 4 — 3155 passed, 1 skipped, 2076 subtests passed in 246.67s (0:04:06)

Проба
Часть 1 — 10 failed, 2658 passed, 2 skipped, 1638 subtests passed in 316.28s (0:05:16)
Часть 2 — 3406 passed, 3479 subtests passed in 537.66s (0:08:57)
Часть 3 — 3 failed, 3212 passed, 2 skipped, 1566 subtests passed in 437.15s (0:07:17)
Часть 4 — 1 failed, 3154 passed, 1 skipped, 2075 subtests passed in 276.49s (0:04:36)

Падения на обеих версиях, иных падений только на базе нет
- `tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py::ObservationRecordTest::test_ac1_helper_assertion_flag_is_not_applicable`
- `tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py::OutcomeLocationTest::test_ac1_outcome_carries_relative_assertion_location`
- `tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_two_sided_observation.py::OutcomeLocationTest::test_ac1_relative_location_on_colliding_seed`
Во вложенных запусках ImportError при сборе. Дополнительная проверка трёх ID командой python -m pytest -p no:xdist -p no:cacheprovider -q с этими тремя адресами на том же пине. При PYTHONPATH с корнем копии на базе 3 падения. Без PYTHONPATH на базе и с пробной правкой по 3 пройдено, по 22 подслучая. Это ограничение окружения, исходная краснота остаётся в полном результате.

Только проба. Семь методов tz_check дают неожиданный фрагмент «проверка ТЗ» при лишней печати. Восьмой метод CmdNewTzTest читает ID с начала stdout и при лишней строке получает KeyError. Сохранить первый вывод с ID для обычного ТЗ. Это несовместимость пробы, требуется сохранить прежнее поведение для всех этих входов.
- `tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::CallersTest::test_ac7_names_at_or_below_labels_are_not_candidates`
- `tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::CallersTest::test_ac7_paths_in_backticks_are_neither_candidates_nor_near_names`
- `tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::NoGitArtelTest::test_ac12_plain_tz_with_unavailable_artel_tree_is_silent`
- `tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::RefsTest::test_ac1_host_and_branch_texts_are_not_refs`
- `tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::RefsTest::test_ac3_bare_file_name_refs`
- `tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::RefsTest::test_ac4_name_near_ref_checked_in_window`
- `tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::TreeTest::test_ac12_plain_tz_output_unchanged`
- `tests/test_analyst_role.py::CmdNewTzTest::test_tz_flag_creates_a_guard_valid_artifact`
Подслучаи внутри этих методов в отчёте pytest
SUBFAILED(label="'Зоны:'") tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::CallersTest::test_ac7_names_at_or_below_labels_are_not_candidates
SUBFAILED(label="'Не входит:'") tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::CallersTest::test_ac7_names_at_or_below_labels_are_not_candidates
SUBFAILED(label="'Только чтение (не менять):'") tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::CallersTest::test_ac7_names_at_or_below_labels_are_not_candidates
SUBFAILED(label="'Приложением:'") tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::CallersTest::test_ac7_names_at_or_below_labels_are_not_candidates
SUBFAILED(target="'artel'") tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py::TreeTest::test_ac12_plain_tz_output_unchanged

Одинаковые пропуски на обеих версиях, эти свойства не доказаны
- `tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::DoctorStartPrecisionTest::test_ac1_doctor_does_not_name_cycle_started_after_pin_with_proc` — точный источник /proc есть только на Linux
- `tests/test_01m3yqb4kmady0bet5n8279n6b_start_precision.py::PinUpdateStartPrecisionTest::test_ac1_cycle_started_after_shift_is_not_named_with_proc` — точный источник /proc есть только на Linux
- `tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[both]` — в реестре forge нет хостинга без job_test_report
- `tests/test_01m6ezxvfgxc6wbda9qjesazrw_hosting_registry.py::test_ac15_full_suite_check_without_ci_module[ci]` — в реестре forge нет хостинга без job_test_report
- `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py::test_ac17_real_docker_compose_run` — настоящий Docker недоступен: Docker не отвечает, образа нет в локальном кэше или выставлена CI

Отдельный частичный опыт, не замена полного. В изолированной копии того же пина в диффе пробы дополнительное условие (tz_check_detail or re.search(r"(?m)^D1-SHA:", tz_raw)), вывод «Исполнимость:», совпадение только при единственной строке с маркером и одном валидном значении. Без PYTHONPATH команда python -m pytest -p no:xdist -p no:cacheprovider -q tests/test_01m598ky8v2p2grd5q67drazna_tz_check.py дала 19 пройденных и 19 подслучаев. Та же команда с адресом tests/test_analyst_role.py::CmdNewTzTest::test_tz_flag_creates_a_guard_valid_artifact дала 1 passed. Вызов cmd_new на изолированном дублёре с остановкой до выдачи ID подтвердил молчание при отсутствии сведений, различение текущего, устаревшего и повторного маркера. Такой путь не требует изменения прежних проверок. Полный набор на этом уточнённом варианте не запускался. Сдаваемый код проверяется отдельно.
