---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: в) пути-признаки (тесты): tests/, tests/sandbox.py, tests/test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py, tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py, tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py, tests/test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py, tests/test_other.py, tests/test_probe.py, tests/test_test_form.py, tests/test_test_lint.py; в) пути-признаки (гейты): orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_advance.py, orchestrator/fsm_merge_gate.py; в) защищённые пути: skills/spec-audit.md, skills/spec-authoring.md, skills/test-authoring.md; в) SPEC требует приложения PLAN; г) budget_usd 50 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033.
spec_sha: d21139e3cb88bc31d9c539f4630981319f3f8393
schema_version: 5
---

# SPEC-AUDIT: правило гейта формы — предмет теста настоящие файлы набора

Аудит второй редакции SPEC (после решения Оператора на гейте SPEC №1).
Глубина — полная. Адреса SPEC.md — строки файла sha d21139e3.

## ТЗ и SPEC
- Требования ТЗ 1–8 перенесены в SPEC 1–8 без потерь; перечень
  приложений ТЗ — требование 9 SPEC (дословно). «Не входит» ТЗ перенесён
  целиком (SPEC.md:356-389). AC-1–AC-5 ТЗ перенесены, с добавками решений.
- Решение 1 (cwd= от временного каталога) — SPEC.md:99-107, требование
  3 (SPEC.md:117-127), AC-3 (оба образца). Перенесено.
- Решение 2 (последний сегмент; `run`/`debug`; прочие атрибуты класса —
  не признак) — требование 2б, примеры совпадают с решением; AC-2 несёт
  `RealPultGitTest.setUp(self)` (нет) и `old.ProbeTest.test_x(self)`
  (находка). Перенесено. Решение заменяет формулировку ТЗ «первый и
  следующие сегменты после модуля» — это право решения гейта.
- Решение 3 (исключения песочниц и своего файла) — AC-2 (`TmpRootTest()`,
  `TmpRootTest.setUp(self)`, `from tests.test_probe import test_x` в
  `tests/test_probe.py`). Перенесено.
- Решение 4 (`parents[k]`) — требование 2а, AC-1 (оба образца). Перенесено.
- Решение 5 (`loadTestsFromTestCase`) — требование 2в(2), AC-3. Перенесено.
- Требований сверх ТЗ и решений нет. Строки «Поверхность решения» у
  AC-1–AC-4 и пояснение у AC-5 — форма записи (skills/spec-authoring.md:120-122).

## Факты против кода
Подтверждено по рабочему каталогу (HEAD 1e813f7fb):
- `orchestrator/test_lint.py`: `_walk_own` :104, `_mentions_file` :148,
  `_rooted` :163, `_path_parts` :171, `_bound_names` :192 (только
  `ast.Assign`/`ast.AnnAssign`, :196-198), `top_level_functions` :229,
  `findings` :241, `random_input_findings` :355-393 (отбор по базе
  :366-375, :385-387), `CHILD_PYTEST` :412, `is_sandbox_source_path`
  :423 (маска `tests/([^/]*_)?sandbox\.py`, :420), `_dotted` :427,
  `_is_child_literal` :606 (литерал `…artel.py` или `"pytest"`),
  `_carries_child` :611, `_medium_findings` :632-654.
- `orchestrator/advance_gates/test_form.py`: `FORM_REFUSAL_ACTION` :22,
  `SANDBOX_HELPERS` :27, `form_findings` :34-57 (вызов случайного входа
  :53-56), `applies` :60-66, `_hint` :69-77, `form_gate` :80-123, деталь
  `"нарушения формы tests/ ({N}): " + "; ".join` :121-123.
- Вызывающие места: `orchestrator/fsm_advance.py:47` (импорт `form_gate`),
  `orchestrator/fsm_merge_gate.py:211` (через `on_merge_gate(test_form.form_gate)`),
  `orchestrator/advance_gates/tests_writing.py:722`,
  `orchestrator/preflight.py:199`. `scripts/guard.py:5031` — `module_test_files`.
- Адреса решений Оператора: `tests/test_fixtures_plugin_conditional.py:65-68`
  (pytest по `tests/test_probe.py`, `cwd=tmp_path`);
  `tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py:53`, `:185`;
  `tests/sandbox.py:1881` (`class TmpRootTest`);
  `tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py:79` (`parents[1]`);
  `tests/test_01m5nhxja3x7c66xtjn4j3e25w_shared_fixtures.py:189`
  (`loadTestsFromTestCase(inv)`, `inv` из `tests.test_invariants`). Все верны.
- Семантика `Path.parents[k]` (k+1 шагов вверх от файла) — поведение
  pathlib, верно.
- Расхождений с кодом не найдено.

