---
task: 01M90APXCSQYXW90SMAVX93FK9
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: команда operator-commit — коммит Оператора в защищённые пути и подъём предела механизмом doc-commit

## Подход
Команда живёт в `orchestrator/notes.py` рядом с `doc-commit` и берёт его
механику: клон артели `_work_dir()`, свежий fetch на каждую попытку,
сверку базы `_build_doc_commit` (база — blob `HEAD:<путь>` копии `--from`
под `HELD_BASE_KEY`, `ref` — sha `FETCH_HEAD` сразу после fetch), повтор
push до `MAX_PUSH_ATTEMPTS`, идентичность `NOTE_AUTHOR_*` и префикс темы
«оператор: ».

Отличия от `doc-commit`:
- запись, прогон и коммит — во временной рабочей копии
  `git worktree add --detach <tmp>/tree <sha>` (каталог
  `tempfile.mkdtemp(prefix="artel-operator-commit-")`, вне `.artel/`), снятой в
  `finally` (`worktree remove --force`, `worktree prune`, `rmtree`): общий
  клон двигают `note`/`doc-commit` принудительным checkout (AC-13);
- гейт полного набора всегда, без `--accept-red`; удержания записи нет —
  сбой fetch или исчерпание push — отказ «в origin ничего не ушло»;
- окно — не окно тишины, а окно мержа: `_silence_window_reason` и новая
  `merge_window_reason` стали обёртками общего `_window_reason(states,
  with_canary)`, тексты и результаты окна тишины прежние;
- канарейка — `canary.refuse_main_move_during_canary("operator-commit", …)`
  до git и повторно после прогона; строка журнала одна за вызов (флаг
  состояния вызова).

Допустимость пути (`operator_commit_path_refusal`) — неканоничный путь
отказан первым, путь `doc-commit` — отказ с подсказкой, затем
`config.is_protected_path` (перечень читается в момент вызова) или
`OPERATOR_COMMIT_LIMIT_FILE`. Сверка предела (`limit_change_refusal`) —
`tokenize.detect_encoding` = utf-8, `ast.parse` из байтов, сравнение дампов
операторов верхнего уровня без позиций, где числа маскируются только в
значении `Assign` с одной целью-`Name`/`AnnAssign` и только если всё значение
— арифметика числовых констант (не `bool`).

Предок `HEAD` копии `--from` сверяется в клоне артели (`merge-base
--is-ancestor <HEAD --from> <sha>`): объекта свежего sha в `--from` может не
быть, а локальный коммит `--from` клону неизвестен — оба случая дают отказ
«правка должна быть незакоммиченной». Байты прежнего `orchestrator/config.py`
читаются `gitcmd.read(... cat-file blob)` — `in_repo` текстовый.

Бюджет SPEC не пересматривается.

## Шаги
1. `notes.py`: `_window_reason` + `merge_window_reason`,
   `operator_commit_path_refusal`, `limit_change_refusal`, константы
   (`OPERATOR_COMMIT_LIMIT_FILE`, `OPERATOR_COMMIT_JOURNAL_ACTION`),
   `cmd_operator_commit` с разбором, сверкой свежести, временной копией,
   гейтом набора, push с повтором, журналом и строкой вывода.
2. `artel.py`: запись `operator-commit` в таблице диспетчера и строка/абзац
   справки; белый список команд роли не трогается.
3. Свой тест `test_merge_window_ignores_canary_and_in_dev_while_silence_window_keeps_them`
   в отдельном файле `tests/test_operator_commit_window.py` (свойство, не
   покрытое AC-1–AC-8). Общий `tests/test_notes_module.py` несёт
   долгоживущие функции задачи — функция вне их перечня там отказана гейтом
   кода вне тестовых функций, поэтому файл модуля оставлен байт в байт как
   у test_author. Регенерация `docs/codebase-map.md`.

Проверка: `plank-run` — 19 passed; `python3 -m pytest
tests/test_operator_commit_window.py tests/test_notes_module.py
tests/test_doc_commit_module.py` — зелёные;
тесты `tests/test_artel*.py` — 16 passed; свой тест покраснел на мутации
`with_canary=True` в `merge_window_reason`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 2 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1, 3 |
| 6 | 1 |
| 7 | 1 |
| 8 | 1 |
| 9 | 1 |
| 10 | 1 |
| 11 | 1 |
| 12 | 1 |
| 13 | 1, 2 |

## Влияние на систему
- `_silence_window_reason` переписан на общий код: тот же порядок проверок
  (канарейка, держатели мьютекса, задачи), те же тексты, состояния —
  `config.NOTE_SILENCE_WINDOW_STATES`, прочитанный в момент вызова;
  существующие тесты окна тишины (`test_window_*`, `test_project_*`) зелёные.
- `note`, `doc-commit`, `doc_commit_content`, `_build_doc_commit`,
  `_suite_gate_refusal`, `canary.refuse_main_move_during_canary`,
  `config.PROTECTED_PATHS`, хук `pre-push`, белый список роли — не изменены.
- Новая команда — канал Оператора в защищённые пути; закрыт рубежом роли
  первым действием и отсутствием в `_ROLE_ALLOWED_COMMANDS`; гейт полного
  набора без обхода. Ни один гейт, тест или лимит не ослаблен.
- Главная копия и общее дерево клона не трогаются; временная копия
  снимается при любом исходе (список рабочих копий клона прежний).
- Откат — revert одного merge-коммита задачи.

## Риски
- Исполняемая конфигурация (`**/conftest.py`, `pyproject.toml`) проходит
  гейт набора и при ослаблении тестов — смысл правки остаётся решением
  Оператора (SPEC «Не входит»).
- До трёх полных прогонов при частых `note` в origin (повтор push).
- Секундный зазор между повторной сверкой окна и push — как у `doc-commit`.
- Временный каталог в системном tmp при аварийном завершении процесса
  (SIGKILL) останется вместе с записью рабочей копии клона; следующий
  `worktree prune` снимет запись, каталог — нет (префикс
  `artel-operator-commit-` не входит в `prune.TEMP_PREFIXES`).

## Предложения системе
- Оболочка шага роли: в PATH нет `cat`/`ls` — `wc`/`grep` есть, а чтение
  каталога документов через `ls` недоступно; мелкая разведка уходит в
  инструмент чтения. Адрес — манифест стека PATH роли.
- `skills/coding-standards.md` («Свои тесты в `tests/` дописывай только на
  свойства, не покрытые…») не говорит, что в общий файл модуля с
  долгоживущими функциями задачи свои функции дописывать нельзя — узнал
  отказом гейта `module_code` после сдачи; стоит назвать это прямо.
- `orchestrator/prune.py::TEMP_PREFIXES` — добавить `artel-operator-commit-`
  отдельной задачей, чтобы осиротевшие каталоги команды убирал `prune`.
