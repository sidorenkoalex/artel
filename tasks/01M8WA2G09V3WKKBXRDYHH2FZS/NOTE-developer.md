# Записка developer — 01M8WA2G09V3WKKBXRDYHH2FZS

## Выяснено
- Реализация: `orchestrator/artifact_branch.py` — PUSH_REASON_HOOK, PUSH_HOOK_ADVICE, classify_push_failure (+ псевдоним), hook_refusal_text, repeated_hook_refusal, journal_push_outcome. `orchestrator/auto.py` — `_hook_refusal_stop`, вызов сразу после проверки stop.
- Возврат из verifying (CI: test_ac7_no_bare_cycle_hint_literals_outside_cycle_hint): подсказка `_hook_refusal_stop` теперь собирает строку запуска через `cycle_hint.launch_text(conn, task_id, "auto")`. launch_hint + auto_cycle — 71 passed, plank-run — 29 passed. Карта регенерирована.

## Не сработало
- `pytest -n 4` в шаге роли падает (node down) — гонять последовательно.

## Где остановился
- Шаг завершён, PLAN ready; код не закоммичен (закоммитит пульт).

## Чего не хватило
- Знания о сторожевом тесте AC-7 (tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py): любая строка «artel.py auto/run <id>» вне cycle_hint запрещена.