## Проверяемость критериев
Все критерии на коде базы красные провалом проверки: AC-1–AC-4 (часть 1)
начинаются с `hasattr(test_lint, "suite_subject_findings")`, AC-4 (часть
2) — с находки нового правила в `form_findings`, AC-5 — с
`refusal is not None` (у образца с одним `old.test_y(...)` прежние
правила находок не дают). Раздела «Зелёный с рождения» нет, и критериев,
проходящих до кода, нет — согласовано. Красная фаза безопасна: образцы —
строки, без git, без запуска pytest и без обхода настоящих `tests/`.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | признак обхода снят; корень через имя модуля не виден; литерал вне `tests/` не освобождает; `..`/уровень `tests/` освобождает; шаблон `glob` не учтён; `parents[1]` — ложная находка; `parents[0]` — корень репозитория |
| AC-2 | да | только `from … import` или только атрибут; импорт внутри функции; сегменты пути модуля как тестовое имя; первый сегмент вместо последнего (`setUp`); `ProbeTest.test_x` не виден; исключения песочницы/своего файла сняты |
| AC-3 | да | `"pytest"` только литералом в вызове; `import_module` в загрузчике; `loadTestsFromTestCase`; `cwd=` с `__file__` даёт находку; `cwd=tmp_path` не снимает / любой `cwd=` снимает; метка `tests/…` вне pytest; текст п.11 потерян. Не ловит: привязку `with tempfile… as` (отклонение 1) |
| AC-4 | да | неизменённые функции судятся; база не передана; неразбираемая база снимает находки; правило в `findings`/`lint_errors_from_files`; `tests/sandbox.py` освобождён; поломку `random_input_findings` при выносе помощника ловят тесты 01M8W8S2 (`test_ac4_base_spares_unchanged_functions`) |
| AC-5 | да | `form_findings` не зовёт правило; деталь мимо `form_findings`; подсказка не дополнена. Критерий подключения — один сценарий отказа по ТЗ (SPEC.md:303-317 объясняет); исход «нет находки → `None`» и прочие состояния держат прежние тесты гейта |

## Зоны
- Зоны SPEC: `orchestrator/test_lint.py`, `orchestrator/advance_gates/test_form.py`,
  `tests/test_test_lint.py`, `tests/test_test_form.py` — покрывают
  требования 1–6 (правило, общий помощник отбора, параметр
  `_is_child_literal`, вызов в `form_findings`, `_hint`) и два новых файла
  тестов модулей (допускает `guard.module_test_files`, `scripts/guard.py:5031`).
- Защищённые `skills/*.md` — только приложением PLAN (требование 9). Расширения
  песочницы ролей нет. `scripts/guard.py` не правится.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Отбор по базе `random_input_findings` выносится в общий помощник (`orchestrator/test_lint.py:366-387`) | Правило случайного входа судит только добавленные/изменённые функции | Да | `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491` и файл `…_form_node.py`, без правок | Остаётся |
| Параметр у `_is_child_literal`/`_carries_child` (`orchestrator/test_lint.py:606-614`) | Признак дочернего pytest/`artel.py` метки размера (`_medium_findings` :632) | Да (вывод не меняется — требование 1) | `tests/test_invariants.py` (`DeterministicTestsLintTest`) и тесты `size_findings` набора | Остаётся |
| `form_findings` получает третье правило `test_lint` (`test_form.py:53-56`) | Гейт формы на `in_dev → verifying`, мерже, выходе `tests_writing`, preflight | Да, усиливается | AC-4, AC-5; прежние `…form_rules.py:434-483` — образцы без признаков, вывод не меняется | Остаётся |
| `_hint` дополняется (`test_form.py:69-77`) | Подсказка: команда повтора и эскалация | Да | `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:198-235` (проверки подстрокой) | Остаётся |
| `test_lint.findings`, `guard.lint_errors_from_files` | `_RULE_CORPUS` (`tests/test_invariants.py`), `ProtectedTestFilesFormTest` | Да — правило в них не входит | AC-4 часть 2 (`lint_errors_from_files` без находки) | Остаётся |

Существующие тесты, вызывающие `form_findings`/`form_gate`/`test_lint`
(`…form_gate.py`, `…form_gate_merge.py`, `…form_rules.py`, `…form_node.py`,
`…random_rule.py`, `test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py`) — в
образцах нет обхода каталога, вызовов `tests.test_*`, списков pytest и
загрузчиков (проверено grep); точные сравнения вывода (`assert
len(expected) == 2` в `…form_gate.py:222`) считаются от `form_findings` в
самом тесте. Ломающихся тестов нет; раздела «Меняемое поведение» не нужно.

