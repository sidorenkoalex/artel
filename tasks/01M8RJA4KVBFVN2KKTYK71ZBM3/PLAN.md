---
task: 01M8RJA4KVBFVN2KKTYK71ZBM3
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: гейт формы и сетевых адресов на гейте мержа; снятие постоянных тестов о тестах

## Подход
Одна функция в `orchestrator/fsm_merge_gate.py` — публичная
`test_form_diff_gate(conn, task_id, state) -> bool` (ANSWER-2 п.1, вариант В;
долгоживущий файл задачи зовёт публичное имя) и закрытое имя-ссылка
`_test_form_diff_gate = test_form_diff_gate`: тело гейта зовёт закрытое имя
глобальным поиском модуля, поэтому подмена
`(fsm_merge_gate, "_test_form_diff_gate", False)` в
`tests/test_full_suite_reuse.py` работает (ANSWER-2 п.1).

Функция берёт строку задачи из базы (`store.get_task`) и прогоняет цепочкой
`_run_gates` два гейта перехода — `tests_writing._network_address_gate`, затем
`test_form.form_gate` — каждый в обёртке: сбой git (действие гейта
оканчивается на «— git не ответил») превращается в `GateRefusal` с действием
`FORM_GIT_REFUSAL_ACTION` («approve отклонён: проверка формы невозможна: git
не ответил»), деталью гейта и пустой подсказкой; находка — та же
`GateRefusal` гейта с пустой подсказкой (совет `advance` не печатается).
Журнал пишет только каркас — одна запись на отказ. После отказа: сбой git —
печать строки с действием, `True`, задача остаётся в `merge_gate`; находка —
`store.set_state(... "escalated", expected_state=state, detail="<действие>:
<деталь>")`, `True`; `escalated_from` не ставится — возврат по умолчанию в
`in_dev` (`orchestrator/fsm.py:1877`), как у `_test_integrity_diff_gate`.
Область (артель, не канарейка) решают сами гейты — копий правил, разбора
диффа и условий нет.

Вызов в `_cmd_approve_merge_gate` — сразу за `_test_integrity_diff_gate` и до
`_ensure_branch_head_published`; `_approve_for_project_people` не тронут.

Снятия требования 5 и правки требования 6 — дословно по перечню мандата.
Правка `setUp` в `tests/test_merge_gate_ci_wait.py` — помощник модуля
`_init_task_clone(branch)`: в клоне артели песочницы
(`repo_context.clone_path(config.DEFAULT_TARGET)`) `git init` на `main`,
пустой коммит и ветка задачи — дифф `tests/` пуст, обе проверки проходят по
настоящему git, без подмены новой проверки.

## Шаги
1. `orchestrator/fsm_merge_gate.py`: `FORM_GIT_REFUSAL_ACTION`,
   `test_form_diff_gate` + `_test_form_diff_gate`, вызов в теле гейта,
   строка композиции в докстринге тела. Проверка — долгоживущие файлы задачи
   `tests/test_01m8rja4kvbfvn2kktyk71zbm3_form_gate_merge.py` (AC-1…AC-5) и
   `..._merge_route.py` (AC-6): 13 passed.
2. Требование 5: из `tests/test_01m5mvsp9yw0dya4yq1ksg0ahf_test_lint.py` удалены
   `test_ac8_exceptions_list_not_read`, `exception_keys`, импорт `Path`; в
   `tests/test_01m4jn2edqp8q3wvyk0ts95zvc_network_address.py` удалены
   `invariant_catches`, импорты `test_invariants`, `config`, `tempfile`,
   `Path`, `mock`, сверка инварианта в `test_ac6`/`test_ac7` (проверка guard
   против ожидания осталась), докстринги исправлены; файлы
   `tests/test_01m4x4wfb01a18x6srs0jf3g2y_delivery_preserved.py`,
   `tests/test_01m70ryn0gmsvjrfk5y96n8mwp_wait_lock_clock.py` удалены; удалён
   `Ac18BanPlacesTest::test_ac18_preflight_sentinel_green_unchanged`; из
   `KillDispatchReasonTest::test_ac16_reason_kwarg_only_with_the_flag` убран
   прогон `KillDispatchYesFlagTest` (сверка вызовов диспетчера осталась),
   докстринг исправлен.
