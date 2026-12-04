# Записка developer — 01M91H9WMPXB3WZBS5F82010E1

## Выяснено
- Реализовано: `config.LEASE_HEARTBEAT_PERIOD_SEC = 300` + новый комментарий
  над `LEASE_STALE_AFTER_SEC`; `store.touch_lease_heartbeat` (один UPDATE с
  условием task_id/pid/hostname, rowcount); `lease.touch_heartbeat`,
  `lease.step_heartbeat` (contextmanager, Event.wait(period), ленивое
  `store.db()` и close в finally потока); в `runner.run_agent_once` в
  `with lease.step_heartbeat(task_id)` обёрнута только
  `proc.wait(timeout=AGENT_TIMEOUT_SEC)` внутри `try`.
- Карта `docs/codebase-map.md` регенерирована.
- tests/test_lease.py + tests/test_runner.py — 46 passed; соседние тесты
  (pytest_journal, lease, vitest_summary, main_copy_watch, kill, parallel_limit) — 48 passed.

## Не сработало
- Bash с `cd ...;` или `W=...;` в составной команде требует подтверждения —
  использовать относительные пути без cd.

## Где остановился
Шаг завершён, PLAN.md status: ready, guard ок.

## Чего не хватило
- Ничего существенного.