## Пути обхода гейтов
1. Привязка именем вне присваивания (отклонение 1): требование 2
   (SPEC.md:48-49) связывает имена только «присваиванием или импортом», как
   и `_bound_names` (`orchestrator/test_lint.py:196-198`). Исключение
   `cwd=` от временного каталога (SPEC.md:99-107) по букве не видит
   `with tempfile.TemporaryDirectory() as raw: holder = str(Path(raw)…)`
   — в базе это `tests/test_01m4pmq5fqmev11wpy64g0gnxs_subtest_failures.py:670-678`
   (pytest по `"tests"` в зеркале во временном каталоге, `cwd=holder`).
   Буквальная реализация даёт ложную находку у теста кода пульта во
   временной песочнице; требования 3 и 8 обязывают её исправить, но AC-3
   форму `with … as` не закрепляет — исправление в замере ни одним
   тестом не держится, а буква требования 2 ему противоречит.
2. «Любой другой функции» в 2в(1) (SPEC.md:93-99) (отклонение 2): признак
   срабатывает у любого вызова, первый аргумент которого — кортеж с
   литералами `"pytest"` и `"tests"`, без запуска чего-либо. В базе:
   `self.rng.choice(('full-suite', 'pytest', 'tests'))` —
   `tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py:168`,
   `tests/test_01m6trm6h57tn8v14hgfv0nqxj_github_ci_report.py:358`
   (выбор имени задания CI). Функции не изменены — отказа нет, но замер
   требования 8 покажет их «ложной находкой» вне категории «временная
   песочница», которую требование 8 обязывает исправлять; новый тест той
   же формы гейт отклонит.
3. Обход каталога по переменной цикла над литеральным кортежем не-`tests`
   каталогов (отклонение 3, наблюдение по букве ТЗ): `(ROOT / directory).rglob`
   при `for directory in PULT_DIRS` — `tests/test_01m4jmmh70nwjg72g422bfy1kc_bare_python3_guard.py:93-95`,
   `(ROOT / d).rglob` — `tests/test_01m5mhvakhr82vzrxzr19wj677_dead_definitions.py:98`.
   По 2а («путь без литералов» / уровень не определяется — SPEC.md:66-68)
   это признак, хотя обходятся `orchestrator/`, `scripts/`, не `tests/`.
   Так задано ТЗ (пример `CODE_ROOT / rel`), поэтому это вопрос Оператору,
   не дефект аналитика; в замере это будут ложные находки без обязанности
   исправления.
4. Остаточные обходы правила (статический разбор, приняты «Не входит»
   SPEC.md:356-389 либо не названы): относительный путь от cwd набора
   (`Path("tests").rglob("*.py")` — pytest запускается из корня);
   `importlib.import_module("tests.test_other").test_x()` и
   `getattr(old, "test_y")()` вне аргумента загрузчика; `Path(__file__)`
   через `os.path.abspath`/`.absolute()` — уровень не определяется
   (признак по букве, ложные срабатывания маловероятны: в `tests/` такие
   корни только в `sys.path`). Это предел правила, не отклонение SPEC;
   первые два — кандидаты в бэклог по итогам замера.

## Вердикт
concerns — SPEC можно вести дальше, решение по трём пунктам за Оператором на гейте:

1. SPEC.md:48-49 против SPEC.md:99-107 и :117-127 — имена, связанные
   `with … as` (и целью `for`), не считаются связанными; исключение
   `cwd=` от `tempfile` не видит образец
   `tests/test_01m4pmq5fqmev11wpy64g0gnxs_subtest_failures.py:670-678`.
   Предложение: в 2в(1) добавить «имя цели `with … as` от вызова функции
   модуля `tempfile` (и имя, присвоенное выражению от него)» и образец в
   AC-3: `with tempfile.TemporaryDirectory() as d: subprocess.run([sys.executable,
   "-m", "pytest", "tests"], cwd=d)` — находки нет.
2. SPEC.md:93-99 — «любой другой функции» с кортежем ловит списки-образцы
   без запуска (`…ci_full_suite.py:168`, `…github_ci_report.py:358`).
   Предложение: принять как известную ложную находку (функции не
   изменены) либо сузить «любую другую функцию» до вызовов `subprocess`,
   pytest.main и функций, чей первый аргумент — список, где `"pytest"`
   стоит после `"-m"` либо первым элементом.
3. SPEC.md:66-68 (буква ТЗ) — обход по переменной цикла над литеральным
   кортежем каталогов вне `tests` даёт признак
   (`…bare_python3_guard.py:95`, `…dead_definitions.py:98`). Предложение:
   оставить как есть (ТЗ) и отметить в замере, либо освобождать имя цикла,
   все значения литерального перечня которого — каталоги, отличные от `tests`.

Факты SPEC о коде, адреса решений Оператора, зоны, приложения и
неослабление — без отклонений.
