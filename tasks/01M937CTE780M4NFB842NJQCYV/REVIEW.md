---
task: 01M937CTE780M4NFB842NJQCYV
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: предел сценариев — гейт на выходе из tests_writing и на in_dev → verifying, запись на гейте SPEC, классы отказов (ТА1б)

## Фаза A — план
Таблица покрытия полна (требования 1–10 → шаги 1–3); шаги — единицы размера MR;
подход (отложенный импорт `scenario_limit` в `fsm`, как у `test_integrity`;
отдельный `_run_gates` на `in_dev`; гейт в списке внутри `if code_diff is not None`)
не спорит с архитектурой. «Влияние на систему» совпадает с diff: 5 файлов
`orchestrator/` из зон и дописанные функции в `tests/test_scenario_limit.py`,
лишнего нет. Откат — revert, описан.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `DECLARED_ACTION`/`COUNTED_ACTION` с текстами SPEC; `DEFAULT_TARGET` в модуле нет; все вызовы `gitcmd` с `repo=` (сторож `tests/test_01m42pencs26d0656x8fr7dfa7_gitcmd_explicit_repo.py` зелёный) |
| 2 | OK | `branch_verdict`: `diff_base` → `diff_name_status(base, branch, "tests")` → `_pair` из `test_integrity` (своей копии нет); `D` и пути вне `tests/*.py` пропускаются; база с ревизии `base`, голова и перечень — с `branch`; `load` по перечню, сбой чтения модуля — `_GitSilence` → «git не ответил»; вызовы атрибутами `gitcmd.<имя>` |
| 3 | OK | `gate_setup`: канарейка / не пульт / нет записей → `(None,None,None)`; `record_rules` — причина либо отсутствие поля; иначе `details[-1]` |
| 4 | OK | `scenario_gate`: канарейка, `is_artel(task_target)`, записи журнала — до `targets.target`; `TargetsError` → `gate_refusal` с причиной записи; `limit = declared(details[-1])[1]`; `COUNTED_ACTION` от «fsm» только при `refusal is None` |
| 5 | OK | `approve_declaration` по семантике SPEC; в `_approve_spec_gate` вызов после «Заменяемых тестов» и до деления, на `declaration_text`; `TargetsError` у пульта не канарейки — печать строки и `entry=None`; запись `DECLARED_ACTION` от «operator» после всех отказов (`fsm.py:1597-1602`), до `update_task`/перехода |
| 6 | OK | `fsm_advance.py:644-647` — в ветви прочитанного кода между гейтом долгоживущих файлов и сухим сбором; `fsm_advance.py:893-897` — отдельный `_run_gates` между `form_gate` и `_outcome_integrity_gate_refuses`; гейт слияния не тронут |
| 7 | OK | три литерала в `refusal_classes.py` совпадают с константами `scenario_limit.py:35-38`; классы роль / Оператор / Оператор |
| 8 | OK | пункт `NOT_CHECKED` «предел сценариев (scenario_limit.scenario_gate)», `()` |
| 9 | OK | запрещённые файлы не тронуты (diff --stat); функции ТА1а не изменены, кроме строки `_parse_items`; в `tests/` только дописанные функции |
| 10 | OK | `scenario_limit.py:557` — `token.isascii() and token.isdigit()` |

## Замечания
Блокирующих, major и minor замечаний нет.

Наблюдение (не замечание): в заявке AC-1 пункт «модуль, которого нет в дереве,
читается (… «git не ответил»)» неточен — `head_texts` несёт `tests/test_stand.py`,
так что git на это чтение ответит; мутацию ловит утверждение о наборе чтений
(«лишнее чтение»), которое та же заявка называет. Чувствительность есть.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_scenario_limit.py tests/test_01m42pencs26d0656x8fr7dfa7_gitcmd_explicit_repo.py -p no:cacheprovider -q` — 25 passed, 8 subtests passed.
- `artel.py plank-run 01M937CTE780M4NFB842NJQCYV` — 21 passed, код выхода pytest 0.
- Временные мутации (код возвращён, `git status` чистый), прогон `tests/test_scenario_limit.py -k …`:
  - база переименования читается по новому пути (`gitcmd.show(base, head_path…)`) → `ac1_branch` красный;
  - `COUNTED_ACTION` пишется и при отказе (`if True:`) → `ac6` красный;
  - гейт снят из списка `tests_writing` → `ac4` и `ac6` красные;
  - в `fsm.py` записывается «нет» вместо разобранного раздела → `ac5` красный;
  - `gate_setup` берёт `details[0]` → `ac2` красный.
- Сверены литералы классов отказов с `scenario_limit.py:35-38`, сигнатуры `gitcmd.diff_name_status/show/ls_tree_files/diff_base` и `test_integrity._pair` (`A`/`C` — базы нет, `D` — головы нет, `R` — база старый путь).

## Предложения системе
- `orchestrator/advance_gates/scenario_limit.py` после ТА1б импортирует на уровне модуля `workspace`/`store`/`targets`: малые тесты ТА1а модуля теперь тянут тяжёлую цепочку импорта (ср. наблюдение PLAN о цикле `fixation → workspace → lease → artifact_branch`). Если цикл проявится при одиночном прогоне, чтение ветки и гейт стоит вынести в отдельный модуль, а правила оставить чистыми.
