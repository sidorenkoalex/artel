---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "в) пути-признаки (тесты): tests/, tests/sandbox.py, tests/test_01m6zemzb8q1pkrxmjbjstpr7t_sandbox_place.py, tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py, tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py, tests/test_01m8qz91qtb4rxwgr0fwaw9k7h_profile_source.py, tests/test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py, tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py, tests/test_other.py, tests/test_probe.py, tests/test_test_form.py, tests/test_test_lint.py, tests/test_x.py; в) пути-признаки (гейты): orchestrator/advance_gates/acceptance.py, orchestrator/advance_gates/test_form.py, orchestrator/advance_gates/tests_writing.py, orchestrator/fsm_advance.py, orchestrator/fsm_merge_gate.py; в) защищённые пути: skills/spec-audit.md, skills/spec-authoring.md, skills/test-authoring.md; в) SPEC требует приложения PLAN; г) budget_usd 50 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: f744bd1f9429297fa6a4ca3d344ce9f8c6ec7fca
schema_version: 5
---

# SPEC-AUDIT: правило гейта формы — предмет теста настоящие файлы набора

Аудит 6, SPEC f744bd1f (sha содержимого сверен `git hash-object`). Код
рабочего каталога — 1e813f7fb.

## ТЗ и SPEC
- Требования ТЗ 1–8 и приложения (ТЗ «Приложением») перенесены в SPEC
  требования 1–9; критерии AC-1–AC-5 — ТЗ плюс образцы решений гейта
  №1.1–№5.1. Раздел «Не входит» и «Только чтение» ТЗ — в SPEC «Не входит».
- Решения гейта №1–№4 отражены (проверено прошлыми аудитами, текст SPEC
  не изменился в этих местах). Решение №5.1 (вариант (б): ложная находка
  исправляется в правиле, `tests/test_test_lint.py` не правится, образец —
  строкой таблицы замера в PLAN с пометкой «ложная находка — исправлена в
  правиле», повторный замер в PLAN) перенесено в требование 8 SPEC
  дословно по смыслу; прежняя фраза №4.2 «вносит образец в тест критерия»
  снята — отклонение аудита 5 закрыто.
- Требований сверх ТЗ и решений гейта нет.

## Факты против кода
Подтверждено по рабочему каталогу:
- `orchestrator/test_lint.py`: `_walk_own` :104, `_mentions_file` :148,
  `_rooted` :163, `_path_parts` :171, `_bound_names` :192,
  `top_level_functions` :229, `findings` :241, `random_input_findings`
  :355-393 (отбор по базе :366-375, пропуск :385-387), `CHILD_PYTEST` :412,
  `is_sandbox_source_path` :423, `_dotted` :427, `_is_child_literal` :606
  (литерал `"pytest"` или суффикс `artel.py` — параметр «только pytest»
  действительно нужен), `_carries_child` :611, `_medium_findings` :632-654.
- `orchestrator/advance_gates/test_form.py`: `FORM_REFUSAL_ACTION` :22,
  `SANDBOX_HELPERS` :27, `form_findings` :34-57 (вызов правила случайного
  входа :53-56, для всех путей), `applies` :60, `_hint` :69-77,
  `form_gate` :80.
- Вызывающие места: `orchestrator/fsm_merge_gate.py:211`
  (`on_merge_gate(test_form.form_gate)`, подсказка снимается :204),
  `orchestrator/advance_gates/tests_writing.py:722`,
  `orchestrator/preflight.py:199`.
- Новые утверждения решения №5.1: `orchestrator/advance_gates/acceptance.py:327`
  — `actual != digest` → «<путь> изменён», отказ с
  `LONG_LIVED_MANIFEST_HINT`; `orchestrator/fsm_advance.py:842` — вызов
  `_long_lived_manifest_refuses` на выходе из `in_dev` после подтяжки.
  Верно: файл теста критерия после лока правкой разработчика не пройдёт.
- `tests/test_test_lint.py`, `tests/test_test_form.py` на базе отсутствуют
  (новые файлы модуля).

