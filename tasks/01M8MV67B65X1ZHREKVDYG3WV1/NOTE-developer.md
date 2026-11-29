# Записка developer

## Выяснено
- Реализовано: `map_growth.has_open_alert(alerts, target)` (ключ target+source) и проверка перед `raise_alert` в `_map_growth_check` по `doctor.alerts.open_alerts(conn, "trigger")`.
- Долгоживущие файлы задачи — 19 passed; `tests/test_doctor.py -k MapGrowth` зелен. Карта регенерирована. guard PLAN.md — ок; PLAN status: ready.

## Не сработало
- guard на каталог отказывает (Is a directory) — давать путь к файлу.

## Где остановился
- Шаг завершён, код не закоммичен (коммитит пульт).

## Чего не хватило
- нет
