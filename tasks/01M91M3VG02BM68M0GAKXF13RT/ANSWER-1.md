---
task: 01M91M3VG02BM68M0GAKXF13RT
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

---
task: 01M91M3VG02BM68M0GAKXF13RT
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER: мандат Оператора на гейте SPEC

## Ответы

Основание: SPEC задачи 01M91M3VG02BM68M0GAKXF13RT, требование 6 и раздел «Матрица неослабления». Понятие порогов суммарного расхода программы снято дополнением 13.09.2026 к ADR-0010 (`docs/adr/0010-stop-loss-as-milestone.md:77`); примечание 29.09.2026 (`docs/adr/0010-stop-loss-as-milestone.md:88`) оставляет инвариант 23 (`docs/invariants.md:53`) справочным до задачи снятия — ею является эта задача. Решение Оператора 04.12.2026 (ответ 14): класс `ProgramSpendAcrossTargetsTest` переписывается в задаче под тем же именем и держит свойство «сумма расхода по задачам всех проектов»; текст строки 23 реестра Оператор правит командой `doc-commit` после слияния.

1. Что разрешено:
   - снять целиком класс `tests/test_multitarget.py::ProgramSpendTest` (помощники `setUp`, `spend_to`, `step`, `events` и семь тестовых функций);
   - в `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest` снять помощники `spend_step`, `events` и функцию `test_threshold_sums_two_different_targets`, вместо неё — одна функция на той же подготовке: после `spend.charge_step` на задаче второго проекта `store.total_spent` равен сумме литеральных трат задач обоих проектов с учётом стоимости списанного шага, литералом (как в AC-3: 30.0 + 50.0 + 2.0 = 82.0); строка документации класса — «Инвариант 23: суммарный расход считается по задачам всех проектов»; импорт `spend` остаётся, снимается только импорт `budget`;
   - снять функцию `tests/test_doctor.py::ProgramThresholdAlertTest::test_crossing_seventy_percent_creates_a_threshold_alert`;
   - в двух функциях `tests/test_runner_role_model.py::ModelFlagJournalTest` (имена прежние) снять подмену `runner.budget.check_program_spend` и утверждения `check.assert_called_once()` и сверку `check.call_args`; утверждения о списанной сумме (`spent` > 0; у второй — `spent` ≠ 0.1) остаются без изменений; строки описания и «Ловит мутацию» приводятся к оставшемуся предмету.
2. Что не разрешено: менять прочие тестовые функции и помощники этих файлов, кроме перечисленного в требовании 6 SPEC (снятие функции уровня модуля `result_event` и ставших неиспользуемыми импортов, правка строк описания модуля и классов); две оставшиеся функции `ProgramThresholdAlertTest`, утверждения о списанной сумме; переименовывать функции `ModelFlagJournalTest`; снимать класс `ProgramSpendAcrossTargetsTest` целиком либо оставлять его без функции суммы по двум проектам; трогать `tests/test_invariants.py` и `docs/invariants.md`.

## Мандат

