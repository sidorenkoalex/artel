# Записка developer

## Выяснено
- Реализовано (итерация 1): schema.MERGE_CI_WATCH_DDL (SCHEMA + migrate), store.merge_ci_* (обёртка
  _merge_ci_transaction), orchestrator/merge_ci.py, подключение в fsm_merge_gate._await_main_ci и auto.
- Возврат с приёмки (дефект пульта: approve подтянул main локально, 4ced1c29, CI этого коммита нет):
  код не менялся. Пин fdb6a3ff — предок головы; origin ветки был на 3e3b58c0.
  Карта перегенерирована после подтяжки (разница только built_at_sha), коммит 4c529bf6.
- tests/test_merge_ci.py — 3 passed; plank-run — 3 passed.

## Не сработало
- `pytest -n 4` в шаге роли: воркеры xdist падают «node down» — гонять с `-p no:xdist`.

## Где остановился
Шаг завершён, PLAN ready; переход in_dev -> verifying отправит голову под CI.

## Чего не хватило
—
