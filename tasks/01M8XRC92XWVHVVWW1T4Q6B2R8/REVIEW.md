---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: review
author_role: reviewer
status: changes_requested
iteration: 1
schema_version: 5
---

# REVIEW: правило гейта формы — предмет теста настоящие файлы набора

## Фаза A — план
- Таблица покрытия полна (треб. 1–9), шаги размера MR, подход по образцу
  `random_input_findings` — конфликта с архитектурой нет.
- Приложение skills (треб. 9): `git apply --check -v` диффа из PLAN на дереве
  ветки — код 0, все три файла применяются.
- «Влияние на систему» сходится с diff: `findings`, `lint_errors_from_files`,
  `scripts/guard.py` не тронуты; новые параметры `owner`/`pytest_only` по
  умолчанию дают прежний вывод (`_is_child_literal` при `pytest_only=False`
  логически равен старому выражению).
- Замер (треб. 8) устарел после подтяжки main — см. R1-F2.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `suite_subject_findings(source, rel, base=None)`, вывод той же формы; помощники `_mentions_file`/`_rooted`/`_bound_names`/`_path_parts`/`_carries_child` переиспользованы с параметрами по умолчанию |
| 2а | OK | пробы: `os.scandir`, `parents[i]` нелитеральный, корень без литералов, шаблон `*/…`, `..` после `orchestrator` — находка; `joinpath("scripts")`, `ROOT / "docs"`, параметр-тёзка корня — нет |
| 2б | OK | `ProbeTest.run(None)`, вложенная функция — находка; `ProbeTest.helper()` — нет |
| 2в(1) | OK | `args=`, `["pytest", "tests"]`, `pt.main` — находка; `["git","log","tests/"]`, `cwd=tmp_path / "p"` — нет |
| 2в(2) | OK | `loadTestsFromTestCase(old.ProbeTest)` — находка. `discover("tests")` (голый литерал) находки не даёт — по букве SPEC («`tests.…` или `tests/…`») так и задано, см. «Предложения системе» |
| 3 | OK, но граница «дочерний `artel.py`» без сторожа | R1-F1 |
| 4 | OK | `_changed_functions` — один помощник для обоих правил; тесты 01M8W8S2… зелёные без правок |
| 5 | OK | `form_findings` зовёт оба правила одним циклом, включая `tests/sandbox.py` |
| 6 | OK | фраза в `_hint` добавлена, прочий текст не изменён |
| 7 | OK | существующие тесты в diff не тронуты |
| 8 | Частично | R1-F2 |
| 9 | OK | приложение применяется |

## Замечания

- major — tests/test_test_lint_suite_forms.py:79-84 (образец `QUIET_CHILD_ARTEL`), заявка :108-109 — заявка «литерал `…artel.py` считается запуском pytest (параметр `pytest_only` не передан)» не исполнима: в списке образца нет ни пути набора, ни литерала `tests/…`, поэтому при мутации `_runs_pytest_on_suite` всё равно не находит элемента для находки. Проверено временной мутацией в процессе (`test_lint._carries_child` подменён обёрткой, игнорирующей `pytest_only`): `suite_subject_findings(QUIET_CHILD_ARTEL, REL)` → `{}`, тест остаётся зелёным; на образце `[sys.executable, "orchestrator/artel.py", "suite-run", "tests/test_a.py"]` тот же мутант даёт ложную находку, код ветки — нет. Последствие: граница требования 3 «дочерний `artel.py` — не находка» (и раздел «Не входит»: `artel.py suite-run`) не охранена ни одним тестом `tests/`, мутация `pytest_only` пройдёт CI. Предложение: добавить в образец элемент `tests/…` (например `"suite-run", "tests/test_other.py"`), чтобы без `pytest_only` правило давало находку.
- minor — PLAN.md, раздел «Замер» — замер на базе `1e813f7f` устарел после подтяжки main `a42d71d`: по текущему `tests/` правило без базы даёт 20 находок, не 19. Лишняя — `tests/test_01m8xxa5dgccxwydkhcb0886hr_suite_tree_real_path.py::test_ac2_pytest_classname_on_tree_root` строка 136. Это pytest по стенду во временном дереве: `cwd=root`, `root = Path(tree.root)`, а `tree` — цель `with appendix_tree.suite_tree(...)`, не `tempfile`, поэтому `"tests/{module}.py::test_probe"` судится как относительный литерал. Правилом связывания и решениями гейта находка не снимается, значит по треб. 8 это «известная ложная находка», а в таблице её нет. Предложение: дописать строку в таблицу замера и исправить итог (20).

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | fixed | tests/test_test_lint_suite_forms.py:79-84, :108-109 | заявка «`pytest_only` не передан» не ловится: в образце `QUIET_CHILD_ARTEL` нет пути набора | граница треб. 3 «дочерний `artel.py`» без сторожа, мутация `pytest_only` проходит зелёной | добавить в список образца элемент `tests/…`, перепроверить временной мутацией. Разработчик: в образец добавлены `"suite-run", "tests/test_other.py"`; без `pytest_only=True` (test_lint.py:1147) `quiet-child-artel` красный |
| R1-F2 | fixed | PLAN.md, «Замер» | замер не учитывает файл, пришедший подтяжкой main: 20 находок, а не 19 | таблица треб. 8 неполна: не учтена известная ложная находка `…01m8xxa5…suite_tree_real_path.py::test_ac2…:136` | дописать строку «известная ложная находка» и итог. Разработчик: замер по a42d71d — 20 находок, строка `…01m8xxa5…:136` дописана как «известная ложная находка», итог исправлен |

## Вердикт
changes_requested — исправить R1-F1 (образец `QUIET_CHILD_ARTEL` должен краснеть
без `pytest_only`) и R1-F2 (строка замера и итог в PLAN). Код правила и
подключение в остальном соответствуют SPEC.

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_test_lint.py tests/test_test_form.py tests/test_test_lint_suite_forms.py tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py` — 130 passed, 23 subtests passed.
- `artel.py plank-run 01M8XRC92XWVHVVWW1T4Q6B2R8` — «планки нет», pytest не запускался.
- Повторный замер: `suite_subject_findings(text, rel)` по всем `tests/**/*.py` головы a42d71d — 20 находок, расхождение с PLAN описано в R1-F2.
- Временная мутация в процессе, без правки файлов: `_carries_child` без `pytest_only` на `QUIET_CHILD_ARTEL` даёт `{}` (не ловится); на образце с `tests/test_a.py` — находка (R1-F1).
- 20 проб граничных форм (таблица выше): все соответствуют SPEC. Одна ложная находка — переприсвоенное `R = R / "orchestrator"`, раскрывается по первому значению; это заявленный риск PLAN, замечанием не ставлю.
- `git apply --check -v` приложения skills из PLAN — код 0.

## Предложения системе
- SPEC-шаблон признаков загрузчика (треб. 2в(2) этой задачи) освобождает `discover("tests")`: голый литерал `tests` не совпадает ни с `tests.…`, ни с `tests/…`, хотя это самая частая форма запуска discover по набору. Аналитику правил формы стоит перечислять голое имя пакета наравне с префиксами (кандидат в бэклог, адрес — `orchestrator/test_lint.py::_suite_module_ref`).
- Разовый замер в PLAN (треб. 8 подобных задач) устаревает при каждой подтяжке main, и ни один гейт этого не видит. Пульту стоит при подтяжке напоминать разработчику, что замер нужно повторить.
