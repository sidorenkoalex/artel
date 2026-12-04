---
task: 01M8Y1F3H4E1WSP8RGMMP0NA8V
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: отметка исполнения manual-критерия — условие approve на приёмке и на гейте мержа

## Подход
Новый модуль `orchestrator/manual_check.py` по образцу `verify.py`
(`_verify_ok`/`_refuse`/`_MIN_SHA`): отметка — запись журнала
`MARK_ACTION` исполнителем `operator` с полным sha головы; решение —
чистая `refusal(manual_ns, steps, chain)` поверх журнала и цепочки головы
(`git rev-list --first-parent --parents`, разбор до первого не-слияния
включительно). Единый внутренний помощник `_read` один раз читает номера
manual-критериев, журнал и цепочку; на нём стоят `pending` и
`approve_refusal`; `approve_refuses` зовёт обе через имя модуля.

Номера manual-критериев — `fsm_autogate.acceptance_manual_numbers`: правило
планки → SPEC.md артефактной ветки → предикат `guard.requires_ac_markup`
(законно пустая планка — `([], None)`) → тексты планки `_plank_sources`.
Закрытость на отказ сделана новым ключом `_plank_sources(strict=True)`:
неответ `ls_tree` и непрочитанный файл планки — ошибка чтения; без ключа
(автогейт, «что проверит approve») поведение прежнее, ни один вызывающий
ключ не передаёт.

Подключение в `fsm` — первой строкой `_approve_acceptance` (до подтяжки
main) и `_approve_merge_gate` (до зависимостей мержа), импорт внутри
функции: модульный даёт цикл fsm → manual_check → fsm_autogate →
advance_gates.acceptance → fsm.

Приспособление тестов (требование 7) — подмена
`manual_check.approve_refuses` → `False` в подготовке стенда каждого файла
перечней, а не в `tests/sandbox.py`: общая `TmpRootTest`/`RealGitSandbox`
накрыла бы разовый AC-16 (`real_git`) и `test_ac2` файла закрытия
(`DocsSandbox` ← `RealGitSandbox`), исполняющие настоящую проверку.

## Шаги
1. `fsm_autogate.acceptance_manual_numbers` + `_plank_sources(strict=)`;
   импорт `yamlmini`.
2. `orchestrator/manual_check.py`: `MARK_ACTION`, `VISIT_ACTION`,
   `mark_detail`, `chain`, `head_chain`, `refusal`, `pending`,
   `approve_refusal`, `approve_refuses`, `cmd_manual_check` (признак роли до
   `lease.run_task_command`, порядок отказов по требованию 2).
3. `fsm._approve_acceptance`/`_approve_merge_gate` — первая строка.
4. `artel.py`: модульный импорт, `_manual_check_args` (ровно пять, иначе
   «Использование: …»), ключ таблицы, строка в «Команды:», абзац докстринга
   после `verify-ok`; в `_ROLE_ALLOWED_COMMANDS` команды нет.
5. Требование 5: в `ArtelMergeTest::test_ac2_…` до `approve` — голова
   кодовой ветки `self.in_repo(task["repo"], "rev-parse", task["branch"])`
   и по вызову `self.cli("manual-check", …, f"AC-{n}", head, "pass", …)` на
   каждую пометку AC-90…AC-<89+manual> с `assertTrue(ok)`.
6. Требование 7, подмена по файлам:
   - setUp песочницы файла (`self.enterContext(mock.patch.object(…))`):
     `MergeSandbox` (main_ci), `ApproveAcceptanceSandbox`
     (approve_acceptance_full_suite; ей же наследует
     `test_suite_lock.ApproveNotStartedTest` — файл не тронут),
     `CiAcceptanceTest`, `MergeGateDependencySandbox`, `ApproveReuseTest`,
     `ProjectDocsRefSandbox`, `UnresolvedContextTest`, `AutogateSkipTest`,
     `BranchFreshnessGateTest`, `ExternalFlowSandbox`, `CanaryWindowTest`,
     `FunctionsSandbox` (manifest_boundaries);
   - списки подмен стенда: фикстура `stand` (ci_full_suite),
     `MergeEnv.setup` (main_ci_wait), `Env.setup` (01m8sy8…merge_gate),
     `tests/merge_outcome_sandbox.py::MergeOutcomeSandbox.setUp`;
   - фикстуры: `env` (unsynced_kill), `division_stand`
     (merge_after_module), `halted` (pair_support, pair_open);
   - третья форма: декоратор
     `@mock.patch.object(manual_check, "approve_refuses", new=mock.Mock(return_value=False))`
     только на `ArtelMergeTest::test_ac11_unreadable_docs_ref_refuses`
     (`new=` — сигнатура метода не меняется).
7. Карта `scripts/codebase_map.py`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 2 |
| 3 | 3 |
| 4 | 4 |
| 5 | 5 |
| 6 | 1–4 (автогейт, запись «что проверит approve», `_plank_sources` без ключа не меняются) |
| 7 | 6 |

