---
task: 01M91M3VG02BM68M0GAKXF13RT
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: снять пороги расхода программы

# Снять остатки предельной суммы программы: константы порогов 70 % и 90 %, проверку пересечения порога после шага роли и её тесты

## Факты

1. Константы предельной суммы программы (раньше её называли «стоп-лосс»): `orchestrator/config.py:377` `PROGRAM_STOP_LOSS_USD = 3000.0` и `orchestrator/config.py:378` `PROGRAM_ALERT_RATIOS = (0.7, 0.9)`. Над ними комментарий `orchestrator/config.py:370`–`orchestrator/config.py:376`: пороги ничего не блокируют и не входят ни в один гейт. Комментарий к `PROGRAM_SPEND_RESEED_TASK_ID` (`orchestrator/config.py:382`) говорит, что пересев «учитывается порогами программы (выше)».
2. Понятие предельной суммы программы снято решением Оператора 13.09.2026 — дополнение 13.09 к `docs/adr/0010-stop-loss-as-milestone.md`. Там же сказано, что константа и связанные отметки остаются «до отдельной задачи по их переименованию или снятию». Эта задача и есть та отдельная задача (ответ 14 Оператора от 04.12.2026).
3. Проверка пересечения порога — `orchestrator/budget.py:460` `budget.check_program_spend(conn, task_id, cost)`. Она берёт сумму `store.total_spent` (`orchestrator/budget.py:488`) и восстанавливает сумму до шага вычитанием стоимости шага. Для каждой доли из `PROGRAM_ALERT_RATIOS` (`orchestrator/budget.py:490`) при пересечении порога она делает три вещи:
   - пишет в журнал задачи действие «программа: порог расхода» (`orchestrator/budget.py:496`);
   - заводит оповещение `kind=threshold`, `source="budget.program_spend"` (`orchestrator/budget.py:498`);
   - печатает «ВНИМАНИЕ: суммарно по всем задачам … пересечён порог N% расхода программы» (`orchestrator/budget.py:493`, `orchestrator/budget.py:500`).

   Ничего не блокирует.
4. Единственный вызов проверки в коде — учёт шага роли `orchestrator/runner.py:2104` `_account_step`, строки `orchestrator/runner.py:2163`–`orchestrator/runner.py:2167`. Стоимость шага для проверки готовит вспомогательная функция `orchestrator/runner.py:2075` `_program_cost` (до `orchestrator/runner.py:2101`). Ей нужна переменная `spent_before` (`orchestrator/runner.py:2139`), и больше её нигде не используют. Сразу после проверки стоит вызов оповещения конверта эпика `orchestrator/runner.py:2170` `budget.check_epic_alert`, он остаётся. Описание `_account_step` (`orchestrator/runner.py:2107`) называет «потолок программы».
5. В `orchestrator/doctor/`, `orchestrator/auto.py`, `orchestrator/report.py`, `scripts/`, `skills/`, `templates/` нет ни вызова `check_program_spend`, ни имён `PROGRAM_STOP_LOSS_USD` и `PROGRAM_ALERT_RATIOS`. Проверено поиском `git grep` по `origin/main` (d9933fe6). Отчёт показывает только суммарный расход (`orchestrator/report.py:797`, `orchestrator/report.py:1489` `store.total_spent`), без порогов. Действие журнала «программа: порог расхода» и источник `budget.program_spend` никто, кроме тестов, не читает.
6. Восстановление суммы расхода (пересев) — `orchestrator/budget.py:503` `budget.reseed_program_spend`. После потери базы оно пересчитывает расход задач из документов RETRO в синтетическую строку `PROGRAM_SPEND_RESEED_TASK_ID`. Вызывается из `orchestrator/catalog.py:56`. От порогов не зависит: в описании (`orchestrator/budget.py:504`–`orchestrator/budget.py:514`) упомянуты `PROGRAM_STOP_LOSS_USD` и `check_program_spend`, но только словами. Сумма — `orchestrator/store.py:1168` `store.total_spent`, без фильтра по проекту.
7. Вид оповещения «порог» (`kind=threshold`, `orchestrator/alerts.py:73`) заводят не только пороги программы:
   - оповещение конверта эпика `orchestrator/budget.py:365`;
   - «планка девальвируется» `orchestrator/amend.py:1625`;
   - канарейка `orchestrator/canary.py:1638`, `orchestrator/canary.py:1717`, `orchestrator/canary.py:2624`;
   - учёт стоимости шага `orchestrator/spend.py:311`, `orchestrator/spend.py:837`.

   В рабочей базе пульта (только чтение) оповещений `threshold` 33: `canary` — 26, `amend_tests.window_threshold` — 5, `budget.program_spend` — 2 (оба подтверждены, последнее от 03.09.2026). Вид остаётся. В описании модуля `orchestrator/alerts.py:4` и `orchestrator/alerts.py:31` вид `threshold` описан как «порог программы».
