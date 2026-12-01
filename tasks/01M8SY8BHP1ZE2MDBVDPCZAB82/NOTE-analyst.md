# NOTE analyst 01M8SY8BHP1ZE2MDBVDPCZAB82

## Выяснено
- ТЗ полное, пишу SPEC без вопросов. Правило ветки — `ci.check_finished` (orchestrator/ci.py:519), вердикт main — `_verdict_of_runs` (ci.py:1707), подписи — `_main_line_runs` (ci.py:1723, лямбды по `status`), обход — `main_line_status` (ci.py:1780).
- `main_line_status` сейчас строку «считаю завершённой» не собирает — нужна новая сборка строк в note после итога.
- Рамка ТЗ $15 ниже пола калибровки $25; budget_usd 25 (пол скила), рамка Оператора из `new` (budget_source=operator) SPEC не перебивается.

## Не сработало
- —

## Где остановился
- SPEC.md написан (status: ready, 4 AC, зоны ci.py + новый тест-файл задачи), guard: ок.
- AC-4 — критерий подключения без строки поверхности (гейт мержа — только чтение).

## Чего не хватило
- —
