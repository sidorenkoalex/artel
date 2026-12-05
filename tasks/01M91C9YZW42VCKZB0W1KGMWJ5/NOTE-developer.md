# Записка developer

## Выяснено
- Реализовано: `config.SUITE_COST_CI_GOAL_SEC = 600`; в `orchestrator/doctor/suite_cost.py` — `GOAL_SOURCE`, `goal_line`, `_last_goal_ack` (как `suite_duration._reference`, max ack_ts), `_goal_check` (ALERT и `recorded_at > last_ack` → `raise_alert`); `_ci_line` теперь возвращает пару (строка «CI:», (длительность, хвост, recorded_at) | None). Строка «CI:» не тронута.
- `docs/triggers.md` строка №35; карта регенерирована.
- Тесты: test_doctor_suite_cost (4), test_01m6y44…_suite_cost, test_doctor, suite_near_limit, project_token, two_sided_observation, codebase_map — зелёные. Мутация `>=` краснит AC-3.

## Не сработало
- —

## Где остановился
- Всё сделано, PLAN ready, guard ок.

## Чего не хватило
- Ничего.
