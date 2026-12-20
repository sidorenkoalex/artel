---
task: 01MA86NQ8X24P0MBWG39B4HA7R
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Принадлежность рабочей копии ожидаемому клону и точная ветка

## Подход

Ввести в workspace единое решение о принадлежности копии: регистрация в ожидаемом клоне, собственный корень, общий Git-каталог, обратная связь регистрации и полная символическая ссылка ветки. Конечный симлинк не считать обычным псевдонимом родительского пути. Ошибку чтения сохранять как untrusted с причиной, без повторного решения в пределах снимка. Обычный on_task_branch сохраняет тип результата True/False/None.

Ручная приёмка получает два снимка, разделённых существующей подтяжкой. Чистое acceptance_copy_decision выбирает pull/suite/skip/refuse; оба разрешённых обработчика FSM используют это правило. Исторические подмены on_task_branch должны сохранять прежние исходы без независимого чтения Git в обход подмены. Прежний manual-отказ остаётся раньше первого снимка, отказ PLAN и NOT_STARTED — раньше обработки accept_red.

ANSWER-4 закрыл вопрос о корне: требуется подтверждать собственные корни обеих сторон, включая ожидаемый клон. Добавляется чтение --show-toplevel клона со сравнением разрешённых путей, без проверки буквального значения настройки Git. Закреплённые тесты неизменны. ANSWER-5 закрыл оставшийся блокер: Оператор выполнил amend-tests двух операций с CODE_ROOT и подтвердил успешную планку на текущем HEAD. Это описание завершения по ANSWER-5; текущий возврат по ANSWER-6 исправляет R1-F1 в workspace.py. Повышение бюджета и смена merge_after не запрашиваются.

## Шаги

1. Получить через ANSWER подтверждённую выписку действующего лока, сверить её с HEAD и базой, десятью разрешёнными адаптациями и покрытием test_author. Новые дублирующие тесты не добавлять.
2. Реализовать classify_copy и обычный контракт в orchestrator/workspace.py; сохранить registered_paths и общие средства регистрации для остальных потребителей.
3. Реализовать чистое acceptance_copy_decision и подключить два снимка только в orchestrator/fsm.py::_approve_acceptance и orchestrator/fsm.py::_acceptance_full_suite_ok. Адресно сверить шесть потребителей из SPEC, заполнить таблицу их фактических реакций и каналов диагностики.
4. Адаптировать только согласованную подготовку: один случай test_auto_cycle, четыре test_review_freshness, один developer test_review_package. Подготовить одно приложение PLAN для четырёх случаев test_invariants, без прямой правки защищённого файла. Сохранить имена, утверждения, вызовы и количество подслучаев.
5. Выполнить адресные тесты затронутых модулей с timeout=120 и планку только через plank-run. На собственной временной копии подтвердить применимость, наложение, обратимость приложения и адресный прогон дерева с приложением. Внести SHA, дайджесты, команды и результаты в PLAN; регенерировать карту, проверить guard и завершить ready после устранения блокера. Полный набор оставляется CI и гейту приёмки; будущий результат CI не объявляется доказанным.

## Покрытие требований

| Требование SPEC | Шаг |
|---|---|
| 1 — обычный публичный контракт | 2, 5 |
| 2 — регистрация, корень, общий каталог, точная ветка и псевдонимы | 2, 5 |
| 3 — одно решение на снимок, чистое правило, совместимость подмен | 2, 3, 5 |
| 4 — отказ до и после подтяжки, утрата своей копии/ветки | 3, 5 |
| 5 — дерево PLAN и прежние штатные исходы | 3, 5 |
| 6 — чтение без ремонта и сохранность данных | 2, 3, 5 |
| 7 — ограничение зон и сверка шести потребителей | 2, 3, 5 |
| 8 — сохранение закреплённых проверок test_author | 1, 5 |
| 9 — десять адаптаций без смены проверок | 1, 4, 5 |
| 10 — приложение инвариантов и свидетельства дерева | 4, 5; AC-18 после verifying |

## Влияние на систему

Прежнее правило on_task_branch смешивает отсутствие регистрации и ошибку Git с первым запуском. Новое правило разрешает None только для действительно отсутствующей копии; существующая недостоверная копия даёт False. Это затрагивает запуск роли и гейты, поэтому изменение поставляется вместе с разрешёнными адаптациями десяти стендов. Прежние проверки счётчиков, свежести вердикта и состава review-пакета сохраняются. Лимиты и утверждения тестов не ослабляются.

Изменяемое действие Оператора — approve из acceptance: недостоверность и утрата уже подтверждённой своей копии больше не становятся пропуском набора. Правило и границы заданы SPEC, требованиями 3–5, ANSWER-1 и ANSWER-2; фактическое соответствие проверяют закреплённые AC-3–AC-10, AC-14, AC-15 и содержательное ревью AC-16. Маршрут разработчика остаётся заданным coding-standards, разделами «Дополнительная проверка: сначала состав закрепления» и «Тесты»: изменять закреплённое без решения нельзя, полный набор в этом шаге не запускается.

Откат будущей реализации — отмена кодового изменения и согласованного приложения единым откатом поставки. Защищённый файл меняется только приложением PLAN; изменение кода и согласованной подготовки образует одну поставку.

## Сверка версий и закрепления

Ниже сохранена история первых шагов. Действующая версия лока и итог сдачи приведены в разделе «Завершение по ANSWER-5»; прежние отказы не являются текущими блокерами.

ANSWER-3 подтвердил действующий лок 6aaab86bc8456dee649c71f86b793941e7722d77, HEAD 9f812e499874e35502bd22732fa979218e9ae7d8, базу 890d1cae087a2910ffb4c17349dd2c9a23915ad8. Пульт show вновь подтвердил in_dev и назначенную ветку; рабочее дерево до правок чистое. Десять разрешённых адаптаций не закреплены. Целых файлов нет; long_lived_module_code.sha256.txt отсутствует, принятых строк вне функций нет. Полный перечень закреплённых функций и сумм (источник ANSWER-3, применимость подтверждена для этой головы):

