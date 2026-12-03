---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/sandbox.py, tests/test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py, tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py, tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py, tests/test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py, tests/test_other.py, tests/test_probe.py, tests/test_test_form.py, tests/test_test_lint.py; в) пути-признаки (гейты): orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_advance.py, orchestrator/fsm_merge_gate.py; в) защищённые пути: skills/spec-audit.md, skills/spec-authoring.md, skills/test-authoring.md; в) SPEC требует приложения PLAN; г) budget_usd 50 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: d83caaa418a15b94dee900a9b923398de181f235
schema_version: 5
---

# SPEC-AUDIT: правило гейта формы — предмет теста настоящие файлы набора

Четвёртый аудит (SPEC d83caaa4, после трёх решений Оператора на гейте SPEC).

## ТЗ и SPEC
- Требования ТЗ 1–8 и приложение (три скила) перенесены в SPEC: требования
  1–9, AC-1–AC-5, «Не входит». Потерь нет.
- Решения гейта №1 (1–5) и №2 (1–3) — в SPEC, как и на аудите 3.
- Решения гейта №3 перенесены полностью:
  №3.1 — определение «путь от `__file__`» (SPEC.md:57-60; действует и для
  2в(1)), образец `Path(orchestrator.__file__).resolve().parent.rglob("*.py")`
  без находки в AC-1 (SPEC.md:257); №3.2 — `walk` только os.walk и метод
  пути (SPEC.md:54-56), образец `ast.walk(tree)` в AC-1 (SPEC.md:258-260);
  №3.3 — адреса раздела «возврат 2» исправлены.
- Противоречий между решениями №1–№3 нет: №3.1 сужает №1.4 (корень через имя
  модуля) только по модулям вне `tests`.
- Требований сверх ТЗ и решений нет.

## Факты против кода
Подтверждено по рабочему каталогу (HEAD 1e813f7f):
- `orchestrator/test_lint.py`: `random_input_findings` — :355-393, отбор по
  базе :366-375, :385-387; `top_level_functions` — :229-238; `_walk_own` —
  :104-117; `_mentions_file` :148-151 (видит `X.__file__` любого модуля — так
  и сказано в решении №3); `_rooted` :163-168, `_path_parts` :171-183,
  `_bound_names` :192-209; `_is_child_literal` :606, `_carries_child` :611,
  `_medium_findings` :632-654, `CHILD_PYTEST` :412; `is_sandbox_source_path`
  :423.
- `orchestrator/advance_gates/test_form.py`: `form_findings` :34-57, вызов
  правила случайного входа :53-56, `_hint` :69-77, `form_gate` :80-123,
  деталь «нарушения формы tests/ (N): » — :121-123.
- Адреса решения №3: `tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py:284`
  (`package = Path(orchestrator.__file__).resolve().parent`), `:287`
  (`package.rglob`) — верны; `tests/test_01m4pmq5fqmev11wpy64g0gnxs_subtest_failures.py:670`
  (`with tempfile.TemporaryDirectory() as raw:`, `holder` — :671) — верен;
  `tests/test_01m4jmmh70nwjg72g422bfy1kc_bare_python3_guard.py:94-95` — верен.
- Утверждений о поведении внешних инструментов (git, ОС) в новой редакции
  нет — опыт не нужен.
- Скан AST всех `tests/*.py` базы на обходы каталога от `__file__` (16 мест)
  и на списки запуска pytest с литералом `tests…` (3 места): прочие формы
  либо освобождены решениями (`PULT_DIRS`/`SCANNED_DIRS`, `orchestrator.__file__`,
  `lease.__file__`, `cwd=tmp_path`, `cwd=holder`), либо тесты о тестах
  (`test_invariants.py:2308`, `:2909`, `excluded_reads.py:28`,
  `sandbox_place.py:51`, `mechanism_removed.py:42`), кроме двух форм ниже
  (отклонения 1, 2).

