# Записка test_author 01M8RJA4KVBFVN2KKTYK71ZBM3

## Выяснено
- Визит 2, по ANSWER-2: AC-1…AC-5 — вариант В, AC-8 — вариант Б. Пометки escalate из acceptance_tests/test_ac7_narrowed_tests_hold.py сняты; других пометок в планке нет.
- tests/test_01m8rja4kvbfvn2kktyk71zbm3_form_gate_merge.py (долгоживущий, AC-1…5): зовёт публичную `fsm_merge_gate.test_form_diff_gate(conn, task_id, "merge_gate")` — третий аргумент позиционно, состояние (как у закрытой функции требования 1; в ANSWER-2 он назван `t`, «с тем же поведением»). AC-8 и закрытые имена из файла убраны. Без кода: 11× AttributeError.
- acceptance_tests/test_ac8_body_reads_task_row.py (разовый): `_cmd_approve_merge_gate(conn, id, "merge_gate", {"branch": …})`, подменены `_profile_refusal_exit`, `_docs_ref_unsynced`, `_protected_path_diff_gate`, `_test_integrity_diff_gate`, `_ensure_branch_head_published`; gitcmd подменён. Без кода красен (не escalated).
- Стаб (откачен): публичная функция + `_test_form_diff_gate = test_form_diff_gate`, вызов за `_test_integrity_diff_gate` в теле: 11/11 и AC-8 зелёные; без вызова в теле AC-8 красен.
- plank-run: 2 failed (AC-8, AC-9 test_full_suite_reuse diff — ожидаемо), 14 passed. preflight: все пункты «пройдена».
- AC-6 (tests/…_merge_route.py): сверка места в теле гейта принимает вызов `_test_form_diff_gate(conn` или публичного `test_form_diff_gate(conn` (ANSWER-2 п.1 разрешает заменить закрытое имя вызовами публичного). Стаб с вызовом публичного имени в теле: AC-6 2/2, AC-1…5 11/11, AC-8 1/1 зелёные; откачен.
- AC-7, AC-9 не трогались.

## Не сработало
- `cd X; …` с несколькими операциями в Bash требует подтверждения — используй абсолютные пути.

## Где остановился
- Шаг закончен.

## Чего не хватило
- —