2e5096f47c348f97434f08d99441e1569e08d8f836492cda6cbfe141703f8a03  tests/test_fsm.py::test_ac10_other_after_pull
53623c6e40bb8a99c8b5e183aed632994be376ff6727558bccdefab4de31deed  tests/test_fsm.py::test_ac14_copy_decision
bfc1cf43ff9549049354e9e37587ab6b1e687cf663386da42fbb04a3a7cc2e97  tests/test_fsm.py::test_ac15_manual_refusal_precedes_untrusted_copy
8638106d60dc7228fc7c76ae561785e045ef3302de16dee6c83a8656e301bf66  tests/test_fsm.py::test_ac3_untrusted_before_pull
572c186633aeb14993d230b2ddfd6a3c4e8f2a330819c0cc11c6b44101738183  tests/test_fsm.py::test_ac4_untrusted_after_pull
ea37fe6b72fff997a44101077d48da213a2b76f891dda52c644a01578d4f0d7b  tests/test_fsm.py::test_ac5_lost_own_copy
6dc70fb9b088d41c476dbab56b82901af18a56417365f6da8b7000f2aef454c9  tests/test_fsm.py::test_ac6_lost_own_branch
382295a41e48c0af16dd0ab5971f2f96d9bbfda50cd9f38405c2ccde92028bda  tests/test_fsm.py::test_ac7_own_after_pull
f2c1e68c7316820e129eefa72e57b67cc8ee7d66e94326213cab5e28fccd55e0  tests/test_fsm.py::test_ac8_plan_refusal_with_accept_red
272b10215baa6023b8700a9c0f2c2067f897ea2296388dbc491ff948bfd81dd9  tests/test_fsm.py::test_ac9_absent_after_pull
0f24145844be62bf36bd1fd058d00df2ebf114877b38ba2095e2ec70106307b7  tests/test_workspace.py::OnTaskBranchTest::test_ac1_membership_and_exact_branch
33bae6d51111f67d1f0697255b4e992bd6b60614d525c2f853f1111c5d7c4d8c  tests/test_workspace.py::OnTaskBranchTest::test_ac1_read_failures_and_strict_kinds
aee102a3f32ae5beff0e5e08ba6ca663ed7af52d8c18ff06d48644957f605e78  tests/test_workspace.py::OnTaskBranchTest::test_ac1_registration_and_object_preservation
e3a6e5dc1fbad72ee0e83e8de12895935fb4228fc69b06e2567534e536c59052  tests/test_workspace.py::OnTaskBranchTest::test_ac2_parent_alias_preserves_ownership

Закреплённые tests/test_workspace.py и tests/test_fsm.py остаются без правок; новые тесты не добавляются: свойства реализации покрыты этими 14 функциями и прежними проверками. Подготовка меняется только в трёх других модулях и приложении инвариантов. В текущем возврате все 14 сумм проверены повторно и совпали; тестовые файлы не менялись.

## Сверка потребителей (AC-11/16)

Адреса сохранены по базе SPEC; код пяти неизменяемых мест не правился. Диагностика обычного контракта остаётся прежней, подробную причину нового строгого результата получает ручная приёмка.

| Адрес базы | True / False / None и граница работы | Диагностика и журнал |
|---|---|---|
| orchestrator/runner.py:599 | True продолжает запуск; False останавливает до агента; None допускает штатный ensure в role_cwd | Печать run отклонён; журнал run отклонён: чужая ветка worktree |
| orchestrator/fsm.py:1761 | True подтверждает own; настоящий False различается как other/untrusted одним classify_copy; None означает absent. Подставленный False сохраняет other и пропуск. Начальное untrusted отказывает до pull; после pull untrusted и утрата own отказывают, own выбирает suite_tree, прочие штатные пары дают пропуск | Обе разрешённые функции действительно вызывают acceptance_copy_decision. Причина отказа одинакова в печати и approve отклонён; прежний именованный пропуск сохранён |
| orchestrator/fsm_autogate.py:482 | Только True допускает дерево полного набора; False и None дают отказ автогейта | Возвращает причину «автогейт: полный набор tests/ не проверен — worktree задачи не заведён»; внешний обработчик автогейта сохраняет вывод/журнал |
| orchestrator/advance_gates/acceptance.py:895 | После ensure False отказывает до планки и дерева; True и None продолжают прежний маршрут | ACCEPTANCE_CODE_COPY_REFUSAL_ACTION в журнале; печать переход отклонён и подсказка workspace/advance |
| orchestrator/advance_gates/tests_writing.py:434 | После успешного ensure False даёт отказ подготовки; True и None не добавляют ошибки | GateRefusal с CODE_COPY_REFUSAL_ACTION, причиной и подсказкой передаётся общему исполнителю гейтов |
| orchestrator/advance_gates/tests_writing.py:770 | Только True разрешает сбор долгоживущих файлов; False и None добавляют ошибку, не дают собрать файлы | errors передаются _long_lived_refusal; общий исполнитель гейтов печатает и журналирует отказ |

Совместимость подмен реализована acceptance_copy_snapshot: настоящий on_task_branch и строгий снимок используют один classify_copy; при замене обычного API вызывается именно замена и её готовый bool/None переводится в класс, без нового чтения Git. Это явная граница совместимости, без исследования внутренностей mock. Обработчики не повторяют ошибочное решение. Новые AC-3/4 подтвердили однократные ошибки до/после pull; AC-15 подтвердил прежний приоритет manual.

## Десять адаптаций (AC-12/17)

