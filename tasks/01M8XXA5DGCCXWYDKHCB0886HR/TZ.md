---
task: 01M8XXA5DGCCXWYDKHCB0886HR
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: временное дерево прогона ветки по настоящему пути

# ТЗ: временное дерево прогона ветки — по настоящему пути

Источник: ложный отказ гейта приёмки задачи 01M8XRC92XWVHVVWW1T4Q6B2R8 (CR-4) на `in_dev -> verifying` 03.12: «AC-1…AC-5 — теста нет в отчёте прогона ветки» при зелёных тестах критериев.

Факты (сверено на пине d77fa07c):
1. У задачи пульта с приложениями PLAN прогон рубежа `in_dev -> verifying` идёт на временном дереве `appendix_tree.suite_tree` (`orchestrator/appendix_tree.py:272`: `holder = Path(tempfile.mkdtemp(prefix="artel-appendix-suite-"))`). На macOS каталог `tempfile` лежит под `/var/folders/…`, а `/var` — символьная ссылка на `/private/var`.
2. Гейт передаёт pytest абсолютный путь выложенной планки в этом дереве (`…/tree/tasks/<id>/acceptance_tests`) вместе с относительными целями `tests/…::<функция>`; `cwd` — то же дерево. pytest берёт корень по настоящему пути (`/private/var/…`), а абсолютный аргумент — по пути со ссылкой; в отчёте JUnit у всех записей `classname=""`.
3. `orchestrator/reporters/outcome.py:124` (`_junit_location`) без `classname` и `file` даёт путь записи пустым («.»), запись не сопоставляется ни с одним файлом задачи (`orchestrator/advance_gates/acceptance.py:618`, `file_records`), и `branch_criterion_problems` (`orchestrator/advance_gates/acceptance.py:690`) пишет «теста нет в отчёте прогона ветки» по каждому критерию.
4. Опыт: то же дерево, тот же вызов pytest с абсолютным путём планки — по пути `/var/folders/…` `classname=""`, по настоящему пути `/private/var/folders/…` — `classname="tests.test_test_form"`; без аргумента планки — `classname` верный при любом пути.
5. Задачи без приложений PLAN гоняются в рабочей копии `.artel/projects/artel/worktrees/<id>` (без символьной ссылки) и дефекта не видят. То же временное дерево служит автогейту, `approve` и `suite-run` (`appendix_tree.suite_tree`), там записи полного набора теряют путь так же.

Требуется:
1. `appendix_tree.suite_tree` создаёт временный каталог и дерево по настоящему пути (`Path(...).resolve()` от каталога `tempfile.mkdtemp`); `SuiteTree.root` — настоящий путь. Уборка (`worktree remove`, `rmtree`, `prune`) — по тому же пути.
2. Вызывающие `suite_tree` (`orchestrator/advance_gates/acceptance.py`, `orchestrator/fsm.py`, `orchestrator/fsm_autogate.py` и др.) не меняются: они получают настоящий путь через `SuiteTree.root`. Остальные вызовы `tempfile.mkdtemp` вне `appendix_tree.py` не меняются.

Критерии:
- AC-1. При временном каталоге, путь которого идёт через символьную ссылку (тест подменяет `tempfile.mkdtemp` каталогом-ссылкой на настоящий каталог в `tmp_path`), `SuiteTree.root` задачи с приложением PLAN равен своему `resolve()`. Ловит мутацию: корень дерева — путь со ссылкой.
- AC-2. Тот же стенд: прогон pytest с абсолютным путём каталога внутри `SuiteTree.root` и относительной целью `tests/…` даёт в отчёте JUnit `classname` с путём модуля (а не пустой). Если стенд с настоящим pytest в долгоживущем тесте невозможен по правилам набора — AC-2 разовый в документах задачи.
- AC-3. Уборка: после выхода из блока `with` нет ни каталога дерева, ни записи рабочей копии в `git worktree list` клона — и при пути через ссылку.

Зоны: orchestrator/appendix_tree.py, tests/test_appendix_tree.py.
Не входит: правка `orchestrator/reporters/outcome.py`, `orchestrator/advance_gates/acceptance.py`, `orchestrator/fsm.py`, `orchestrator/fsm_autogate.py` и прочих вызывающих; перенос планки в относительный путь.

Рамка: $25.
