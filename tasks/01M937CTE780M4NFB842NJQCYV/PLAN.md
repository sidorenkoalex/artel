---
task: 01M937CTE780M4NFB842NJQCYV
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: предел сценариев — гейт на выходе из tests_writing и на in_dev → verifying, запись на гейте SPEC, классы отказов (ТА1б)

## Подход
Связка над функциями ТА1а без новых правил. В `scenario_limit.py`
добавляются константы `DECLARED_ACTION`/`COUNTED_ACTION` и четыре функции:
`branch_verdict` (чтение ветки по образцу `test_form.form_gate`: база
`gitcmd.diff_base`, записи `gitcmd.diff_name_status` под `tests`, пары путей
`test_integrity._pair`, тексты `gitcmd.show`, перечень дерева головы
`gitcmd.ls_tree_files`; `load` читает модуль головы только по перечню, отказ
чтения внутри `load` прерывает узел `scenario_findings` внутренним
исключением и превращается в исход «git не ответил»), `gate_setup` и
`approve_declaration` (чистые решения), `scenario_gate` (только чтения
входов и запись исхода; журнал читается раньше записи проекта, git — только
когда перечень есть). Все вызовы `gitcmd` — атрибутами модуля с `repo=`.

Подключение: в `fsm_advance.tests_writing` гейт добавляется в список внутри
`if code_diff is not None` сразу за `_tests_writing_long_lived_gate`; в
`fsm_advance.in_dev` — отдельный `_run_gates` между гейтом формы и гейтом по
исходам. В `fsm._approve_spec_gate` запись проекта читается
`targets.target` (только у задачи пульта, не канарейки; `TargetsError` —
`entry=None` и печать строки), решение `approve_declaration` по
`declaration_text` после «Заменяемых тестов» и до деления; запись журнала —
рядом с записями остальных объявлений, после всех отказов. Модуль в `fsm`
импортируется отложенно (как `test_integrity`): соседи гейтов импортируют
`fsm`.

Требование 10 — в `_parse_items` одна строка: `token.isascii() and
token.isdigit()`.

## Шаги
1. `scenario_limit.py`: константы, `branch_verdict`, `gate_setup`,
   `approve_declaration`, `scenario_gate`; правка разбора числа (треб. 10).
2. `refusal_classes.py` (три литерала), `preflight.NOT_CHECKED` (пункт).
3. Подключение в `fsm_advance.py` (оба перехода) и в `fsm._approve_spec_gate`.
4. Карта `scripts/codebase_map.py`; прогон долгоживущих тестов задачи,
   планки `plank-run`, тестов затронутых модулей.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 1, 3 |
| 6 | 3 |
| 7 | 2 |
| 8 | 2 |
| 9 | 1–3 (условия «нет записи — ничего не читается») |
| 10 | 1 |

## Влияние на систему
Гейт новый и по умолчанию молчит: у задачи без записи `DECLARED_ACTION`, у
канарейки и внешнего проекта он возвращает `None` до чтения записи проекта
и git; запись артели песочниц поля `scenarios` не несёт, поэтому `approve`
и оба перехода существующих тестов прежние. Существующие гейты, их порядок
и тексты не меняются: новый гейт встаёт между соседями, не перед ними.
Откат — revert коммита задачи; запись `DECLARED_ACTION` в журнале без гейта
безвредна.

## Риски
- Порядок на `in_dev`: отдельный `_run_gates` после гейта формы — отказ
  формы старше отказа предела.
- `load` ловит сбой чтения модуля только через исключение внутри узла ТА1а;
  исключение внутреннее и ловится только в `branch_verdict`.

## Предложения системе
- `python3 -m pytest tests/test_refusal_classes.py` одиночно падает при
  сборе: цикл импорта `fixation → workspace → lease → artifact_branch →
  fixation` (`artifact_branch.py:413` читает `fixation.FIXATION_AUTHOR_NAME`
  при определении функции). В полном наборе не виден, т.к. `fsm` уже
  импортирован; ловушка для прогона «тестов затронутых модулей».