Версия до: база 890d1cae087a2910ffb4c17349dd2c9a23915ad8 и HEAD 9f812e499874e35502bd22732fa979218e9ae7d8 имеют одинаковые четыре адаптируемых модуля. Версия после: текущий незакоммиченный diff от HEAD, SHA256 04e7de36d119d2a6dec95b3ee589b15ca8313b7bd46779378797a69a3dfbd35c; дерево кода cd83e424c0dec1aa809214abeabd8ffa70299404, с приложением 6ecd95efd5217c75b90694951ad11a7f80712756. Код коммитит пульт после шага; эти SHA деревьев относятся к собственному временному репозиторию проверки, не к опубликованному коммиту задачи.

Девять случаев получают локальный зарегистрированный worktree на своей orphan-ветке. Подмена только границы ввода-вывода направляет обязательные чтения принадлежности в настоящий Git стенда. Сами on_task_branch/classify_copy не подменяются. В review_package каталог возникает при первом штатном ensure. Имена, утверждения, ожидаемые литералы, прежние проверяемые вызовы и набор подслучаев сохранены. Новых тестовых функций нет. Дубликатов покрытых свойств не добавлено; защищённые четыре случая поставляются только приложением.

| Случай | Подготовка и сохранённое свойство | Проверка |
|---|---|---|
| tests/test_auto_cycle.py::AutoStopsWhereTheOperatorIsNeededTest::test_review_iterations_are_passed_without_the_operator | Своя копия; acceptance, четыре вызова агента, review_iters=1 | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter | Своя копия только полного цикла; все step и итог (1,1,4) | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_escalation_and_return_do_not_make_the_verdict_fresh | Своя копия; старый вердикт после эскалации не становится свежим | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_every_return_to_dev_requires_a_new_verdict | Своя копия; каждый возврат требует новый вердикт, прежние сообщения сохранены | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_stale_verdict_is_not_passed_by_any_command | Своя копия; все команды и subTest, прежнее исключение kill | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_fresh_verdict_passes_to_acceptance | Своя копия в back_to_review_after_acceptance_reject; approved №2 проводит | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_reviewer_prompt_asks_for_next_iteration | Та же подготовка; iteration: 2 в промпте роли | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_approved_does_not_pass_after_acceptance_reject | Та же подготовка; review и обе строки причины | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_verdict_is_journaled | Та же подготовка; ровно одна запись отказа | pytest дерева с приложением: passed; прямой запуск: OK |
| tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package | Каталог отсутствует до ensure; нет review-пакета, точный список Git-вызовов и перенос PLAN сохранены | pytest дерева с приложением: passed; прямой запуск: OK |

## Проверки

Все pytest-прогоны адресные, с -p no:cacheprovider -p timeout -o timeout=120; полный набор не запускался.

1. python3 -m pytest tests/test_workspace.py tests/test_fsm.py -p no:cacheprovider -p timeout -o timeout=120 -q — 1 failed, 74 passed, 32 subtests passed, 50.22s. Единственный отказ — закреплённый AC-1 root; остальные новые случаи, включая AC-14 (16 вариантов), прошли. Это не зелёная сдача.
2. python3 -m pytest tests/test_auto_cycle.py tests/test_review_freshness.py tests/test_review_package.py -p no:cacheprovider -p timeout -o timeout=120 -q — 221 passed, 31 subtests passed, 17.34s. После сужения границы чтения подготовки повторены все десять адаптаций на итоговом дереве с приложением — 10 passed, 35 subtests passed, 8.91s.
3. Итоговая команда в /private/tmp/artel-4a-delivery-m8cca1ry:

```sh
python3 -m pytest tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter tests/test_auto_cycle.py::AutoStopsWhereTheOperatorIsNeededTest::test_review_iterations_are_passed_without_the_operator tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_fresh_verdict_passes_to_acceptance tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_reviewer_prompt_asks_for_next_iteration tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_approved_does_not_pass_after_acceptance_reject tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_verdict_is_journaled tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package -p no:cacheprovider -p timeout -o timeout=120 -q
```

Прямые запуски (без pytest-подготовки) завершились кодом 0:

```sh
python3 tests/test_auto_cycle.py AutoStopsWhereTheOperatorIsNeededTest.test_review_iterations_are_passed_without_the_operator -v
python3 tests/test_review_freshness.py ReviewFreshnessScenarioTest.test_fresh_verdict_passes_to_acceptance ReviewFreshnessScenarioTest.test_reviewer_prompt_asks_for_next_iteration ReviewFreshnessScenarioTest.test_stale_approved_does_not_pass_after_acceptance_reject ReviewFreshnessScenarioTest.test_stale_verdict_is_journaled -v
python3 tests/test_review_package.py CmdRunReviewPackageTest.test_developer_step_has_no_package -v
python3 tests/test_invariants.py FreshVerdictGuardsAcceptanceTest CountersNeverResetTest.test_no_transition_of_the_full_cycle_resets_a_counter -v
```

Первые три — в рабочем каталоге задачи: 1/4/1 тестов OK (1.091/2.851/0.296s); последний — во временном дереве с приложением: 4 теста OK (4.880s). В инвариантном сценарии commands штатно напечатано предупреждение нечитаемой ссылки синтетического эпика; сценарий успешен.

4. Дополнительная совместимость: команда python3 -m pytest tests/test_approve_acceptance_full_suite.py tests/test_01m46c776szemypbqgpnjn1txy_appendix_gates.py tests/test_suite_lock.py tests/test_01m48wt5x7zc7332drh85vy19d_suite_reuse.py tests/test_acceptance_branch_publication.py tests/test_branch_freshness_gate.py tests/test_long_lived_transitions.py -p no:cacheprovider -p timeout -o timeout=120 -q остановлена после таймаута подготовки git add в первом тесте приложений. 12 passed и 2 subtests подтверждают выполненные проверки, включая прежние исходы approve и подставленный False. Остальные не считаются проверенными. Повтор отказавшей операции не выполнялся.

