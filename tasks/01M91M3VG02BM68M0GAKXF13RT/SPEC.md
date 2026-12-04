---
task: 01M91M3VG02BM68M0GAKXF13RT
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/config.py, orchestrator/budget.py, orchestrator/runner.py, orchestrator/alerts.py, tests/test_multitarget.py, tests/test_multitarget_invariants.py, tests/test_doctor.py, tests/test_runner_role_model.py
budget_usd: 45
---

# SPEC: снять пороги расхода программы

## Контекст
Понятие предельной суммы программы («стоп-лосс») снято решением Оператора
13.09.2026 (дополнение к `docs/adr/0010-stop-loss-as-milestone.md`), но в
коде остался его контур: константы `config.PROGRAM_STOP_LOSS_USD` и
`config.PROGRAM_ALERT_RATIOS` (`orchestrator/config.py:377`–`378`) и проверка
пересечения порогов `budget.check_program_spend`
(`orchestrator/budget.py:460`), которую после учёта стоимости каждого шага
роли зовёт `runner._account_step` (`orchestrator/runner.py:2169`) со
стоимостью от `runner._program_cost` (`orchestrator/runner.py:2079`).
Проверка ничего не блокирует, её записи журнала и оповещения
`budget.program_spend` никто, кроме тестов, не читает. Эта задача — та
«отдельная задача по снятию», которую называет дополнение 13.09 (ответ 14
Оператора от 04.12.2026): снимает мёртвый контур и 11 тестов, которые его
держат, сохраняя сумму расхода, пересев и вид оповещения `threshold`.

## Требования

1. После учёта стоимости шага роли пульт больше не проверяет пересечение
   порогов суммарного расхода программы: нет записи журнала с действием
   «программа: порог расхода», нет оповещения с источником
   `budget.program_spend`, нет печати «ВНИМАНИЕ: суммарно по всем задачам …
   пересечён порог N% расхода программы». Списание стоимости шага
   (`spend.charge_step` / `spend.charge_missing_result`) и оповещение
   конверта эпика после него (`budget.check_epic_alert`) идут как раньше и в
   прежнем порядке.
2. Снимаются функция `budget.check_program_spend`, вспомогательная функция
   `runner._program_cost`, вызов проверки в `runner._account_step` и ставшая
   ненужной переменная `spent_before` в `runner._account_step`.
3. Снимаются константы `config.PROGRAM_STOP_LOSS_USD` и
   `config.PROGRAM_ALERT_RATIOS` вместе с комментарием над ними. Новых
   констант, порогов и проверок вместо них не вводится.
4. Тексты, описывающие снятое как действующее, перестают на него ссылаться
   (правятся только тексты, код этих мест не меняется):
   - комментарий к `PROGRAM_SPEND_RESEED_TASK_ID` в `orchestrator/config.py`
     («учитывается порогами программы (выше)»);
   - описание (docstring) `budget.reseed_program_spend` — упоминания
     `PROGRAM_STOP_LOSS_USD` и `check_program_spend`;
   - описание `runner._account_step` — «потолок программы»;
   - описание модуля `orchestrator/alerts.py` — описание вида `threshold`
     как «порог программы» и упоминание `check_program_spend`.
5. Не меняются:
   - `store.total_spent` — сумма по задачам всех проектов;
   - `budget.reseed_program_spend` и его вызов из `orchestrator/catalog.py`;
   - `config.PROGRAM_SPEND_RESEED_TASK_ID`;
   - вид оповещения `threshold` в `alerts.KINDS` и все прочие места, где его
     заводят (`budget.check_epic_alert`, `amend`, `canary`, `spend`);
   - `budget.check_epic_alert`;
   - потолок задачи (`budget.budget_block`, `budget.enforce_budget`,
     `config.BUDGET_ALERT_RATIO`);
   - строка суммарного расхода в `artel report`.