8. Тесты, которые утверждают снимаемое поведение. Их 11 функций в четырёх файлах, все с вызовом `budget.check_program_spend` либо с подменой этой функции:
   - `tests/test_multitarget.py:550` класс `ProgramSpendTest` целиком — помощники `setUp`, `spend_to`, `step`, `events` и семь функций: `tests/test_multitarget.py:573`, `tests/test_multitarget.py:586`, `tests/test_multitarget.py:599`, `tests/test_multitarget.py:609`, `tests/test_multitarget.py:617`, `tests/test_multitarget.py:626`, `tests/test_multitarget.py:636`;
   - `tests/test_multitarget_invariants.py:498` класс `ProgramSpendAcrossTargetsTest` целиком — помощники `spend_step`, `events` и функция `tests/test_multitarget_invariants.py:517` `test_threshold_sums_two_different_targets`;
   - `tests/test_doctor.py:877` `ProgramThresholdAlertTest::test_crossing_seventy_percent_creates_a_threshold_alert`;
   - `tests/test_runner_role_model.py:242` `ModelFlagJournalTest::test_a_step_charged_by_the_tariff_still_moves_the_program_total` и `tests/test_runner_role_model.py:271` `ModelFlagJournalTest::test_the_program_threshold_gets_the_charged_sum_not_the_cli_price`. Оба подменяют `runner.budget.check_program_spend` и проверяют аргумент, который готовит `_program_cost`.
9. Что из этих тестов остаётся без дела после снятия классов:
   - в `tests/test_multitarget.py` — импорт `budget` и `spend` (`tests/test_multitarget.py:26`–`tests/test_multitarget.py:28`) и вспомогательная функция уровня модуля `result_event` (`tests/test_multitarget.py:62`): её зовёт только `tests/test_multitarget.py:651` внутри `ProgramSpendTest`; из других файлов `tests/test_multitarget.py` не импортируют;
   - в `tests/test_multitarget_invariants.py` — импорт `budget` и `spend` (`tests/test_multitarget_invariants.py:36`–`tests/test_multitarget_invariants.py:37`);
   - в `tests/test_doctor.py` — импорт `budget` и `spend` (`tests/test_doctor.py:33`–`tests/test_doctor.py:34`); строки `tests/test_doctor.py:895`, `tests/test_doctor.py:897` содержат текст `"budget.program_spend"` только как литерал источника.

   Линтера неиспользуемых импортов в CI нет: в `.github/workflows/ci.yml` найден только `py_compile` двух файлов. Два оставшихся теста `ProgramThresholdAlertTest` (`tests/test_doctor.py:893`, `tests/test_doctor.py:903`) проверяют подавление повтора и повторное оповещение после подтверждения у самого `alerts.raise_alert` — порогов программы они не касаются. Строка описания класса (`tests/test_doctor.py:871`) и строка описания модуля `tests/test_multitarget.py:6` говорят о порогах программы.
10. Строка 23 реестра инвариантов (`docs/invariants.md:53`) ссылается на `test_multitarget_invariants.ProgramSpendAcrossTargetsTest`. Этот класс — единственный тест, который считает сумму расхода по задачам двух разных проектов. Прочие тесты суммы работают с одним проектом:
    - `tests/test_multitarget.py:349` (`test_states_and_spending_are_untouched`);
    - `tests/test_canary.py:1430` (`test_total_spent_counts_canary_task_alongside_product`, обе задачи в `config.DEFAULT_TARGET`);
    - `tests/test_program_spend_reseed.py`.

    Механической проверки, что тест из реестра существует, не нашёл ни в `tests/test_invariants.py`, ни в `scripts/guard.py`.