5. Предварительный черновик приложения: четыре отказа отсутствующего Git в пустом клоне инвариантов устранены инициализацией именно этого временного клона; затем один отказ чтения abbrev-ref unborn-основного клона устранён сужением адаптера только до чтений классификации. Исторические сторонние чтения оставлены прежней песочнице. Итоговые результаты приведены выше; эти ошибки не замаскированы правками проверок.

6. 14/14 сумм закреплённых функций повторно совпали через scripts.guard.long_lived_function_digests; git diff HEAD -- tests/test_workspace.py tests/test_fsm.py tests/test_invariants.py пуст. Карта регенерирована python3 scripts/codebase_map.py; git diff --check чист. Мутационные прогоны новых собственных тестов неприменимы: новые проверки не добавлялись, старые утверждения не менялись.

7. python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA86NQ8X24P0MBWG39B4HA7R test_delivery.py — 3 failed, 0.17s. Вывод _delivery показывает прежний PLAN (вопрос о выписке лока, нет нынешних таблиц/приложения). _pult читает сохранённую ссылку документов, а текущий PLAN попадёт туда штатным чекпоинтом пульта после шага. Это не проверка текущего текста: повтор необходим после сохранения. Планка/помощник не правились, ручной выкладки или публикации документов не было.

## Свидетельство приложения (AC-13)

Единственное приложение ниже меняет tests/test_invariants.py. SHA256 патча cc54e85b41a6a97defc3e99968d552186d39fc2aaf98827f5b05ff5dc2b1d288; исходные байты файла на базе SPEC и HEAD совпадают, SHA256 57075fbdef11984dc5431cab21d75b24fd82cd69084ee4f7b43ba669b133afb9.

Собственная копия /private/tmp/artel-4a-delivery-m8cca1ry получена через git archive HEAD и наложение текущих пяти изменённых файлов кода/подготовки и карты. Архивное дерево HEAD c3ed6ff72cd236384020dacd3211d6742a972330. Дерево текущей поставки без приложения cd83e424c0dec1aa809214abeabd8ffa70299404; после приложения 6ecd95efd5217c75b90694951ad11a7f80712756. После обратного применения — опять cd83e424c0dec1aa809214abeabd8ffa70299404, исходные байты восстановлены. Во временном репозитории создан служебный коммит для проверки чистоты: git status --porcelain пуст до применения и после обратного применения. Настоящие копии задач и пульта не менялись.

Временный патч /private/tmp/artel-4a-invariants.patch содержит ровно байты приложения. Последовательность из корня собственной копии:

```sh
git apply --check /private/tmp/artel-4a-invariants.patch
git apply /private/tmp/artel-4a-invariants.patch
git apply --reverse --check /private/tmp/artel-4a-invariants.patch
git apply --reverse /private/tmp/artel-4a-invariants.patch
git status --porcelain
```

Все команды завершились кодом 0, status пуст; сумма исходного файла совпала. Патч применён повторно для адресных тестов. Локальная проверка не доказывает будущий CI: AC-18 остаётся ревьюверу/Оператору после verifying с заданием, SHA, публикацией applied, ссылкой документов и порядком дайджестов. Будущий результат не заявляется.

## Риски

Принадлежность подтверждается снимком, атомарность против конкурентной подмены вне SPEC. Дерево с защищённым приложением проверяется отдельно, фактический CI подтверждают ревьювер и Оператор после verifying (AC-18).

## Предложения системе

1. Бриф developer не доставляет SHA tests_locked_sha и подтверждение полноты трёх перечней. ANSWER-3 снял блокер; версионированная выписка в пакете роли устранила бы отдельную эскалацию.
2. В предыдущем шаге ls отсутствовал в PATH (127); проверить формирование окружения роли.
3. Разовая планка test_delivery.py:41,61 использует CODE_ROOT / строка при строковом CODE_ROOT помощника Пульта. ANSWER-4 подтверждает TypeError и согласовывает две замены Path(CODE_ROOT) силами Оператора после сохранения кода; на момент ANSWER-4 исходник ещё содержал обе операции. ANSWER-5 подтвердил штатное исправление и успешный прогон. Проверять разовую планку с настоящим помощником перед закреплением.
4. Дополнительный прогон совместимости остановлен после timeout=120 в AutogateAppendixTest.test_ac1_autogate_green_with_plan_appendix: ожидание subprocess на git add в подготовке (зерно 651189180), до проверяемого поведения. Итог 1 failed, 12 passed, 2 subtests, 130.64s; прерван Ctrl-C, повтор этой операции не выполнялся.
5. plank-run читает PLAN через _pult.artifact_text из ссылки документов: в текущем шаге получен прежний PLAN с вопросом о локе, хотя новый файл уже записан в каталог документов. Все три разовых проверки отказали по старому тексту. Нужен штатный режим проверки несохранённого PLAN либо явная подсказка о проверке после чекпоинта. Для адресного дерева с приложением также использован временный репозиторий; предложить адресный режим suite-run с приложениями.

## Приложение: подготовка инвариантов

