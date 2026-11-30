---
task: 01M8Q27WA37FW8M8V5B8PPRDKK
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: гейт формы тестов на переходе in_dev → verifying

## Фаза A: план
- Таблица покрытия полна: требования 1–9 → шаги 1–5; шаги — единицы размера MR.
- Подход по образцу `_network_address_gate` (`orchestrator/advance_gates/tests_writing.py:214-259`):
  та же проверка канарейки/`repo_context.is_artel`, тот же `git_hint`, явный `repo=`.
- Приложения 1 и 2 (требования 8, 9) — по тексту сверены с SPEC: п.8 — оба пункта
  (`coding-standards.md` раздел «Тесты», `review-checklist.md` п.3 с пунктом про
  `tests/sandbox.py`); п.9 — `templates/SPEC.md` (фраза + строка образца),
  `spec-authoring.md` (абзац, три пункта, «Такой критерий — малый», «Критерий
  подключения — средний…», «размер — по ресурсам…», «строки размера»),
  `spec-audit.md` (строка размера и обоснование большого), `review-checklist.md`
  (замечание о тяжести и заголовок абзаца); ссылки на раздел переименованы в
  «Поверхность решения (ADR-0032)» во всех трёх местах. Лишних правок нет.
  `git apply --check` сам не повторял — заявлено в PLAN.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `test_form.py::form_gate`: канарейка и не-артель — `None` до git; `diff_base`/`diff_name_status(base, branch, "tests", repo=)`/`show(..., repo=)`; `_in_scope` по пути головы — удаление (`head_path=None`) и не-`tests/**/*.py` не читаются; без находок — `None`, журнал не пишется |
| 2 | OK | Пары — `test_integrity._pair` (R: база по старому пути; A/C: базы нет; D: головы нет); «изменена» решает guard через `lint_base` — своего разбора нет |
| 3 | OK | `form_findings` зовёт `guard.lint_errors_from_files` (кроме ровно `tests/sandbox.py`) и `guard.pytest_style_errors_from_files` с `lint_base`, без `sandbox_sources`; голова без разбора — находка с `exc.msg` и строкой; `guard` — атрибутом модуля, подмены действуют (AC-3 зелёный) |
| 4 | OK | `FORM_REFUSAL_ACTION`, `detail` — все находки через «; » с числом, `hint` — способы исправления, эскалация для залоченного файла, `artel.py advance <id>` |
| 5 | OK | Каждый сбой (`diff_base`, `diff_name_status`, `show` головы/базы) — `FORM_GIT_REFUSAL_ACTION` с путём/запросом; обе константы в модуле и в `REFUSAL_CLASSES` с верными классами |
| 6 | OK | `fsm_advance.py:876-880` — сразу за `_test_integrity_gate_refuses`, перед `_outcome_integrity_gate_refuses`; прежние гейты не тронуты (планка AC-8, 4 сценария — зелёная) |
| 7 | OK | `scripts/guard.py`, `orchestrator/test_lint.py`, прочие гейты в diff отсутствуют |
| 8 | OK | Приложение 1 PLAN (защищённые пути — Оператору) |
| 9 | OK | Приложение 2 PLAN |

## Замечания
Замечаний уровня blocker/major/minor нет.

Наблюдения (не замечания):
- Литералы действий повторены в `refusal_classes.py:86-87` и `test_form.py:22-23` — так же
  устроены соседние гейты (`MUTATION_CLAIM_GIT_REFUSAL_ACTION`); расхождение ловит
  `test_ac7_form_actions_are_module_constants_in_refusal_classes`.
- Место гейта в цепочке после мержа держит только планка (AC-8) — принятый остаток по
  ANSWER-1 п.3, не замечание.
- Своих тестов в `tests/` разработчик не добавил: все свойства требований 1–7 держат
  долгоживущие файлы задачи `tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_{rules,gate}.py`;
  повторов нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_rules.py tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py tests/test_network_address_gate.py tests/test_refusal_classes.py tests/test_test_integrity_gate.py tests/test_mutation_claim_gate.py tests/test_fsm_advance_gate_smoke.py` — 99 passed, 19 subtests passed (26 с).
- `artel.py plank-run 01M8Q27WA37FW8M8V5B8PPRDKK` — `test_ac4_run_gates.py`, `test_ac8_transition.py`: 2 passed, код выхода pytest 0.
- Сверены сигнатуры чтением: `test_integrity._pair` (`test_integrity.py:257-273`), `gitcmd.diff_name_status/diff_base/show` (`gitcmd.py:1936, 2005, 2095`), `store.task_target` (`store.py:1188`), `guard.lint_errors_from_files`/`pytest_style_errors_from_files` (`guard.py:4648, 5084`) — вызовы гейта им соответствуют.
- Временные мутации (`SANDBOX_HELPERS`, `_in_scope`) запустить не удалось: правка файла и подключаемый плагин pytest отклонены правами шага, `pytest.main` из `python -c` отклонён сторожем роли как полный прогон.

## Предложения системе
- Приём «временная мутация» из review-checklist в шаге ревьювера на практике недоступен: правка кода (sed/cp) и запуск pytest с плагином мутации из `/tmp` требуют подтверждения, а `pytest.main` в `python -c` сторож роли принимает за полный прогон набора. Нужна команда пульта (например `artel.py mutate-run <id> <файл> <подмена>`) или явное разрешение.