## Проверяемость критериев
Образцы — строки исходника, без git и подпроцессов: красная фаза безопасна.
Краснота — провалом проверки: AC-1–AC-4 с `assert hasattr(test_lint,
"suite_subject_findings")` первым; во второй части AC-4 первой
утверждается находка нового правила в `form_findings`; в AC-5 первой —
`refusal is not None` (на базе образец с `old.test_y(...)` других правил не
трогает). Критериев, зелёных на коде базы, нет — раздел «Зелёный с
рождения» не нужен. «Поверхность решения» есть у AC-1–AC-4; у AC-5 — фраза о
критерии подключения и равенство детали отказа выводу `form_findings`
(ADR-0032).

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | признак обхода снят; корень через имя модуля не виден; литерал вне `tests` не освобождает; литерал под `tests/` или `..` освобождает; шаблон `glob` не учтён; `parents[1]` — ложная находка, `parents[0]` — корень репозитория; цикл по перечню вне `tests` — находка, с `tests` — освобождён; `orchestrator.__file__` принят за `tests/`; `ast.walk` — находка. **Не ловит:** литерал каталога в привязке имени корня не учитывается (`PACKAGE = …parent.parent / "orchestrator"`, `PACKAGE.rglob`) — отклонение 1 |
| AC-2 | да | только `from … import` или только атрибут модуля; импорт внутри функции не виден; сегменты пути модуля — тестовое имя; судится первый сегмент после модуля; тестовый метод импортированного класса не виден; модуль песочниц или свой файл дают находку |
| AC-3 | да | `"pytest"` только литералом в вызове; `import_module` в загрузчике не виден; `loadTestsFromTestCase` не видит класс чужого файла; `cwd=` от `__file__` при списке без пути набора — находка; `cwd=` от `tmp_path`, цель `with … as` и имя от неё не снимают признак; любой `cwd=` снимает; перечень со словом `pytest` — находка; обёртка `-m pytest` не видна; метка `tests/…` вне списка — находка; текст п.11 потерян. **Не ловит:** имя, присвоенное прямо от вызова `tempfile` (`tmp = Path(tempfile.mkdtemp())`, `cwd=tmp`), не снимает признак — отклонение 2 |
| AC-4 | да | неизменённые функции судятся; `form_findings` не передаёт базу; неразбираемая база снимает находки; правило в `test_lint.findings`/`lint_errors_from_files`; `tests/sandbox.py` освобождён; общий помощник отбора меняет `random_input_findings` — `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491` |
| AC-5 | да | `form_findings` не зовёт правило; деталь мимо `form_findings`; подсказка не дополнена |

## Зоны
- Зоны `orchestrator/test_lint.py`, `orchestrator/advance_gates/test_form.py`,
  `tests/test_test_lint.py`, `tests/test_test_form.py` покрывают требования
  1–6 (сужение `_mentions_file` по решению №3.1 — параметром либо фильтром в
  `test_lint.py`, в зоне; вывод `test_lint.findings` при этом не меняется —
  требование 4). Карта `docs/codebase-map.md` — общая зона.
- Новые файлы модулей на ветке отсутствуют — создаются.
- `skills/*.md` — только приложением PLAN (требование 9). Песочница ролей не
  расширяется.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Отбор по базе `random_input_findings` выносится в общий помощник (`orchestrator/test_lint.py:366-387`) | неизменённые функции не судятся — `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491` | да | тот же тест без правок (требование 4) | остаётся |
| `form_findings` получает третье правило (`orchestrator/advance_gates/test_form.py:34-57`) | равенство вывода `form_findings` выводу guard — `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py:434-483`; деталь = находки `form_findings` — `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:198-234`; узел случайного входа — `tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py` | да: образцы этих тестов без обхода, pytest, загрузчика и импорта `tests.*` | те же тесты без правок | остаётся |
| `_hint` дополняется фразой (`test_form.py:69-77`) | вхождения `artel.py advance <id>` и «эскал» — `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:233-234` | да (требование 6: прочий текст не меняется) | тот же тест; AC-5 | остаётся |
| Правило вне `test_lint.findings` и `guard.lint_errors_from_files`; возможный параметр `_mentions_file` (решение №3.1) | закреплённый набор образцов — `tests/test_invariants.py` `test_rule_corpus_is_frozen`; `ProtectedTestFilesFormTest` — `tests/test_invariants.py:2293-2314` | да (требование 4) | те же тесты; AC-4 вторая часть | остаётся |
| `_is_child_literal`/`_carries_child` могут получить параметр | `_medium_findings` — `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py` | да (требование 1) | существующие тесты метки размера | остаётся |

