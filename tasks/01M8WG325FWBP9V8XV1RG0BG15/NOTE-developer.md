# NOTE developer

## Выяснено
- Реализация: `orchestrator/prune.py` (aged_files, _canary_log_candidates, _suite_result_candidates, _targets_candidates с регуляркой `targets-\d{8}T\d{6}Z[-n].yaml`, temp_root/TEMP_PREFIXES/temp_orphans, _runner_lines, _remove_files; `_print_report` — новые kw-аргументы, строки temp_left и runners печатаются после «нечего убирать»), `projects.backup_copy` (os.open 0o600 O_EXCL), `config.PRUNE_TEMP_MIN_AGE_SEC`, `tests/sandbox.py::isolate_prune_temp` + два вызова по мандату ANSWER-1, справка artel.py, docs/retention.md, карта.
- plank-run 14 passed; тесты prune/записи проектов 80 passed; свой файл tests/test_prune_retention_kinds.py (2 теста, мутации проверены).

## Не сработало
- Переменные shell (`$X`) в Bash роли запрещены — мутации гонял python-скриптом с subprocess.

## Где остановился
Шаг завершён, PLAN.md status: ready.

## Чего не хватило
- Ничего существенного; бриф с SPEC и планкой был достаточен.
