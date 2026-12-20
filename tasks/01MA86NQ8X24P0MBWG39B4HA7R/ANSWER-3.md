---
task: 01MA86NQ8X24P0MBWG39B4HA7R
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-3: ответ Оператора

## Ответы

1. Вариант А. Подтверждаю применимость выписки на 20.12.2026. Источник сессии Оператора — чтение tasks.tests_locked_sha Пульта по 01MA86NQ8X24P0MBWG39B4HA7R, затем git ls-tree и git show именно для этого лока в клоне проекта, сверка через scripts.guard.long_lived_function_digests на коде. Состояние escalated. Лок 6aaab86bc8456dee649c71f86b793941e7722d77, HEAD 9f812e499874e35502bd22732fa979218e9ae7d8, база 890d1cae087a2910ffb4c17349dd2c9a23915ad8 — прямой родитель HEAD. Документы 2895e87e31d055ad79b9650f49cd27d86947d366, от лока в acceptance_tests отличий нет. Полное имя каталога tasks/01MA86NQ8X24P0MBWG39B4HA7R/acceptance_tests/.

long_lived.sha256.txt существует, пустой файл, ноль байтов, целых файлов в списке нет.
long_lived_module_code.sha256.txt отсутствует в дереве лока, строк принятого кода вне функций и сумм базы по нему нет.
long_lived_functions.sha256.txt полностью, все 14 из 14 сумм совпали на данном HEAD:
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

От базы до HEAD изменялись только tests/test_fsm.py и tests/test_workspace.py. Все четыре файла адаптаций на HEAD совпадают с базой, ни один из десяти случаев в этих перечнях не закреплён в данной задаче. Исторические ограничения и узкая граница мандата сохранены. Только подготовка рабочих копий в перечисленных случаях:
tests/test_auto_cycle.py::AutoStopsWhereTheOperatorIsNeededTest::test_review_iterations_are_passed_without_the_operator
tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter
tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_escalation_and_return_do_not_make_the_verdict_fresh
tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_every_return_to_dev_requires_a_new_verdict
tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_stale_verdict_is_not_passed_by_any_command
tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_fresh_verdict_passes_to_acceptance
tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_reviewer_prompt_asks_for_next_iteration
tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_approved_does_not_pass_after_acceptance_reject
tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_verdict_is_journaled
tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package

Подтверждение не расширяет права. Остальное по принятой SPEC, ANSWER-1 и ANSWER-2. Реализовать, приложить в PLAN только разрешённый дифф tests/test_invariants.py и выполнить доступные проверки. Для проверки новой версии сверять применимость по § «Сверка до правки» без доступа к БД и ссылкам. Пока лок и база не менялись, при изменении кода сравни со списками выше, докажи неизменность закреплённых функций и отсутствие пересечения с подготовкой. Новых поправок к закреплённым проверкам и amend-tests нет.

## Матрица неослабления

| Что меняется | Свойство | Сохранение | Проверка | Решение |
|---|---|---|---|---|
| Сведения о закреплении | Все 14 функций и разовые тесты | Да | 14 сумм и дерево acceptance_tests от лока | Оставить без правок |
| Подготовка 10 случаев | Прежние входы, действия, утверждения и число случаев | Да | Предварительная парная сверка D1 в ANSWER-1 и условия AC-12/17 | Только согласованные стенды |
| Доставка четырёх из десяти | Защита tests/test_invariants.py | Да | AC-13/18, проверка приложения и CI | Только через единственное приложение PLAN |
