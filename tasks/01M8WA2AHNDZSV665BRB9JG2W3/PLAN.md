---
task: 01M8WA2AHNDZSV665BRB9JG2W3
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: бюджет задачи в центах и два теста без поиска числа подстрокой

## Подход
Перенос приёма конверта эпика (`epic_spent`, `epic_envelope_warning`) на потолок
задачи в `orchestrator/budget.py`:
- `task_spent(t)` — единственная точка округления трат задачи до центов
  (`round(spent_with_estimate(t), 2)`); её зовут `budget_block` и `enforce_budget`,
  сравнение и тексты берут одно значение;
- `budget_exhausted(spent, budget)` — `round(spent*100) >= round(budget*100)`;
- `budget_warning(spent, budget)` — `round(spent*100)*100 >= round(budget*100)*percent`,
  `percent = round(config.BUDGET_ALERT_RATIO*100)` при каждом вызове.
`spent_with_estimate`, `epic_*`, тексты, ключ подавления, `escalated_from`, sha из
review — без изменений. Две тестовые функции правятся строго по мандату ANSWER-1.

## Шаги
1. `orchestrator/budget.py`: `task_spent`, `_cents`, `budget_exhausted`,
   `budget_warning`; `budget_block` и `enforce_budget` переведены на них.
2. `tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_test_author_report.py:232-233` —
   `assertTrue/assertFalse(standalone(section, …))`;
   `tests/test_01m5enwtdd8np9smpfx3jn08j9_watch_report.py:237-238` —
   `assertRegex/assertNotRegex` с `(?<![\d.,])` + `re.escape(число)` + « с».
3. Регенерация `docs/codebase-map.md`; прогон `tests/test_budget.py` (долгоживущие
   AC-1, AC-2), `tests/test_spec_budget.py`, `tests/test_budget_live_lease_and_escalation.py`,
   `tests/test_journal_warning_once.py` и двух правленых файлов — 81 passed.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 (не трогается) |
| 5 | 1 (код вне budget.py не меняется) |
| 6 | 2 |
| 7 | 2 (прочие тесты не меняются) |

## Влияние на систему
Лимит потолка задачи становится строже только на границе (траты ровно в потолок —
исчерпание; ровно 70 % — предупреждение); правило «потолок ≤ 0 — нет потолка» и
тексты те же. Вызовы `runner`, `fsm_autogate`, `auto` получают поведение через
`budget_block`/`enforce_budget` без правки. Два утверждения в тестах становятся
строже к ложному совпадению (мандат ANSWER-1). Откат — revert коммита задачи.

## Риски
Хранение трат в базе остаётся в дробных долларах; `canary.py` по-прежнему
печатает `spent_with_estimate` без округления (только текст, вне зоны).

## Предложения системе
