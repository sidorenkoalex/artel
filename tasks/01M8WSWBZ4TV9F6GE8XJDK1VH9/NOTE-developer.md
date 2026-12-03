# Записка developer

## Выяснено
- Правка — условие в `record_criterion` (acceptance.py): `node_test_name`
  до rsplit при `not cfile.labelled and not vitest`.
- tests/test_advance_gates_acceptance.py — 8 passed; plank-run — 1 passed;
  тесты вызывающих (4 файла) — 49 passed. Карта регенерирована.

## Не сработало
- `pytest -n 4` в шаге: воркеры падают («node down») — гонять без -n.

## Где остановился
- Шаг завершён, PLAN.md status: ready.

## Чего не хватило
- Ничего.
