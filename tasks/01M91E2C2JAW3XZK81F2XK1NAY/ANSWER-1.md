---
task: 01M91E2C2JAW3XZK81F2XK1NAY
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

---
task: 01M91E2C2JAW3XZK81F2XK1NAY
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER: мандат Оператора на гейте SPEC

## Ответы

Основание: SPEC задачи 01M91E2C2JAW3XZK81F2XK1NAY, требование 8 — новая сверка «Чем покрыто после» в `answer` отказывает входным данным существующих сценариев, где ячейка покрытия называет несуществующий в кодовой ветке файл либо ослабляемый тест. Перечень краснеющих функций получен прогоном полного набора с пробной правкой (04.12.2026, копия `origin/main` d9933fe6, 12 060 тестов): после правки помощников краснеют ровно 10 функций в 5 файлах; `tests/`, `orchestrator/answer.py`, `orchestrator/advance_gates/mandate.py` с d9933fe6 до 14cc6954 не менялись.

1. Что разрешено — только правка входных данных, способ задан для каждой функции:
   - Способ А — «файл в ветке»: ячейка «Чем покрыто после» остаётся прежней ссылкой; сценарий до подачи `answer` кладёт в кодовую ветку задачи названный ссылкой файл с тестовой функцией (для ссылки с номером строки — так, чтобы строка лежала внутри тестовой функции). Только способ А, «не покрыто» запрещено, для: `test_ac1_artel_answer_and_bare_refusals_keep_artel_scope`, `test_ac2_external_answer_uses_project_weakening_scope`, `test_ac5_matrix_coverage_reference_follows_project_scope` (только подслучаи канала `answer`; подслучаи `zones-extend` не трогаются) файла `tests/test_01m55vdvvdvww2mtj01f88n5fm_weakening_mandate_scope.py`; `test_ac14_artel_and_none_profile_cell_rule_unchanged`, `test_ac17_component_id_in_backticks_covers`, `test_ac18_non_py_path_in_scope_covers` файла `tests/test_01m5d02n3b428v8bwc3pam9qct_id_mandate_answer.py`. Для способа А разрешено дополнить подготовкой файла в ветке помощники `MandateScopeSandbox.weakening_answer` (`tests/test_01m55vdvvdvww2mtj01f88n5fm_weakening_mandate_scope.py:259`), `matrix` (там же, :123), `cell_outcome` и `cell_task` (`tests/test_01m5d02n3b428v8bwc3pam9qct_id_mandate_answer.py`) либо сделать это в теле функции; текст ячеек и ожидаемые исходы не меняются.
   - Способ Б — «не покрыто»: ячейка «Чем покрыто после» — «не покрыто», «Решение» — «ок при условии: <замена>». Только способ Б для: `tests/test_01m56tnz3e72xy9xstavs99cn2_parametrize_gate.py::ChangedParametrizeFindingTest::test_ac4_changed_parametrize_found_like_undeclared_assertion` (подслучай «мандат Оператора на метод»; правится помощник `ParametrizeGateSandbox.weakening_answer`, :341), `tests/test_outcome_components_module.py::test_ac13_path_mandate_on_consumer_lifts_finding` (правится помощник `mandate_answer`, :316), `tests/test_01m5j0jyw3gzsshhk3tycytq3j_outcome_prior.py::Ac19StrictModeTest::test_ac19_strict_edit_and_mandates`; в помощниках меняются только ячейки «Чем покрыто после» и «Решение».
   - Способ Б также для помощников, общих для многих сценариев: `tests/mandate_matrix.py::matrix`, `tests/outcome_gate_sandbox.py::operator_mandate`, `tests/prior_outcome_sandbox.py::operator_answer` (умолчание `covered`, :273) и `grant` (умолчание `covered`, :302), `tests/test_outcome_prior_module.py::grant` — меняются только ячейки «Чем покрыто после» и «Решение».
   - `tests/test_outcome_components_module.py::test_ac14_id_mandate_on_consumer_lifts_finding`: покрытие `other` выбирается из имён без `broken` (`tests/components_outcome_sandbox.py:94–99` — не меньше трёх имён); ячейка остаётся ссылкой.
