# Записка developer — 01M8W8RT0K7WCHN46FJC6WQEMT

## Выяснено
- Реализация: `orchestrator/advance_gates/tests_writing.py` — `green_list`, `criterion_findings(..., long_lived_green=)`, `green_long_lived_nodes`, константы `GREEN_LONG_LIVED_COUNTED_ACTION`/`GREEN_LONG_LIVED_NONE`/`LONG_LIVED_GREEN_NOT_PASSED`; запись журнала на двух выходах без находок (только `repo_context.is_artel(target)`). Закрытые `_green_list`/`_criterion_findings` переименованы (внешних пользователей не было).
- `orchestrator/fsm_autogate.py` — `green_birth_stop_reason(conn, task_id)` + вызов сразу после пробного периода через `_green_birth_stop(task_id)`, который читает БД пульта (`store.db()`), а не `conn` вызывающего: юнит-тесты `tests/test_fsm_autogate.py` подают `object()` вместо соединения (13 падений при прямом `conn`). Прецедент — `_plank_rule`.
- Импорт `tests_writing` в `fsm_autogate` — отложенный (цепочка tests_writing → knowledge_cards → brief → fsm).

## Не сработало
- Прямой `green_birth_stop_reason(conn, …)` в `_autogate_conditions` — ломал 13 тестов `tests/test_fsm_autogate.py` (conn=object()).

## Где остановился
- Шаг завершён: код, карта, PLAN.md status: ready (guard ок), планка 2 passed, 25 долгоживущих зелёные; тесты автогейта/F2P/model_sets/preflight зелёные.

## Чего не хватило
- Что юнит-тесты автогейта подают `object()` как conn — обнаружилось только прогоном.
