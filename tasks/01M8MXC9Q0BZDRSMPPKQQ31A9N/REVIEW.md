---
task: 01M8MXC9Q0BZDRSMPPKQQ31A9N
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: doctor — строки бэклога «в задаче», чья задача завершена или отсутствует

## Фаза A: план
- Таблица покрытия полна: требования 1–8 разнесены по шагам 1–3; шаги — модуль разбора (`notes.py`), правило и строка (`misc_checks.py` + фасад/`all_checks`), карта и прогон — размер MR, не микрооперации.
- Подход не конфликтует с архитектурой: чтение без сети переиспользует `_known_origin_main`, перебор строк — общий с `note --set-state` (`_iter_table_rows`), так что неоднозначность считается ровно теми строками, среди которых ищет `_find_unique_row`.
- «Влияние на систему» = diff: 4 файла кода зоны SPEC (+ карта), `tests/` вне лока не тронут, гейты/лимиты не тронуты, `fail` строка не даёт. Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `notes.py::known_origin_backlog` — `git show <known>:docs/backlog.md`, sha из `_known_origin_main` (rev-parse без fetch); клон не заводится (`workspace.repo` — только путь); `.git` проверяется до git, чтобы не подняться к родительскому репозиторию. Строка в `all_checks` (`cli.py:277`) одна, ветки `--fix` нет. |
| 2 | OK | `task_row_id`: `re.match(r"в задаче ([0-9A-Za-z]+)")` по последней ячейке `_row_cells` (ячейки уже без крайних пробелов); жадная цепочка кончается на первом ином знаке; форма ULID не требуется. |
| 3 | OK | `tasks.get(task_id)` — точное совпадение; `done`/`killed` — расхождение, прочие состояния — нет, отсутствие — `absent`. |
| 4 | OK | `warn`, число, `[n] таблица: «строка» — id: вид; команда`; строка — `row_text` (та же форма, что `_dropped_rows`, который переведён на неё же); divided — «задача поделена на id (state), …» без команды; absent — «задачи нет в базе». |
| 5 | OK | Неоднозначность — `key in other` по полным строкам всех трёх таблиц (`table_rows`), удержанная `set-state` — `record["key"] in line` по полной строке; held → `artel.py note --flush` с сохранением слов о неоднозначности и `ambiguous=True`; указание Оператора п.7 (flush и у divided/absent) выполнено. |
| 6 | OK | `ok` — «строк «в задаче»: N, расхождений с базой нет». |
| 7 | OK | Три причины `skip` в `known_origin_backlog`, плюс `except Exception` → `skip` в `check_backlog_task_rows`. |
| 8 | OK | Тесты — только в долгоживущих файлах задачи, у каждого «Ловит мутацию: …»; существующие тесты не изменены (diff `tests/` пуст вне перечня лока). |

Указание Оператора на гейте SPEC, пункты 1–5 и 7, сверено по долгоживущим файлам: п.1 — `test_ac4_held_record_reaches_check_line`; п.2 — `test_ac1_long_row_key_past_80_chars`, `test_ac4_long_row_key_and_ambiguity_by_full_row`; п.3 — сравнение через `parts()` как множество в `test_ac3_…`; п.4 — снимок `shared_state_snapshot` только вокруг `check_backlog_task_rows` (`checked`), `doctor_lines` без снимка; п.5 — `test_ac5_clone_dir_not_a_repository_is_skip_like_no_clone` с проверкой, что родители — не репозитории; п.7 — `test_ac4_held_record_on_row_without_command_names_flush`. Расхождений с указанием нет.

Цена тестов (ADR-0032): AC-1/2/4 — малые, на функциях поверхности; AC-3/5/6 — средние, на настоящем git — соответствует размерам критериев. Логика правила в команде не повторена: `check_backlog_task_rows` только собирает входы и берёт исход из `backlog_task_rows_verdict`.

## Замечания
Блокирующих и major нет. Наблюдения без требования правки:
- minor — orchestrator/doctor/misc_checks.py:155 — `_backlog_tasks(conn)` и `pending_notes()` стоят вне `try`: сбой БД уронил бы строку исключением. SPEC требование 7 говорит только о непрочитанном файле, а БД у `doctor` общая для всех строк — сбой здесь заметят и другие проверки; правки не требует.
- minor — orchestrator/doctor/misc_checks.py:95 — у поделённой задачи без частей текст «задача поделена на » обрывается пустым списком; в БД `closed_as=divided` без частей не возникает штатно — вкус.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: обе позиции «Замечаний» — minor-наблюдения без требования правки.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8MXC9Q0BZDRSMPPKQQ31A9N` — отказ «планки нет» (в `refs/artifacts/…` нет `test_*.py`; критерии закрыты долгоживущими файлами `tests/`), pytest не запускался.
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_rule.py` — 81 passed.
- `python3 -m pytest -q -p no:cacheprovider tests/test_notes_module.py tests/test_doctor.py tests/test_01m5wcxbr9k8cn586w1ap3zn6q_gitlab_doctor_probe.py` — 245 passed (рефакторинг `_iter_matching_rows` не сломал `note --set-state/--append/--drop`; песочницы без клона дают `skip`).
- Временные мутации (скрипт в каталоге документов, код восстановлен, `git status` чист, скрипт убран `task-rm`), прогон двух файлов задачи: pending → `[]` в строке — 1 красный (`test_ac4_held_record_reaches_check_line`); неоднозначность только среди строк «в задаче» — 3 красных; удержанная запись по усечённой строке — 5; признак деления игнорирован — 1; поиск задачи по началу id — 2; `git show HEAD:` вместо известной вершины — 4; поиск `в задаче` по всей строке — 11. Все заявленные мутации ловятся.
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md` — расхождение только в `built_at_sha`, карта свежа; регенерация отменена `git checkout -- docs/codebase-map.md`.

## Предложения системе
- Bash-песочница роли отклоняет heredoc с `{`/`'` и shell-функции («expansion obfuscation», «function_definition») — приём «временная мутация» из review-checklist удобнее делать скриптом в каталоге документов + `task-rm`; стоит упомянуть это в скиле.
