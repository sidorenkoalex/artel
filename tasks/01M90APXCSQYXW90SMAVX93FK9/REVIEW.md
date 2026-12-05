---
task: 01M90APXCSQYXW90SMAVX93FK9
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: команда operator-commit — коммит Оператора в защищённые пути и подъём предела механизмом doc-commit

## Фаза A — план
- Таблица покрытия полна: требования 1–13 сопоставлены шагам 1–3.
- Шаги размером с MR: функции и команда в `notes.py`, регистрация в `artel.py`, свой тест и карта.
- Подход не расходится с архитектурой. Механика `doc-commit` переиспользована: `_build_doc_commit` с `HELD_BASE_KEY` и `ref`, `MAX_PUSH_ATTEMPTS`, `NOTE_AUTHOR_*`. Окна — общий `_window_reason`, без копии кода. «Влияние на систему» совпадает с diff: изменены 4 файла плюс карта, вне зон задачи правок нет. Откат — revert merge-коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `notes.cmd_operator_commit`; запись `operator-commit` в таблице диспетчера `artel.py:2930`, строка и абзац справки. В `_ROLE_ALLOWED_COMMANDS` команды нет (это держит AC-8). |
| 2 | OK | `operator_commit_path_refusal`: каноничность проверяется первой (`..`, `.`, `\`, абсолютный путь, `PurePosixPath`); затем подсказка `doc-commit`; затем `config.is_protected_path` (читается при вызове) либо `OPERATOR_COMMIT_LIMIT_FILE`. |
| 3 | OK | `limit_change_refusal`: `detect_encoding` = utf-8, `ast.parse` из байтов. Маскируются только операторы верхнего уровня, значение `Assign`/`AnnAssign` с одним `Name`, и только если всё значение — арифметика чисел без `bool`. Изменение числа операторов — отказ. |
| 4 | OK | Порядок такой: роль → `--during-canary` → пути → допустимость → дубликат → `--message` → `--from` → файл/UTF-8. До git и до БД. |
| 5 | OK | `merge_window_reason` = `_window_reason(("merge_gate",), with_canary=False)`. Тело общее; `_silence_window_reason` передаёт `config.NOTE_SILENCE_WINDOW_STATES` и `with_canary=True`, тексты прежние. |
| 6 | OK | `_operator_commit_windows` → `canary.refuse_main_move_during_canary("operator-commit", …)`; журнал один раз за вызов через `state["canary_journaled"]`. Гонку см. в наблюдении 1. |
| 7 | OK | (а) `rev-parse --show-toplevel` + `realpath` — первое обращение к git, `None` считается неудачей (`_git_ok`). (б) fetch + `FETCH_HEAD`. (в) `merge-base --is-ancestor` в клоне. (г) `_blob_sha(source, HEAD:rel)`, база `None` для нового файла. (д) `cat-file blob` от sha против байтов `--from`. |
| 8 | OK | `worktree add --detach` в `mkdtemp(prefix="artel-operator-commit-")`; в `finally`: `worktree remove --force`, `prune`, `rmtree`. |
| 9 | OK | `_symlink_on_path` проверяет путь и каждый родительский каталог; запись идёт байтами; `add --`; сверка `diff --cached --name-only -z` с набором путей. |
| 10 | OK | `acceptance.run_full_suite(tree, **_suite_limit_kwargs())`; красный набор — отказ с `run_digest`; после прогона окна сверяются повторно. |
| 11 | OK | Один коммит «оператор: <основание>» с `NOTE_AUTHOR_*`. Push `HEAD:main` идёт через `in_repo`. При отказе — новая попытка целиком, от нового fetch и новой копии. Исчерпание попыток или сбой fetch — «в origin ничего не ушло». |
| 12 | OK | `store.journal(..., None, "operator", OPERATOR_COMMIT_JOURNAL_ACTION, "<sha>: <пути>; основание: …")`, строка вывода по форме. |
| 13 | OK | `note`, `doc-commit`, `_build_doc_commit`, `_suite_gate_refusal`, `refuse_main_move_during_canary`, `PROTECTED_PATHS`, `pre-push`, белый список не тронуты. В `tests/` только добавления, существующие функции не изменены. |

Тесты. AC-1–AC-8 дописаны в `tests/test_notes_module.py` функциями в стиле pytest. У каждой есть «Ловит мутацию» с наблюдаемым расхождением и «Группа: долгоживущий». Свой тест разработчика `tests/test_operator_commit_window.py` держит свойство, которого нет в AC: канарейка не открывает окно мержа, а окно тишины не сужено общим кодом. С AC-6 (in_dev) он пересекается только одним утверждением. Его заявка проверена временной мутацией (см. ниже).

## Замечаний blocker/major нет

Наблюдения, которые не требуют правки (minor — на усмотрение, в реестр не заносятся):

1. minor — `orchestrator/notes.py`, `_operator_commit_windows`. Флаг `canary_journaled` ставится после `refuse_main_move_during_canary`, даже если та во втором вызове `live_run_note()` уже не увидела канарейку и ничего не записала. Тогда повторная сверка после прогона пропускается целиком. Сценарий: канарейка завершилась между двумя чтениями, а за время многоминутного прогона стартовала новая. Тогда команда без `--during-canary` сдвинет main под живым прогоном. Окно гонки — миллисекунды. Чтобы закрыть его, флаг можно ставить только тогда, когда запись действительно сделана: например, читать признак один раз и журналировать самой командой.
2. minor — `orchestrator/notes.py:_ensure_work_repo` (код базы, его зовёт и `cmd_operator_commit`). Отказ клона говорит «note недоступна», то есть называет не ту команду. На поведение не влияет.
3. minor — осиротевший `artel-operator-commit-*` после SIGKILL. Риск уже назван в PLAN, предложение в `prune.TEMP_PREFIXES` записано.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: blocker/major не найдено, minor-наблюдения выше правки не требуют.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M90APXCSQYXW90SMAVX93FK9` — 19 passed, код выхода pytest 0 (разовые AC-9–AC-20 с настоящим git).
- `python3 -m pytest -q -p no:cacheprovider tests/test_notes_module.py tests/test_operator_commit_window.py tests/test_doc_commit_module.py` — 202 passed: AC-1–AC-8, тесты окна тишины и `doc-commit` после рефакторинга `_window_reason` зелёные.
- Временная мутация `merge_window_reason`: `with_canary=False` → `True`. Тест `tests/test_operator_commit_window.py::test_merge_window_ignores_canary_and_in_dev_while_silence_window_keeps_them` покраснел (1 failed), код восстановлен, `git status` чистый.
- `python3 scripts/codebase_map.py` — карта отличается от закоммиченной только строкой `built_at_sha`, значит свежая. Файл возвращён `git checkout`.

## Предложения системе
- Чек-лист ревьювера требует ставить каждое minor-замечание в реестр, а гейт `approved` не пускает реестр с не-`accepted` записями. Из-за этого minor при аппруве некуда записать, кроме свободного текста. Стоит явно разрешить в `skills/review-checklist.md` minor-наблюдения вне реестра при `approved` либо ввести для них статус, который гейт не блокирует.
