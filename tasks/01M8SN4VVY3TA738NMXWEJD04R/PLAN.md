---
task: 01M8SN4VVY3TA738NMXWEJD04R
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: note печатает строку итога при успешной отправке

## Подход
Строку итога печатает сам путь одной записи `_run` (`orchestrator/notes.py`):
раздел, в который легла правка, известен только там — его возвращает
`_fetch_and_build` → `_build_for` (у вставки и `--now` — раздел вызова, у
видов по ключу — раздел найденной строки ключа через `_find_unique_row`).
Печать — сразу после `_commit_and_push`, вернувшего sha, и только для видов
заметок: `doc-commit` и `--apply` исключены, их строку по-прежнему печатает
вызывающий код (`_doc_commit_request`, ветка `--apply` в `cmd_note`) — иначе
строка задвоилась бы (AC-6). Удержание окном возвращает `None` до коммита,
отказ push уходит в `sys.exit` — строки в обоих случаях нет.

`_sent_line` переименован в публичную `sent_line` (требование 4); вне модуля
на старое имя никто не ссылался (`git grep _sent_line` — только
`orchestrator/notes.py`). Флаш правок конфигурации в `_flush_pending` печатает
`sent_line(request, request["path"], sha)` только при `sha is not None`;
`SystemExit`/`OSError` идут прежними ветками `continue` без строки.

## Шаги
1. `orchestrator/notes.py`: `_sent_line` → `sent_line`; печать в `_run` для
   видов заметок после успешного push; печать в `_flush_pending` после
   успешного `_attempt` правки конфигурации. Карта `docs/codebase-map.md`
   перегенерирована (`python3 scripts/codebase_map.py`).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 (`_run`) |
| 2 | 1 (`_flush_pending`) |
| 3 | 1 (печать только при sha; doc-commit/apply исключены в `_run`) |
| 4 | 1 (переименование) |

Проверка: долгоживущие файлы задачи
`tests/test_01m8sn4vvy3ta738nmxwejd04r_sent_line.py`,
`tests/test_01m8sn4vvy3ta738nmxwejd04r_note_output.py` и соседние
`tests/test_notes_module.py`, `tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py`,
`tests/test_doc_commit_module.py` — 236 passed; прочие файлы, зовущие
`cmd_note`/`_flush_pending` (role_environment, role_refusal, project_area,
mutex_readers_all_rows, backlog_link_flow) — 88 passed. Своих тестов не
добавлял: все свойства SPEC покрыты долгоживущими файлами задачи.

## Влияние на систему
Меняется только вывод `note` при успехе и флаша правки конфигурации; код
выхода, коммиты, журнал, удержание и отказы не тронуты. Гейты, лимиты и
тесты не ослаблены, существующие тесты не правились. Откат — revert
merge-коммита.

## Риски
Внешние сценарии, разбирающие вывод `note` как пустой при успехе, увидят новую
строку — в репозитории таких нет (`git grep cmd_note` по `orchestrator/`).

## Предложения системе
- `python3 -m pytest … -n 4` в worktree роли падает «node down: Not properly
  terminated» на всех воркерах (xdist в окружении роли) — прогон шёл без `-n`,
  ~11 минут на 10 файлов; стоит отметить в coding-standards, что `-n` в шаге
  роли не работает.
