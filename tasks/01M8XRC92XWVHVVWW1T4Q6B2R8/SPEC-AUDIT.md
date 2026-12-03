---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/sandbox.py, tests/test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py, tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py, tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py, tests/test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py, tests/test_other.py, tests/test_probe.py, tests/test_test_form.py, tests/test_test_lint.py; в) пути-признаки (гейты): orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_advance.py, orchestrator/fsm_merge_gate.py; в) защищённые пути: skills/spec-audit.md, skills/spec-authoring.md, skills/test-authoring.md; в) SPEC требует приложения PLAN; г) budget_usd 50 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: aebbc262cb022c5257c513e38747624e5fdf3219
schema_version: 5
---

# SPEC-AUDIT: правило гейта формы — предмет теста настоящие файлы набора

Третий аудит (SPEC aebbc262, после двух решений Оператора на гейте SPEC).

## ТЗ и SPEC
- Требования ТЗ 1–8 и приложение (три скила) перенесены в SPEC: требования
  1–9, AC-1–AC-5, «Не входит». Потерь нет.
- Решения гейта №1 (1–5) и №2 (1–3) перенесены полностью: 2в(1) — `cwd=`
  от `tmp_path`/`tempfile`, цель `with … as` и имя от неё, сужение «списка с
  `pytest`» (subprocess/pytest.main либо `"pytest"` первым или после `"-m"`);
  2б — последний сегмент, `run`/`debug`, исключения песочниц и своего файла;
  2а — `parents[k]`, переменная цикла по литеральному перечню; 2в(2) —
  `loadTestsFromTestCase`. Образцы решений — в AC-1, AC-2, AC-3 с
  «Ловит мутацию». Противоречий между решениями №1 и №2 нет (№2.1 лишь
  уточняет №1.1).
- Требований сверх ТЗ и решений нет. Строка ТЗ «Существующие тесты не
  меняются и остаются зелёными» перенесена в требование 7 и в «Не входит»
  (держит полный набор) — по смыслу та же.

## Факты против кода
Подтверждено по рабочему каталогу:
- `orchestrator/test_lint.py`: `random_input_findings` — :355-393, отбор по
  базе :366-375, :385-387; `top_level_functions` — :229-238; `_walk_own` —
  :104; `_mentions_file`/`_rooted`/`_path_parts`/`_bound_names` —
  :148-209; `_is_child_literal` :606, `_carries_child` :611,
  `_medium_findings` :632-654, `CHILD_PYTEST` :412; `is_sandbox_source_path`
  :423 (регэксп `tests/([^/]*_)?sandbox\.py`, :420).
- `orchestrator/advance_gates/test_form.py`: `form_findings` :34-57,
  вызов правила случайного входа :53-56, `_hint` :69-77, `form_gate` :80-123.
- Вызывающие места: `orchestrator/fsm_advance.py:47`,
  `orchestrator/fsm_merge_gate.py:211`,
  `orchestrator/advance_gates/tests_writing.py:722`,
  `orchestrator/preflight.py:199`.
- Адреса решений возврата 1: `tests/test_fixtures_plugin_conditional.py:65`,
  `tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py:53`, `:185`,
  `tests/sandbox.py:1881`, `tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py:79`,
  `tests/test_01m5nhxja3x7c66xtjn4j3e25w_shared_fixtures.py:189-190` — верны.
- Адреса решений возврата 2 в SPEC (раздел «Решения Оператора на гейте SPEC
  (возврат 2)») сдвинуты: `with tempfile.TemporaryDirectory() as raw:` и
  `holder = …` — `tests/test_01m4pmq5fqmev11wpy64g0gnxs_subtest_failures.py:669-670`
  (в SPEC — `:668-669`); генератор по `PULT_DIRS` —
  `tests/test_01m4jmmh70nwjg72g422bfy1kc_bare_python3_guard.py:94-95` (в SPEC —
  `:96-97`). `tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py:168` —
  верен. Сдвиг справочный, на требования не влияет (отклонение 3).
- **Не подтверждено как безопасное — поведение `_mentions_file`, на которое
  опирается уровень корня 2а.** `_mentions_file`
  (`orchestrator/test_lint.py:148-151`) считает «от `__file__`» и атрибут
  `X.__file__` любого модуля. Требование 1 обязывает правило брать корень этим
  помощником, а 2а говорит: «`__file__` с ровно одним шагом вверх — каталог
  `tests/`, обход от него … — признак при любых литералах». Для
  `Path(orchestrator.__file__).resolve().parent` (это `orchestrator/`, не
  `tests/`) буква даёт признак. Такая форма есть в базе в тестах кода
  пульта, которые обходят настоящий `orchestrator/` (не тесты о тестах):
  `tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py:284-287`,
  `tests/test_01m5mhvm25kh83wgz5k256wn9q_observation_freshness.py:163-165`,
  `tests/test_01m5w27cy7k7nr9347nkd8f0nx_unsupported_project.py:518-520`,
  `tests/test_01m4xv9xpjzd29py0ntnz98m02_commands.py:24-26`
  (`Path(lease.__file__).resolve().parent`). Отклонение 1.

