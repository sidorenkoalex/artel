---
task: 01M8Y1F3H4E1WSP8RGMMP0NA8V
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: отметка исполнения manual-критерия — условие approve на приёмке и на гейте мержа

## Фаза A — план
- Таблица покрытия PLAN полна: требования 1–7 → шаги 1–6 (требование 6 «не меняется» — ключ `strict` по умолчанию выключен, проверено по diff `orchestrator/fsm_autogate.py`: прежние вызывающие `_plank_sources` (`fsm_autogate.py:209`, `:435`) ключ не передают).
- Шаги — единицы размера MR; подход (модуль по образцу `verify.py`, ленивый импорт в `fsm` из-за цикла fsm → manual_check → fsm_autogate → advance_gates.acceptance → fsm) с архитектурой не конфликтует.
- «Влияние на систему» соответствует diff: 4 файла `orchestrator/`, тесты задачи, подготовка стендов перечней требования 7; `tests/sandbox.py`, `tests/test_invariants.py`, `scripts/` не тронуты. Откат — revert merge-коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `fsm_autogate.acceptance_manual_numbers`: порядок правило → `artifact_source.resolve` → SPEC.md (`show`, `None` → «… SPEC.md не прочитан …») → `guard.requires_ac_markup` → `_plank_sources(strict=True)`. Неответ `ls_tree` и непрочитанный файл (с путём) — причина; пустая планка — `not has_files`, где `has_files = bool(py_paths or pairs)` (хвост `_plank_sources`, `fsm_autogate.py:183–193` — прочитал, чтобы сверить «долгоживущие без разовых» с требованием); пустая строка причины долгоживущих заменена текстом. Номера — только `kind == "manual"`. |
| 2 | OK | `manual_check.py`: константы, `mark_detail`, `chain` (до первого не-слияния включительно), `head_chain` с `--first-parent --parents --max-count=100`, `refusal` (визит, actor/action, sha из цепочки, последняя отметка, порядок частей «fail» → «без отметки»), общий помощник `_read` для `pending`/`approve_refusal`, `approve_refuses` зовёт обе по имени модуля, подсказки — из `pending`; `cmd_manual_check` — признак роли до `lease.run_task_command`, порядок отказов как в требовании, запись с полным sha головы и `summary.strip()`. Строка действия входа `state -> acceptance` совпадает с форматом журнала переходов (`brief.py:1533–1558` — `state -> <состояние>`). |
| 3 | OK | `fsm.py:1721–1728`, `:1770–1775` — первые действия обоих обработчиков, до свежести/подтяжки и до мьютекса/зависимостей; флаги не участвуют. |
| 4 | OK | Модульный импорт, `_manual_check_args` (ровно 5), ключ диспетчера, строка «Команды:», абзац после `verify-ok`; в `_ROLE_ALLOWED_COMMANDS` нет (AC-11 диспетчера зелёный). |
| 5 | OK | `test_ac2_closing_…`: голова `rev-parse`, по вызову `manual-check` на AC-90…AC-<89+manual> с `assertTrue(ok)`; прочее не тронуто (AC-17 зелёный); настоящая проверка исполняется (AC-21 зелёный). |
| 6 | OK | Автогейт, `_acceptance_manual_criteria`, «что проверит approve», канарейка, `reject` не тронуты. |
| 7 | OK | Подмена `approve_refuses → False` в подготовке стендов: `setUp`/`setUpClass` песочниц, списки патчей `MergeEnv`/`Env`/`MergeOutcomeSandbox`, фикстура `halted`, autouse-фикстуры `no_manual_check` модулей; декоратор — только на `test_ac11_unreadable_docs_ref_refuses`. `MergeSandbox` файла закрытия — свой класс (`test_01m4m67…merge_closing.py:231`), подмена `main_ci.MergeSandbox` его не накрывает. Тесты задачи снимают подмену `importlib.reload` и утверждают настоящую функцию (AC-12). AC-22 (все 84 узла, утверждения и вызовы `approve` равны базе) зелёный. Мандат — ANSWER-2. |

Тесты: каждый новый тест несёт «Ловит мутацию» с наблюдаемым расхождением (например, `test_ac13_merge_gate_approve_refused_with_every_flag` — без проверки на `merge_gate` вызывается `merge_gate_refuses`, `gates != []`); тесты `tests/test_fsm_autogate.py` и новых файлов помечены `Группа: долгоживущий` — свойство после мержа держится в `tests/`. «Изменённые утверждения тестов» в пакете — только данные фикстуры `halted` (добавлен третий менеджер в `with`, словарь `yield` тот же) — покрыто мандатом ANSWER-2, утверждения не менялись.

## Замечания

Замечаний уровня blocker/major/minor нет.

Наблюдения (не замечания, правки не требуют):
- `approve_refuses` читает планку и голову дважды (`approve_refusal`, затем `pending`) — так задано SPEC (требование 2, разделение для подмены в тестах); цена — второй `git rev-list` и второй `show` только на пути отказа.
- Перебазирование/сжатие ветки (`pull.prepare_branch`) идёт на переходе `in_dev -> verifying`, т.е. до нового визита приёмки; подтяжка на `approve` приёмки — `git merge` (`pull.evaluate`) — коммит-слияние, отметку не снимает. Сценария «пульт сам сдвигает голову не-слиянием между отметкой и approve» в diff-окрестности не нашёл.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: замечаний в этой итерации не заведено.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_manual_check.py tests/test_fsm.py tests/test_artel.py tests/test_fsm_autogate.py tests/test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py` — 61 passed, 11 subtests passed.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01M8Y1F3H4E1WSP8RGMMP0NA8V` — 4 passed (AC-16 живой путь с git, AC-17, AC-21, AC-22), код выхода pytest 0.
- `python3 -m pytest -q -p no:cacheprovider -p no:xdist tests/test_invariants.py tests/test_suite_lock.py tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py` — 109 passed, 1239 subtests passed (инварианты не покраснели; файл закрытия с правкой требования 5 и декоратором зелёный). Попытка того же с `-n 8` упала на старте воркеров xdist («node down») — окружение шага, не тесты.
- `grep` по `docs/codebase-map.md` — `manual_check` (43 вхождения) и `acceptance_manual_numbers` в карте есть; CI коммита 5127112b зелёный (пакет).

## Предложения системе
- Прогон `pytest -n 8` в шаге ревьювера падает «node down: Not properly terminated» на старте воркеров (окружение роли) — либо назвать в миссии прогон без xdist, либо разобрать причину в `runner.role_env`.
