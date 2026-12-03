---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "в) пути-признаки (тесты): tests/, tests/sandbox.py, tests/test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py, tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py, tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py, tests/test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py, tests/test_other.py, tests/test_probe.py, tests/test_test_form.py, tests/test_test_lint.py, tests/test_x.py; в) пути-признаки (гейты): orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_advance.py, orchestrator/fsm_merge_gate.py; в) защищённые пути: skills/spec-audit.md, skills/spec-authoring.md, skills/test-authoring.md; в) SPEC требует приложения PLAN; г) budget_usd 50 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: 55bbc22401680a1c0d5f21fbd837548110537dbe
schema_version: 5
---

# SPEC-AUDIT: правило гейта формы — предмет теста настоящие файлы набора

Аудит пятой редакции SPEC (sha 55bbc224, `git hash-object` совпадает с
миссией; `scripts/guard.py SPEC.md` — ок). Код — рабочий каталог на 1e813f7f.

## ТЗ и SPEC
- Требования ТЗ 1–8 и приложения (skills/*) перенесены в SPEC 1–9 без
  потерь; критерии AC-1–AC-5 ТЗ — в SPEC с образцами всех решений гейта.
- Решения гейта №1 (1–5), №2 (1–3), №3 (1–3) — перенесены (проверены
  прошлыми аудитами, текст SPEC с тех пор в этих местах не ослаблен).
- Решение №4.1 (правило связывания) — вводная треб. 2 (SPEC.md:50-57),
  литералы привязки в 2а, имя от `tempfile` в 2в(1); образцы `PACKAGE`
  (нет находки), `TESTS` (находка) — AC-1, `tmp = Path(tempfile.mkdtemp())`
  с `cwd=tmp` — AC-3; строки «Ловит мутацию» — есть. Перенесено.
- Решение №4.2 — треб. 8 (SPEC.md:209-221). Перенесено дословно по
  смыслу; следствие решения разобрано ниже (отклонение 1).
- Требований SPEC сверх ТЗ и решений нет.

## Факты против кода
Подтверждено по рабочему каталогу:
- `random_input_findings` — orchestrator/test_lint.py:355-393, отбор по
  базе :366-387 (словарь `ast.dump` по `top_level_functions`, база с
  `SyntaxError` — базы нет); `top_level_functions` — :229-238;
  `_mentions_file` :148-151 (видит `X.__file__` любого модуля — сужение
  задаёт 2а, как и сказано в решении №3.1); `_rooted` :163-168;
  `_path_parts` :171-183; `_bound_names` :192-209 (только
  `Assign`/`AnnAssign` — цели `with … as` помощник не связывает, это
  работа нового кода, SPEC её прямо требует); `_walk_own` :104-117;
  `CHILD_PYTEST` :412; `_dotted` :427-436; `_is_child_literal` :606;
  `_carries_child` :611; `_medium_findings` :632-654;
  `is_sandbox_source_path` (regex `tests/([^/]*_)?sandbox\.py`).
- orchestrator/advance_gates/test_form.py: `FORM_REFUSAL_ACTION` :22,
  `SANDBOX_HELPERS` :27, `form_findings` :34-57 (случайный вход :53-56 для
  всех путей), `applies` :60-66, `_hint` :69-77, `form_gate` :80-123,
  деталь «нарушения формы tests/ (N): » + «; » :121-123.
- Адреса решения №4: tests/test_01m4s0jvb85w9ty1esgnbh97fp_importers.py:15
  (`PACKAGE = Path(__file__).resolve().parent.parent / "orchestrator"`),
  :46 (`PACKAGE.rglob("*.py")`); tests/test_fsm_advance_tests_writing_test_groups.py:210
  (`tmp = Path(tempfile.mkdtemp())`, запуск pytest по
  `"tests/test_long_lived.py"` — :218-220). Верны.
- `docs/codebase-map.md`, который поменяет новая открытая функция, — в
  `COMMON_ZONES` (orchestrator/config.py:993), зоны не требует.

Ложных утверждений о коде не найдено.

## Проверяемость критериев
Все тесты AC-1–AC-4 первым утверждают `hasattr(test_lint,
"suite_subject_findings")`, AC-4 ч.2 — находку нового правила в выводе
`form_findings`, AC-5 — `refusal is not None`: на коде базы каждый красен
провалом проверки; «Зелёного с рождения» нет, раздел не нужен. Тесты —
на строках-образцах без git и БД (AC-5 — подмена `gitcmd`), рекурсии,
процессов и меняющих команд против настоящего репозитория нет.
Поверхность решения указана у каждого критерия-правила; AC-5 — критерий
подключения с утверждением равенства детали выводу `form_findings` на
тех же тройках; прочие состояния `form_gate` задача не меняет (SPEC
обосновывает в AC-5).

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | признак обхода снят / не видит корня через имя; литерал вне `tests` (в т.ч. из привязки `PACKAGE`) не освобождает; `TESTS` освобождён; `parents[k]` неверно; цикл по перечню; `orchestrator.__file__` принят за `tests/`; `ast.walk` даёт находку |
| AC-2 | да | только `from…import` или только атрибут; импорт в функции не виден; тестовое имя по первому сегменту (`setUp`); модуль песочниц или свой файл дают находку |
| AC-3 | да | `*head`/имя-список не видно; `import_module` в аргументе загрузчика; `loadTestsFromTestCase`; `cwd=` от `tmp_path`/`with … as`/`tmp = Path(tempfile.mkdtemp())` не снимает признак; любой `cwd=` снимает; перечень `rng.choice` даёт находку; `-m pytest` у своей обёртки не виден; хвост о п.11 потерян |
| AC-4 | да | неизменённые функции судятся; база не передана из `form_findings`; неразбираемая база снимает находки; правило в `findings`/`lint_errors_from_files`; `tests/sandbox.py` освобождён |
| AC-5 | да | `form_findings` не зовёт правило; деталь мимо `form_findings`; подсказка не дополнена |

## Зоны
Зоны (`orchestrator/test_lint.py`, `orchestrator/advance_gates/test_form.py`,
`tests/test_test_lint.py`, `tests/test_test_form.py`) покрывают требования
1–7; skills/* — только приложением PLAN (треб. 9), защищённые пути
(`config.PROTECTED_PATHS`, orchestrator/config.py:871) не входят в зоны.
Исключение — следствие треб. 8, см. отклонение 1: правка залоченного
файла теста не запрещена зоной, но закрыта сверкой лока.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Отбор по базе `random_input_findings` выносится в общий помощник (test_lint.py:366-387) | Неизменённые функции не судятся — tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491 | да | тот же тест без правок (треб. 4) | остаётся |
| `form_findings` получает третий вызов `test_lint` (test_form.py:53-56) | Вывод = guard + случайный вход: tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py:434-483, tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py:142-144 | да — образцы этих тестов (паузы, живые файлы, случайный вход) признаков нового правила не несут | те же тесты | остаётся |
| Деталь и подсказка `form_gate` (test_form.py:69-77, :121-123) | tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:198-236 (`len(expected) == 2` на образцах-паузах, `artel.py advance`, «эскал» в подсказке) | да — подсказка только дополняется | тот же тест; AC-5 | остаётся |
| Гейт мержа `test_form_diff_gate` (fsm_merge_gate.py:211) | tests/test_01m8rja4kvbfvn2kktyk71zbm3_form_gate_merge.py | да | тот же тест | остаётся |
| `guard.lint_errors_from_files`, `test_lint.findings` | `ProtectedTestFilesFormTest`, `test_rule_corpus_is_frozen` (tests/test_invariants.py) | да — не меняются (треб. 4) | те же тесты; AC-4 ч.2 | остаётся |
| Сверка лока долгоживущих файлов (acceptance.py:311-340) | отказ «изменён» у правленного залоченного файла на in_dev (fsm_advance.py:842) | да — SPEC её не ослабляет, но треб. 8 поручает правку, которую она отклонит | — | отклонение 1 |

Раздела «Меняемое поведение» нет: существующие тесты не меняются (треб. 7).

## Пути обхода гейтов
- Треб. 8 (решение №4.2): «известная ложная находка» принимается без
  возврата SPEC, а отнесение находки к «не снимается правилами» делает сам
  разработчик. Буквальное исполнение позволяет пометить так находку,
  которую правило связывания на деле снимает. Решение Оператора снимает
  это по содержанию; проверка — ревью таблицы замера в PLAN. Отклонением
  не поднимаю.
- Иных путей не найдено: место правила вне `findings`/guard закреплено
  AC-4 ч.2, `tests/sandbox.py` не освобождён (AC-4), деталь отказа сверяется
  с `form_findings` (AC-5).

## Вердикт
concerns — одно отклонение, решаемое Оператором на гейте.

1. **Треб. 8 поручает разработчику правку залоченного файла теста, канал не
   задан** (SPEC.md:213-217, решение №4.2). Замер треб. 8 делается в
   `in_dev`; исправив ложную находку, разработчик «вносит образец в тест
   критерия того же признака (AC-1 — AC-3)», то есть в
   `tests/test_test_lint.py`. Этот файл пишет автор тестов в
   `tests_writing`, и после лока он в перечне долгоживущих файлов задачи:
   сверка `_long_lived_manifest_refuses`
   (orchestrator/advance_gates/acceptance.py:311-340, сравнение sha256
   блоба :327-332) на выходе из `in_dev` (orchestrator/fsm_advance.py:842)
   отклонит любой изменённый файл с подсказкой «код чинится под тест;
   правка теста — `amend-tests` по решению Оператора» (acceptance.py:30-31).
   Новая функция в том же файле тоже меняет его sha; новый файл тестов —
   вне зон. Буквально исполнить треб. 8 разработчик не может: шаг
   кончится отказом или эскалацией. Нужен выбор Оператора: (а) образец
   вносится через эскалацию и `amend-tests` (ADR-0012) — тогда так и
   написать в треб. 8; (б) образец исправленной ложной находки остаётся
   строкой таблицы замера PLAN (разово), без правки теста; (в) образцы
   известных из прошлых аудитов форм — уже в AC-1–AC-3, а для новых
   находок замера достаточно (б). Дефолт аудитора — (б).