```diff
diff --git a/tests/test_invariants.py b/tests/test_invariants.py
--- a/tests/test_invariants.py
+++ b/tests/test_invariants.py
@@ -1148,6 +1148,10 @@
     tests/test_review_freshness.py.
     """
 
+    def setUp(self):
+        super().setUp()
+        _registered_task_fixture(self)
+
     def test_every_return_to_dev_requires_a_new_verdict(self):
         """Требование 2.2: путь SPEC → ревью → приёмка → возврат → ревью."""
         self.write_spec("ready")
@@ -1689,6 +1693,8 @@
         patcher = patch_sleep(runner, lambda _: None)
         patcher.start()
         self.addCleanup(patcher.stop)
+        if self._testMethodName == "test_no_transition_of_the_full_cycle_resets_a_counter":
+            _registered_task_fixture(self)
 
     def counters(self) -> dict:
         row = self.task_row()
@@ -2723,6 +2729,38 @@
             f"{clean_violations}")
 
 
+def _registered_task_fixture(case):
+    """Только согласованный сценарий получает настоящую копию своего клона."""
+    from orchestrator import workspace as ws
+    from tests.sandbox import stand_git
+    from subprocess import CompletedProcess
+
+    clone = ws.repo(config.DEFAULT_TARGET)
+    wt = ws.path(case.TASK, config.DEFAULT_TARGET)
+    branch = case.task_row()["branch"]
+    assert clone.parent.parent.resolve() == config.PROJECTS.resolve()
+    assert wt.parent.parent == clone.parent and not wt.exists()
+    if not (clone / ".git" / "HEAD").is_file():
+        stand_git(clone, "init", "-q", "-b", config.MAIN_BRANCH)
+    stand_git(clone, "worktree", "add", "-q", "--orphan", "-b", branch, str(wt))
+    previous = gitcmd.in_repo
+
+    def read(root, *args, **kwargs):
+        if root in (clone, wt) and args in (
+            ("worktree", "list", "--porcelain"),
+            ("symbolic-ref", "-q", "HEAD"),
+            ("rev-parse", "--path-format=absolute", "--show-toplevel"),
+            ("rev-parse", "--path-format=absolute", "--git-common-dir"),
+            ("rev-parse", "--path-format=absolute", "--absolute-git-dir"),
+        ):
+            return CompletedProcess(args, 0, stand_git(root, *args), "")
+        return previous(root, *args, **kwargs)
+
+    source = mock.patch.object(gitcmd, "in_repo", read)
+    source.start()
+    case.addCleanup(source.stop)
+
+
 if __name__ == "__main__":
     unittest.main()
 
```

## История исследования AC-1 до ANSWER-4

Среда: macOS, Git 2.50.1 (Apple Git-155), Python 3.13.12. Неизменённый закреплённый тест — HEAD 9f812e499874e35502bd22732fa979218e9ae7d8, лок выше. Опыт не читает настоящие копии и не использует origin/сеть:

```python
import subprocess
import tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(prefix="artel-4a-root-", dir="/private/tmp") as name:
    root = Path(name)
    clone, copy, neighbor = root / "repo", root / "copy", root / "neighbor"
    clone.mkdir()

    def git(where, *args):
        result = subprocess.run(["git", "-C", str(where), *args],
                                capture_output=True, text=True, timeout=10)
        print(args, result.returncode, result.stdout.strip(), result.stderr.strip())
        return result

    git(clone, "init", "-q", "-b", "main")
    git(clone, "worktree", "add", "--orphan", "-b", "task/test", str(copy))
    git(clone, "worktree", "add", "--orphan", "-b", "neighbor", str(neighbor))
    git(copy, "rev-parse", "--show-toplevel")
    git(copy, "config", "core.worktree", str(neighbor))
    git(copy, "rev-parse", "--show-toplevel")
    git(clone, "rev-parse", "--show-toplevel")
    git(copy, "config", "--get", "core.worktree")
```

Все команды вернули 0. Два show-toplevel из copy дали один путь .../copy, из clone — .../neighbor; config --get подтвердил .../neighbor. Опыт показал изменение корня основного клона при неизменном корне кандидата. ANSWER-4 установил, что это действительный отрицательный вход: принадлежность требует достоверности обеих сторон. Прежний вывод о необходимости правки подготовки снят; исправлена проверка корня ожидаемого клона, тест оставлен неизменным.

## Итог проверки артефакта

python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA86NQ8X24P0MBWG39B4HA7R/PLAN.md — код 0, GUARD: ок (1 файлов). git diff --check — код 0. Это результат предыдущего шага. Его вопрос о подготовке AC-1 закрыт ANSWER-4; актуальный блокер и проверки этого возврата приведены ниже.


## Продолжение по ANSWER-4

HEAD a3c01d6cc78f5f47e8b2a522c30f8918f28aa5ca, база 890d1cae087a2910ffb4c17349dd2c9a23915ad8, лок 6aaab86bc8456dee649c71f86b793941e7722d77 подтверждены ANSWER-4; исходное рабочее дерево чистое. Пульт show подтвердил in_dev и назначенную ветку. План этого возврата: подтвердить корень клона; повторить адресные тесты workspace/fsm и адаптаций с приложением; проверить обратимость приложения и guard. Прежние результаты выше — история предыдущего шага.

### Результаты текущего возврата

Исправлена orchestrator/workspace.py:553: собственный корень ожидаемого клона читается тем же _copy_git_path, что и корень кандидата, и сравнивается с clone.resolve(strict=True). Ошибка/иной корень дают untrusted с причиной. Буквальное значение core.worktree не проверяется. Остальные файлы реализации и подготовки не менялись; карта регенерирована. Дополнительных тестов нет: AC-1 уже удерживает это свойство. Сверка через scripts.guard.long_lived_function_digests подтвердила 14/14 сумм ANSWER-3/4.

Версия поставки: HEAD a3c01d6cc78f5f47e8b2a522c30f8918f28aa5ca плюс незакоммиченный diff SHA256 12b7687124b84279f5b3794f383086e512c3e1f37fc3324f3decde519babad37; SHA256 workspace.py 3a53593288f083f39e94c16379d0d92637d4818ba3248ca49aa7e44ead0914e1. База SPEC остаётся 890d1cae087a2910ffb4c17349dd2c9a23915ad8.

Адресные результаты:

