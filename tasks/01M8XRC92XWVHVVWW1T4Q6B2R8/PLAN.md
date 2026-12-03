---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: правило гейта формы — предмет теста настоящие файлы набора

## Подход
Новое правило — открытая функция `test_lint.suite_subject_findings(source,
rel, base=None)` рядом с `random_input_findings`, вывод той же формы.
Разбор одного файла — `_SuiteModule` (связывания уровня модуля, импорты
`tests`/`tests.<имя>`, корни от `__file__`, списки с `"pytest"`, псевдонимы
`subprocess`/`pytest`/`tempfile` — один раз на файл); на каждую судимую
функцию — `_SuiteScope` (добавляет имена функции, переменные циклов, импорты
внутри функции; параметр заслоняет имя модуля). Правило связывания
требования 2: имя несёт все выражения, с которыми связано (`_name_values` —
присваивание, `:=`, цель `with … as`), и при разборе пути
(`_root_info`), загрузчика (`_suite_module_ref`), временного каталога
(`_temporary`) и списка запуска (`_list_node`/`_flat_elements`) имя
раскрывается по цепочке.

- 2а: `_root_info` даёт (число шагов вверх от `__file__` либо «не
  определяется», сегменты после корня): `.parent`, `os.path.dirname`,
  `parents[k]` с целым литералом (k+1 шагов), прозрачные `Path`/`str`/
  `resolve`/`abspath`, части `/`, `joinpath`, `os.path.join` — через
  `_path_parts`. `<модуль>.__file__` — корень только у `tests`/`tests.<имя>`
  (параметр `owner` у `_mentions_file`/`_rooted`, без него вывод прежний).
  `_walks_suite`: уровень `tests/` и ниже, «не определяется» — находка; у
  корня репозитория путь свободен, только если первый сегмент (литералы
  пути + шаблон `glob`/`rglob`) — каталог, отличный от `tests`, а `..`
  нигде нет. Переменная цикла по литеральному перечню каталогов вне `tests`
  — сегмент-каталог. `walk` — только `os.walk` и метод пути (получатель не
  от `__file__`, как `ast`, — не путь).
- 2б: `_SuiteScope.suite_ref` — (модуль, сегменты внутри модуля) по
  `from tests.<имя> import`, `import tests.<имя> [as]`, `from tests import
  <имя> [as]`; свой модуль и модули песочниц — `None`. Тестовое имя — по
  последнему сегменту; `run`/`debug` — у тестового класса и его экземпляра.
- 2в(1): список запуска — первый аргумент или `args=`; `"pytest"` ищут
  `_carries_child(…, pytest_only=True)`; запуск — `pytest.main`, функция
  `subprocess` или `"pytest"` первым/после `"-m"`. Путь от `__file__` в
  списке — всегда находка; литерал `tests`/`tests/…` — кроме `cwd=` от
  временного каталога. 2в(2): `loadTestsFrom*`/`discover`.
- Требование 4: отбор вынесен в `_changed_functions(tree, base)`; им
  пользуются и новое правило, и `random_input_findings` (поведение
  прежнее, тесты 01M8W8S2… зелёные без правок).
- Требование 5–6: `form_findings` зовёт оба правила `test_lint` одним
  циклом для каждой головы (включая `tests/sandbox.py`); `_hint` дополнен
  фразой.

## Шаги
1. `orchestrator/test_lint.py`: параметры `owner` (`_mentions_file`,
   `_rooted`) и `pytest_only` (`_is_child_literal`, `_carries_child`) с
   прежним умолчанием; помощник `_changed_functions`; правило
   `suite_subject_findings`.
2. `orchestrator/advance_gates/test_form.py`: вызов правила в
   `form_findings`, фраза в `_hint`, строка докстринга модуля.
3. `tests/test_test_lint_suite_forms.py` (новый, свой): формы записи вне
   образцов критериев — `os.listdir`, `glob.glob` с `os.path.join`,
   `from tests import <имя>`, `.run()` экземпляра, `loadTestsFromNames`,
   `discover`, список запуска в имени; без находки — путь `os.path` к
   `orchestrator`, дочерний `artel.py suite-run tests/test_other.py`.
   Мутации проверены: без `os.listdir`/`glob.glob` в `WALK_FUNCTIONS` два
   случая красные; без `pytest_only=True` в `_runs_pytest_on_suite`
   (`orchestrator/test_lint.py:1147`) краснеет `quiet-child-artel`.
