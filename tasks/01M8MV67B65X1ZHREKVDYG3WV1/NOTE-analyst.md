# Записка analyst

## Выяснено
- Факты ТЗ сверены с кодом: `map_growth.py:99` зовёт `alerts.raise_alert`, повтор там — по полному тексту (`alerts.py:105`, `store.open_alert_exists`).
- SPEC написан, status: ready, guard ок. Поверхность AC-1 названа `orchestrator.doctor.map_growth.has_open_alert(alerts: list[dict], target: str) -> bool` (имя выбрал аналитик, ТЗ имени не давал).
- Открытые оповещения в модуле уже читаются через `store.alerts_older_than(conn, _FAR_FUTURE_TS)` с фильтром в Python (`map_growth.py:43-47`) — тот же приём годен для отбора неподтверждённых.

## Не сработало
- Ничего.

## Где остановился
- SPEC сдан, вопросов нет.

## Чего не хватило
- Образца формата зоны для долгоживущих тестов задачи в других SPEC: взял маску `tests/test_<id>_*.py`, guard её принял.
