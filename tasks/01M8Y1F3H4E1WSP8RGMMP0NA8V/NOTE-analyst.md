# Записка analyst — 01M8Y1F3H4E1WSP8RGMMP0NA8V

## Выяснено
- Шаг 2 (возврат со spec_gate, решения 1–6 Оператора 03.12) — все шесть внесены в SPEC.
- Р1: адреса сверены — fsm_autogate.py:150 (`ls_tree … or []`), :161 (`text is None` пропуск), :388 (отказ автогейта «каталог пуст»). Требование 1 дополнено fail-closed; исключение skip_tests — из frontmatter SPEC.md артефактной ветки (как fsm.py:1600 читает meta). AC-18 добавлен; AC-15 уточнён: `show` для SPEC.md отдаёт SPEC без skip_tests.
- Р2: `manual_check.pending(conn, id, t) -> (номера без pass, sha головы|"", причина)` в требовании 2; approve_refusal строится из него; AC-14 подменяет acceptance_manual_numbers, store.task_steps (fail по AC-2), head_chain; поверхность AC-12/13 — approve_refuses.
- Р3: класс «пропуск» в AC-12/13 (fsm.py:1724 → _pull_main_or_escalate → pull.evaluate; fsm.py:1775 merge_gate_refuses).
- Р4: AC-17 — разовый (сравнение AST + запуск функции), правку делает test_author под мандатом; требование 5 дополнено.
- Р5: AC-19 (отказы cmd_manual_check), AC-20 (диспетчер, 4/6 аргументов).
- Р6: абзац «О красноте до кода» удалён.
- Критериев 20, бюджет 85 оставлен; guard ок.

## Не сработало
- Bash с `$?` отклоняется (simple_expansion); `ls` в оболочке нет.

## Где остановился
- SPEC.md status: ready, guard ок.

## Чего не хватило
- —