11. Остальные свойства уже держат другие тесты:
    - оповещение эпика после шага через настоящий `runner.cmd_run` — `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py` (функции `test_ac3_…`, `test_ac4_…`, `test_ac5_…`);
    - пересев — `tests/test_program_spend_reseed.py` (9 функций);
    - списание по тарифу без цены от CLI — `tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py:413` и `tests/test_step_cost.py` (функции у строк 523–657; утверждения поштучно не сверял);
    - вид `threshold` у учёта стоимости шага — `tests/test_step_cost.py:414`.
12. `docs/codebase-map.md:569` перечисляет `check_program_spend`. Карту после слияния перегенерирует сам пульт (`orchestrator/fsm_postmerge.py:98`), CI сверяет её содержимым.

## Требуется

1. После учёта стоимости шага роли пульт больше не проверяет пересечение порогов суммарного расхода программы. Нет записи журнала «программа: порог расхода», нет оповещения с источником `budget.program_spend`, нет печати «ВНИМАНИЕ: суммарно по всем задачам …». Списание стоимости шага и оповещение конверта эпика после него идут как раньше и в прежнем порядке.
2. Функция `budget.check_program_spend`, вспомогательная функция `runner._program_cost`, её вызов в `runner._account_step` и ставшая ненужной переменная `spent_before` снимаются.
3. Константы `config.PROGRAM_STOP_LOSS_USD` и `config.PROGRAM_ALERT_RATIOS` снимаются вместе с комментарием над ними. Новых констант, порогов и проверок вместо них не вводится.
4. Тексты, которые описывают снятое как действующее, перестают на него ссылаться:
   - комментарий к `PROGRAM_SPEND_RESEED_TASK_ID` в `orchestrator/config.py`;
   - описание `budget.reseed_program_spend`;
   - описание `runner._account_step`;
   - описание вида `threshold` и упоминание `check_program_spend` в описании модуля `orchestrator/alerts.py`.

   Правятся только тексты, код этих мест не меняется.
5. Не меняются:
   - `store.total_spent` — сумма по задачам всех проектов;
   - `budget.reseed_program_spend` и его вызов из `catalog`;
   - `config.PROGRAM_SPEND_RESEED_TASK_ID`;
   - вид оповещения `threshold` в `alerts.KINDS` и все прочие места, где его заводят;
   - `budget.check_epic_alert`;
   - потолок задачи (`budget_block`, `enforce_budget`, `config.BUDGET_ALERT_RATIO`);
   - строка суммарного расхода в `artel report`.
