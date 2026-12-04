---
task: 01M91M3VG02BM68M0GAKXF13RT
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: снять пороги расхода программы

## Подход
Чистое снятие мёртвого контура «стоп-лосса» программы (дополнение 13.09.2026
к ADR-0010): код проверки, её вспомогательная функция, вызов из учёта шага и
константы уходят одним диффом вместе с тестами, которые их держат, — по
мандату Оператора (ANSWER-1). Сумма расхода (`store.total_spent`), пересев
(`budget.reseed_program_spend`), вид оповещения `threshold` и оповещение
конверта эпика не трогаются. Тексты, описывавшие снятое как действующее,
приводятся к факту (код этих мест не меняется). Бюджет SPEC ($45) не
переоцениваю.

## Шаги
1. Код: снять `budget.check_program_spend` (`orchestrator/budget.py`),
   `runner._program_cost`, переменную `spent_before` и вызов проверки в
   `runner._account_step` (`orchestrator/runner.py`), константы
   `PROGRAM_STOP_LOSS_USD`/`PROGRAM_ALERT_RATIOS` с комментарием
   (`orchestrator/config.py`); порядок `charge_step`/`charge_missing_result`
   → `check_epic_alert` сохранён.
2. Тексты: комментарий к `PROGRAM_SPEND_RESEED_TASK_ID`, docstring
   `reseed_program_spend`, docstring `_account_step` («конверт эпика» вместо
   «потолка программы»), docstring модуля `orchestrator/alerts.py` (без
   `check_program_spend`; `threshold` описан через его фактических заводчиков:
   `budget.check_epic_alert`, `amend`, `canary`, `spend`).
3. Тесты по мандату:
   - `tests/test_multitarget.py`: снят класс `ProgramSpendTest` целиком,
     `result_event`, импорты `json`, `budget`, `spend`; строка описания модуля
     без «порогов суммарного расхода программы».
   - `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest`:
     сняты `spend_step`, `events`, `test_threshold_sums_two_different_targets`;
     новая `test_total_spent_sums_two_different_targets` (30.0 + 50.0 + шаг
     2.0 через `spend.charge_step` на задаче `sled` → `store.total_spent` ==
     82.0); docstring класса — «Инвариант 23: суммарный расход считается по
     задачам всех проектов»; снят импорт `budget`, `spend` остался.
   - `tests/test_doctor.py`: снята
     `ProgramThresholdAlertTest::test_crossing_seventy_percent_creates_a_threshold_alert`,
     импорты `budget`/`spend`; docstring класса — подавление повтора и
     повторное оповещение после подтверждения; две оставшиеся функции и
     `setUp` без изменений.
   - `tests/test_runner_role_model.py::ModelFlagJournalTest`: в двух функциях
     (имена прежние) сняты подмена `runner.budget.check_program_spend`,
     `check.assert_called_once()` и сверка `check.call_args`; утверждения
     `spent > 0` и `spent != 0.1` без изменений; docstring и «Ловит мутацию»
     переписаны под списание по тарифу.
4. `python3 scripts/codebase_map.py` — карта регенерирована (снята
   `check_program_spend` из публичных функций `budget`).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 2 |
| 5 | 1, 2 (не трогаются; проверено AC-2 и прогоном `tests/test_program_spend_reseed.py`, `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py`, `tests/test_step_cost.py`) |
| 6 | 3 |
| 7 | 3 (прочие тесты не менялись) |

## Влияние на систему
- Затронут учёт шага роли (`runner._account_step`): уходит только чтение
  `spent_usd` до шага и вызов проверки; списание и оповещение эпика — те же
  вызовы в том же порядке.
- Инвариант 23 (`docs/invariants.md:53`): пороги 70/90 % сняты решением
  Оператора (дополнение 13.09 и примечание 29.09 к ADR-0010); свойство «сумма
  по задачам всех проектов» держит переписанный класс
  `ProgramSpendAcrossTargetsTest` под прежним именем — ссылка реестра верна.
  Текст строки 23 правит Оператор (`doc-commit`) после слияния.
- Ослабление тестов — строго по строке мандата ANSWER-1; иных функций не
  трогал. Проверка мутацией (временная правка, код возвращён):
  `store.total_spent` с фильтром `target='artel'` → красная
  `test_total_spent_sums_two_different_targets`; `store.charge` снят из
  `spend.charge_step` → она же красная; `charge_step` игнорирует
  `cost_from_cli: false` → красная
  `test_the_program_threshold_gets_the_charged_sum_not_the_cli_price`;
  шаг без цены не списывается по тарифу → красная
  `test_a_step_charged_by_the_tariff_still_moves_the_program_total`.
- Прогоны: `tests/test_multitarget.py`, `tests/test_multitarget_invariants.py`,
  `tests/test_runner_role_model.py`, `tests/test_program_spend_reseed.py`,
  `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py`,
  `tests/test_step_cost.py` — 142 passed; `tests/test_doctor.py` — 114 passed;
  планка `plank-run` — 3 passed.
- Откат — revert одного merge-коммита: состояние БД и схема не меняются.

## Риски
- Открытые оповещения `budget.program_spend` в рабочей базе стали бы
  сиротами — по SPEC («Не входит») открытых нет.

## Предложения системе
- `python3 -m pytest … -n 4` в шаге разработчика роняет все воркеры xdist
  («node down: Not properly terminated», «no tests ran») — без `-n` те же
  файлы зелёные; стоит отметить в скиле/карточке знаний, что в шаге роли
  xdist не работает.
