---
task: 01MA86NQ8X24P0MBWG39B4HA7R
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-5: ответ Оператора

## Ответы

1. Вариант А. Обе замены согласованы Оператором, проверены независимо на отсутствие ослабления и закреплены сессией Оператора штатным amend-tests. Только строки 41 и 61 файла test_delivery.py, Path(CODE_ROOT) при соединении путей. Утверждения и AC-1 неизменны. На коде b30acd8c157665a23e0e393e1540f8f6e95b0825 и новом локе повторный python3 orchestrator/artel.py plank-run 01MA86NQ8X24P0MBWG39B4HA7R из корня Пульта дал rc=0, 3 passed in 0.71s. Снимок PLAN при прогоне тот, что в ссылке ниже. Перенеси свидетельство с указанием исполнителя. При сохранении дерева и выполнении всех критериев разработки завершить PLAN ready без правок кода и тестов. Не выдавать ожидаемую приёмку и CI за полученные.

Актуальная выписка сессии Оператора 20.12.2026. По tasks.tests_locked_sha БД Пульта, git ls-tree и git show в клоне проекта на escalated лок и ссылка документов refs/artifacts/01MA86NQ8X24P0MBWG39B4HA7R совпали: 1787cd00d135974428594896d1fc493a6263a240. Прежний лок 6aaab86bc8456dee649c71f86b793941e7722d77 для сравнения. HEAD b30acd8c157665a23e0e393e1540f8f6e95b0825, база 890d1cae087a2910ffb4c17349dd2c9a23915ad8 подтверждена merge-base. Префикс tasks/01MA86NQ8X24P0MBWG39B4HA7R/acceptance_tests/
long_lived.sha256.txt и созданный Пультом long_lived_module_code.sha256.txt пустые, ноль байтов каждый. long_lived_functions.sha256.txt полностью, 14/14 сумм на текущем HEAD сверены через scripts.guard.long_lived_function_digests:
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

На новой версии в отдельной выгрузке b30acd8c157665a23e0e393e1540f8f6e95b0825 сессия Оператора повторила опыт ANSWER-4 с настоящим Git. До подмены и после восстановления own/True. Общая подмена корня клона и отдельная подмена корня связанной копии дали untrusted/False с разными причинами. В этой выгрузке pytest для tests/test_workspace.py::OnTaskBranchTest дал 7 passed, 33 subtests passed in 5.27s. Дальнейших мандатов на изменение проверок нет.

## Матрица неослабления

| Что меняется | Свойство | Сохранение | Проверка | Решение |
|---|---|---|---|---|
| AC-11, только тип пути | Границы изменений FSM и шесть потребителей | Да | test_ac11_consumer_scope, AST утверждений совпадает | Закреплено штатно |
| AC-12, только тип пути | Все 10 случаев и действия, 4 через PLAN | Да | test_ac12_fixture_changes, test_ac13_appendix, AC-16–18 сохранены | Закреплено штатно |
| Доверие корням | Подмену обоих корней отвергаем | Да | Прежний AC-1, контроль 14 сумм и отдельный опыт | Сохранить |

Независимая проверка подтвердила обе замены до подачи.