## Проверяемость критериев
Все образцы — строки исходника, без git, без подпроцессов: красная фаза
безопасна (рекурсии, порождения процессов, меняющих команд нет). Краснота —
провалом проверки: AC-1–AC-4 с `assert hasattr(test_lint,
"suite_subject_findings")` первым; во второй части AC-4 первой
утверждается находка нового правила в выводе `form_findings`; в AC-5 первой
— `refusal is not None` (на базе образец с `old.test_y(...)` других правил
не трогает; даже если бы тронул, следующее утверждение о находке нового
правила падает провалом проверки). Критериев, зелёных на коде базы, нет —
раздел «Зелёный с рождения» не нужен. Строки «Поверхность решения» есть у
AC-1–AC-4; у AC-5 — фраза, почему это критерий подключения, и утверждение —
равенство детали отказа выводу `form_findings` на тех же тройках (ADR-0032).

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | признак обхода снят; корень через имя модуля не виден; литерал вне `tests` не освобождает путь от корня репозитория; литерал под `tests/` или `..` освобождает; шаблон `glob` не учтён; `parents[1]` — ложная находка, `parents[0]` — корень репозитория; цикл по перечню вне `tests` — находка, перечень с `tests` освобождён. **Не ловит:** уровень от `X.__file__` чужого модуля (отклонение 1); `walk`, проверяемый по аргументу, а не по получателю (`ast.walk(tree)` при `tree`, связанном с корнем, — отклонение 2) |
| AC-2 | да | только `from … import` или только атрибут модуля; импорт внутри функции не виден; сегменты пути модуля — тестовое имя; судится первый сегмент после модуля (`setUp` базового класса); тестовый метод импортированного класса не виден; модуль песочниц или свой файл дают находку |
| AC-3 | да | `"pytest"` только литералом прямо в вызове (имя-список, `*head` не видны); `import_module` в аргументе загрузчика не виден; `loadTestsFromTestCase` не видит класс чужого файла; `cwd=` от `__file__` при списке без пути набора — находка; `cwd=` от временного каталога, цель `with … as` и имя от неё не снимают признак; любой `cwd=` снимает; перечень значений со словом `pytest` — находка; обёртка с `-m pytest` не видна; метка `tests/…` вне списка запуска — находка; текст про п.11 потерян |
| AC-4 | да | неизменённые функции судятся; `form_findings` не передаёт базу; неразбираемая база снимает находки; правило попало в `test_lint.findings` или `lint_errors_from_files`; `tests/sandbox.py` освобождён; общий помощник отбора меняет `random_input_findings` — ловят тесты `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491` |
| AC-5 | да | `form_findings` не зовёт правило; деталь гейта мимо `form_findings`; подсказка не дополнена |

## Зоны
- Зоны `orchestrator/test_lint.py`, `orchestrator/advance_gates/test_form.py`,
  `tests/test_test_lint.py`, `tests/test_test_form.py` покрывают требования
  1–6; карта `docs/codebase-map.md` — в `config.COMMON_ZONES`
  (`orchestrator/config.py:993`).
- Новые файлы модулей `tests/test_test_lint.py`, `tests/test_test_form.py` на
  ветке отсутствуют — создаются.
- `skills/test-authoring.md`, `skills/spec-authoring.md`, `skills/spec-audit.md`
  — защищённые пути, только приложением PLAN (требование 9). Песочница ролей
  не расширяется.
- `scripts/guard.py`, вызывающие места факта 4 и существующие тесты — только
  чтение; требования их правки не требуют.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Отбор по базе `random_input_findings` выносится в общий помощник (`orchestrator/test_lint.py:366-387`) | неизменённые функции правилом случайного входа не судятся — `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491` | да | тот же тест без правок (требование 4) | остаётся |
| `form_findings` получает третье правило (`orchestrator/advance_gates/test_form.py:34-57`) | равенство вывода `form_findings` выводу guard на образцах — `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py:434-483`; деталь отказа = находки `form_findings` — `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:198-234`; узел случайного входа — `tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py:142`, `:206-227` | да: образцы этих тестов — паузы, циклы до срока, чтение файла от `__file__` через `read_text` (`form_rules.py:129`, `:169`, `:374`, `:425`) без обхода, pytest, загрузчика и импорта `tests.*` — новое правило их вывод не меняет | те же тесты без правок | остаётся |
| `_hint` дополняется фразой (`orchestrator/advance_gates/test_form.py:69-77`) | подсказка несёт `artel.py advance <id>` и «эскал» — `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:233-234` (проверка вхождением) | да, если фраза добавлена до «затем повтори artel.py advance» и прочий текст сохранён (требование 6) | тот же тест; AC-5 | остаётся |
| Правило не входит в `test_lint.findings` и `guard.lint_errors_from_files` | закреплённый набор образцов — `tests/test_invariants.py` `test_rule_corpus_is_frozen`; защищённые файлы `tests/` — `ProtectedTestFilesFormTest` | да (требование 4) | те же тесты; AC-4 вторая часть (`lint_errors_from_files` без находки нового правила) | остаётся |
| `_is_child_literal`/`_carries_child` могут получить параметр (требование 1) | метка размера: дочерний pytest/`artel.py` в среднем файле — `_medium_findings`, тесты `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py` | да — требование 1 обязывает не менять вывод `_medium_findings`, `size_findings` | существующие тесты метки размера | остаётся |

