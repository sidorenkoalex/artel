## Выяснено
- Кроме двух случаев tests/test_projects_target_set.py, policy.sandbox с произвольным значением и ожиданием успеха несут ещё 4 метода других файлов: test_01m5scgsqn0at0b07h7m9803ra_local_layer.py::test_ac3_policy_sandbox_moves_to_top_level (:353-375, значения required/слово), test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py::test_ac9_hash_inside_quotes_not_comment (:481-499), test_01m6phs9xqtppz73v80acgszjs_target_set_key.py::test_ac11_old_form_unchanged (:467-492), test_01m6qz4rr80b2bym9axg5zmas4_target_set_block.py::test_ac8_value_key_and_show_forms_unchanged (:617-645). Все краснеют от требования 1; ТЗ/SPEC говорят «другие тесты не меняются».
- test_01m6kbd...::test_ac4_value_read_otherwise_refused с policy.sandbox (:335-339) остаётся зелёным, но теряет мутацию (сверка «читается тем же» маскируется новым отказом).
- guard.assertion_changes на правке двух случаев даёт находки со знаком «правило не умеет оценить строгость» — гейт неослабления пропустит их только по строке «Ослабление тестов разрешено:» в ANSWER-n (test_integrity._answer_mandate). ANSWER-n у задачи нет; раздел «Меняемое поведение» — свободный текст, guard его не разбирает (функции без класса формой не выражаются).
- ADR-0023 в рабочей копии поправки 30.11.2026 не несёт.
- Факты SPEC о targets.py (605-608, 936, 971, 1016-1020), yamlmini (off → 'off'), doctor (targets_local_layer_check → layers()) подтверждены.

## Не сработало
- Bash с `cd …;` и переменными оболочки отклоняется песочницей — абсолютные пути одной командой.

## Где остановился
- SPEC-AUDIT.md записан, verdict fail.

## Чего не хватило
- Канал мандата: гейт читает только ANSWER-n (`orchestrator/advance_gates/test_integrity.py:1061`), не ТЗ — искал дольше всего.