- `python3 -m pytest tests/test_workspace.py tests/test_fsm.py -p no:cacheprovider -p timeout -o timeout=120 -q` — 74 passed, 33 subtests passed, 56.30s, код 0. Прежнее падение AC-1 root устранено без изменения теста.
- На дереве с приложением `/private/tmp/artel-4a-answer4-oi16y8ny`: `python3 -m pytest tests/test_auto_cycle.py tests/test_review_freshness.py tests/test_review_package.py tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter -p no:cacheprovider -p timeout -o timeout=120 -q` — 225 passed, 66 subtests passed, 25.42s, код 0.
- Четыре команды прямого запуска из раздела «Проверки» повторены в этой временной копии с приложением: auto — 1 тест OK (1.203s), freshness — 4 OK (2.871s), package — 1 OK (0.259s), invariants — 4 OK (5.502s). Во всех код 0. Прежнее предупреждение о ссылке синтетического эпика не изменило успех сценария.

Разовый опыт корней выполнен только в собственном TemporaryDirectory под /private/tmp, без origin и сети. Подготовка: git init -b main, две git worktree add --orphan для task/check и neighbor; хуки отключены, GIT_CONFIG_NOSYSTEM=1, GIT_CONFIG_GLOBAL=/dev/null, таймаут каждой команды 10 секунд. Подменены только workspace.repo/path на временные адреса, классификатор и Git настоящие. Последовательность: исходное own/True; config core.worktree на neighbor меняет show-toplevel клона при прежнем корне кандидата — untrusted/False с причиной корня клона; --unset восстанавливает own/True. После extensions.worktreeConfig=true отдельный config --worktree core.worktree меняет корень кандидата при прежнем корне клона — untrusted/False с причиной корня копии; --unset восстанавливает own/True. Общий родительский символьный псевдоним для обоих адресов — own/True. Это разовый опыт требований ANSWER-4, не новый постоянный тест и не замена планки.

Приложение неизменно: SHA256 cc54e85b41a6a97defc3e99968d552186d39fc2aaf98827f5b05ff5dc2b1d288. Временная копия получена git archive HEAD с наложением текущих workspace.py и карты; собственный временный Git-коммит сделал её чистым деревом применения. Выполнены git apply --check, git apply, git apply --reverse --check, git apply --reverse (патч передавался через stdin), все код 0. Деревья: исходное 8f43aa4fac20934d2ccf0d931116bb8d4c1f4653 → с приложением c6dd2a20ae5403ee8fcd1b7d74bd1a12f9f9151c → восстановленное 8f43aa4fac20934d2ccf0d931116bb8d4c1f4653. После reverse git status --porcelain пуст; исходные байты test_invariants.py совпали, SHA256 57075fbdef11984dc5431cab21d75b24fd82cd69084ee4f7b43ba669b133afb9. Приложение затем снова наложено только в этой временной копии для указанных проверок. Проверка применимости на исходной базе SPEC из предыдущего шага сохраняется: байты инвариантов не изменились. Будущий CI не заявляется; AC-18 остаётся после verifying.

Известный блокер подтверждён чтением доставленного acceptance_tests/test_delivery.py (SHA256 3709a4c38220c1dbd359bcd4a620a82b3b5fce6fab16dbe4b33c9d3358117c34): строки 41 и 61 по-прежнему делят строковый CODE_ROOT оператором /. Пульт orchestrator/plank_helper.py:36 объявляет CODE_ROOT строкой. Фактический исход 2 failed, 1 passed засвидетельствован ANSWER-4; в этом шаге повтор известного TypeError не выполнялся согласно его порядку. Ни планка, ни помощник, ни лок не правились. Зелёный результат всей планки в этом шаге не заявляется.

Итоговый guard текущего возврата: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA86NQ8X24P0MBWG39B4HA7R/PLAN.md` — код 0, `GUARD: ок (1 файлов)`. `git diff --check` — код 0. Полный набор и мерж не выполнялись.

## Завершение по ANSWER-5

Предыдущая эскалация закрыта ответом Оператора ANSWER-5 от 20.12.2026. Обе замены `CODE_ROOT` на `Path(CODE_ROOT)` в разовой планке выполнила и закрепила сессия Оператора через штатный `amend-tests`; разработчик планку, помощник и перечни не менял. Утверждения тестов сохранены. Дополнительных мандатов или правок кода не потребовалось.

Актуальная поставка — HEAD `b30acd8c157665a23e0e393e1540f8f6e95b0825`, база `890d1cae087a2910ffb4c17349dd2c9a23915ad8`. В начале этого возврата `git status --short` пуст, `git rev-parse HEAD` совпал с ANSWER-5. Команда Пульта `show 01MA86NQ8X24P0MBWG39B4HA7R` подтвердила состояние `in_dev`, проект artel и назначенную ветку. REVIEW.md отсутствует. Код и тесты в этом возврате не менялись, повторная генерация карты не требуется.

Действующий лок по подтверждённой выписке Оператора — `1787cd00d135974428594896d1fc493a6263a240`; он заменяет исторический `6aaab86bc8456dee649c71f86b793941e7722d77`. При выписке ссылка документов совпадала с новым локом. `long_lived.sha256.txt` и созданный Пультом `long_lived_module_code.sha256.txt` пустые (0 байт); целых закреплённых файлов и принятых строк кода вне функций нет. Полный перечень 14 функций выше не изменился. Разработчик повторно сверил доставленный перечень через `scripts.guard.long_lived_function_digests`: 14/14 совпали. Десять адаптаций остаются в согласованном объёме; новых дополнительных проверок нет.

Свидетельство успешной планки переносится из ANSWER-5 с указанием исполнителя: сессия Оператора на указанном HEAD и новом локе выполнила из корня Пульта `python3 orchestrator/artel.py plank-run 01MA86NQ8X24P0MBWG39B4HA7R` — код 0, **3 passed in 0.71s**. Прогон использовал сохранённый PLAN из ссылки документов `1787cd00d135974428594896d1fc493a6263a240`, до настоящего изменения статуса. Это полученный результат Оператора, не новый прогон разработчика и не свидетельство будущего CI.

В отдельной выгрузке того же HEAD сессия Оператора также подтвердила `tests/test_workspace.py::OnTaskBranchTest`: **7 passed, 33 subtests passed in 5.27s** и реальный опыт подмены обоих корней: каждая подмена даёт `untrusted/False` с собственной причиной, исходное состояние и восстановление — `own/True`. Источник — ANSWER-5. Предыдущие адресные прогоны разработчика (74 passed/33 subtests для workspace и FSM; 225 passed/66 subtests для адаптаций с приложением; прямые запуски всех десяти случаев) сохраняют силу для неизменённого кода. Повторять их при изменении только документов оснований нет.

SHA256 `orchestrator/workspace.py` повторно совпал с проверенной версией: `3a53593288f083f39e94c16379d0d92637d4818ba3248ca49aa7e44ead0914e1`. Единственное приложение PLAN также побайтно неизменно: `cc54e85b41a6a97defc3e99968d552186d39fc2aaf98827f5b05ff5dc2b1d288`. Результаты применимости, обратимости и восстановления исходного дерева в разделе продолжения по ANSWER-4 остаются свидетельствами этой поставки.

Все шаги разработки завершены, PLAN переведён в `ready`. Полный набор и мерж в этом шаге не выполнялись. Содержательное ревью AC-16/17 и подтверждение фактически исполненного дерева CI AC-18 остаются последующим этапам; их успех не заявляется.

Проверка артефакта этого возврата: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA86NQ8X24P0MBWG39B4HA7R/PLAN.md` — код 0, `GUARD: ок (1 файлов)`. `git diff --check` — код 0.


