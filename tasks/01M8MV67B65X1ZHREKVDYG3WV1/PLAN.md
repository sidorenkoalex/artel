---
task: 01M8MV67B65X1ZHREKVDYG3WV1
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: doctor: одно открытое оповещение о росте карты кодовой базы на проект

## Подход
Ключ повтора алерта `map.growth` — проект и источник, не текст (образец —
`orchestrator/acceptance.py:3826-3828`, алерт длительности полного прогона).
В `orchestrator/doctor/map_growth.py` добавлена публичная функция
`has_open_alert(alerts, target) -> bool`: `any` по строкам с
`target == target` и `source == MAP_GROWTH_SOURCE`; поле `message` не
читается, строки — dict или `sqlite3.Row` (доступ по ключу).
`_map_growth_check` перед `raise_alert` спрашивает правило по
`alerts.open_alerts(conn, "trigger")` и при открытом алерте его не
заводит; строка проверки по-прежнему `warn` с текстом последнего
измерения. `raise_alert`, фасад `doctor/__init__.py` и прочие источники
не тронуты. После `ack` алерт выпадает из `open_alerts` — новое
срабатывание снова заводит алерт (требование 3).

## Шаги
1. `has_open_alert` + подключение в `_map_growth_check`
   (`orchestrator/doctor/map_growth.py`); регенерация `docs/codebase-map.md`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1 (не меняется `alerts.py`) |
| 6 | 1 |
| 7 | долгоживущие файлы test_author, свои тесты не добавлялись |

## Влияние на систему
Затронута одна проверка `doctor` (`map-growth:<проект>`): меньше дублей
алерта, сигнал не теряется — открытый алерт остаётся, строка `warn`
несёт свежий текст, после `ack` алерт заводится заново. Гейты, лимиты,
тесты не ослабляются; `MapGrowthCheckTest` (`tests/test_doctor.py`)
зелен без правки. Откат — revert merge-коммита.

Проверка: `python3 -m pytest tests/test_01m8mv67b65x1zhrekvdyg3wv1_*.py`
— 19 passed; `tests/test_doctor.py -k MapGrowth` — зелено.

## Риски
Нет: доп. чтение `open_alerts` на проект только при превышении порога.

## Предложения системе
