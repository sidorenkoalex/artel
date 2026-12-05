# Записка developer

## Выяснено
- Реализовано: schema.MERGE_CI_WATCH_DDL (SCHEMA + migrate), store.merge_ci_* (обёртка
  _merge_ci_transaction: commit при открытой транзакции, BEGIN IMMEDIATE, rollback на исключении и
  на ответе False), orchestrator/merge_ci.py, подключение в fsm_merge_gate._await_main_ci (после print)
  и auto (верх while в _auto_cycle, перед auto_stop_advice, после memory.poll += 1 в _supervise).
- tests/test_merge_ci.py — 3 passed; plank-run — 3 passed; main_ci_wait, main_ci_line, auto_cycle,
  verify_flow, mr_sync, epic_restart — 233 passed (8.5 мин, без xdist).
- Карта перегенерирована.

## Не сработало
- `pytest -n 4` в шаге роли: воркеры xdist падают «node down» — гонять с `-p no:xdist`.

## Где остановился
Шаг завершён, PLAN ready.

## Чего не хватило
—
