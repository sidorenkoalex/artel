# Записка developer 01M8RJA4KVBFVN2KKTYK71ZBM3

## Выяснено
- Код: orchestrator/fsm_merge_gate.py — публичная test_form_diff_gate(conn, task_id, state) + алиас _test_form_diff_gate (тело гейта зовёт алиас — подмена в test_full_suite_reuse работает), вызов за _test_integrity_diff_gate.
- Требования 5–8 сделаны: снятия по мандату, помощник _init_task_clone в tests/test_merge_gate_ci_wait.py (git init клона артели песочницы repo_context.clone_path), подмена в test_full_suite_reuse, приложение skills/coding-standards.md в PLAN (git apply --check ок), карта.
- Долгоживущие 13/13, plank-run 16/16, form_findings/network на изменённых tests/ — пусто.
- test_persistently_moved_main_exits_by_ceiling_with_real_wait_loop теперь ~22 с (40 заходов с настоящим git).

## Не сработало
- ls/cat в Bash нет в PATH — пользуйся Read/find/grep. pytest -n (xdist) — node down.

## Где остановился
- Шаг закончен: соседние файлы гейта мержа зелёные (137 passed), PLAN status: ready, guard ок.

## Чего не хватило
- Как в песочнице TmpRootTest получить рабочий git клона артели — нашёл через workspace.task_repo → repo_context.clone_path.