Ослабление тестов разрешено: tests/test_multitarget.py::ProgramSpendTest, tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::spend_step, tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::events, tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::test_threshold_sums_two_different_targets, tests/test_doctor.py::ProgramThresholdAlertTest::test_crossing_seventy_percent_creates_a_threshold_alert, tests/test_runner_role_model.py::ModelFlagJournalTest::test_a_step_charged_by_the_tariff_still_moves_the_program_total, tests/test_runner_role_model.py::ModelFlagJournalTest::test_the_program_threshold_gets_the_charged_sum_not_the_cli_price

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| снятие tests/test_multitarget.py::ProgramSpendTest (:550), пороги 70 % и 90 % | пересечение порогов суммарного расхода программы даёт печать «ВНИМАНИЕ» и запись журнала «программа: порог расхода» | нет — понятие снято дополнением 13.09 к ADR-0010, проверка снимается тем же диффом (требования 1–3 SPEC) | не нужно | ок |
| снятие tests/test_multitarget.py::ProgramSpendTest (:550), однократность и тишина ниже порога | порог — событие пересечения, однократно; ниже порога тишины не нарушает | нет — порог снимается | не нужно | ок |
| снятие tests/test_multitarget.py::ProgramSpendTest (:550), неизвестная стоимость шага | неизвестная стоимость шага не даёт пересечения порога | нет — порог снимается | не нужно | ок |
| снятие tests/test_multitarget.py::ProgramSpendTest (:550), сумма по всем задачам | порог считается по сумме всех задач, не одной | да — сумма `store.total_spent` по всем задачам остаётся | tests/test_multitarget.py::TargetColumnTest::test_states_and_spending_are_untouched | ок |
| снятие tests/test_multitarget.py::ProgramSpendTest (:550), вызов из шага | проверку порога зовёт шаг через `runner.cmd_run` | нет — вызов снимается (требование 2) | не нужно | ок |
| снятие tests/test_multitarget.py::ProgramSpendTest (:550), учёт стоимости шага | шаг через `runner.cmd_run` списывает свою стоимость в `spent_usd` | да | tests/test_step_cost.py::CmdRunCostTest::test_step_cost_lands_in_spent_and_journal | ок |
| снятие tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::spend_step | помощник: `spend.charge_step` и вызов `budget.check_program_spend`; утверждений не несёт | нет — зовёт снимаемую функцию | не нужно | ок |
| снятие tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::events | помощник: записи журнала «программа: порог расхода»; утверждений не несёт | нет — действие журнала снимается | не нужно | ок |
| переписывание tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::test_threshold_sums_two_different_targets (:517), порог | инвариант 23: порог 70 % считается по сумме трат задач двух разных проектов | нет — порог снят (дополнение 13.09 и примечание 29.09 к ADR-0010) | не нужно | ок |
| переписывание tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::test_threshold_sums_two_different_targets (:517), сумма по проектам | сумма расхода по задачам всех проектов, не одного | да | не покрыто | ок при условии: новая функция класса ProgramSpendAcrossTargetsTest (требование 6 SPEC) с литеральными тратами двух проектов и разовый AC-3; мутации AC-3 на новой функции сверяются независимой проверкой приёмки |
| снятие tests/test_doctor.py::ProgramThresholdAlertTest::test_crossing_seventy_percent_creates_a_threshold_alert (:909), порог | пересечение 70 % заводит оповещение `threshold` с источником `budget.program_spend` | нет — порог снимается | не нужно | ок |
| снятие tests/test_doctor.py::ProgramThresholdAlertTest::test_crossing_seventy_percent_creates_a_threshold_alert (:909), вид оповещения | вид оповещения `threshold` заводится и подавляет повтор | да | tests/test_doctor.py::ProgramThresholdAlertTest::test_repeated_alert_is_not_duplicated, tests/test_doctor.py::ProgramThresholdAlertTest::test_after_ack_the_same_condition_can_alert_again, tests/test_step_cost.py::ChargeMissingResultTest::test_unknown_rate_role_credits_the_estimate_and_raises_threshold_alert | ок |
| правка tests/test_runner_role_model.py::ModelFlagJournalTest::test_a_step_charged_by_the_tariff_still_moves_the_program_total (:242), передача суммы в порог | сумма шага уходит в проверку порога | нет — проверка снимается | не нужно | ок |
| правка tests/test_runner_role_model.py::ModelFlagJournalTest::test_a_step_charged_by_the_tariff_still_moves_the_program_total (:242), списание | шаг без цены CLI списывается по тарифу (`spent` > 0) | да, утверждение остаётся под прежним именем | не покрыто | ок при условии: утверждение `spent` > 0 сохраняется (п.2); гейт неослабления по функции под мандатом только запишет изменённые утверждения в журнал — сохранность сверяют ревьювер и независимая проверка приёмки |
| правка tests/test_runner_role_model.py::ModelFlagJournalTest::test_the_program_threshold_gets_the_charged_sum_not_the_cli_price (:271), передача суммы в порог | в проверку порога уходит списанная сумма, а не цена CLI | нет — проверка снимается | не нужно | ок |
| правка tests/test_runner_role_model.py::ModelFlagJournalTest::test_the_program_threshold_gets_the_charged_sum_not_the_cli_price (:271), списание по тарифу | при `cost_from_cli: false` списано по тарифу, а не ценой CLI 0.1 (`orchestrator/spend.py:180`) | да, утверждения остаются под прежним именем | не покрыто | ок при условии: утверждения `spent` > 0 и `spent` ≠ 0.1 сохраняются (п.2); гейт неослабления по функции под мандатом только запишет изменённые утверждения в журнал — сохранность сверяют ревьювер и независимая проверка приёмки |

Независимая проверка: годно при условии — добавить в строку мандата и в матрицу помощников `ProgramSpendAcrossTargetsTest::spend_step` и `::events` (требование 6 SPEC); в строках правки функций `ModelFlagJournalTest` заменить «гейт неослабления сравнит версии» на сверку ревьювером и приёмкой; в пункте 2 разрешить снятие `result_event`, импортов и правку строк описания; вынести в отдельные строки «да» со ссылками учёт стоимости шага и вид оповещения `threshold` — условия внесены в эту редакцию (сверено с origin/main 06db491f, ссылка документов f0eb970b).
