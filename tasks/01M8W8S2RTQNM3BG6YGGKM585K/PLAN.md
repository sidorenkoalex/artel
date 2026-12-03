---
task: 01M8W8S2RTQNM3BG6YGGKM585K
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Случайный вход без закреплённого зерна — находка гейта формы; трёхкратный повтор у задач пульта снимается

## Подход
Правило — чистый разбор `ast` в `orchestrator/test_lint.py` (только
стандартная библиотека, как весь модуль): `random_input_findings(source,
rel, base=None)`.

- Имена модулей `random`/`secrets` и импортированные из них имена (с
  псевдонимами) собираются по всем импортам файла (`_random_bindings`).
- Обход узла функции верхнего уровня целиком (декораторы, умолчания, тело,
  вложенные функции, лямбды), без полей `annotation`/`returns`
  (`_random_hits`): вызов функции модуля — находка, кроме
  `random.Random(<int|str литерал>)` ровно с одним позиционным аргументом;
  обращение без вызова — находка, кроме имён классов `Random`/`SystemRandom`;
  чтение «заражённого» имени уровня модуля — находка.
- Заражённые имена модуля — существующий `_bound_names` (неподвижная точка
  «имя от имени») над присваиваниями `tree.body` с тестом «в значении есть
  находка».
- База: `ast.dump(func)` без атрибутов позиций — сдвиг строк не меняет
  дамп; функция, совпавшая с одноимённой функцией базы, пропускается;
  неразбираемая база — базы нет.
- Текст: «строка N: случайный вход без закреплённого зерна — <выражение>;
  входы перечисли литералами `parametrize` либо возьми
  `random.Random(<литерал>)`».

Узел `test_form.form_findings` прибавляет строки «<ключ>: <нарушение>»
правила для каждой тройки, с её базой, у всех путей (в том числе
`tests/sandbox.py`). Прежние находки не трогаются.

Условие применимости гейта формы вынесено в `test_form.applies(conn,
task_id, t)` (не канарейка и `repo_context.is_artel` проекта) — его зовут
`form_gate` и рубеж приёмки; второго определения «задача пульта» нет.
В `_acceptance_run_body` вызов `_seed_repeats_escalate` идёт только при
`not applies(...)`. Импорт `test_form` в `advance_gates/acceptance.py` —
внутри функции: `test_form → test_integrity → two_sided →
advance_gates.acceptance` замкнул бы цикл на уровне модуля.

## Шаги
1. Правило `random_input_findings` в `orchestrator/test_lint.py`.
2. Подключение к узлу `form_findings`, вынос `applies` в `test_form.py`.
3. Условие вызова повтора в `orchestrator/advance_gates/acceptance.py`.
4. Требование 8 по мандату ANSWER-1/ANSWER-2:
   - `tests/test_01m48frd9rjdbbvt2sn0fy5g2a_seed_repeats.py`: `is_canary=1`
     в последнем `update_task` `SeedRepeatSandbox.prepare`, докстринг класса
     и шести методов — «канареечная задача»;
   - `tests/test_01m8rmm649bjkfcaq894xbyfw5_advance_runs.py`:
     `box.set_row(is_canary=1)` перед `advance_in_dev()`, докстринг,
     `random.Random(box.seed)` → `random.Random(20261203)`;
   - `tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py`: место
     «повторы долгоживущих файлов с зерном» в `places()` — только при
     `self.kind != ARTEL_PULT`; в образце `LONG_LIVED_TEXT`
     `seed = 20261202`;
   - `tests/test_long_lived_transitions.py`: в `LONG_LIVED_SOURCE`
     `seed = 20261202`.
5. Регенерация `docs/codebase-map.md`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 2 |
| 4 | 2 (узел один на всех вызывающих) |
| 5 | 2, 3 |
| 6 | 3 (константа, `_seed_repeats_escalate`, `run_repeat`, `carries_random_seed` не тронуты) |
| 7 | 3 (условие стоит после отказа красного прогона и сверки критериев; прочее не меняется) |
| 8 | 4 |

Проверено (передний план):
- `tests/test_01m8w8s2rtqnm3bg6yggkm585k_random_rule.py`,
  `_form_node.py`, `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py` —
  52 passed;
- `_no_repeats.py`, `test_01m48frd9…_seed_repeats.py`,
  `test_01m8rmm649…_advance_runs.py` — 13 passed;
  `tests/test_long_lived_transitions.py` — 10 passed;
- `test_01m5mvsp9…_test_lint.py`, `test_01m8q27wa…_form_rules.py`,
  `test_01m8rja4k…_form_gate_merge.py`, `test_01m59kmpg…_plank_rule.py`,
  `test_01m6xhjh6…_size_rules.py` — 119 passed;
- `tests/test_01m52eehsrd93wmphwb5vjyrkd_profile_callers.py` — 27 passed,
  43 subtests passed.
- Узел `form_findings` на всех файлах `tests/` диффа ветки против
  merge-base — находок нет (гейт формы самой задаче не откажет).

## Влияние на систему
- Гейт формы (`in_dev → verifying`, гейт слияния, выход из
  `tests_writing` для дописанных функций, `preflight`) получает новое
  правило — только усиление; прежние находки, подсказка, действия журнала
  и класс отказа не меняются.
- Повтор с зерном снят у задач пульта вне канарейки — по решению Оператора
  (ANSWER-1); его место занимает правило гейта формы с тем же условием
  применимости (`applies`), так что задач без обеих проверок нет. У
  внешних и канареечных задач повтор прежний.
- Существующие тесты повтора перенесены на канареечную задачу по мандату;
  утверждения, имена и число методов не менялись.
- В `tests/` без базы правило даёт находки в 481 файле (1235 строк) —
  судятся только функции, изменённые веткой, поэтому старые файлы
  отказывают лишь при правке своих функций со случайным входом (это и есть
  цель правила; см. риски).
- Откат — revert merge-коммита задачи.

## Риски
- Следующие задачи, меняющие функции песочниц со `random.randrange` в
  `setUp` (например `FunctionsSandbox.setUp`, `SeedRepeatSandbox.setUp`),
  получат отказ формы и должны будут закрепить зерно литералом.
- Перезасев, `getattr(random, …)`, атрибуты тела класса и изменённое имя
  модуля при неизменённой читающей функции правилом не судятся (SPEC «Не
  входит», остаток принят Оператором).

## Предложения системе
- 481 файл `tests/` с находкой правила без базы: ближайшие задачи,
  правящие `setUp` песочниц (`tests/test_long_lived_transitions.py::_TransitionSandbox`,
  `FunctionsSandbox`), упрутся в отказ формы — стоит отдельной задачей
  закрепить зёрна в общих песочницах, пока это не стало трением каждой
  задачи.