6. Существующие тесты из фактов 8 и 9 снимает либо правит разработчик по мандату Оператора на гейте SPEC (ADR-0033, п. 8 и поправка 02.12.2026, А7а). Автор тестов эти файлы не трогает. Состав правки:
   - снимается целиком класс `ProgramSpendTest` (`tests/test_multitarget.py:550`);
   - класс `ProgramSpendAcrossTargetsTest` (`tests/test_multitarget_invariants.py:498`) **не снимается, а переписывается под тем же именем** (решение Оператора 04.12.2026, «в задаче»): на него ссылается строка 23 реестра инвариантов, и он — единственный тест суммы расхода по задачам двух разных проектов. Снимаются помощники `spend_step` и `events` и функция `test_threshold_sums_two_different_targets`; вместо неё — одна функция (имя по усмотрению разработчика, например `test_total_spent_sums_two_different_targets`) на той же подготовке: задача пульта и задача второго проекта, траты — литералами; после `spend.charge_step` на задаче второго проекта `store.total_spent` равен сумме трат обеих задач, а не трат одного проекта. Строка документации класса — «Инвариант 23: суммарный расход считается по задачам всех проектов». Порогов, `config.PROGRAM_STOP_LOSS_USD` и `budget.check_program_spend` в классе не остаётся;
   - снимается функция `tests/test_doctor.py:877`;
   - функции `tests/test_runner_role_model.py:242` (`test_a_step_charged_by_the_tariff_still_moves_the_program_total`) и `tests/test_runner_role_model.py:271` (`test_the_program_threshold_gets_the_charged_sum_not_the_cli_price`) не снимаются, а правятся: убираются подмена `runner.budget.check_program_spend` и два утверждения о ней (`check.assert_called_once()` и сверка `check.call_args`); утверждения о списанной сумме (`spent` больше 0; у второй функции — сумма не равна цене CLI 0.1) остаются. Они держат свойство, не связанное с порогами: при `cost_from_cli: false` шаг через `runner.cmd_run` списывается по тарифу, а не ценой CLI (`orchestrator/spend.py:180`); другого теста на этот случай нет. Имена функций и строки описания приводятся к оставшемуся предмету; строка «Ловит мутацию» у обеих функций правится обязательно (ADR-0033, А7в);
   - снимаются ставшие неиспользуемыми импорты `budget` и `spend` в трёх файлах из факта 9, функция `result_event` в `tests/test_multitarget.py:62` и импорт `json` в `tests/test_multitarget.py:12` (используется только в `result_event`);
   - строка мандата «Ослабление тестов разрешено: …» перечисляет поимённо все снимаемые классы и функции и обе правимые функции: гейт неослабления тестов (`orchestrator/advance_gates/test_integrity.py`) иначе отказывает уменьшению числа тестов и утверждений;
   - правятся строки описания `tests/test_multitarget.py:6` (без «порогов суммарного расхода программы») и класса `tests/test_doctor.py:871` (подавление повтора оповещения `threshold` и повторное оповещение после подтверждения).

   Тела, имена и литералы двух оставшихся функций `ProgramThresholdAlertTest` не меняются.
7. Прочие существующие тесты не меняются.

## Критерии приёмки

AC-1 и AC-2 — разовые тесты в документах задачи (ADR-0033, п. 11 и А7а: поведение снимается, долгоживущим сторожем остаётся набор из факта 11). Входы — литералы, без настоящей базы пульта, без настоящих записей проектов и без сети. Песочница — та же, что у образца `tests/test_multitarget.py:636`: местный класс `_MultitargetTmpRootTest` этого файла (`tests/test_multitarget.py:95`; голый `tests.sandbox.TmpRootTest` шаг роли не исполнит — нет карты кодовой базы, шаблонов, скилов и подмен предварительных проверок). Итог запуска строится в самом тесте (`tests.sandbox.event`, `tests/sandbox.py:464`), а не через `result_event` из `tests/test_multitarget.py` — её требование 6 снимает; из `tests.test_multitarget` импортируются только `_MultitargetTmpRootTest` и `fake_git_config`. Процесс роли подменён так же, как в образце: `runner.spawn_agent` возвращает новый `FakeProc` с итогом запуска со стоимостью на каждый шаг, `runner.gitcmd.git` подменён на `fake_git_config`. Перед каждым шагом создаётся маркер плана (`PLAN.md`) тем же приёмом, что `CmdRunCostTest.seed_plan_marker` в `tests/test_step_cost.py`, чтобы шаг завершался одной попыткой и задача оставалась в `in_dev`; число попыток каждого шага — одна, это утверждается.

- AC-1 (поверхность — шаг роли `runner.cmd_run`). Задача в `in_dev`, `budget_usd=0` (потолка нет), `spent_usd=2099.0`. Шаг со стоимостью 2.0, затем `spent_usd` выставляется в 2699.0 и идёт второй шаг со стоимостью 2.0. Суммы — литералами: на коде базы первый шаг пересекает 2100, второй — 2700. После шагов:
  - у задачи нет записей журнала с действием «программа: порог расхода»;
  - нет оповещений с `source='budget.program_spend'`;
  - вывод не содержит «расхода программы»;
  - после первого шага `store.total_spent` равен 2101.0.

  На коде базы первое утверждение падает. Случай на границе: сумма после шага равна старому порогу, 2101 и 2701, то есть ровно на $1 выше. Ловит мутацию: вызов проверки порога оставлен в `_account_step`; проверка перенесена в другое место учёта шага; снят заодно учёт стоимости шага (сумма не 2101.0).