Проверка: `tests/test_manual_check.py`, `tests/test_fsm.py`,
`tests/test_artel.py`, `tests/test_fsm_autogate.py`, справка
`test_01m5m0kqpv0fj9nsmdcq3xb76w_help_registry.py` — 61 зелёный; 84 узла
перечней требования 7 — зелёные; `plank-run` — 4 passed (AC-16, AC-17,
AC-21, AC-22); затронутые файлы `tests/` целиком и соседи общих песочниц
(40 файлов, 665 тестов) — зелёные. `scripts/guard.py` по документам задачи
— ок.

Итерация после ANSWER-2 (мандат Оператора на приспособление тестов
перечней и правку `test_ac2_closing_…`): код не менялся — гейт
неослабления отказал ложной находкой «правило не умеет оценить строгость»
(сдвиг литералов подготовки после вставки подмены), тела тестов равны
базе; мандат ANSWER-2 перечисляет все 36 функций отказа. После подтяжки
main (2b81ef7d1, зоны задачи не задеты) карта регенерирована; тесты
модулей задачи — 57 зелёных.

Итерация 3 (отказ гейта формы: 18 находок «случайный вход без
закреплённого зерна» в `setUp`/фикстурах, ставших изменёнными из-за
вставленной подмены). Подмена вынесена из функций со случайным входом,
сами они возвращены к базе байт в байт: у шести unittest-песочниц
(`ProjectDocsRefSandbox`, `MergeGateDependencySandbox`,
`ExternalFlowSandbox`, `AutogateSkipTest`, `CiAcceptanceTest`,
`CanaryWindowTest`) — новый `setUpClass` с
`cls.enterClassContext(mock.patch.object(manual_check, "approve_refuses", return_value=False))`;
в `stand` (ci_full_suite), `env` (unsynced_kill), `division_stand`
(merge_after_module) — новая autouse-фикстура модуля `no_manual_check`.
Утверждения и вызовы `approve` не тронуты. Проверка формы локально
(`test_form.form_findings` по 25 изменённым файлам `tests/` против базы
160c2a676): 0 находок (на закоммиченной голове — те же 18). Затронутые 9
файлов + тесты задачи — 232 passed; `plank-run` — 4 passed; карта
регенерирована.

## Влияние на систему
- Новый отказ `approve` на `acceptance` и `merge_gate` для каждой задачи с
  manual-критерием: без отметки `manual-check` Оператор не примет и не
  смержит её. Это цель задачи (инцидент 03.12); задачи без manual-критериев
  и законно без планки (`skip_tests`, SPEC версии ниже 2) не задеты.
  Задача с непрочитанной планкой/SPEC.md получает отказ «manual-критерии
  планки не прочитаны» (закрыто на отказ по решению гейта SPEC №1);
  выход — `reject` либо починка ссылки документов.
- Гейты, лимиты, инварианты не ослаблены: проверка добавлена первой, все
  прежние проверки `approve` и их порядок после неё не меняются;
  `_plank_sources` для прежних вызывающих — то же поведение (ключ
  `strict` по умолчанию выключен).
- Тесты: утверждения и вызовы `approve` существующих тестов не менялись
  (AC-22 сверяет синтаксические деревья); подмена в подготовке стендов
  снимает с них только новую проверку — её держат тесты задачи.
  `tests/test_invariants.py` не тронут.
- Откат — revert merge-коммита задачи: модуль новый, правки fsm/artel —
  по одной точке.

## Риски
- Подмена в setUp песочницы файла действует и на тесты файла вне перечней
  (они вызывали `approve` без новой проверки и до задачи) — их поведение
  прежнее.
- `head_chain` ограничен `--max-count=100`: цепочка из более чем 100
  слияний подряд обрежется — отметка по совсем старому sha не засчитается
  (безопасная сторона: отказ, не пропуск).
- Принятый SPEC риск: merge-коммит с правкой кода отметку не снимает.

## Предложения системе
- Гейт формы (`advance_gates/test_form.py`) судит изменённую функцию
  целиком: строка подмены в `setUp` с давним `random.randrange` без зерна
  делает её нарушителем — правило случайного входа стоит применять к
  добавленным строкам, а не ко всему телу изменённой функции; и проверку
  формы стоит выставить командой для developer (как `preflight` у
  test_author), чтобы не узнавать о ней отказом advance.
- `_plank_sources` молча глотает неответ `ls_tree` и непрочитанный файл
  планки и для автогейта (`fsm_autogate.py` условие «а»): там это
  превращается в «каталог пуст», а не в «не прочитан» — стоит перевести
  автогейт на `strict=True` отдельной задачей.
- В PATH шага роли нет `ls`/`cat` (zsh `command not found`) — разведка
  уходит в `python3 -c`; стоит назвать это в миссии или добавить утилиты в
  PATH роли (`runner.role_env`).
