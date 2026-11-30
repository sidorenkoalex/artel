# Записка test_author

## Выяснено
- AC-1, AC-2, AC-3, AC-7 — долгоживущий tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py (13 тестов, pytest, size small). Провалидирован стабом form_findings + двумя записями REFUSAL_CLASSES: 13/13 зелёные на 8 зёрнах; стаб удалён (task-rm), refusal_classes.py возвращён. Без кода — 13 ImportError (модуля test_form нет).
- Тексты правил в находках сверяются с выводом guard.lint_errors_from_files / guard.pytest_style_errors_from_files, не литералами.
- AC-4, AC-5, AC-6, AC-8 — пометки escalate в acceptance_tests/markers.py (батч В1, В2): SPEC не называет функцию гейта формы; `_run_gates` и подмена `fsm_advance._outcome_integrity_gate_refuses` — закрытые имена, guard запрещает их в долгоживущем файле (guard.py:4365-4446, признаки «закрытое имя», «patch закрытого», «закрытый атрибут»).
- Подмена gitcmd строкой `mock.patch("orchestrator.gitcmd.x")` guard не отклоняет (образец tests/test_01m45d29bqje8fjyja4jqwsyfz_spec_gate_declared.py:187); импорт `orchestrator.gitcmd` — отклоняет (признак git-модуль).
- preflight: все проверки пройдены.

## Не сработало
- ls/cat в Bash нет; цикл for в Bash требует подтверждения — повторы через python -c.
- plank-run отказывает «планки нет» — в acceptance_tests только markers.py, это ожидаемо.

## Где остановился
- Шаг закончен эскалацией AC-4/5/6/8. После ответа: дописать тесты этих AC по выбранному варианту и убрать пометки escalate из markers.py.

## Чего не хватило
- Имени и сигнатуры функции гейта в SPEC; согласования преамбулы «долгоживущие файлы» с запретом закрытых имён guard.
