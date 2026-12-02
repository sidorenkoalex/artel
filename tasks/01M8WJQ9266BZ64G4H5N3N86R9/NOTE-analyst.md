# Записка analyst

## Выяснено
- ТЗ достаточно; SPEC.md написан (status: ready, budget_usd 25, 2 AC, зоны: `orchestrator/advance_gates/acceptance.py`, `tests/test_advance_gates_acceptance.py`). guard — ок.
- Адреса ТЗ сверены: `file_records` — acceptance.py:611, точное сравнение — :637, `CriterionFile` — :459, `CaseResult` — orchestrator/reporters/outcome.py:43. Файла `tests/test_advance_gates_acceptance.py` на базе нет.
- «Зелёный с рождения» нет: оба AC падают первой строкой (`node_test_name` отсутствует).
- merge_after не ставил: строки «Порядок: после …» в ТЗ нет; «Условие старта» (zone-reorder с 01M8W8S2RTQNM3BG6YGGKM585K) — решение Оператора, вынесено в «Не входит».

## Не сработало
- guard поднял сигнал «затронут инвариантный механизм» по путям, упомянутым только как «только чтение» (`scripts/guard.py` и др.) — закрыто секцией «Оценка объёма» (монолит + «Прогноз диффа: 6 КиБ»).

## Где остановился
- Шаг завершён.

## Чего не хватило
- Сигнал инвариантов в guard (`_zone_paths`) считает любой упомянутый путь, а не зоны — дольше всего выяснял, откуда сигнал.
