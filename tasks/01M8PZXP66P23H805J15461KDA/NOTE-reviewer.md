# Записка ревьювера, итерация 1

## Выяснено
- `plank-run` отказал «планки нет»: планка задачи — долгоживущие `tests/test_01m8pzxp66p23h805j15461kda_*.py`, по ним 105 passed (3:18).
- Соседние тесты (argv, notes_module, batch_flush, kill_cleanup, merge_gate_ci_wait, invariants, project_target) — 273 passed.
- Временная мутация (`_drop_mismatched` до push) ловится `test_ac8_push_refusal_keeps_mismatched_record_held`.
- Карта свежая (отличается только `built_at_sha`); приложение PLAN проходит `git apply --check`.
- `_closing_outcome` → только done/killed (`fsm.TERMINAL_STATES`), поэтому ValueError в `closing_backlog_state` недостижим.
- `mr_sync.py:505` тоже идёт через узел закрытия, то есть удержит запись закрытия, если у задачи есть связь. Записано наблюдением, не замечанием.

## Не сработало
- `plank-run 01M8PZXP66P23H805J15461KDA` — в зафиксированной планке нет test_*.py.

## Где остановился
- REVIEW.md итерации 1 записан: approved, реестр пуст.

## Чего не хватило
- Не знал, что у этой задачи планка целиком в `tests/`, а `plank-run` её не гоняет: выяснил только отказом команды.
