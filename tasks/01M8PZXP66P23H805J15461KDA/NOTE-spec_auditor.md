# Записка аудитора SPEC

## Выяснено
- Факты SPEC/ТЗ о коде сходятся: notes.py `_find_unique_row`:633, `_apply_set_state`:675 (заменяет ячейку целиком и пересобирает строку `"| " + " | ".join`), `_hold_pending`:336, `_flush_batch`:1426, `known_origin_backlog`:614; cleanup.py `_cmd_kill`:621 (`_skip_closing_unsynced`:689 / `_commit_closing`:691 только при `won`); fsm_merge_gate.py:1601-1602.
- `note --flush` при пустом удержании fetch не делает (`_flush_pending`:1553 — `_flush_batch` не зовётся; `cmd_note`:1739) — совет «освежить вершину `note --flush`» из требования 3 ложен в этом случае.
- `_flush_batch`:1466 — запись, отказавшая в построении, остаётся удержанной; правило снятия записи по требованию 8 — новая ветка.
- `catalog.cmd_new`:953 зовёт `workspace.ensure_clone` (при отсутствии клона — клонирует); существующий клон не трогает (workspace.py:197).

## Не сработало
- Опыт git во временном каталоге отклонён разрешениями.

- Разница ТЗ без заголовков `diff --git`: `guard.plan_appendices` её отвергает (scripts/guard.py:762-766), «дословно» в требовании 12 с этим конфликтует.
- `kill` при сдвинутой голове ссылки выигрывает переход и зовёт `_commit_closing` (store.py:1327 пропускает killed).

## Где остановился
- SPEC-AUDIT.md сдан: verdict concerns, О-1…О-8, guard ок.

## Чего не хватило
- Опыта git (отказ разрешений); поиск, сдвигает ли `new`/`kill` известную клону вершину (`workspace._fetched_base` с `--refmap=`), занял дольше всего.