4. Карта `docs/codebase-map.md` регенерирована.
5. Разовый замер (требование 8) — ниже.

Проверено: `python3 -m pytest tests/test_test_lint.py tests/test_test_form.py
tests/test_test_lint_suite_forms.py tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py
tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py
tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py`
— 130 passed; размерные правила (`…size_rules.py`, `…size_gate_paths.py`),
`…form_gate_merge.py`, `…merge_route.py`, линт/форма `test_invariants.py` —
зелёные. `form_findings` на трёх новых файлах тестов без базы — находок
нет. Планки у задачи нет (`plank-run`: «планки нет»).

## Замер (требование 8, разовый, не тест)
Правило по всем `tests/**/*.py` головы `a42d71d` (после подтяжки main) без
отбора по функциям (`suite_subject_findings(text, rel)`): **20 находок** —
обход каталога 5, вызов теста другого файла 6, запуск pytest/загрузчика 9.
Из них 19 — тесты о тестах, 1 — известная ложная находка (пришла подтяжкой
main, файл `…01m8xxa5…`): правилом связывания и решениями гейта SPEC она не
снимается — `cwd=root`, где `root` идёт от цели `with
appendix_tree.suite_tree(...) as tree`, не от `tempfile`/`tmp_path`.
Исправлений правила по замеру не потребовалось. Прежний замер по базе
`1e813f7f` давал 19 находок — тот же перечень без строки `…01m8xxa5…`.

| Адрес | Признак | Пометка |
|---|---|---|
| test_01m48wt5x7zc7332drh85vy19d_excluded_reads.py::ExcludedReadsTest::test_ac17_… :28 | обход `Path(__file__).parent.rglob` | тест о тестах |
| test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py::ProfileTimeoutAcceptanceTest::test_ac18_… :28 | загрузчик `loadTestsFromModule` (import_module tests.…) | тест о тестах |
| test_01m4fytb8qwjnhycp35k8qc4e3_db_readers.py::NamedTestsWithEmptyDbTest::test_ac3_… :322 | `loadTestsFromNames(NAMED_TESTS)` | тест о тестах |
| test_01m5nhxja3x7c66xtjn4j3e25w_shared_fixtures.py::_run_invariant :190 | `loadTestsFromTestCase` класса test_invariants | тест о тестах |
| test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py::cmd_run_sandbox :675 | экземпляр `CmdRunReviewPackageTest` чужого файла | тест о тестах (чужой тестовый класс как фикстура) |
| test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py::sibling_files :51 | обход `here.parent.glob` | тест о тестах |
| test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py::test_ac15_… :143 | дочерний pytest по файлам `tests/` | тест о тестах |
| test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py::all_files :42 | обход `CODE_ROOT / rel`, перечень с `tests` | тест о тестах |
| test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py::_both_files :79, :80 | `loadTestsFromModule(import_module(tests.…))` | тест о тестах |
| test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py::_limit_test :85 | `loadTestsFromName(…, module tests.…)` | тест о тестах |
| test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py::test_ac5_… :280 | `loadTestsFromName` по модулю `tests.…` | тест о тестах |
| test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py::test_ac2_… :107 | `old.test_ac10_…` | тест о тестах |
| test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py::test_ac3_… :132 | `old.test_ac10_…` | тест о тестах |
| test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py::test_ac4_… :170, :178 | `old.test_ac13_…` | тест о тестах |
| test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py::test_ac2_pytest_classname_on_tree_root :136 | `subprocess.Popen` pytest с `"tests/{module}.py::test_probe"`, `cwd=root` от `appendix_tree.suite_tree` | известная ложная находка (стенд во временном дереве, не настоящий файл набора) |
| test_agent_failure_cli_isolation.py::CliIsolationTest::run_flaky_test :62 | экземпляр `test_agent_failure.CmdRunFailureTest` | тест о тестах |
| test_invariants.py::ProtectedTestFilesFormTest::test_protected_… :2308 | обход `(REPO_ROOT / 'tests').rglob` | тест о тестах |
| test_invariants.py::SandboxPatchedAttrsCoverWorktreesInvariantTest::test_repo_tree_… :2909 | обход `(REPO_ROOT / 'tests').glob` | тест о тестах |