## Проверяемость критериев
Все критерии — на строках-образцах без git/БД (AC-1–AC-4 ч.1) или с
подменой `gitcmd` (AC-4 ч.2, AC-5); тесты сами не обходят `tests/`, не
вызывают чужих тестов и не запускают pytest — красная фаза безопасна
(нет рекурсии, порождения процессов, меняющих команд). Красная фаза —
провалом проверки (`hasattr` первым; в AC-4 ч.2 — находка нового правила
первой; в AC-5 — `refusal is not None`: на базе вызов `old.test_y(...)` ни
одно правило guard не ловит, отказа нет). Поверхность решения указана у
каждого критерия; AC-5 — один сценарий подключения с утверждением
равенства детали выводу `form_findings` (ADR-0032 соблюдён, причина
одного сценария названа). Раздела «Зелёный с рождения» нет — и не нужен:
ни один критерий на базе не проходит.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | признак обхода снят; корень через имя модуля не виден; литерал вне `tests/` не освобождает; `..`/корень уровня `tests/` освобождает; `parents[k]` неверно; цикл по перечню; `__file__` чужого модуля; `ast.walk`; правило связывания (`PACKAGE`/`TESTS`) |
| AC-2 | да | только `from…import` или только атрибут; импорт внутри функции; сегменты пути модуля как тестовое имя; тестовое имя по первому сегменту (`setUp`); модуль песочниц/свой файл дают находку |
| AC-3 | да | `"pytest"` только прямым литералом; `import_module` в загрузчике; `loadTestsFromTestCase`; `cwd=` от `__file__`/временного каталога (оба направления, `with … as`, прямое присваивание от `tempfile`); перечень значений с `pytest`; обёртка `-m pytest`; метка-строка; потеря текста п.11 |
| AC-4 | да | неизменённые функции судятся; база не передана; неразбираемая база снимает всё; правило в `findings`/`lint_errors_from_files`; `tests/sandbox.py` освобождён |
| AC-5 | да | `form_findings` не зовёт правило; деталь мимо `form_findings`; подсказка не дополнена |

Требование 8 (замер и исправление ложных находок) — разовое, в PLAN,
отдельного критерия не имеет по решению №5.1; исправление правила,
сделанное по замеру, долгоживущим тестом не закрепляется — это принятое
Оператором следствие варианта (б), не отклонение.

## Зоны
Зоны `orchestrator/test_lint.py`, `orchestrator/advance_gates/test_form.py`,
`tests/test_test_lint.py`, `tests/test_test_form.py` покрывают требования
1–6. Требование 8 исправляет только `orchestrator/test_lint.py` (в зоне).
`scripts/guard.py` не правится (требование 4). Защищённые `skills/*.md` —
только приложением PLAN (требование 9). `docs/codebase-map.md` — общая
зона (`config.COMMON_ZONES`). Песочница ролей не расширяется.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| Отбор по базе `random_input_findings` выносится в общий помощник | `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py:491` (`test_ac4_base_spares_unchanged_functions`) | да | те же тесты без правок (требование 4) | принято |
| `form_findings` получает третий вызов `test_lint` | `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py:434-483` (мультимножества с guard) | да — образцы без обхода/вызова чужих тестов/pytest | те же тесты; новое правило на их образцах находок не даёт (ТЗ факт 7) | принято |
| `_hint` дополняется фразой | `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:233-234` — проверки вхождением | да | те же тесты; AC-5 | принято |
| `test_lint.findings` / `guard.lint_errors_from_files` | `tests/test_invariants.py` `_RULE_CORPUS`, `test_rule_corpus_is_frozen`, `ProtectedTestFilesFormTest` | да — не меняются (требование 4) | AC-4 ч.2 (guard без находок нового правила) | принято |
| Помощники `_is_child_literal`/`_carries_child` могут получить параметр | `_medium_findings`, `size_findings` — `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py` | да — вывод не меняется (требование 1) | те же тесты | принято |

Существующих тестов, которые сломаются, не найдено.

## Пути обхода гейтов
- Исправление ложной находки по требованию 8 могло бы расширить
  исключения правила сверх решений гейта; ограничение — «которую снимает
  правило связывания требования 2 или уже принятые решения гейта SPEC»,
  остальное — «известная ложная находка» в таблице PLAN; AC-1–AC-3
  держат признаки на своих образцах. Ревью видит таблицу замера.
- Отбор по базе: правка существующей функции файла факта 2 даёт находку
  (функция изменена) — задумано (требование 4, AC-4).
Новых путей обхода не найдено.

## Вердикт
pass. Отклонение аудита 5 (канал внесения образца в залоченный тест
критерия, требование 8) снято решением гейта №5.1: SPEC требование 8
теперь задаёт исправление в правиле без правки
`tests/test_test_lint.py`, утверждения решения сверены
(`orchestrator/advance_gates/acceptance.py:327`,
`orchestrator/fsm_advance.py:842`). Прочие факты, зоны, критерии и
матрица без расхождений.