6. Существующие тесты, утверждающие снимаемое поведение, снимает либо правит
   **разработчик** по мандату Оператора на гейте SPEC (ADR-0033, п. 8 и
   поправка 02.12.2026, А7а). Автор тестов эти файлы не трогает. Состав
   правки:
   - снимается целиком класс `tests/test_multitarget.py::ProgramSpendTest`
     (помощники `setUp`, `spend_to`, `step`, `events` и функции
     `test_crossing_seventy_percent_warns_and_journals`,
     `test_ninety_percent_is_a_second_event`,
     `test_threshold_fires_once_not_on_every_step`,
     `test_quiet_below_the_threshold`,
     `test_unknown_step_cost_is_not_a_crossing`,
     `test_sum_covers_all_tasks_not_only_the_current_one`,
     `test_a_step_run_is_what_moves_the_program_counter`);
   - класс `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest`
     **не снимается, а переписывается под тем же именем** (решение Оператора
     04.12.2026): на него ссылается строка 23 реестра инвариантов
     (`docs/invariants.md`), и он — единственный тест суммы расхода по задачам
     двух разных проектов. Снимаются помощники `spend_step`, `events` и
     функция `test_threshold_sums_two_different_targets`; вместо неё — одна
     функция (имя по усмотрению разработчика, например
     `test_total_spent_sums_two_different_targets`) на той же подготовке:
     задача пульта и задача второго проекта, траты — литералами; после
     `spend.charge_step` на задаче второго проекта `store.total_spent` равен
     сумме трат обеих задач, а не трат одного проекта. Строка документации
     класса — «Инвариант 23: суммарный расход считается по задачам всех
     проектов». Порогов, `config.PROGRAM_STOP_LOSS_USD` и
     `budget.check_program_spend` в классе не остаётся. Элементы мандата для
     этого класса — поимённо функциями и помощниками
     (`ProgramSpendAcrossTargetsTest::spend_step`, `::events`,
     `::test_threshold_sums_two_different_targets`), не классом целиком
     (решение Оператора на гейте SPEC, решение 1). Основание правки теста
     инварианта 23 — раздел «Матрица неослабления»;
   - снимается функция
     `tests/test_doctor.py::ProgramThresholdAlertTest::test_crossing_seventy_percent_creates_a_threshold_alert`;
     тела, имена и литералы двух оставшихся функций `ProgramThresholdAlertTest`
     не меняются;
   - функции
     `tests/test_runner_role_model.py::ModelFlagJournalTest::test_a_step_charged_by_the_tariff_still_moves_the_program_total`
     и
     `tests/test_runner_role_model.py::ModelFlagJournalTest::test_the_program_threshold_gets_the_charged_sum_not_the_cli_price`
     не снимаются, а правятся: убираются подмена
     `runner.budget.check_program_spend` и два утверждения о ней
     (`check.assert_called_once()` и сверка `check.call_args`); утверждения о
     списанной сумме (`spent` больше 0; у второй функции — сумма не равна цене
     CLI 0.1) остаются. Они держат свойство «при `cost_from_cli: false` шаг
     через `runner.cmd_run` списывается по тарифу, а не ценой CLI»
     (`orchestrator/spend.py:180`). Имена функций не меняются; строки
     описания приводятся к оставшемуся предмету (решение Оператора на гейте
     SPEC, решение 4: гейт неослабления сравнивает утверждения функций по
     именам, `orchestrator/advance_gates/test_integrity.py:1171`, — с
     прежними именами сохранённые утверждения о списанной сумме остаются под
     механической сверкой). Правятся только подмена
     `runner.budget.check_program_spend`, два утверждения о ней, строка
     описания и строка «Ловит мутацию» — последняя у обеих функций
     обязательно (ADR-0033, А7в);
   - снимаются ставшие неиспользуемыми импорты `budget` и `spend` в
     `tests/test_multitarget.py` и `tests/test_doctor.py`; в
     `tests/test_multitarget_invariants.py` снимается только импорт `budget`
     (`tests/test_multitarget_invariants.py:36`), импорт `spend` остаётся —
     правленый класс зовёт `spend.charge_step` (решение Оператора на гейте
     SPEC, решение 2); снимается функция уровня модуля `result_event`
     (`tests/test_multitarget.py:62`) и импорт `json`
     (`tests/test_multitarget.py:12`, используется только в `result_event`);
   - правятся строки описания модуля `tests/test_multitarget.py` (без
     «порогов суммарного расхода программы») и класса
     `tests/test_doctor.py::ProgramThresholdAlertTest` (подавление повтора
     оповещения `threshold` и повторное оповещение после подтверждения).

   Строка мандата «Ослабление тестов разрешено: …» на гейте SPEC
   перечисляет поимённо все снимаемые классы и функции и обе правимые
   функции выше (их перечень с матрицей — раздел «Матрица неослабления»): иначе гейт неослабления тестов
   (`orchestrator/advance_gates/test_integrity.py`) отказывает уменьшению
   числа тестов и утверждений. Мандат даёт Оператор; эта SPEC только
   называет его состав.