Сверка с образцами решений Оператора (находок нет, как требует SPEC):
`test_01m4s0jvb85w9ty1esgnbh97fp_importers.py` (`PACKAGE`),
`test_01m4jmmh70nwjg72g422bfy1kc_bare_python3_guard.py` (`PULT_DIRS`),
`test_01m4pmq5fqmev11wpy64g0gnxs_subtest_failures.py` (`with tempfile … as raw`),
`test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py` (`rng.choice`),
`test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py` (`orchestrator.__file__`),
`test_fsm_advance_tests_writing_test_groups.py` (`mkdtemp`),
`test_fixtures_plugin_conditional.py` (`cwd=tmp_path`),
`test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py` (`setUp`),
`test_01m4p4zp37wv81410ytzhkqc8d_preflight.py` (`parents[1]`).
Файлы требования 7 дают находки только без базы; с базой их неизменённые
функции не судятся.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1, 3 |
| 3 | 1 |
| 4 | 1 |
| 5 | 2 |
| 6 | 2 |
| 7 | — (существующие тесты не тронуты) |
| 8 | 5 |
| 9 | Приложение ниже |

## Влияние на систему
Гейт формы (`form_findings`) получает третье правило во всех четырёх
вызывающих местах на прежних условиях (артель, не канарейка); с базой
судятся только добавленные и изменённые функции, так что существующие
тесты о тестах отказа не получают, пока их не трогают. `test_lint.findings`,
`guard.lint_errors_from_files`, `scripts/guard.py` не менялись. Новые
параметры помощников (`owner`, `pytest_only`) по умолчанию дают прежний
вывод — `findings`, `_medium_findings`, `size_findings` не меняются (их
тесты зелёные). Вынос `_changed_functions` поведение
`random_input_findings` не меняет. Ничего не ослабляется. Откат — revert
коммита ветки.

## Риски
- Статический разбор — сигнал, не гарантия: пути от `config.ROOT`, код
  уровня модуля вне функций, чтение текста файла без обхода не видны (раздел
  SPEC «Не входит»).
- Имя со многими присваиваниями раскрывается по первому значению, которое
  даёт путь от `__file__`; возможны редкие ложные находки в новых тестах —
  автор перепишет по подсказке гейта.

## Приложение: skills (требование 9)
Патч проверен `git apply --check` на чистом дереве ветки — применяется.

```diff
diff --git a/skills/test-authoring.md b/skills/test-authoring.md
--- a/skills/test-authoring.md
+++ b/skills/test-authoring.md
@@ -106,6 +106,12 @@
 - ни литерала `tasks/`, ни идентификатора задачи, ни `gitcmd`/
   `artifact_branch`, ни вызова git через `subprocess` — это факты задачи,
   им место в разовом файле;
+- функция `tests/` не обходит каталог `tests/` от `__file__`, не
+  вызывает тестовую функцию другого файла `tests/` и не запускает
+  pytest или загрузчик unittest по настоящему файлу набора — такую
+  проверку пиши разовой в документах задачи (ADR-0033 пп.11, 13), а
+  образцы для кода пульта, проверяющего тесты, держи во временной
+  песочнице; находку даёт гейт формы;
 - свойство проверяется на НЕСКОЛЬКИХ входах, а где естественно — на
   входах, порождаемых при каждом запуске модулем `random`; зерно
   печатается (`print(f"зерно: {seed}")`) и входит в текст провала, чтобы
diff --git a/skills/spec-authoring.md b/skills/spec-authoring.md
--- a/skills/spec-authoring.md
+++ b/skills/spec-authoring.md
@@ -24,6 +24,9 @@
 проверка из этого перечня дана в ТЗ, укажи её в разделе «Не входит»
 одной строкой с пояснением «её держит пульт». Не добавляй для неё
 отдельный `AC-n`.
+Критерий, предмет которого — настоящие файлы `tests/` (их состав,
+текст, исполнение другого теста), — разовый, в документах задачи;
+долгоживущий тест на него гейт формы отклоняет (ADR-0033 пп.11, 13).
 
 ## Два исхода, третьего нет
 Прочитал ТЗ — либо оно достаточно для SPEC, либо нет. Не пытайся
diff --git a/skills/spec-audit.md b/skills/spec-audit.md
--- a/skills/spec-audit.md
+++ b/skills/spec-audit.md
@@ -38,6 +38,10 @@
   все состояния, где команда принимает решение, и утверждение — равенство
   исхода команды выводу функции на том же входе, а не «команда вызывает
   функцию» (такая мутация поведенчески нейтральна).
+  Долгоживущий критерий, тест которого обязан обходить `tests/`,
+  вызывать чужой тест или запускать pytest либо загрузчик unittest по
+  настоящему файлу набора, — отклонение: такой критерий разовый
+  (ADR-0033 пп.11, 13).
   Раздел «## Зелёный с рождения» (skills/spec-authoring.md, одноимённый
   раздел): каждый перечисленный AC-n действительно проходит на коде базы
   (сверь с кодом), а каждый критерий, который проходит до кода, — в
```