Существующих тестов, которые сломаются, не найдено; мандаты не нужны.
Раздела «Меняемое поведение» нет и не нужно.

## Пути обхода гейтов
- **Ложная находка у теста кода пульта по настоящему `orchestrator/` —
  «пометка в замере» вместо исправления.** Требование 8 обязывает исправлять
  только ложные находки «у теста кода пульта на образцах во временной
  песочнице». Форма `PACKAGE = Path(__file__).resolve().parent.parent /
  "orchestrator"` и обход `PACKAGE.rglob("*.py")` в другой функции
  (`tests/test_01m4s0jvb85w9ty1esgnbh97fp_importers.py:15`, `:46`) — тест
  кода пульта, не тест о тестах, но не во временной песочнице. Буква 2а
  (SPEC.md:69-75: «литералы — части пути … и шаблон в аргументе `glob`»)
  не говорит, входят ли литералы выражения, с которым связано имя корня, в
  литералы пути; реализация, которая видит у `PACKAGE.rglob("*.py")` только
  `"*.py"`, судит его как «путь без литералов» — признак — и вправе
  пометить находку «ложной» в замере и сдать. Будущие тесты такой формы
  получат отказ гейта формы (отклонение 1).
- `tmp = Path(tempfile.mkdtemp())` и `cwd=tmp`
  (`tests/test_fsm_advance_tests_writing_test_groups.py:210`, `:218`) — это
  образец во временной песочнице, поэтому замер требования 8 обяжет
  исправить; но AC-3 эту форму не закрепляет (отклонение 2).
- Обход кодом уровня модуля и чтение текста без обхода — сознательно «Не
  входит» (ТЗ, SPEC); не отклонение.

## Вердикт
concerns — SPEC можно вести дальше после решения Оператора по пункту 1;
пункт 2 Оператор может снять без возврата.

1. **Литералы пути через имя корня не определены** (SPEC требование 2а,
   SPEC.md:53-54, :69-75; AC-1, SPEC.md:239-268). Корень «через имя модуля
   или функции» учитывается, но не сказано, входят ли литералы-сегменты из
   выражения, связанного с этим именем, в «литералы пути». Ложная находка в
   базе: `tests/test_01m4s0jvb85w9ty1esgnbh97fp_importers.py:15`, `:46`
   (обход настоящего `orchestrator/`, тест кода пульта). Требование 8 её
   исправления не требует (не временная песочница).
   Предлагаемое решение (дефолт): литералы пути — и литералы выражений, с
   которыми связаны имена корня по цепочке (`PACKAGE = ROOT /
   "orchestrator"` → первый сегмент-каталог `orchestrator`); в AC-1 —
   образец `PACKAGE = Path(__file__).resolve().parent.parent /
   "orchestrator"` уровня модуля и `PACKAGE.rglob("*.py")` в функции —
   находки нет; `TESTS = ROOT / "tests"` и `TESTS.glob("*.py")` — находка.
   Ловит мутацию: литерал в привязке имени корня не учитывается (ложная
   находка); привязка с `tests` освобождает путь.
2. **Прямое присваивание от вызова `tempfile` в 2в(1)** (SPEC.md:125-131;
   AC-3). Перечень «связанным с таким вызовом считается…» называет цель
   `with … as` и имя от «такого имени» или `tmp_path`; имя, присвоенное
   выражению с вызовом `tempfile` (`tmp = Path(tempfile.mkdtemp())`), явно
   не названо, хотя решение №1.1 его подразумевает («имя, связанное с таким
   выражением»). Форма есть в базе:
   `tests/test_fsm_advance_tests_writing_test_groups.py:210`, `:218`.
   Замер требования 8 её поймает (временная песочница), но AC-3 образца нет.
   Предложение: в AC-3 — образец `tmp = Path(tempfile.mkdtemp())`,
   `subprocess.run([sys.executable, "-m", "pytest", "tests/test_x.py"],
   cwd=tmp)` — находки нет.
