---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/sandbox.py, tests/test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py, tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py, tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py, tests/test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py, tests/test_other.py, tests/test_probe.py, tests/test_test_form.py, tests/test_test_lint.py; в) пути-признаки (гейты): orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_advance.py, orchestrator/fsm_merge_gate.py; в) защищённые пути: skills/spec-audit.md, skills/spec-authoring.md, skills/test-authoring.md; в) SPEC требует приложения PLAN; г) budget_usd 50 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: 832c30ab5acaeca97050f9d4f4b91f1663ca0bb5
schema_version: 5
---

# SPEC-AUDIT: правило гейта формы — предмет теста настоящие файлы набора

Проверено на рабочем каталоге `1e813f7fb` (= origin/main; c556311b — его
предок). sha SPEC.md (`git hash-object`) = 832c30ab…, совпадает с миссией.

## ТЗ и SPEC
Требования 1–8 SPEC — это пп.1–8 «Требуется» ТЗ, перенесённые почти
дословно. Требование 9 SPEC = блок «Приложением» ТЗ (три правки скилов),
AC-1…AC-5 = критерии ТЗ. «Не входит» SPEC = «Не входит» ТЗ плюс строка
«Только чтение». ANSWER-n и решений гейта SPEC нет. Требований сверх ТЗ
нет. В SPEC нет фактов ТЗ 6–7 (почему правило не входит в `findings` и
`lint_errors_from_files`), но их следствие записано в требовании 4 и в AC-4
(SPEC.md:128-130, :250-253) — потери нет.

Противоречие, перенесённое из ТЗ без вопроса, — см. «Проверяемость», п.1.
Оно есть уже в ТЗ (ТЗ «Требуется» 2в(1) против 3 и 8), и аналитик не мог
снять его сам.

## Факты против кода
Подтверждено:
- `orchestrator/test_lint.py`: `random_input_findings` — :355-393, словарь
  узлов базы — :366-375, пропуск совпавшей функции — :386; `top_level_functions` —
  :229-238; `_mentions_file` :148, `_rooted` :163, `_path_parts` :171,
  `_bound_names` :192; `_is_child_literal` :606, `_carries_child` :611,
  `_medium_findings` :632-654, `CHILD_PYTEST` :412; `is_sandbox_source_path`
  :423; `pytest_aliases` :44-61.
- `orchestrator/advance_gates/test_form.py`: `form_findings` :34-57, вызов
  правила случайного входа :53-56, исключение `SANDBOX_HELPERS` — только для
  guard-линта (:48), `_hint` :69-77, `form_gate` :80-123.
- Четыре места вызова: `fsm_advance.py:47` (импорт) и `:885`;
  `fsm_merge_gate.py:211` (подсказка снимается — :204);
  `advance_gates/tests_writing.py:722`; `preflight.py:199`.
- `scripts/guard.py`: `_method_dumps` :4552-4560, `lint_errors_from_files`
  :4563-4590, проверка планки и долгоживущих файлов :4487, `module_test_files`
  :5031 — `tests/test_test_lint.py` и `tests/test_test_form.py` подходят
  под `_MODULE_TEST_FILE`.
- `tests/test_invariants.py`: `ProtectedTestFilesFormTest` :2293-2314 (сам
  обходит `rglob` — :2308), `_RULE_CORPUS` :2354, `sandbox_root_clean`
  :2391-2393; `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491`
  (`test_ac4_base_spares_unchanged_functions`).
- Опыт (python3, без репозитория): `ast.dump` двух функций, отличающихся
  только номерами строк, равны — утверждение «узел без номеров строк» верно;
  `ast.walk` f-строки `f"{Path(__file__)…}"` находит `Name('__file__')` —
  форма `files` в AC-3 видна помощником `_mentions_file`.
- `docs/codebase-map.md` входит в `config.COMMON_ZONES` (`config.py:993`):
  карту после правки `orchestrator/*.py` можно регенерировать без расширения зон.

Неточностей в адресах не найдено.

## Проверяемость критериев

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | признак обхода снят; корень через имя модуля не виден; литерал `orchestrator` не освобождает путь (ложная находка); `..` или подкаталог уровня `tests/` освобождает путь; шаблон `glob` не учитывается. Мутацию «признак видит только `glob`/`rglob`, а не `iterdir`, os.listdir, os.scandir, glob.glob» образцы AC ловят лишь через os.walk |
| AC-2 | частично | путь только через `from … import` или только через атрибут; импорт внутри функции; сегменты пути модуля. **Не ловит** «модуль песочницы даёт находку» (п.2 ниже) и не проверяет форму `from tests import <имя> as …` (SPEC.md:72) |
| AC-3 | да | `*head` и имя-список не видны; `import_module` в аргументе загрузчика не виден; `cwd=` даёт находку; метка-строка даёт находку; хвост о п.11 потерян. Только `loadTestsFromModule`: `loadTestsFromName(s)` и `discover` от `__file__` без образца |
| AC-4 | да | неизменённые функции судятся; `form_findings` не передаёт базу; неразбираемая база снимает находки; правило попало в `findings`/`lint_errors_from_files`; `tests/sandbox.py` освобождён; поведение `random_input_findings` держат тесты :491 |
| AC-5 | да | `form_findings` не зовёт правило; деталь собрана мимо `form_findings`; подсказка не дополнена |