7. Прочие существующие тесты не меняются.

## Критерии приёмки

Общая обстановка разовых тестов AC-1 и AC-2 (ADR-0033, п. 11 и А7а:
поведение снимается, долгоживущим сторожем остаются уже существующие тесты
— оповещение эпика `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py`,
пересев `tests/test_program_spend_reseed.py`, списание по тарифу
`tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py` и
`tests/test_step_cost.py`): тесты лежат в документах задачи; входы —
литералы, без настоящей базы пульта, без настоящих записей проектов и без
сети. Песочница — местный класс `_MultitargetTmpRootTest` из
`tests/test_multitarget.py` (как у образца
`ProgramSpendTest::test_a_step_run_is_what_moves_the_program_counter`; голый
`tests.sandbox.TmpRootTest` шаг роли не исполнит). Из `tests.test_multitarget`
импортируются только `_MultitargetTmpRootTest` и `fake_git_config`; итог
запуска строится в самом тесте через `tests.sandbox.event`
(`tests/sandbox.py:464`), не через `result_event` (её снимает требование 6).
Процесс роли подменён как в образце: `runner.spawn_agent` возвращает новый
`FakeProc` с итогом запуска со стоимостью на каждый шаг,
`runner.gitcmd.git` подменён на `fake_git_config`. Перед каждым шагом
создаётся маркер плана (`PLAN.md`) тем же приёмом, что
`CmdRunCostTest.seed_plan_marker` в `tests/test_step_cost.py`, чтобы шаг
завершался одной попыткой и задача оставалась в `in_dev`; число попыток
каждого шага — одна, это утверждается.

AC-1. Шаг роли через `runner.cmd_run` не проверяет порогов программы.
Задача в `in_dev`, `budget_usd=0` (потолка нет), `spent_usd=2099.0`. Шаг со
стоимостью 2.0; затем `spent_usd` выставляется в 2699.0 и идёт второй шаг со
стоимостью 2.0 (на коде базы первый шаг пересекает 2100, второй — 2700; сумма
после шага — 2101 и 2701, ровно на $1 выше старого порога). Каждый шаг —
одна попытка (утверждается). После шагов:
- у задачи нет записей журнала с действием «программа: порог расхода»;
- нет оповещений с `source='budget.program_spend'`;
- вывод не содержит «расхода программы»;
- после первого шага `store.total_spent` равен 2101.0.

На коде базы первое утверждение падает. Поверхности решения у критерия нет:
это последовательность учёта шага роли (`runner.cmd_run` →
`runner._account_step`), а не правило с выбором ветки поведения — критерий
проверяет её отсутствие на настоящем шаге. Ловит мутацию: вызов проверки
порога оставлен в `_account_step` (вход 2099 → 2101 даёт запись журнала);
проверка перенесена в другое место учёта шага (тот же вход через
`runner.cmd_run`); снят заодно учёт стоимости шага (сумма после первого шага
не 2101.0).

AC-2. Модули без снятого, со всем сохраняемым:
`hasattr(config, "PROGRAM_STOP_LOSS_USD")`,
`hasattr(config, "PROGRAM_ALERT_RATIOS")`,
`hasattr(budget, "check_program_spend")` и
`hasattr(runner, "_program_cost")` ложны;
`hasattr(budget, "reseed_program_spend")` и `hasattr(store, "total_spent")`
истинны; `config.PROGRAM_SPEND_RESEED_TASK_ID` равен
`"PROGRAM-SPEND-RESEED"`; `"threshold"` входит в `alerts.KINDS`. На коде базы
падает первое утверждение. Поверхности решения у критерия нет: это факт
задачи (состав модулей), разовая группа. Ловит мутацию: снятая проверка либо
вспомогательная функция оставлены мёртвым кодом либо константы оставлены;
заодно снят пересев, сумма расхода либо вид оповещения `threshold`.

