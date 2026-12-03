---
task: 01M8XXA5DGCCXWYDKHCB0886HR
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "в) пути-признаки (тесты): tests/, tests/test_appendix_tree.py; в) пути-признаки (гейты): orchestrator/advance_gates/acceptance.py, orchestrator/fsm_autogate.py; в) SPEC требует приложения PLAN"
spec_sha: 818a7ebabf3dff8e15e70eb69e8a6468d09f2db0
schema_version: 5
---

# SPEC-AUDIT: временное дерево прогона ветки — по настоящему пути

Вторая редакция SPEC (после первого решения Оператора на гейте SPEC).
Сверено: `git hash-object SPEC.md` = 818a7ebabf3dff8e15e70eb69e8a6468d09f2db0.

## ТЗ и SPEC
- ТЗ «Требуется» п. 1 (resolve каталога `mkdtemp`, `SuiteTree.root` —
  настоящий путь, уборка по тому же пути) — SPEC требование 1, дословно.
- ТЗ п. 2 (вызывающие и прочие `mkdtemp` не меняются) — SPEC требование 2
  и «Не входит».
- ТЗ AC-1 — SPEC AC-1 без изменений смысла.
- ТЗ AC-2 + решение 1 — SPEC AC-2: равенство `classname` `tests.<модуль>`,
  ini-файл в корне, `tests/` с малым файлом, `timeout` ≤ 120 с,
  `-p no:cacheprovider`, отчёт в `tmp_path`, запасной вариант — разовый тест.
  Все элементы решения перенесены.
- ТЗ AC-3 + решение 2 — SPEC AC-3: держатель `holder.resolve()` не
  существует, нет каталога дерева и записи `git worktree list`. Перенесено.
- Решение 3 — адреса `acceptance.py:624`/`:689` в «Контексте» исправлены.
- «Не входит» ТЗ (outcome.py, acceptance.py, fsm.py, fsm_autogate.py,
  относительный путь планки) — перенесено полностью.
- Требований сверх ТЗ и решений нет. Расхождений нет.

## Факты против кода
- `orchestrator/appendix_tree.py:272` — `holder = Path(tempfile.mkdtemp(prefix="artel-appendix-suite-"))`: подтверждено.
- `orchestrator/appendix_tree.py:236-292` — `suite_tree`; `finally` на
  :288-291: `worktree remove --force str(tree)`, `shutil.rmtree(holder,
  ignore_errors=True)`, `worktree prune`: подтверждено.
- `orchestrator/reporters/outcome.py:124` — `_junit_location`: путь из
  `file`, иначе из `classname`; при пустых обоих путь пуст: подтверждено.
- `orchestrator/advance_gates/acceptance.py:624` (`file_records`) и `:689`
  (`branch_criterion_problems`): подтверждено.
- Вызывающие берут путь из `tree.root` (`acceptance.py`, `fsm.py`,
  `fsm_autogate.py`, `suite_run.py`, `pull.py`) — правки в них не нужны.
- Поведение внешних инструментов — проверено опытом (macOS, каталог в
  `/private/tmp` и ссылка на него, `timeout` у каждого вызова, без команд
  против репозиториев пульта):
  - pytest с `pytest.ini` в корне дерева, `cwd` — дерево, абсолютный путь
    каталога-планки и относительная цель `tests/test_x.py::test_a`: по пути
    через ссылку — `classname=""` у `test_a`; по настоящему пути —
    `classname="tests.test_x"`. Утверждение «Контекста» и форма AC-2
    подтверждены.
  - `shutil.rmtree(<ссылка>, ignore_errors=True)` молча ничего не удаляет:
    и ссылка, и настоящий каталог остаются. Утверждение «Материалов» и
    краснота AC-3 на коде базы подтверждены.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да — подмена `tempfile.mkdtemp` каталогом-ссылкой в `tmp_path`, разбор PLAN подменяется так же, как в `tests/test_appendix_tree.py:119-136` | корень дерева — путь со ссылкой (`resolve()` нет). До кода красный: `root != root.resolve()` |