Красная фаза: тесты AC-1–AC-4 сначала проверяют `hasattr` либо находку нового
правила, AC-5 — `refusal is not None`. На базе все пять падают провалом
проверки. Тесты исполняют только разбор строк и `form_gate` с подменой
`gitcmd`. Ни subprocess, ни git, ни рекурсии, поэтому безопасная форма
задана. Раздела «Зелёный с рождения» нет, и это верно: все критерии ждут
красноты. Строки «Поверхность решения» есть у AC-1…AC-4. AC-5 — критерий
подключения без перечня состояний. Его довод (SPEC.md:269-273) таков: новое
правило живёт внутри `form_findings`, а связку четырёх мест держат их прежние
тесты. Это решение задано ТЗ («один сценарий») и по коду верно: все четыре
места зовут ту же `form_findings`.

Отклонения:
1. **Внутреннее противоречие 2в(1)/AC-3 и 3/8.** По требованию 2в(1)
   (SPEC.md:88-92) признак даёт литерал `tests/…` в списке pytest, а `cwd=`
   «не смотрится». Требование 3 (SPEC.md:99-100) объявляет «путь под
   `tmp_path`» не находкой, требование 8 (SPEC.md:149-151) — ложную находку у
   образца во временной песочнице дефектом, который надо исправить до сдачи.
   В базе такой тест есть: `tests/test_fixtures_plugin_conditional.py:64-68`
   запускает `[sys.executable, "-m", "pytest", "tests/test_probe.py", …]` с
   `cwd=tmp_path` по образцу, записанному в `tmp_path/tests/` (:62). По
   2в(1) это находка, по 3/8 — дефект правила. Замер требования 8 упрётся в
   эту развилку, а «исправить» её можно только против буквы 2в(1) и AC-3
   (там `cwd=` закреплён как не влияющий). Нужно решение Оператора: учитывать
   ли `cwd=` от `tmp_path`/`tempfile` как снятие признака с относительного
   литерала `tests/…` либо принять такие тесты как «тест о тестах».
2. **AC-2 не ловит заявленную мутацию «модули песочниц дают находку»**
   (SPEC.md:211-216). Образец — `wait_processes_gone` (`tests/sandbox.py:607`),
   имя не тестовое, поэтому находки нет и без исключения песочниц. В
   `tests/sandbox.py` есть имена, тестовые по определению SPEC.md:76-77:
   `TmpRootTest` :1881, `InitializedTmpRootTest` :2066 и др. Чтобы исключение
   проверялось, нужен вызов тестового имени из песочницы (например
   `TmpRootTest.setUp(self)`). Та же слабость у «вызова тестовой функции
   своего же файла» (SPEC.md:213): локальный вызов `test_x()` без импорта
   `from tests.test_probe import …` не проходит через исключение `rel`.
3. **Неопределённый уровень корня `.parents[N]`** (SPEC.md:54-57). Уровень
   задан только для `.parent`, `.resolve().parent` и os.path.dirname, а
   `Path(__file__).resolve().parents[1]` встречается в `tests/` 34 раза
   (например `tests/test_01m4p4zp37wv81410ytzhkqc8d_preflight.py:79`). По
   букве («уровень не определяется» → признак) `CODE_ROOT / "orchestrator"`
   с таким корнем даст ложную находку. Скорее всего это поймает замер
   требования 8, но форму лучше назвать в SPEC: `parents[k]` = k+1 шагов.
4. **Вызов атрибута импортированного тестового класса** (SPEC.md:69-75).
   Признак б) говорит о «вызове имени, импортированного из `tests.<имя>`»,
   но не о вызове его атрибута. В базе есть законный случай — базовый класс
   песочницы, живущий в тестовом файле:
   `tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py:185`
   (`RealPultGitTest.setUp(self)`, импорт из `tests.test_git_fixation`) и
   `tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py:151`. По
   правилу «первый и следующие сегменты после модуля» (SPEC.md:73-75) это
   находка у изменённой функции такого класса. Это ложная находка у
   помощника-песочницы: такие функции не тесты о тестах. Граница не задана.