AC-3. Суммарный расход считается по задачам всех проектов. Разовый тест в
документах задачи (ADR-0033, А7а: «критерий нового поведения покрывается
разовым тестом в документах задачи; долгоживущим сторожем остаётся правленая
функция»; решение Оператора на гейте SPEC, решение 3). Песочница — местный
класс `_MultitargetInvariantsTmpRootTest` из
`tests/test_multitarget_invariants.py` (из этого модуля импортируется только
он); входы — литералы, без настоящей базы пульта, без настоящих записей
проектов и без сети. Задача пульта (проект `config.DEFAULT_TARGET`) и задача
проекта `sled` заведены `store.insert_task` с различными литеральными тратами
`spent_usd` (например 30.0 и 50.0); затем `spend.charge_step` списывает шаг
стоимостью литералом (например 2.0) на задачу проекта `sled`. После этого
`store.total_spent` равен сумме трат обеих задач с учётом шага (в примере —
82.0), а не тратам одной из них. Автор тестов долгоживущий тест этого
свойства не пишет, пометки `manual`/`skip` для AC-3 не ставит; долгоживущим
сторожем остаётся класс
`tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest`, который
правит разработчик (требование 6). Поверхности решения у критерия нет: это
свойство суммы `store.total_spent` на подготовке двух проектов, а не новое
правило с выбором ветки. Ловит мутацию: `store.total_spent` считает траты
только проекта задачи либо только проекта по умолчанию (сумма равна 30.0 или
52.0); сумма не включает шаг, списанный последним (сумма 80.0).

## Зелёный с рождения
AC-3 — `store.total_spent` на коде базы уже суммирует траты задач всех проектов без фильтра по проекту (`orchestrator/store.py:1168`), `spend.charge_step` уже добавляет стоимость шага к `spent_usd`; задача это поведение сохраняет, разовый тест на базе проходит, правленый класс держит свойство дальше.

## Матрица неослабления
Перечень функций, помощников и классов под мандат «Ослабление тестов
разрешено: …» (ADR-0033, А7а; решение Оператора на гейте SPEC, решение 1),
сверенный с кодом ветки задачи. Строка — на каждую функцию и класс под
мандат. Для `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest`
элементы мандата — функциями и помощниками, не классом целиком.

