# Записка analyst

## Выяснено
- ТЗ достаточно, пишется SPEC (без QUESTIONS).
- Закрытие при `done`: `fsm_merge_gate.py:1601-1602` зовёт `_finalize_done_state`, затем `cleanup._commit_closing` — значит, удержание при `done` можно повесить на путь в `cleanup.py` (зона), не трогая `fsm_merge_gate.py` (только чтение).
- Разница-приложение ТЗ (`CLAUDE.md`, `skills/conventions-core.md`): строки контекста совпадают с файлами worktree (CLAUDE.md:29-41, skills/conventions-core.md:9-19). `git apply --check` не прогнан: составная команда отклонена песочницей.
- Защищённые пути в `zones:` гейт SPEC отказывает (`fsm.py:1439`), поэтому файлы приложения названы в «Материалах», не в zones.
- `artel.main()` без argv: тест разбора идёт через `artel._cmd_new`/`sys.argv` (`tests/test_new_argv_parsing.py:162-173`).

## Не сработало
- Bash с `cd …;` и переменными отклоняется — нужны одиночные команды с абсолютными путями.

## Где остановился
- SPEC.md написан (status: ready, budget 45, 9 AC), guard: ок. Поверхности: notes.backlog_link_check, notes.apply_expected_state, notes.closing_backlog_state (новые публичные имена). Секция деления — обоснование монолита + запасная граница деления по notes.py.

## Чего не хватило
- Как пульт классифицирует CLAUDE.md (защищён или нет): не проверял, файлы приложения положил в «Материалы».
