---
task: 01M8XXA5DGCCXWYDKHCB0886HR
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: временное дерево прогона ветки — по настоящему пути

## Фаза A: план
- Таблица покрытия полна: требование 1 → шаг 1, требование 2 → шаг 1
  (вызывающие не тронуты); шаг 2 — повторная сдача после ANSWER-1 без
  правки кода.
- Размер шага соответствует задаче (одна строка + карта); подход не
  противоречит архитектуре: путь меняется в единственной точке создания
  держателя, всё остальное (`tree`, `SuiteTree.root`, уборка в `finally`)
  выводится из него.
- «Влияние на систему» совпадает с diff: изменён только
  `orchestrator/appendix_tree.py` (+ сгенерированная карта); долгоживущий
  файл задачи — от test_author и `amend-tests` Оператора (ANSWER-1).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/appendix_tree.py:276` — `holder = Path(tempfile.mkdtemp(...)).resolve()`; `tree = holder / "tree"` (:277) — настоящий путь; `SuiteTree(tree, …)` (:292); уборка `worktree remove --force str(tree)`, `shutil.rmtree(holder)`, `worktree prune` (:294-296) — по тем же настоящим путям. |
| 2 | OK | Вызывающие `suite_tree` и прочие `tempfile.mkdtemp` не тронуты: diff — один файл, один хунк внутри `suite_tree`. Ветки без приложений/не артель (:259-271) по-прежнему отдают `wt`. |
| AC-1 | OK | `test_ac1_suite_tree_root_is_real_path[None|main]` — зелёные; на мутации красные. |
| AC-2 | OK | `test_ac2_pytest_classname_on_tree_root` — вложенный pytest с `timeout=120`, `-p no:cacheprovider`, отчёт в `tmp_path`, `classname == tests.<модуль>`; зелёный, на мутации красный. |
| AC-3 | OK | `test_ac3_cleanup_removes_real_holder_and_worktree[None|main]` — нет дерева, настоящего держателя и записи в `git worktree list`; зелёные, на мутации красные. |

Тесты: долгоживущий файл `tests/test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py`
несёт `Группа: долгоживущий` (свойство кода — верно), у каждой функции —
«Ловит мутацию: …» с наблюдаемым расхождением (путь со ссылкой ≠ `resolve()`;
`classname` пуст/с префиксом; настоящий держатель остаётся). Свойство
закрыто в `tests/` — сторож после мержа есть. Зерно закреплено литералом
по ANSWER-1 (`amend-tests`), утверждения не менялись. Существующие тесты
`tests/` в diff не изменены (`git diff 2a4ea1c2a...HEAD --stat -- tests/` —
только новый файл задачи), ослаблений нет. Разработчик собственных тестов,
повторяющих долгоживущие, не добавлял.

Простота: минимально возможная правка, комментарий объясняет причину.
Безопасность: защищённые пути не тронуты.
Откат — revert одного коммита.

## Замечания
Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Замечаний в итерации 1 нет; прошлых итераций нет.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py tests/test_appendix_tree.py -p no:cacheprovider -q` — 9 passed (5.04 с).
- Временная мутация (сторож): убрал `.resolve()` в `orchestrator/appendix_tree.py:276`, прогнал `tests/test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py` — 5 failed (оба AC-1, AC-2, оба AC-3); код возвращён `git checkout -- orchestrator/appendix_tree.py`, `git status --short` пуст, строка :276 снова с `.resolve()`.
- `artel.py plank-run 01M8XXA5DGCCXWYDKHCB0886HR` — отказ «планки нет: в refs/artifacts/… нет файлов test_*.py»: все критерии закрыты долгоживущим файлом в `tests/`, планки задачи нет.
- `git diff 2a4ea1c2a...HEAD --stat -- tests/` — только новый долгоживущий файл задачи (183 строки), прочие тесты не тронуты.
- CI коммита 44e68202 зелёный (по пакету).

## Предложения системе
- Подтверждаю наблюдение PLAN: `preflight` выхода `tests_writing` не ловит «случайный вход без закреплённого зерна», который затем ловит гейт формы на `in_dev -> verifying` — задача ушла в эскалацию и `amend-tests` из-за чужого файла; стоит выровнять правило в `orchestrator/preflight.py` с `orchestrator/advance_gates/test_form.py`.
- Остаток после закрепления зерна в долгоживущем файле: `random.Random(20261203)` + печать «зерно» — избыточный ритуал (имя каталога детерминировано); не дефект, но шаблон «закрепить зерно» мог бы советовать просто литеральное имя.
