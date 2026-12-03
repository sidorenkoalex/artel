---
task: 01M8XXA5DGCCXWYDKHCB0886HR
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/appendix_tree.py, tests/test_appendix_tree.py
budget_usd: 25
---

# SPEC: временное дерево прогона ветки — по настоящему пути

## Контекст
У задачи пульта с приложениями PLAN прогон рубежа `in_dev -> verifying`
(и автогейта, `approve`, `suite-run`) идёт на временном дереве
`appendix_tree.suite_tree` (`orchestrator/appendix_tree.py:272`:
`holder = Path(tempfile.mkdtemp(prefix="artel-appendix-suite-"))`). На macOS
каталог `tempfile` лежит под `/var/folders/…`, а `/var` — символьная ссылка
на `/private/var`. pytest берёт корень по настоящему пути, а абсолютный
аргумент планки — по пути со ссылкой, и в отчёте JUnit у всех записей
`classname=""`. `orchestrator/reporters/outcome.py:124` (`_junit_location`)
даёт такой записи пустой путь, она не сопоставляется с файлами задачи
(`orchestrator/advance_gates/acceptance.py:624`, `file_records`), и
`branch_criterion_problems` (`orchestrator/advance_gates/acceptance.py:689`)
пишет «теста нет в отчёте прогона ветки» по каждому критерию при зелёных
тестах. Прецедент — ложный отказ гейта приёмки задачи
01M8XRC92XWVHVVWW1T4Q6B2R8 (CR-4) 03.12. Опыт Оператора: тот же вызов pytest
по настоящему пути `/private/var/folders/…` даёт верный `classname`.

## Требования
1. `appendix_tree.suite_tree` создаёт временный каталог и дерево по
   настоящему пути: каталог, возвращённый `tempfile.mkdtemp`, приводится к
   настоящему пути (`Path(...).resolve()`); `SuiteTree.root` — настоящий
   путь. Уборка (`git worktree remove`, `shutil.rmtree`, `git worktree
   prune`) — по тому же настоящему пути.
2. Вызывающие `suite_tree` (`orchestrator/advance_gates/acceptance.py`,
   `orchestrator/fsm.py`, `orchestrator/fsm_autogate.py` и др.) не
   меняются: настоящий путь они получают через `SuiteTree.root`. Остальные
   вызовы `tempfile.mkdtemp` вне `orchestrator/appendix_tree.py` не
   меняются.

## Критерии приёмки

AC-1. При временном каталоге, путь которого идёт через символьную ссылку
(тест подменяет `tempfile.mkdtemp` каталогом-ссылкой на настоящий каталог в
`tmp_path`), `SuiteTree.root`, выданный `orchestrator.appendix_tree.suite_tree`
для задачи с приложением PLAN, равен своему `resolve()`. Ловит мутацию:
корень дерева — путь со ссылкой. Строки поверхности решения нет: критерий
проверяет путь, по которому функция раскладывает дерево в файловой системе
(последовательность действий с git и каталогами), а не правило разбора,
отказа или выбора ветки поведения.

AC-2. Тот же стенд, что в AC-1 (временный каталог через символьную ссылку),
и в дереве — ini-файл pytest в корне (`pyproject.toml` с разделом
`[tool.pytest.ini_options]` или `pytest.ini` с разделом `[pytest]`) и
каталог `tests/` с одним малым тестовым файлом. Прогон pytest с `cwd` —
`SuiteTree.root`, с абсолютным путём каталога внутри `SuiteTree.root` и
относительной целью `tests/<файл>::<функция>` даёт в отчёте JUnit запись,
`classname` которой РАВЕН точечному пути модуля теста `tests.<модуль>`
(не пустой и без префикса временного каталога). Вложенный pytest — с
пределом времени (`timeout=` у вызова, не больше 120 с), без плагинов
набора (`-p no:cacheprovider`), отчёт JUnit — в `tmp_path`. Ловит мутацию:
корень дерева — путь со ссылкой (на нём `classname` пуст или несёт префикс
временного каталога). Если такой стенд в долгоживущем тесте нарушает
правила набора (гейт формы тестов), тест AC-2 — разовый, в документах
задачи, той же формы. Строки поверхности решения нет: критерий —
наблюдаемое поведение внешнего инструмента на дереве, которое выкладывает
`suite_tree`, отдельного решения в нём нет.

AC-3. Уборка: после выхода из блока `with` `orchestrator.appendix_tree.suite_tree`
(стенд AC-1, путь через ссылку) нет ни каталога дерева, ни временного
каталога-держателя по настоящему пути (`holder.resolve()` не существует,
где `holder` — каталог, выданный подменённым `tempfile.mkdtemp`), ни записи
рабочей копии дерева в `git worktree list` клона. Ловит мутацию:
`resolve()` применён только к `SuiteTree.root`, а уборка держателя идёт по
пути со ссылкой или не удаляет настоящий каталог. Строки поверхности
решения нет: критерий — последовательность действий с git и каталогами
при уборке.

## Не входит
- Правка `orchestrator/reporters/outcome.py`,
  `orchestrator/advance_gates/acceptance.py`, `orchestrator/fsm.py`,
  `orchestrator/fsm_autogate.py` и прочих вызывающих `suite_tree`.
- Перенос аргумента планки в относительный путь.
- Правка вызовов `tempfile.mkdtemp` вне `orchestrator/appendix_tree.py`.

## Материалы
- TZ.md задачи, факты 1–5 (сверено Оператором на пине d77fa07c).
- `orchestrator/appendix_tree.py:236-292` — `suite_tree`, создание (:272) и
  уборка (`finally`: `git worktree remove --force`,
  `shutil.rmtree(holder, ignore_errors=True)`, `git worktree prune`)
  временного дерева.
- Решения Оператора на гейте SPEC (первое решение гейта): решение 1 —
  AC-2 (равенство `classname`, форма стенда); решение 2 — AC-3 (держатель
  по настоящему пути); решение 3 — адреса `file_records` (:624) и
  `branch_criterion_problems` (:689) в «Контексте», сверены с кодом базы.
- Опыт аналитика (macOS, временный каталог вне репозитория): `git worktree
  add` по пути `<tmp>/link/tree` регистрирует настоящий путь
  `/private/…/real/tree`; `git worktree remove --force` по пути через
  ссылку удаляет каталог дерева; `shutil.rmtree(<ссылка>,
  ignore_errors=True)` на ссылке молча ничего не удаляет — ссылка и
  настоящий каталог-держатель остаются. Поэтому AC-3 в новой редакции на
  коде базы красный (держатель `holder.resolve()` существует), и раздела
  «Зелёный с рождения» нет: все три критерия ждут красноты до кода.
- Опыт аудитора SPEC (записка spec_auditor): с ini-файлом pytest в корне
  дерева относительная цель по пути со ссылкой даёт `classname=""`, по
  настоящему пути — `tests.test_x`.
