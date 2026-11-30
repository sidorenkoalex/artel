## Выяснено
- Правило `targets.sandbox_error` + вызов в `targets.check` (после `ref_required`) закрывает и запись пульта, и локальный слой (`merge_local` зовёт `check`), и `target-set` (сверка через `merge_local`).
- Прежняя проверка не-строки в `_check_local_sections` оставлена — даёт `'policy.sandbox'` для AC-2 (г).
- Девять функций мандата переведены на `policy.ref_required`; затронутые модули — 256 passed, планка — 3 passed.

## Не сработало
- `ls`, `sed -i` в составной команде — отклоняются сторожем bash; мутацию делал через Edit.

## Где остановился
- Шаг завершён, PLAN.md status: ready.

## Чего не хватило
- —