Существующих тестов, которые сломаются, не найдено; правки тестов в
мандатах не нужны. Раздела «Меняемое поведение» в SPEC нет и не нужно.

## Пути обхода гейтов
- **Ложная находка как «пометка в замере» вместо исправления.** Требование 8
  обязывает исправлять ложные находки только «у теста кода пульта на образцах
  во временной песочнице». Ложная находка у теста кода пульта, который
  обходит настоящий `orchestrator/` от `orchestrator.__file__` (отклонение 1),
  под эту формулу не подпадает: исполнитель вправе пометить её «ложная
  находка» и сдать, а будущие тесты такой формы получат отказ гейта формы.
  Исправить её по букве 2а нельзя: буква сама предписывает признак.
- **`walk` по аргументу.** 2а называет «вызов … `walk` у пути» (получатель)
  и os.walk «с путём» (аргумент). Имя, связанное через `_bound_names` с
  корнем, — любое выражение, упоминающее корень, в том числе
  `tree = ast.parse((ROOT / "orchestrator" / f).read_text())`; реализация,
  которая смотрит аргумент у любого `*.walk`, даст находку на `ast.walk(tree)`
  (в базе — например
  `tests/test_01m4jd3srn66sd6bm63xaghb11_suite_tree_ci_in_base.py:470`,
  `tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py:118`,
  `tests/test_plank_helper.py:58`). Буква SPEC это исключает, но ни один
  образец AC-1 не закрепляет — мутация проходит планку (отклонение 2).
- Обход через код уровня модуля (`FILES = sorted(ROOT.rglob(...))` +
  `parametrize`) и чтение текста без обхода — сознательно «Не входит»
  (ТЗ, SPEC), кандидаты в бэклог по замеру; не отклонение.

## Вердикт
concerns — SPEC можно вести дальше после решения Оператора по пункту 1;
пункты 2–3 Оператор может снять без возврата.

1. **Уровень корня от `X.__file__` чужого модуля** (SPEC требование 2а,
   требование 1; `orchestrator/test_lint.py:148-151`). Буква 2а относит
   `Path(<модуль>.__file__).resolve().parent` к каталогу `tests/` и даёт
   признак при любых литералах; это ложная находка у тестов кода пульта,
   которые обходят `orchestrator/`:
   `tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py:284-287`,
   `tests/test_01m5mhvm25kh83wgz5k256wn9q_observation_freshness.py:163-165`,
   `tests/test_01m5w27cy7k7nr9347nkd8f0nx_unsupported_project.py:518-520`,
   `tests/test_01m4xv9xpjzd29py0ntnz98m02_commands.py:24-26`. Требование 8 её
   исправления не требует (это не образец во временной песочнице).
   Предлагаемое решение (дефолт): корень набора — только голое имя
   `__file__` (и `<модуль>.__file__` модуля `tests.<имя>`); путь от
   `<модуль>.__file__` модуля вне `tests` — не путь от `__file__` в смысле
   2а и 2в(1). В AC-1 — образец
   `Path(orchestrator.__file__).resolve().parent.rglob("*.py")` без находки.
   Ловит мутацию: `X.__file__` чужого модуля принят за каталог `tests/`.
   Альтернатива: оставить букву (автор пишет `Path(__file__)…parent.parent
   / "orchestrator"`), явно записав это в SPEC и в приложение к
   `skills/test-authoring.md`.
2. **`walk` у получателя не закреплён образцом** (SPEC требование 2а; AC-1).
   Нет отрицательного образца вида `ast.walk(tree)` при
   `tree = ast.parse((ROOT / "orchestrator" / "x.py").read_text())` — мутация
   «`walk` судится по аргументу у любого получателя» проходит планку, а
   ложные находки у тестов кода пульта (см. «Пути обхода») требование 8
   исправлять не обязывает. Предложение: добавить такой образец в AC-1 без
   находки.
3. **Сдвинутые адреса** в SPEC, раздел «Решения Оператора на гейте SPEC
   (возврат 2)»: `subtest_failures.py:668-669` → `:669-670`;
   `bare_python3_guard.py:96-97` → `:94-95`. Справочные, на требования не
   влияют.
