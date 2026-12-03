---
task: 01M8XXA5DGCCXWYDKHCB0886HR
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: временное дерево прогона ветки — по настоящему пути

## Подход
Одна строка в `orchestrator/appendix_tree.py` (`suite_tree`): каталог,
выданный `tempfile.mkdtemp(prefix="artel-appendix-suite-")`, приводится к
настоящему пути `Path(...).resolve()` до вычисления `tree = holder / "tree"`.
Отсюда настоящими становятся и `SuiteTree.root` (требование 1, AC-1, AC-2),
и вся уборка в `finally` — `git worktree remove --force <tree>`,
`shutil.rmtree(holder)`, `git worktree prune` (требование 1, AC-3):
`shutil.rmtree` больше не получает ссылку, на которой он молча ничего не
удаляет. Вызывающие `suite_tree` не меняются — путь они берут из
`SuiteTree.root` (требование 2). Комментарий у строки объясняет причину
(macOS `/var` → `/private/var`, пустой `classname` JUnit).

Все три AC покрыты долгоживущим файлом test_author
`tests/test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py`; свойств вне
его в задаче нет — собственных тестов не добавлял.

## Шаги
1. `orchestrator/appendix_tree.py:272` — `holder = Path(tempfile.mkdtemp(...)).resolve()`;
   регенерация `docs/codebase-map.md` (`python3 scripts/codebase_map.py`).
   Проверка: `python3 -m pytest tests/test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py tests/test_appendix_tree.py -p no:cacheprovider -p timeout -o timeout=120` — 9 passed
   (по записке test_author на базе эти же долгоживущие тесты красные: 5 assert).
2. Повторная сдача после ANSWER-1: Оператор закрепил зерно в долгоживущем
   файле командой `amend-tests` (коммит 44e682022); код не менялся.
   Проверка: тот же вызов pytest — 9 passed.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 (вызывающие не тронуты) |

## Влияние на систему
Затронут только способ построения пути временного дерева прогона ветки
(рубеж `in_dev -> verifying`, автогейт, `approve`, `suite-run`,
`mutation-run`, подтяжка main). Ветки без приложений PLAN и задачи не
артели идут прежним путём (рабочая копия `wt`) — не меняются. На Linux,
где `/tmp` не ссылка, `resolve()` возвращает тот же путь. Гейты, тесты,
лимиты не ослабляются; `tests/test_appendix_tree.py` зелёный без правок.
Откат — revert одного коммита.

## Риски
- Если `TMPDIR` указывает на каталог через несколько ссылок — `resolve()`
  раскрывает их все; это и требуется.

## Предложения системе
- Гейт формы тестов (`in_dev -> verifying`) отказывает по долгоживущему
  файлу test_author, а `preflight` выхода из `tests_writing` правило
  «случайный вход без закреплённого зерна» не поймал (записка test_author:
  «preflight: все проверки пройдены») — расхождение проверок двух рубежей;
  адрес: `orchestrator/preflight.py` / `orchestrator/advance_gates/test_form.py`,
  класс «ловушка для следующей роли, которую она не вправе чинить».
