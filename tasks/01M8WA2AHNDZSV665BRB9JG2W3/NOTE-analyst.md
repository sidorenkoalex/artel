# Записка аналитика

## Выяснено
- Шаг 3 (второй возврат с гейта SPEC, два решения): оба внесены, status: ready, guard ок.
- Решение 1: AC-2 случай 2 — одна трата $24,994 при потолке $25 → `enforce_budget` ложь, задача в `in_dev`; строка «Ловит мутацию» — «$24,994 из $25 даёт эскалацию». Python: round(24.994,2)=24.99, round(24.994*100)=2499, ceil(...)=2500, 24.994>=24.99 True. `store.charge` не округляет (store.py:1033).
- Решение 2: в «Матрице неослабления» добавлены строки `orchestrator/budget.py::budget_block` (:376) и `orchestrator/budget.py::enforce_budget` (:394, :415), «Чем покрыто после» — tests/test_budget.py (AC-1/AC-2) и прежние tests/test_spec_budget.py, test_budget_live_lease_and_escalation.py, test_journal_warning_once.py (все зовут эти функции, проверено grep).
- Ссылки на черновик `ANSWER-CR6-mandate.md` заменены на `ANSWER-1.md` (мандат подан).
- `mandate.matrix_refusals(SPEC, [], test_ids=<2 id мандата>)` → [] — форма матрицы годна.

## Не сработало
- `cmd; echo rc=$?` в Bash отклоняется сторожем — guard звать без `$?`.

## Где остановился
- Шаг завершён.

## Чего не хватило
- Ничего существенного.
