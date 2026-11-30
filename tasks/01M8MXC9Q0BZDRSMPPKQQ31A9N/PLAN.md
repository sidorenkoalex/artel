---
task: 01M8MXC9Q0BZDRSMPPKQQ31A9N
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: doctor — строки бэклога «в задаче», чья задача завершена или отсутствует

## Подход
Три слоя, как в SPEC.

- `orchestrator/notes.py` — разбор документа и чтение без сети:
  - `table_rows(text)` — все строки трёх таблиц `SECTION_HEADINGS` после
    шапки и разделителя в порядке файла (`_iter_table_rows`; прежний
    `_iter_matching_rows` переписан поверх него фильтром по ключу — перебор
    один, поведение `note --set-state` прежнее);
  - `task_row_id(line)` — идентификатор строки «в задаче» по последней
    ячейке (`^в задаче ([0-9A-Za-z]+)`), иначе `None`;
  - `backlog_task_rows(text)` — поверхность AC-1 (`table`, `row`, `task_id`),
    `row` — форма `_dropped_rows` (`" | ".join(_row_cells(line))[:80]`);
  - `known_origin_backlog()` — `(текст, причина)`: клон артели
    (`workspace.repo`) без `.git` — причина; вершина `_known_origin_main`
    пустая — причина; `git show <sha>:docs/backlog.md` отказал — причина.
    Ни fetch, ни `ensure_clone`, ни записи.
- `orchestrator/doctor/misc_checks.py`:
  - `backlog_task_rows_verdict(text, tasks, pending)` — чистое правило
    (AC-2, AC-4): вид `done`/`killed`/`divided`/`absent`; неоднозначность —
    ключ `в задаче <id>` подстрокой в ≥2 строках `table_rows` (полных, не
    усечённых); удержанная запись `set-state`, чей ключ — подстрока полной
    строки, — команда `artel.py note --flush` (и при неоднозначности тоже,
    `ambiguous` остаётся истинным, слова о неоднозначности остаются);
  - `check_backlog_task_rows(conn)` — читает `known_origin_backlog`,
    собирает `tasks` из `store.all_tasks` (`closed_as == CLOSED_AS_DIVIDED`,
    части по `parent_task_id`), `pending` — `notes.pending_notes()`; отказ
    чтения — `skip` с причиной; любое исключение чтения — тоже `skip`.
- `doctor/__init__.py` — реэкспорт; `doctor/cli.py` — строка в `all_checks`
  рядом с `check_pending_notes`.

## Шаги
1. notes.py: `_iter_table_rows`, `table_rows`, `task_row_id`,
   `backlog_task_rows`, `known_origin_backlog`.
2. misc_checks.py: правило и строка; фасад и `all_checks`.
3. Карта `scripts/codebase_map.py`; прогон долгоживущих файлов задачи и
   `tests/test_notes_module.py`, `tests/test_doctor.py`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 2 |
| 2 | 1 |
| 3 | 2 |
| 4 | 2 |
| 5 | 1, 2 |
| 6 | 2 |
| 7 | 1, 2 |
| 8 | 3 (тесты написал test_author, долгоживущие файлы задачи) |

## Влияние на систему
- `note --set-state/--append/--drop` ищут строку через `_iter_matching_rows`;
  он переписан на общий перебор без смены семантики (те же разделы, та же
  граница `## `, тот же пропуск шапки и разделителя, порядок — по разделам,
  как был) — покрывает `tests/test_notes_module.py`.
- Новая строка `doctor` — только `warn`/`ok`/`skip`, `fail` не бывает: код
  выхода `doctor` не меняется. В песочницах без клона артели — `skip`.
- Гейты, лимиты, тесты не трогаются. Откат — revert merge-коммита.

## Риски
- `git -C <клон>` без `.git` поднялся бы к родительскому репозиторию — поэтому
  наличие `<клон>/.git` проверяется до вызова git.

## Предложения системе