## Повторная сдача (после обрыва шага)
Шаг 4 оборвался ошибкой связи агента (ECONNREFUSED, 3/3 попытки) — код
не менялся. После подтяжки main (`8425e11f3`) карта перегенерирована
(`python3 scripts/codebase_map.py`, сменился только `built_at_sha`).
Повторно: `python3 -m pytest tests/test_test_lint.py tests/test_test_form.py
tests/test_test_lint_suite_forms.py tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py
tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py
tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py` — 112 passed.
Прежний отказ advance «AC-1..AC-5 — теста нет в отчёте прогона ветки»
(`orchestrator/advance_gates/acceptance.py:705`) кодом ветки не
вызывается: тесты критериев есть в `tests/test_test_lint.py` и
`tests/test_test_form.py` и зелёные; у задачи нет ни одного `suite-run`
(команда `--wait` отказывает: «прогонов нет»), отчёт прогона ветки строит
пульт.

## Ответ на ревью (итерация 1)
- R1-F1 — fixed: образец `QUIET_CHILD_ARTEL`
  (`tests/test_test_lint_suite_forms.py:81`) теперь
  `[sys.executable, "orchestrator/artel.py", "suite-run",
  "tests/test_other.py"]`. Временная мутация — снят `pytest_only=True` на
  `orchestrator/test_lint.py:1147`: `quiet-child-artel` красный (находка
  «запуск pytest … — subprocess.run»); код возвращён, `git status` — правка
  только в файле теста и карте.
- R1-F2 — fixed: замер повторён по голове `a42d71d` — 20 находок; строка
  `…01m8xxa5…::test_ac2_pytest_classname_on_tree_root :136` дописана с
  пометкой «известная ложная находка», итог исправлен.
- Прогон: те же 8 файлов, что в «Проверено» — 130 passed, 23 subtests
  passed. Карта регенерирована (сменился только `built_at_sha`).

## Повторная сдача (возврат с приёмки, голова 73cca078)
Причина возврата — не код: голова после подтяжки main (`73cca078`) не
отправлена в origin, режим `full_suite: ci` не может принять итог CI.
Код не менялся. После подтяжки карта перегенерирована
(`python3 scripts/codebase_map.py`, сменился только `built_at_sha` →
`73cca078`), правило conventions-core о карте после подтяжки. Повторно
на голове подтяжки: те же 8 файлов, что в «Проверено», — 130 passed,
23 subtests passed. Сдача `ready` повторяет переход `in_dev → verifying`,
который отправит ветку в origin под CI.

## Повторная сдача (ANSWER-1, пин c543d8c9)
По ANSWER-1: код задачи не менялся. Main с пином `c543d8c97` уже
подтянут в ветку (`454697dc9`, `git merge-base --is-ancestor c543d8c97
HEAD` — да). Карта перегенерирована (`python3 scripts/codebase_map.py`):
сменился только `built_at_sha` (`9586e128` → `454697dc`). На голове
подтяжки те же 8 файлов, что в «Проверено», — 130 passed, 23 subtests
passed. Сдача `ready`: переход `in_dev → verifying` отправит голову в
origin под CI.

## Предложения системе
- Возврат с приёмки «повторить переход» требует от роли шага с правкой,
  хотя правки кода не нужно: переход `in_dev → verifying` после подтяжки
  main approve-ом мог бы выполнять сам пульт (отправка головы и ожидание
  CI) без шага разработчика.
- Отказ «теста нет в отчёте прогона ветки» при зелёных тестах критериев в
  `tests/` не называет, какой отчёт (CI/suite-run, sha) смотрел гейт —
  роль не может отличить свой дефект от отсутствия/устаревания отчёта;
  добавить в текст отказа источник и sha отчёта.
- Bash-инструмент роли отклоняет длинный heredoc («Parser aborted») и
  перенаправление в путь с `$VAR`: разовые сценарии замера приходится
  писать файлом в каталог документов и убирать `task-rm`. Команда пульта
  «разовый сценарий в документах задачи» сняла бы обход.