2. Что не разрешено. Менять утверждения, ожидаемые значения, вид утверждения, число случаев, принимаемые и отказываемые исходы; удалять функции, подслучаи и варианты; способ Б там, где назначен способ А; трогать прочие функции и помощники этих файлов и шесть файлов, краснеющих только через помощники.

## Мандат

Ослабление тестов разрешено: tests/test_01m55vdvvdvww2mtj01f88n5fm_weakening_mandate_scope.py::ArtelMandateUnchangedTest::test_ac1_artel_answer_and_bare_refusals_keep_artel_scope, tests/test_01m55vdvvdvww2mtj01f88n5fm_weakening_mandate_scope.py::ExternalMandateScopeTest::test_ac2_external_answer_uses_project_weakening_scope, tests/test_01m55vdvvdvww2mtj01f88n5fm_weakening_mandate_scope.py::MatrixTestReferenceByProfileTest::test_ac5_matrix_coverage_reference_follows_project_scope, tests/test_01m56tnz3e72xy9xstavs99cn2_parametrize_gate.py::ChangedParametrizeFindingTest::test_ac4_changed_parametrize_found_like_undeclared_assertion, tests/test_01m5d02n3b428v8bwc3pam9qct_id_mandate_answer.py::test_ac14_artel_and_none_profile_cell_rule_unchanged, tests/test_01m5d02n3b428v8bwc3pam9qct_id_mandate_answer.py::test_ac17_component_id_in_backticks_covers, tests/test_01m5d02n3b428v8bwc3pam9qct_id_mandate_answer.py::test_ac18_non_py_path_in_scope_covers, tests/test_01m5j0jyw3gzsshhk3tycytq3j_outcome_prior.py::Ac19StrictModeTest::test_ac19_strict_edit_and_mandates, tests/test_outcome_components_module.py::test_ac13_path_mandate_on_consumer_lifts_finding, tests/test_outcome_components_module.py::test_ac14_id_mandate_on_consumer_lifts_finding

## Матрица неослабления