## Зоны
Зоны (`orchestrator/test_lint.py`, `orchestrator/advance_gates/test_form.py`,
`tests/test_test_lint.py`, `tests/test_test_form.py`) покрывают всё, что
меняют требования 1–6. Общий помощник отбора и параметр `_is_child_literal`
лежат в `test_lint.py`. `scripts/guard.py` не трогается: требование 4 и
«Не входит» это фиксируют. Карта — в `COMMON_ZONES`. Защищённые
`skills/*.md` (требование 9) меняются только приложением PLAN, их нет в
зонах, это верно. Песочница ролей не расширяется. Замер требования 8 пишется
в PLAN, а не в код.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Отбор по базе в `random_input_findings` выносится в общий помощник | правило случайного входа судит только новые и изменённые функции — `orchestrator/test_lint.py:366-387`; `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491` | да | тот же тест :491 и `tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py`, без правок (требование 4) | принять |
| `form_findings` получает третье правило `test_lint` | вывод `form_findings` = guard + случайный вход на образцах без обхода — `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py:434-483` | да: образцы TEMPLATES (:369-378) читают живые файлы, а не обходят каталог; проверено grep — признаков нового правила в них нет | те же тесты | принять |
| `_hint` дополняется фразой | подсказка несёт «artel.py advance <id>» и «эскал» — `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:233-234` | да: фраза дописывается, остальной текст не меняется (требование 6) | тот же тест | принять |
| `test_lint.findings`/`guard.lint_errors_from_files` не меняются | закреплённый набор `tests/test_invariants.py:2354`/`:2405`; защищённые файлы `:2293-2314` (сам обходит `tests/`, :2308) | да | те же тесты; AC-4 (guard без находок нового правила) | принять |
| Помощник `_is_child_literal`/`_carries_child` получает параметр | `_medium_findings` и `size_findings` — `orchestrator/test_lint.py:632-691`, тест `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py` и тесты меток размера | да (требование 1: вывод не меняется) | существующие тесты меток размера | принять |

Существующие тесты, которые зовут `form_findings`/`form_gate` (`…form_gate.py`,
`…form_gate_merge.py`, `…form_node.py`, `…module_exit.py`, `…preflight.py`),
проверены grep на образцы с `__file__`-обходом, импортом `tests.test_*` с
вызовом, списком `"pytest"`: в образцах этих тестов признаков нового правила
нет, и они не сломаются. Раздел «Меняемое поведение» не нужен и отсутствует
верно.

## Пути обхода гейтов
Все пути ниже либо прямо отнесены ТЗ в «Не входит», либо лежат вне его
перечней. Отклонением SPEC они не считаются — это материал для решения
Оператора и бэклога:
- Обход от относительного пути (`Path("tests").glob("test_*.py")`,
  `os.listdir("tests")`). Набор запускается из корня репозитория, поэтому
  такой обход читает настоящие файлы и проходит мимо правила. Корни не от
  `__file__` вынесены в «Не входит» (SPEC.md:303).
- `unittest.TestLoader().loadTestsFromTestCase(<класс из tests.test_*>)` — нет
  в перечне 2в(2) (SPEC.md:93). Пример в базе:
  `tests/test_01m5nhxja3x7c66xtjn4j3e25w_shared_fixtures.py:188-190` исполняет
  класс из `tests.test_invariants` (с подменой PATH на копию). Признак б) его
  тоже не видит: класс передан аргументом, а не вызван. Это прямое
  «исполнение другого настоящего теста» (п.13), и пропуск не заявлен в
  «Не входит» — **отклонение 5** (concerns: дополнить 2в(2) либо записать в
  «Не входит»).
- `importlib.import_module("tests.test_other").test_y()` и
  `getattr(old, "test_y")()`: признак б) смотрит только импорты-операторы.
- Код уровня модуля (`FILES = sorted(ROOT.rglob(...))` + `parametrize`) —
  вынесен в «Не входит».

## Вердикт
**concerns.** Факты SPEC верны, зоны достаточны, красная фаза безопасна. Для
решения Оператора на гейте остаются пять отклонений:
1. SPEC.md:88-92 (2в(1), `cwd=` не смотрится) и AC-3 против SPEC.md:99-100 и
   :149-151 (путь под `tmp_path` — не находка, ложную находку чинить). Живой
   пример — `tests/test_fixtures_plugin_conditional.py:64-68`: правило
   обязано найти его и обязано не находить. Нужно решение, какое правило
   главнее.
2. SPEC.md:211-216 (AC-2): образец `wait_processes_gone`
   (`tests/sandbox.py:607`) не тестовое имя, поэтому мутацию «модули песочниц
   дают находку» тест не поймает. То же у «своего файла» без импорта.
   Образец должен вызывать тестовое имя из песочницы (`TmpRootTest`,
   `tests/sandbox.py:1881`) и импортировать из `tests.test_probe`.
3. SPEC.md:54-57: уровень корня `Path(__file__).resolve().parents[N]` не
   задан, а в `tests/` таких корней 34. По букве это признак, то есть ложные
   находки у законного обхода `orchestrator/`.
4. SPEC.md:69-75: вызов атрибута импортированного тестового класса-песочницы
   (`RealPultGitTest.setUp(self)` —
   `tests/test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate.py:185`) по букве
   «сегменты после модуля» — находка, хотя это помощник, а не чужой тест.
5. SPEC.md:93-98: `loadTestsFromTestCase` нет ни в признаке, ни в «Не
   входит». Пример исполнения чужого настоящего теста в базе —
   `tests/test_01m5nhxja3x7c66xtjn4j3e25w_shared_fixtures.py:188-190`.

Мелочь без отдельного отклонения: образцы AC не покрывают формы `iterdir`,
os.listdir, os.scandir, glob.glob, `from tests import <имя> as …`,
`loadTestsFromName(s)` и `discover` от `__file__`, которые требования
называют признаками.