## Продолжение по ANSWER-6: R1-F1

Пульт show подтвердил in_dev и назначенную ветку перед записью артефактов.
Текущий HEAD 550346adbbd305228b3932d687005fc57a52a384; рабочее дерево
исходно чистое. Относительно проверенного b30acd8c157665a23e0e393e1540f8f6e95b0825
в реализации и пяти затронутых тестовых модулях, включая инварианты, различий нет.
База SPEC — 890d1cae087a2910ffb4c17349dd2c9a23915ad8.

План возврата: разрешать относительный backlink от admin, сохраняя абсолютный
адрес и строгое сравнение назначения. Выполнить разрешённый ANSWER-6 разовый
опыт до/после на собственном локальном Git: абсолютные/относительные связи,
чужое назначение, оба корня и родительский псевдоним. Затем адресные проверки
workspace/FSM и штатная планка, регенерация карты и guard. Постоянные тесты
и приложение не меняются; дополнительных проверок в tests/ нет.

Изменение восстанавливает прежний контракт действительной своей копии для
штатных относительных связей Git. Граница отказа по конечному назначению,
проверки двух корней, команды и маршрут роли из coding-standards сохраняются.
Откат этой правки — восстановление строки разрешения backlink; остальные
части поставки не затрагиваются. Свидетельство CI из ANSWER-6 относится только
к старому дереву: новое CI и AC-18 проверит сессия Оператора после публикации.


### Исправление и опыт R1-F1

В workspace.py:565 основание разрешения заменено на `(admin / backlink)`.
Path сохраняет абсолютный правый операнд без изменения; относительный
разрешается от admin. Проверки пустоты, strict=True и точного конечного
назначения сохранены. Аналогичных независимых разборов backlink в diff нет.

Разовый опыт ANSWER-6: `python3 /private/tmp/artel-4a-r1f1-check.py before`
и та же команда с `after`, обе rc=0. Скрипт запускается из рабочего каталога,
импортирует его workspace, использует TemporaryDirectory под /private/tmp,
настоящие Git и классификатор; подменены только repo/path на свой стенд.
Подготовка: init -b main, пустой локальный commit, две worktree add, без origin
и сети; hooks отключены, системный/глобальный Git config выключены, каждый
процесс Git ограничен 10 секундами.

До правки: абсолютная связь own/True → repair --relative-paths даёт
untrusted/False → repair --no-relative-paths восстанавливает own/True.
После правки: абсолютная, относительная и относительная через псевдоним
родителя дают own/True. Относительное и абсолютное чужие назначения дают
untrusted/False (Git уже не подтверждает регистрацию); подмена корня клона
и корня копии дают untrusted/False с соответствующими причинами.
Восстановление назначения, обоих корней и абсолютного формата даёт own/True.
Перед/после каждой пары чтений сверены SHA256 всех файлов стенда: совпадают.
Временные репозитории убраны контекстом TemporaryDirectory. Это разовый
опыт, не новая постоянная проверка и не дополнительный сценарий tests/.
Карта регенерирована `python3 scripts/codebase_map.py`, rc=0.


### Результат возврата по ANSWER-6

R1-F1 исправлен; в реестре REVIEW разработчиком поставлен fixed,
не accepted. Статус/вердикт ревьювера не изменены.

Проверяемая версия: HEAD 550346adbbd305228b3932d687005fc57a52a384 +
незакоммиченный diff SHA256
7878f24cd1656e7ebbd012682a638c872e5c8a6235ed696f5fe7e2e62b2379db.
SHA256 workspace.py:
61290b948660be80df055a2b01a0e9276e3bbb99ec07a43a4f15eaaaf4475a11.
Изменены только workspace.py и автогенерируемая карта (её built_at_sha).

`python3 -m pytest tests/test_workspace.py tests/test_fsm.py
tests/test_approve_acceptance_full_suite.py -p no:cacheprovider -p timeout
-o timeout=120 -q` — rc=0, **86 passed, 35 subtests passed in 53.38s**.
Команда выполнена в переднем плане через subprocess.run с общим timeout=300.

