# Записка spec_auditor — 01M8SE352G4BYM2TDH4GHYYN86

## Выяснено
- Проводка выхода (orchestrator/fsm_advance.py:566-658) гонит один словарь `long_lived` из `_tests_writing_code_diff` в покрытие, `extra` сухого сбора и `paths` гейта перечня. Требования 6–7 при неизменной проводке выполнимы только ключами-узлами `путь::функция` в этом словаре; зон у `_tests_writing_code_diff` нет (нет conn).
- `guard.plank_file_group` (scripts/guard.py:4042-4060) читает докстринг МОДУЛЯ — к тексту функции напрямую неприменима.
- Ни один тест в tests/ не зовёт `test_function_occurrences` (grep пуст).
- Опыт: `__test__ = False` у функции снимает лишний сбор; вложенный `pytest.main --collect-only` в процессе теста работает (pytest 9.1.1).
- Подсказку `_long_lived_refusal` у артели держит tests/test_01m5aa5ts90rdj2afxb882wtpd_labelled_gates.py:1043-1046.
- Сторож tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py:1079 требует, чтобы функции guard из тела `_tests_writing_long_lived_gate` совпадали с теми, что называет preflight.

## Не сработало
- Bash с `$VAR` и f-строками в heredoc отклоняется песочницей — опыт делал через `python3 -` с %-форматом.

## Где остановился
- SPEC-AUDIT.md записан: verdict concerns, status ready.

## Чего не хватило
- Канал, по которому новые данные проходят неизменную проводку fsm_advance, пришлось выводить из кода — в SPEC его нет.
