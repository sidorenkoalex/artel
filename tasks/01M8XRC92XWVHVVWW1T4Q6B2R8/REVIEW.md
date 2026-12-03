---
task: 01M8XRC92XWVHVVWW1T4Q6B2R8
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: правило гейта формы — предмет теста настоящие файлы набора

## Фаза A — план
- Таблица покрытия полна (треб. 1–9); шаги размера MR; подход по образцу
  `random_input_findings` с архитектурой не конфликтует (как в итерации 1).
- Раздел «Ответ на ревью (итерация 1)» закрывает R1-F1 и R1-F2; «Замер»
  обновлён на голову `a42d71d`: 20 находок, строка `…01m8xxa5…:136` —
  «известная ложная находка» (треб. 8).
- «Влияние на систему» сходится с инкрементальным diff: правка только в
  образце `tests/test_test_lint_suite_forms.py:81` (и `built_at_sha` карты).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | без изменений с итерации 1 |
| 2а | OK | без изменений с итерации 1 |
| 2б | OK | без изменений с итерации 1 |
| 2в(1) | OK | без изменений с итерации 1 |
| 2в(2) | OK | без изменений с итерации 1 |
| 3 | OK | граница «дочерний `artel.py`» теперь охранена: `quiet-child-artel` краснеет без `pytest_only` (проверено мутацией) |
| 4 | OK | `_changed_functions` — общий помощник; тесты 01M8W8S2… зелёные |
| 5 | OK | `form_findings` зовёт правило для каждой головы, включая `tests/sandbox.py` |
| 6 | OK | фраза в `_hint` |
| 7 | OK | существующие тесты не тронуты |
| 8 | OK | повторный замер ревьювером по текущему `tests/` — 20 находок, адреса совпадают с таблицей PLAN |
| 9 | OK | приложение skills применяется (`git apply --check`, итерация 1; приложение не менялось) |

## Замечания

Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | accepted | tests/test_test_lint_suite_forms.py:81, :108-109 | заявка «`pytest_only` не передан» не ловилась | граница треб. 3 без сторожа | исправлено: в образце `"suite-run", "tests/test_other.py"`; мутация `_carries_child` без `pytest_only` даёт находку → тест красный, на ветке `{}` |
| R1-F2 | accepted | PLAN.md, «Замер» | замер не учитывал файл подтяжки main | таблица треб. 8 неполна | исправлено: итог 20, строка `…01m8xxa5…::test_ac2…:136` — «известная ложная находка»; повторный замер ревьювера совпал |

## Вердикт
approved — оба замечания итерации 1 закрыты, новых blocker/major нет.

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_test_lint.py tests/test_test_form.py tests/test_test_lint_suite_forms.py tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py tests/test_01m8w8s2rtqnm3bg6yggkm585k_form_node.py tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py` — 130 passed, 23 subtests passed.
- Временная мутация в процессе (без правки файлов): `test_lint._carries_child` подменён обёрткой, отбрасывающей `pytest_only`; `suite_subject_findings(QUIET_CHILD_ARTEL, REL)` → находка «запуск pytest … — subprocess.run» (тест `quiet-child-artel` покраснел бы); без мутации — `{}`.
- Замер: `suite_subject_findings(text, rel)` по всем `tests/**/*.py` головы f2a2714 — итого 20 находок, 18 адресов, совпадают с таблицей PLAN.
- Планки у задачи нет (итерация 1, `plank-run`: «планки нет»).

## Предложения системе
- Предложения итерации 1 (`discover("tests")` голым литералом; устаревание разового замера при подтяжке main) остаются в силе.