`python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run
01MA86NQ8X24P0MBWG39B4HA7R` — rc=0, **3 passed in 0.71s** по итогу Пульта
(сессионная строка pytest: 0.82s). Это штатная планка сохранённого комплекта
документов; текущие дополнения PLAN попадут в ссылку после чекпоинта.
Приложение побайтно прежнее, его SHA256
cc54e85b41a6a97defc3e99968d552186d39fc2aaf98827f5b05ff5dc2b1d288;
применимость и обратимость подтверждены планкой.

14/14 сумм функций совпали с доставленным
acceptance_tests/long_lived_functions.sha256.txt (SHA256
b5f1d97c73f9ba8cb95ffc9aad72313a0bb3bc9822634cfb9cc6e40e8b95e366);
long_lived.sha256.txt и long_lived_module_code.sha256.txt в том же каталоге
пустые. Источник подтверждённого лока — ANSWER-5/REVIEW:
1787cd00d135974428594896d1fc493a6263a240. Новый состав или новые права из
этой сверки не выводятся: постоянные тесты не редактировались.
Первое служебное чтение перечня по адресу корня документов дало
FileNotFoundError; затем использован фактический адрес acceptance_tests/.

Полный набор не запускался. Старое свидетельство AC-18 из ANSWER-6
не доказывает эту исправленную версию; новое свидетельство после публикации
получает сессия Оператора. Мерж не выполнялся.

### Воспроизводимость разового опыта

Ниже сохранён полный текст временного сценария, чтобы проверка до/после
не зависела от сохранности /private/tmp. Это опыт по разрешению ANSWER-6,
не приложение к коду и не изменение tests/. Аргумент before применяется
к исходному HEAD, after — к исправленному рабочему дереву.

```python
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
from orchestrator import workspace

mode = sys.argv[1]
env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
results = []
with tempfile.TemporaryDirectory(prefix='artel-4a-r1f1-', dir='/private/tmp') as name:
    root = Path(name)
    layout = root / 'layout'
    layout.mkdir()
    clone, copy, neighbor = (layout / part for part in ('repo', 'copy', 'neighbor'))
    clone.mkdir()

    def git(where, *args):
        result = subprocess.run(
            ['git', '-c', 'core.hooksPath=/dev/null', '-C', str(where), *args],
            capture_output=True, text=True, timeout=10, env=env, check=True)
        return result.stdout.strip()

    def contents():
        return {str(p.relative_to(layout)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in layout.rglob('*') if p.is_file()}

    def observe(label, kind, expected, repo_path=clone, copy_path=copy):
        before = contents()
        with patch.object(workspace, 'repo', return_value=repo_path), patch.object(
                workspace, 'path', return_value=copy_path):
            strict = workspace.classify_copy('local-check', 'task/check', 'artel')
            ordinary = workspace.on_task_branch('local-check', 'task/check', 'artel')
        assert strict['kind'] == kind, (label, strict)
        assert ordinary is expected, (label, ordinary)
        assert bool(strict['reason']) == (kind == 'untrusted'), (label, strict)
        assert contents() == before, label
        results.append({'case': label, **strict, 'ordinary': ordinary, 'preserved': True})

    git(clone, 'init', '-q', '-b', 'main')
    git(clone, '-c', 'user.name=Local Check', '-c', 'user.email=check@example.invalid',
        'commit', '-q', '--allow-empty', '-m', 'local fixture')
    git(clone, 'worktree', 'add', '-q', '-b', 'task/check', str(copy))
    git(clone, 'worktree', 'add', '-q', '-b', 'neighbor', str(neighbor))
    admin = Path(git(copy, 'rev-parse', '--absolute-git-dir'))
    backlink = admin / 'gitdir'
    observe('absolute', 'own', True)
    git(clone, 'worktree', 'repair', '--relative-paths', str(copy))
    value = backlink.read_text().strip()
    assert not Path(value).is_absolute()
    assert (admin / value).resolve() == (copy / '.git').resolve()
    observe('relative', 'untrusted' if mode == 'before' else 'own', mode != 'before')
    if mode == 'after':
        alias = root / 'alias'
        alias.symlink_to(layout, target_is_directory=True)
        observe('relative-parent-alias', 'own', True, alias / 'repo', alias / 'copy')
        saved = backlink.read_bytes()
        for relative in (True, False):
            address = os.path.relpath(neighbor / '.git', admin) if relative else str(neighbor / '.git')
            backlink.write_text(address + '\n')
            observe('foreign-relative' if relative else 'foreign-absolute', 'untrusted', False)
            backlink.write_bytes(saved)
        observe('restored-backlink', 'own', True)
        git(clone, 'config', 'core.worktree', str(neighbor))
        observe('wrong-clone-root', 'untrusted', False)
        git(clone, 'config', '--unset', 'core.worktree')
        git(clone, 'config', 'extensions.worktreeConfig', 'true')
        git(copy, 'config', '--worktree', 'core.worktree', str(neighbor))
        observe('wrong-copy-root', 'untrusted', False)
        git(copy, 'config', '--worktree', '--unset', 'core.worktree')
        observe('restored-roots', 'own', True)
    git(clone, 'worktree', 'repair', '--no-relative-paths', str(copy))
    observe('restored-absolute', 'own', True)
print(json.dumps({'mode': mode, 'results': results}, ensure_ascii=False, indent=2))
```


Итоговая проверка артефактов: `python3 scripts/guard.py
/Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA86NQ8X24P0MBWG39B4HA7R/PLAN.md
/Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA86NQ8X24P0MBWG39B4HA7R/REVIEW.md`
— rc=0, `GUARD: ок (2 файлов)`. `git diff --check` — rc=0.
