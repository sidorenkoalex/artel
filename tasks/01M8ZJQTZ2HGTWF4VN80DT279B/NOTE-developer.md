# Записка developer — 01M8ZJQTZ2HGTWF4VN80DT279B

## Выяснено
- Реализация: `tests_writing.new_file_random_input_errors`, аргумент `random_input` у `_tests_writing_long_lived_gate` (после строки группы), `fsm_advance` передаёт `test_form.applies(conn, task_id, t)`; preflight — `_long_lived(..., random_input)` с условием `repo_context.is_artel(target) and not row["is_canary"]`.
- 8 литералов образцов заменены (только адреса из «Материалов» SPEC).
- 10 модулей тестов (включая test_tests_writing, random_rule, form_node, test_preflight, review_long_lived_exclude) — 144 passed. Мутация «аргумент не передан» краснит AC-3.
- Карта регенерирована.

## Не сработало
- `sed -i` и heredoc python в bash отклоняются песочницей — правка литералов через Edit.

## Где остановился
- Шаг завершён, PLAN.md status: ready.

## Чего не хватило
- —