- AC-3 (долгоживущий; правленый класс `ProgramSpendAcrossTargetsTest` по требованию 6). Ловит мутацию: `store.total_spent` считает траты только проекта задачи либо только проекта по умолчанию (сумма равна тратам одной задачи); сумма не включает задачу, списанную последним шагом.
- AC-2 (поверхность — модули). `hasattr(config, "PROGRAM_STOP_LOSS_USD")`, `hasattr(config, "PROGRAM_ALERT_RATIOS")`, `hasattr(budget, "check_program_spend")` и `hasattr(runner, "_program_cost")` ложны. `hasattr(budget, "reseed_program_spend")` и `hasattr(store, "total_spent")` истинны. `config.PROGRAM_SPEND_RESEED_TASK_ID` равен `"PROGRAM-SPEND-RESEED"`. `"threshold"` входит в `alerts.KINDS`. На коде базы падает первое утверждение. Ловит мутацию: снятая проверка либо вспомогательная функция оставлены мёртвым кодом либо константы оставлены; заодно снят пересев, сумма расхода либо вид оповещения `threshold`.

Проверка набора: зелёные `tests/test_program_spend_reseed.py`, `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py`, `tests/test_step_cost.py`, `tests/test_canary.py`, оставшиеся функции `tests/test_doctor.py`, `tests/test_multitarget.py`, `tests/test_multitarget_invariants.py`, `tests/test_runner_role_model.py` и полный набор CI. Новых долгоживущих тестов задача не добавляет; долгоживущий тест суммы по двум проектам — правленый класс `ProgramSpendAcrossTargetsTest` (AC-3).

Зоны: `orchestrator/config.py`, `orchestrator/budget.py`, `orchestrator/runner.py`, `orchestrator/alerts.py`, `tests/test_multitarget.py`, `tests/test_multitarget_invariants.py`, `tests/test_doctor.py`, `tests/test_runner_role_model.py`.

Только чтение (не менять): `scripts/`, `skills/`, `templates/` (места поиска), `orchestrator/advance_gates/test_integrity.py`, `orchestrator/store.py`, `orchestrator/catalog.py`, `orchestrator/report.py`, `orchestrator/spend.py`, `orchestrator/amend.py`, `orchestrator/canary.py`, `orchestrator/retro.py`, `orchestrator/fsm_postmerge.py`, `orchestrator/doctor/`, `orchestrator/auto.py`, `tests/sandbox.py`, `tests/test_program_spend_reseed.py`, `tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py`, `tests/test_step_cost.py`, `tests/test_canary.py`, `tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py`, `tests/test_invariants.py`, `scripts/guard.py`, `.github/workflows/ci.yml`.

Не входит:
- Новая редакция текста строки 23 `docs/invariants.md` («суммарный расход считается по задачам всех проектов») — командой `doc-commit` Оператора после слияния задачи. Ссылка строки на класс `ProgramSpendAcrossTargetsTest` остаётся верной: класс переписывается в этой задаче (требование 6).
- Документы: `docs/adr/0010-stop-loss-as-milestone.md` (дополнение 13.09 и примечание 29.09 называют константу оставленной), `docs/adr/0014-budget-default-and-role-cap.md`, `docs/adr/0005-data-preservation-and-memory.md`, `docs/roadmap-history.md`, отчёты в `docs/audits/` — правит Оператор либо они остаются историей.
- `docs/codebase-map.md` — пульт перегенерирует её после слияния.
- Подтверждённые оповещения `budget.program_spend` в рабочей базе — открытых нет.
- Переименование `reseed_program_spend`, `PROGRAM_SPEND_RESEED_TASK_ID` и действия журнала «программа: пересев расхода».

Приоритет: 3 — уборка мёртвого контура после решения 13.09: пороги ничего не блокируют, дефекта нет, но 11 тестов и проверка на каждом шаге поддерживают снятое понятие.

Аналитику: текст SPEC будет называть пути `orchestrator/*.py`, упомянутые в `docs/invariants.md`, — проверка формы SPEC потребует раздела «Оценка объёма и деление»; монолит обоснован тем, что задача только снимает код.
Рамка: $25