Основание правки теста инварианта 23 (`docs/invariants.md:53`; ослабить тест
инварианта может только Оператор решением об архитектуре —
`docs/invariants.md:6`): дополнение 13.09.2026 к ADR-0010
(`docs/adr/0010-stop-loss-as-milestone.md:77`) снимает понятие предельной
суммы программы, примечание 29.09.2026 к нему
(`docs/adr/0010-stop-loss-as-milestone.md:88`) оставляет инвариант 23
(пороги 70 %/90 % суммарного расхода программы) справочным до задачи
снятия — ею и является эта задача. Свойство инварианта «сумма по задачам
всех проектов» сохраняется правленым классом (требование 6, разовый AC-3);
снимаются только пороги 70/90 %.

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `tests/test_multitarget.py::ProgramSpendTest` (класс целиком, `tests/test_multitarget.py:548`) | пороги 70/90 % суммарного расхода программы: запись журнала, оповещение, печать | нет — понятие снято (дополнение 13.09 к ADR-0010), поведение снимается (требование 1) | AC-1, AC-2 (разовые) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::setUp` | подготовка класса (задача через `catalog.cmd_new`) | нет — вспомогательный, уходит с классом | AC-1, AC-2 (разовые) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::spend_to` | помощник: выставить суммарный расход | нет — вспомогательный, уходит с классом | AC-1, AC-2 (разовые) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::step` | помощник: `spend.charge_step` + `budget.check_program_spend` | нет — зовёт снимаемую функцию | AC-1, AC-2 (разовые) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::events` | помощник: записи «программа: порог расхода» | нет — действие журнала снимается | AC-1 (разовый) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::test_crossing_seventy_percent_warns_and_journals` | пересечение 70 % — печать и запись журнала | нет — порог снимается | AC-1 (разовый: записи нет) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::test_ninety_percent_is_a_second_event` | пересечение 90 % — вторая запись | нет — порог снимается | AC-1 (разовый: второй шаг 2699→2701 без записи) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::test_threshold_fires_once_not_on_every_step` | порог — событие пересечения, однократно | нет — порог снимается | AC-1 (разовый) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::test_quiet_below_the_threshold` | ниже порога — тишина | нет — порог снимается | AC-1 (разовый) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::test_unknown_step_cost_is_not_a_crossing` | неизвестная стоимость не пересекает порог | нет — порог снимается | AC-1 (разовый) | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::test_sum_covers_all_tasks_not_only_the_current_one` | порог считается по сумме всех задач, не одной | частично: порог снимается, сумма по всем задачам остаётся | `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest` (правленый класс, требование 6), `tests/test_multitarget.py:349`; разовый AC-3 | снять по мандату |
| `tests/test_multitarget.py::ProgramSpendTest::test_a_step_run_is_what_moves_the_program_counter` | проверку порога зовёт шаг через `runner.cmd_run` | нет — вызов из `_account_step` снимается (требование 2); учёт стоимости шага через `cmd_run` остаётся и покрыт `tests/test_step_cost.py` | AC-1 (разовый: шаг через `runner.cmd_run` без записи порога) | снять по мандату |
| `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::spend_step` | помощник: `spend.charge_step` + `budget.check_program_spend` | нет — зовёт снимаемую функцию | новая функция правленого класса `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest` зовёт `spend.charge_step` сама | снять по мандату |
| `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::events` | помощник: записи «программа: порог расхода» | нет — действие журнала снимается | AC-1 (разовый) | снять по мандату |
| `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest::test_threshold_sums_two_different_targets` (`tests/test_multitarget_invariants.py:517`) | инвариант 23: порог 70 % по сумме трат задач двух разных проектов | частично: пороги 70/90 % снимаются, сумма по задачам всех проектов остаётся | новая функция того же класса `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest` (требование 6); разовый AC-3 | переписать по мандату; основание — дополнение 13.09 и примечание 29.09 к ADR-0010 (см. выше) |
| `tests/test_doctor.py::ProgramThresholdAlertTest::test_crossing_seventy_percent_creates_a_threshold_alert` (`tests/test_doctor.py:909`) | пересечение 70 % заводит оповещение `threshold` | нет — порог снимается; вид `threshold` и его подавление повтора остаются | AC-1 (разовый: нет оповещения `budget.program_spend`); `tests/test_doctor.py::ProgramThresholdAlertTest::test_repeated_alert_is_not_duplicated` и `::test_after_ack_the_same_condition_can_alert_again` (без изменений); AC-2 (`threshold` в `alerts.KINDS`) | снять по мандату |
| `tests/test_runner_role_model.py::ModelFlagJournalTest::test_a_step_charged_by_the_tariff_still_moves_the_program_total` (`tests/test_runner_role_model.py:242`) | шаг без цены CLI списывается по тарифу (`spent` > 0) и эта сумма уходит в проверку порога | частично: списание остаётся, передача суммы в проверку порога снимается | та же функция под прежним именем `tests/test_runner_role_model.py::ModelFlagJournalTest::test_a_step_charged_by_the_tariff_still_moves_the_program_total` (утверждение `spent` > 0 сохраняется) | править по мандату: снять подмену `runner.budget.check_program_spend` и утверждения `check.assert_called_once()`, сверку `check.call_args`; имя не меняется |
| `tests/test_runner_role_model.py::ModelFlagJournalTest::test_the_program_threshold_gets_the_charged_sum_not_the_cli_price` (`tests/test_runner_role_model.py:271`) | при `cost_from_cli: false` списано по тарифу, а не ценой CLI 0.1 (`orchestrator/spend.py:180`); эта сумма уходит в проверку порога | частично: списание по тарифу остаётся, передача суммы в проверку порога снимается | та же функция под прежним именем `tests/test_runner_role_model.py::ModelFlagJournalTest::test_the_program_threshold_gets_the_charged_sum_not_the_cli_price` (утверждения `spent` > 0 и `spent` ≠ 0.1 сохраняются) | править по мандату: снять подмену `runner.budget.check_program_spend` и утверждения `check.assert_called_once()`, сверку `check.call_args`; имя не меняется |

Прочие элементы правки тестовых файлов, не являющиеся тестовыми функциями
(импорты `budget`/`spend`/`json`, функция уровня модуля `result_event` в
`tests/test_multitarget.py`, строки описания модуля и классов), свойств не
держат и в мандат не входят (требование 6).

## Оценка объёма и деление
Сработавшие сигналы: число файлов зоны — 8 (≥ 5); зона задевает механизм, на
который опирается запись `docs/invariants.md` (строка 23 — сумма расхода
программы, `orchestrator/*.py` зоны упомянуты в реестре).