3. Требование 6: помощник `_init_task_clone` и его вызов в `setUp`
   `MovedMainRetryInCycleTest`, новый `setUp` `FreshPathDefersToWaitLoopTest`;
   подмена `(fsm_merge_gate, "_test_form_diff_gate", False)` в перечне
   `MergeGateFreshSuiteTest::test_fresh_flag_reaches_appendix_suite_through_cycle`.
4. Требование 7: приложение ниже; `git apply --check` на чистом дереве ветки —
   применяется (проверено).
5. Требование 8: `python3 scripts/codebase_map.py`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 1 |
| 4 | 1 |
| 5 | 2 |
| 6 | 3 |
| 7 | 4 |
| 8 | 5 |
| 9 | 1 (долгоживущие файлы test_author; новых тестов разработчика не потребовалось — свойства AC-1…AC-6 покрыты ими, AC-7…AC-9 — планкой) |

## Влияние на систему
- Гейт мержа артели получает два fail-closed отказа: находка формы/адреса —
  эскалация, сбой git — отказ без эскалации (задача остаётся на гейте).
  Защита только добавляется; прежние гейты мержа, их порядок и тексты не
  меняются. `GateWiringTest` (порядок «защищённые пути — неослабление —
  слияние») держится местом вызова.
- Существующие тесты, проходящие тело гейта мержа артели с подменённым git,
  могли бы краснеть от новой проверки; прогнаны файлы, подменяющие шаги
  тела (`tests/test_test_integrity_gate.py`, `test_plan_appendix.py`,
  `test_01m45fk56dwmnbrka1vwm12h19_merge_gate.py`, `test_full_suite_reuse.py`,
  `test_merge_gate_ci_wait.py`, `test_artifact_ref_sync.py`,
  `test_long_lived_transitions.py`, `test_protected_paths_gate.py`,
  `test_report_outcome_module.py`, `test_task_component_places.py`,
  `test_01m44ep0d47f498tee08mngbyt_merge_gate_merge_after.py`,
  `test_01m443hv9sjyvyqthjsq87qv68_merge_gate_applied.py`,
  `test_01m3sf7dpfgez7vyeggxgtx49e_main_ci.py`,
  `test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py`) — все зелёные (120 + 137
  passed, плюс 21 в `test_merge_gate_ci_wait.py`); планка `plank-run` — 16
  passed; правила формы и сетевых адресов на изменённых файлах `tests/` против
  базы — находок нет. Полный набор — CI и гейт приёмки.
- Снятые тесты — только по мандату Оператора (перечень требования 5); свойства
  остаются у исполняемых настоящих тестов и у гейта мержа.
- Откат — revert коммита задачи.

## Риски
- `MovedMainRetryInCycleTest::test_persistently_moved_main_exits_by_ceiling_with_real_wait_loop`
  теперь ~22 с вместо <1 с: 40 заходов тела гейта, в каждом настоящий git
  двух гейтов. В пределе 120 с; утверждения не тронуты.
- Детали эскалации находки начинаются с действия гейта перехода
  («переход отклонён: …») — так требует требование 3 / AC-3 (действие и деталь
  гейта в детали эскалации).

## Приложение 1: skills/coding-standards.md (требование 7)

```diff
diff --git a/skills/coding-standards.md b/skills/coding-standards.md
index 9c5c8d2e2..5667984bb 100644
--- a/skills/coding-standards.md
+++ b/skills/coding-standards.md
@@ -79,9 +79,7 @@ PLAN вправе один раз, при первой сдаче, поднят
   правило. Функции, которой пауза или чтение живого документа нужны по
   существу, выход один — помощник `tests/sandbox.py`: пауза — например
   `wait_processes_gone`, `patch_sleep`; чтение живого документа, который
-  сам предмет теста, — помощником `tests/sandbox.py`. Перечень исключений
-  обхода дерева (`_EXCEPTIONS` в `tests/test_invariants.py`) гейт не
-  читает.
+  сам предмет теста, — помощником `tests/sandbox.py`.
 - Долгоживущие файлы задачи (`tests/test_<id задачи в нижнем
   регистре>_*.py`, их пишет test_author, ADR-0020) зафиксированы
   перечнем сумм так же, как приёмочные тесты: не правь их, расхождение с
```

## Предложения системе
- Окружение шага роли: в Bash нет `ls`/`cat` (zsh: command not found) — роль
  тратит вызовы на обход; стоит либо вернуть coreutils в PATH роли, либо
  назвать это в миссии.
- `pytest -n` (xdist) в шаге роли падает «node down» — разработчику нечем
  ускорить прогон затронутых модулей; стоит назвать это в скиле.