Общее: утверждения функций не меняются, меняются только входные данные ячейки покрытия способом из п.1. Новая сверка только добавляет отказы: файл в ветке (способ А) отказной случай принимаемым не делает; способ Б назначен только тем функциям, где содержимое ячейки не предмет проверки. По правилу самой задачи (требование 7 SPEC) тест, правящийся по мандату, покрытием себя не называет — отсюда «не покрыто» и «ок при условии».

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| входы tests/test_01m55vdvvdvww2mtj01f88n5fm_weakening_mandate_scope.py::ArtelMandateUnchangedTest::test_ac1_artel_answer_and_bare_refusals_keep_artel_scope (:297), канал `answer`, способ А | у артели `answer` принимает мандат на `tests/…::T::m` и отказывает `backend/tests/…` прежним текстом | да, утверждения и ссылка в ячейке прежние | не покрыто | ок при условии: функция зелёная с прежними утверждениями; правка — только файл в ветке |
| та же функция, `mandate.refusals` без задачи | область артели в `mandate.refusals` без задачи | да, эта часть не меняется | не покрыто | ок при условии: часть функции без `answer` не правится |
| входы tests/test_01m55vdvvdvww2mtj01f88n5fm_weakening_mandate_scope.py::ExternalMandateScopeTest::test_ac2_external_answer_uses_project_weakening_scope (:343), способ А | у внешнего проекта `answer` принимает мандат на путь под `backend/tests/` и отказывает `tests/…`, называя область | да, утверждения и ссылка прежние | не покрыто | ок при условии: функция зелёная с прежними утверждениями; правка — только файл в ветке |
| входы tests/test_01m55vdvvdvww2mtj01f88n5fm_weakening_mandate_scope.py::MatrixTestReferenceByProfileTest::test_ac5_matrix_coverage_reference_follows_project_scope (:507), подслучаи канала `answer`, способ А | ссылка «Чем покрыто после» засчитывается по области профиля в канале `answer` | да, ссылки прежние; файл кладётся так, что случайная строка N лежит внутри тестовой функции | не покрыто | ок при условии: функция зелёная с прежними утверждениями; «не покрыто» запрещено |
| та же функция, подслучаи канала `zones-extend` | ссылка засчитывается по области профиля в канале `zones-extend` | да, не меняются (новая сверка в `zones-extend` не действует, требование 6) | не покрыто | ок при условии: подслучаи `zones-extend` не правятся |
| входы tests/test_01m56tnz3e72xy9xstavs99cn2_parametrize_gate.py::ChangedParametrizeFindingTest::test_ac4_changed_parametrize_found_like_undeclared_assertion (:424), подслучай мандата, способ Б | смена значения варианта `parametrize` — отказ перехода и находка; мандат на метод — проход | да, утверждения прежние; ячейка не предмет проверки | не покрыто | ок при условии: функция зелёная с прежними утверждениями; правится только помощник `weakening_answer` (:341), ячейки покрытия и «Решение» |
| входы tests/test_01m5d02n3b428v8bwc3pam9qct_id_mandate_answer.py::test_ac14_artel_and_none_profile_cell_rule_unchanged (:676), способ А | у артели и при профиле `None` ячейка с идентификатором Vitest отказана, с `tests/test_<…>.py` — принята | да, ячейки прежние | не покрыто | ок при условии: функция зелёная с прежними утверждениями; «не покрыто» запрещено |
| входы tests/test_01m5d02n3b428v8bwc3pam9qct_id_mandate_answer.py::test_ac17_component_id_in_backticks_covers (:785), способ А | идентификатор своего компонента в кавычках — покрытие; без кавычек, чужой компонент, путь вне области — нет | да, ячейки прежние | не покрыто | ок при условии: функция зелёная с прежними утверждениями; «не покрыто» запрещено |
| входы tests/test_01m5d02n3b428v8bwc3pam9qct_id_mandate_answer.py::test_ac18_non_py_path_in_scope_covers (:831), способ А | путь не `*.py` в области — покрытие; вне области — нет | да, ячейки прежние | не покрыто | ок при условии: функция зелёная с прежними утверждениями; «не покрыто» запрещено |
| входы tests/test_01m5j0jyw3gzsshhk3tycytq3j_outcome_prior.py::Ac19StrictModeTest::test_ac19_strict_edit_and_mandates (:364), способ Б | строгий режим: правка существующего файла тестов — находка; снимает её только мандат на путь | да, утверждения прежние; ячейка не предмет проверки | не покрыто | ок при условии: функция зелёная с прежними утверждениями |
| входы tests/test_outcome_components_module.py::test_ac13_path_mandate_on_consumer_lifts_finding (:347), способ Б | мандат на файл теста другого компонента с матрицей принят `answer` и снимает находку на рубеже | да, утверждения прежние | tests/test_01m5jgsaanr1nzyqd4fcsve48y_mandate_components.py::Ac13WeakeningElementTest::test_ac13_frontend_path_element_accepted_on_backend_task | ок: покрытие путём другого компонента через `answer` держит названный тест; правится только помощник `mandate_answer` (:316) |
| входы tests/test_outcome_components_module.py::test_ac14_id_mandate_on_consumer_lifts_finding (:365) | мандат по идентификатору сломанного теста другого компонента принят и снимает находку | да, ячейка остаётся ссылкой на имя без `broken` | не покрыто | ок при условии: функция зелёная с прежними утверждениями |

Независимая проверка: годно при условии: в пункте 1 для ac5, ac14, ac17 и ac18 разрешён только файл в кодовой ветке, ячейка остаётся ссылкой, «не покрыто» запрещено; в пункт 1 добавлены помощники `weakening_answer` (parametrize) и `mandate_answer` (components); остальное по перечню, форме и границе правки входов сверено с origin/main 14cc6954 — условия внесены в эту редакцию.