Материал для решения Оператора — **обоснование монолита**: задача только
снимает код и тесты, которые этот код держат. Снятие `check_program_spend` /
`_program_cost` / констант (`orchestrator/budget.py`, `orchestrator/runner.py`,
`orchestrator/config.py`) и снятие/правка тестов, которые их зовут или
подменяют (`tests/test_multitarget.py`, `tests/test_multitarget_invariants.py`,
`tests/test_doctor.py`, `tests/test_runner_role_model.py`), неразделимы:
часть «код» без части «тесты» оставляет набор красным (тесты зовут снятую
функцию и константы, `ImportError`/`AttributeError`), часть «тесты» без
части «код» снимает сторожей ещё действующего поведения. Правка
`orchestrator/alerts.py` — только текст. Четыре из восьми файлов — тесты с
удалениями; объём правки мал.

Бюджет: таблица калибровки по 8 файлам зоны даёт верхний уровень (~$85), ТЗ
называет рамку $25, решение Оператора на гейте SPEC (решение 6) принимает
значение выше рамки, не выше $60. Поставлено $45: объём — удаления и правка
текста, три критерия, все разовые; к ним — правка класса инварианта 23 и
двух функций под мандатом с матрицей, второй круг гейта SPEC уже пройден;
запас — на две итерации ревью (+~$6 каждая). Уровень $45 — ряд калибровки
«до 15 критериев и до 7 файлов», ближайший к фактическому объёму (8 файлов,
из них четыре — тесты с удалениями).

## Не входит
- Новая редакция текста строки 23 `docs/invariants.md` — командой
  `doc-commit` Оператора после слияния; ссылка строки на класс
  `ProgramSpendAcrossTargetsTest` остаётся верной (класс переписывается,
  требование 6).
- Документы `docs/adr/0010-stop-loss-as-milestone.md`,
  `docs/adr/0014-budget-default-and-role-cap.md`,
  `docs/adr/0005-data-preservation-and-memory.md`, `docs/roadmap-history.md`,
  отчёты в `docs/audits/` — правит Оператор либо остаются историей.
- `docs/codebase-map.md` — пульт перегенерирует её после слияния
  (`orchestrator/fsm_postmerge.py`).
- Подтверждённые оповещения `budget.program_spend` в рабочей базе — открытых
  нет.
- Переименование `reseed_program_spend`, `PROGRAM_SPEND_RESEED_TASK_ID` и
  действия журнала «программа: пересев расхода».
- Новые долгоживущие тесты: задача их не добавляет; долгоживущий сторож суммы
  по двум проектам — правленый класс `ProgramSpendAcrossTargetsTest`
  (требование 6), AC-3 закрывается разовым тестом.
- Правка файлов только для чтения: `scripts/`, `skills/`, `templates/`,
  `orchestrator/advance_gates/test_integrity.py`, `orchestrator/store.py`,
  `orchestrator/catalog.py`, `orchestrator/report.py`,
  `orchestrator/spend.py`, `orchestrator/amend.py`, `orchestrator/canary.py`,
  `orchestrator/retro.py`, `orchestrator/fsm_postmerge.py`,
  `orchestrator/doctor/`, `orchestrator/auto.py`, `tests/sandbox.py`,
  `tests/test_program_spend_reseed.py`,
  `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py`,
  `tests/test_step_cost.py`, `tests/test_canary.py`,
  `tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py`,
  `tests/test_invariants.py`, `.github/workflows/ci.yml`.
- Зелёный набор `tests/` (в том числе `tests/test_program_spend_reseed.py`,
  `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py`,
  `tests/test_step_cost.py`, `tests/test_canary.py` и оставшиеся функции
  правленых файлов) и зелёный CI — её держит пульт.

## Материалы
- ТЗ: `tasks/01M91M3VG02BM68M0GAKXF13RT/TZ.md` (факты 1–12).
- Решения Оператора на гейте SPEC (возврат по SPEC-AUDIT `concerns`, О1–О6),
  решения 1–6.
- `docs/adr/0010-stop-loss-as-milestone.md`, дополнение 13.09.2026.
- `docs/adr/0033-test-suite-rules.md`, п. 8, 11, поправка 02.12.2026 (А7а — `:93`, А7в).
- Код на ветке задачи: `orchestrator/runner.py:2079` `_program_cost`,
  `:2143` `spent_before`, `:2169`–`2171` вызов проверки, `:2174`
  `check_epic_alert`; `orchestrator/budget.py:460`, `:503`;
  `orchestrator/config.py:370`–`386`; `orchestrator/alerts.py:4`, `:31`.
