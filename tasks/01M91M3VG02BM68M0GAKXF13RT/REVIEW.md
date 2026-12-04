---
task: 01M91M3VG02BM68M0GAKXF13RT
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: снять пороги расхода программы

## Фаза A: план
- Таблица покрытия полна: требования 1–7 привязаны к шагам 1–3; шаг 4 (карта) — по конвенции.
- Шаги размера MR, не микрооперации; подход (снятие контура одним диффом с тестами по мандату ANSWER-1) соответствует решению «монолит» SPEC.
- «Влияние на систему» совпадает с диффом: 8 файлов зоны SPEC + `docs/codebase-map.md`, вне зоны ничего нет. Откат — revert, схема БД не меняется.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/runner.py` `_account_step`: вызов `budget.check_program_spend` снят; `charge_missing_result`/`charge_step` → `budget.check_epic_alert` — тот же порядок (runner.py:2139). Планка AC-1 зелёная. |
| 2 | OK | `check_program_spend`, `_program_cost`, `spent_before` сняты; `grep` по `orchestrator scripts tests` — ни одной ссылки (совпадения `spent_before` только в параметре помощника `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py:121`, к снятому не относится). |
| 3 | OK | `PROGRAM_STOP_LOSS_USD`, `PROGRAM_ALERT_RATIOS` и комментарий сняты; новых констант нет. |
| 4 | OK | Тексты исправлены во всех четырёх местах: комментарий к `PROGRAM_SPEND_RESEED_TASK_ID`, docstring `reseed_program_spend`, docstring `_account_step` («конверт эпика»), docstring `alerts.py` (`threshold` — через `check_epic_alert`, `amend`, `canary`, `spend`). Код этих мест не тронут. |
| 5 | OK | `store.total_spent`, `reseed_program_spend`, `PROGRAM_SPEND_RESEED_TASK_ID`, `alerts.KINDS`, `check_epic_alert`, потолок задачи, `report` в диффе не меняются; `budget`/`alerts` импорты в `budget.py`/`runner.py` по-прежнему используются. |
| 6 | OK | Сверено по диффу с ANSWER-1 и указанием Оператора: `ProgramSpendTest` снят целиком; у `ProgramSpendAcrossTargetsTest` сняты `spend_step`, `events`, `test_threshold_sums_two_different_targets`, добавлена `test_total_spent_sums_two_different_targets` (различные литералы 30.0/50.0, шаг 2.0, ожидание — литерал 82.0, docstring класса по SPEC); в `test_doctor.py` снята одна функция, две оставшиеся и `setUp` не изменены; в `test_runner_role_model.py` сняты только подмена `check_program_spend`, `check.assert_called_once()` и сверка `check.call_args` — `assertGreater(spent, 0.0)` и `assertNotAlmostEqual(spent, 0.1, …)` сохранены, имена прежние, docstring и «Ловит мутацию» переписаны. Импорты: `json`/`budget`/`spend` сняты в `test_multitarget.py`, `budget`/`spend` — в `test_doctor.py`, в `test_multitarget_invariants.py` снят только `budget`; `result_event` снята. |
| 7 | OK | Прочие тестовые функции не тронуты (дифф `tests/` — только перечисленное). |

## Замечания

Нет замечаний blocker/major/minor.

Наблюдения (не дефекты):
- Имя `test_the_program_threshold_gets_the_charged_sum_not_the_cli_price` после правки описывает уже снятый порог — сохранено намеренно по SPEC (требование 6, решение 4: имя держит утверждения под механической сверкой гейта). Переименование, если нужно, — отдельно, решением Оператора.
- Неиспользуемые импорты `canary` (`tests/test_doctor.py:33`) и `artifact_branch`/`gitcmd`/`workspace` как имена (`tests/test_multitarget_invariants.py`) — с базы, задачей не внесены.
- Указание Оператора на гейте SPEC: закреплённые тесты с ним не расходятся (планка зелёная, AC-3 на литералах).

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M91M3VG02BM68M0GAKXF13RT` — 3 passed, код выхода pytest 0.
- `python3 -m pytest -q -p no:cacheprovider tests/test_multitarget.py tests/test_multitarget_invariants.py tests/test_runner_role_model.py tests/test_doctor.py tests/test_program_spend_reseed.py tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py tests/test_step_cost.py` — 256 passed, 40 subtests passed.
- Временная мутация `store.total_spent` (`WHERE target='sled'` и `WHERE target='artel'`) → `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest` красный (1 failed) в обоих случаях; код восстановлен, `git status` чистый.
- `grep -rn "check_program_spend|_program_cost|PROGRAM_STOP_LOSS_USD|PROGRAM_ALERT_RATIOS|порог расхода" orchestrator scripts tests` — ссылок нет.
- AST-проверка неиспользуемых импортов верхнего уровня в 8 файлах диффа — новых нет (оставшиеся — с базы).
- `python3 scripts/codebase_map.py` — содержимое карты без строки `built_at_sha` совпадает с закоммиченной (файл возвращён).

## Предложения системе
- Указание Оператора на гейте SPEC называет `tests/test_multitarget.py::ProgramSpendTest` строкой 550, SPEC — 548: адреса строк в SPEC/мандате дрейфуют от подтяжек main; ссылаться на символы, а не строки, где возможно.
