# Записка developer

## Выяснено
- notes.py: `_iter_table_rows` (общий перебор строк трёх таблиц), `_iter_matching_rows` теперь фильтр поверх него; новые `table_rows`, `task_row_id`, `row_text` (форма `_dropped_rows`, он тоже переведён на неё), `backlog_task_rows`, `known_origin_backlog` (клон без `.git` → причина; `_known_origin_main` пуст → причина; `git show <sha>:docs/backlog.md` отказал → причина).
- misc_checks.py: `backlog_task_rows_verdict` (чистое правило), `check_backlog_task_rows(conn)`; фасад `doctor/__init__.py`, строка в `all_checks` после `check_pending_notes`.
- Команды в тексте — с префиксом `artel.py`; удержанная запись даёт `artel.py note --flush` для любого вида, включая divided/absent.
- Прогоны: оба долгоживущих файла задачи — 81 passed; test_notes_module + test_doctor + gitlab_doctor_probe — 245 passed. Карта регенерирована. guard PLAN.md — ок.

## Не сработало
- `pytest -n 4` в шаге — узлы xdist падают «Not properly terminated»; без `-n` идёт.

## Где остановился
PLAN.md status: ready; код в worktree не закоммичен (коммитит пульт).

## Чего не хватило
- (нет)