| AC-2 | да — вложенный pytest с `timeout`, отчёт в `tmp_path` | корень через ссылку → `classname=""` (подтверждено опытом). До кода красный; рекурсии и порождения процессов без предела нет: один дочерний pytest с `timeout`, на собственном дереве теста |
| AC-3 | да — после `with`: `holder.resolve()` не существует, `git worktree list` без дерева | `resolve()` только у `SuiteTree.root`, держатель убирается по ссылке → настоящий держатель остаётся (подтверждено опытом). До кода красный |

- Поверхность решения: у всех трёх критериев — фраза, почему её нет
  (раскладка дерева, поведение внешнего инструмента, уборка). Критерии —
  не правило разбора/выбора; обоснование принимаю.
- «Зелёный с рождения»: раздела нет, все три критерия красные на базе —
  сверено (AC-1, AC-3 по коду :272/:290; AC-2 и AC-3 опытом). Правильно.
- Безопасность красной фазы: меняющие команды — только `git worktree` в
  клоне-дублёре теста; настоящего репозитория пульта критерии не касаются.

## Зоны
- Правка — одна функция `orchestrator/appendix_tree.py` (зона), тесты —
  `tests/test_appendix_tree.py` (зона). Требования ничего вне зон не
  заставляют менять.
- Защищённые пути (`config.PROTECTED_PATHS`) не затронуты; приложения PLAN
  не нужны. Песочница ролей не расширяется.
- Метка размера: в `tests/test_appendix_tree.py` нет `pytestmark`, правило
  меток включается профилем (`project_profile.size_marks_required`,
  `orchestrator/project_profile.py:252`); вложенный pytest в этом файле
  форме не противоречит, а на случай отказа гейта формы у AC-2 есть
  запасной путь — разовый тест.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `suite_tree`: путь держателя/дерева (`appendix_tree.py:272`) | отказ дерева с `fixable` — `tests/test_appendix_tree.py:138`, `:159` | да: путь на отказ не влияет | те же тесты | остаётся |
| `suite_tree`: уборка в `finally` (`appendix_tree.py:288-291`) | уборка дерева на любом исходе (требование 2 SPEC 01M4JD3SRN66SD6BM63XAGHB11) | да, усиливается: держатель удаляется и при пути через ссылку | AC-3 | усиливается |
| Пути `SuiteTree.root` для вызывающих | `tests/test_01m4kg7vhhxtvtw5ttx2pgy5ry_suite_run_readonly_db.py:71-77` сравнивает через `realpath` | да | тот же тест | остаётся |

Существующие тесты, вызывающие `suite_tree` (`grep -rln suite_tree tests/` —
10 файлов), путь держателя не подменяют и с путём `mkdtemp` дословно не
сравнивают (`artel-appendix-suite`, `appendix_tree.tempfile` в `tests/` не
встречаются); ни один не сломается. Раздела «Меняемое поведение» нет и не
нужно.

## Пути обхода гейтов
- `SuiteTree(tree.resolve(), …)` без resolve держателя — проходит AC-1,
  ловится AC-3 (держатель остаётся) — закрыто.
- Подмена каталога через `dir=` у `mkdtemp` или `TMPDIR` вместо `resolve()`
  — даёт тот же настоящий путь, смысл гейта не обходит.
- Правка вызывающих или `outcome.py` вместо `appendix_tree.py` — вне зон,
  отказ гейта зон.
Путей обхода не найдено.

## Вердикт
pass. Отклонений нет: все три решения Оператора перенесены в SPEC
(AC-2, AC-3, адреса `acceptance.py:624`/`:689`); факты SPEC о коде
подтверждены по `orchestrator/appendix_tree.py:272`, `:288-291`,
`orchestrator/reporters/outcome.py:124`; утверждения о pytest и
`shutil.rmtree` подтверждены опытом; каждый критерий красный до кода и
ловит названную мутацию; существующие тесты не ломаются.
