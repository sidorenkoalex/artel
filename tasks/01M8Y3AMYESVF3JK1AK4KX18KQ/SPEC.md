---
task: 01M8Y3AMYESVF3JK1AK4KX18KQ
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/acceptance.py, tests/test_01m6trky1a41qszmcxy9tkyxg7_ci_result.py, tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py
budget_usd: 25
---

# SPEC: итог задания CI принимается для дерева с приложениями PLAN в режиме `full_suite: ci`

## Контекст
Запись пульта — компонент `default` с `full_suite: ci` (`targets.yaml:64`).
В этом режиме `orchestrator/acceptance.py::_acceptance_suite_run`
(строка 5307) уходит в `_ci_job_suite_run` → `_ci_job_run` (строка 5557),
а тот зовёт `_ci_result_conditions` (строка 5570) без `appendix_refusal`.
Поэтому дерево гейта с наложенными приложениями PLAN всегда даёт причину
`TREE_DIFFERS` (строка 5368), и итог задания CI не принимается — даже когда
CI доказал наложение тех же приложений. Задача 01M8XRC92XWVHVVWW1T4Q6B2R8 с
приложениями PLAN к защищённым скилам 03.12 не прошла из-за этого ни
автогейт приёмки, ни `approve` на `acceptance`. Режим `local` (строки
5316–5320) уже передаёт `appendix_refusal=lambda head:
_appendix_ci_refusal(conn, task_id, repo, head, base)` (SPEC
01M6TRKY1A41QSZMCXY9TKYXG7, требование 3, условия 3а–3з) и принимает итог
с основанием `CI_BASIS_APPENDICES`.

## Требования
1. `_ci_job_run` передаёт в `_ci_result_conditions` ту же проверку
   доказательства приложений, что и режим `local`:
   `appendix_refusal=lambda head: _appendix_ci_refusal(conn, task_id, repo,
   head, <база записи>)`. База записи — то же значение, что `_ci_job_run`
   уже передаёт в `_ci_result_conditions` базой:
   `entry.get("base") or config.MAIN_BRANCH`.
2. Когда дерево гейта отличается от дерева головы и доказательство есть
   (`_appendix_ci_refusal` вернула пустую строку), итог задания CI
   принимается: исход определяется `ci.job_full_suite`, а к записи
   добавляется основание `CI_BASIS_APPENDICES`.
3. Когда доказательства нет (`_appendix_ci_refusal` вернула непустую
   причину), исход прежний — «неизвестно» (`FULL_SUITE_NOT_STARTED`) с
   этой причиной в тексте.
4. Когда деревья равны, поведение прежнее: `_appendix_ci_refusal` не
   вызывается.
5. Всё остальное не меняется: условия 3а–3з, режим `local`, режим `both`
   (локальный прогон идёт как прежде), гейт мержа.

## Критерии приёмки
Все три критерия проверяются через публичную `acceptance_suite` в режиме
`full_suite: ci`, на временном стенде (временный репозиторий и подменённая
запись проекта, не настоящий репозиторий пульта). Подменяются
`acceptance._appendix_ci_refusal` и `ci.job_full_suite`; дерево гейта
делается отличным от дерева головы (AC-1, AC-2) или равным ему (AC-3).

AC-1. Режим `ci`, дерево гейта с приложениями отличается от дерева
головы, доказательство CI есть: `_appendix_ci_refusal` подменена так,
что возвращает `""`, а `ci.job_full_suite` — зелёный итог. Тогда
`acceptance_suite` даёт зелёный исход (`green` истинно, исход
`FULL_SUITE_GREEN`), а текст записи (`detail`) содержит основание
`CI_BASIS_APPENDICES` («для дерева с приложениями PLAN»). Ловит мутацию:
`_ci_job_run` вызывает `_ci_result_conditions` без `appendix_refusal`.
Поверхность решения: orchestrator.acceptance.acceptance_suite(conn, root, task_id, branch, repo, actor="…") -> FullSuiteRun(green, outcome, digest, log_path, detail)

AC-2. Тот же стенд, но доказательства нет: `_appendix_ci_refusal`
возвращает непустую причину. Тогда `acceptance_suite` даёт исход «не
начат» (`green` ложно, исход `FULL_SUITE_NOT_STARTED`), и в тексте исхода
есть эта причина. Ловит мутацию: дерево с приложениями принимается без
доказательства.
Поверхность решения: orchestrator.acceptance.acceptance_suite(conn, root, task_id, branch, repo, actor="…") -> FullSuiteRun(green, outcome, digest, log_path, detail)

AC-3. Режим `ci`, дерево гейта равно дереву головы: поведение прежнее —
при зелёном `ci.job_full_suite` исход зелёный, в записи нет основания
`CI_BASIS_APPENDICES`, а подменённая `_appendix_ci_refusal` не вызывается
ни разу. Ловит мутацию: проверка доказательства зовётся всегда.
Поверхность решения: orchestrator.acceptance.acceptance_suite(conn, root, task_id, branch, repo, actor="…") -> FullSuiteRun(green, outcome, digest, log_path, detail)

## Зелёный с рождения
AC-3 — на базе `_ci_job_run` не передаёт `appendix_refusal`, поэтому
`_appendix_ci_refusal` в режиме `ci` не вызывается вообще; при равных
деревьях итог зелёного `ci.job_full_suite` принимается без основания
приложений. Критерий держит это поведение после правки.

## Не входит
- `targets.yaml`.
- `orchestrator/fsm.py`: подсказка «повтори, когда машина освободится» при
  непринятом итоге CI — отдельная задача (файл в зоне задачи 01M8Y1F3).
- Условия 3а–3з (`_appendix_ci_refusal` и её проверки) — не меняются.
- Гейт мержа.
- `ci.yml`.
- Режимы `local` и `both` (локальный прогон `both` идёт как прежде) —
  поведение не меняется.

## Материалы
- ТЗ: `tasks/01M8Y3AMYESVF3JK1AK4KX18KQ/TZ.md`.
- `orchestrator/acceptance.py`: `acceptance_suite` (5248),
  `_acceptance_suite_run` (5294), `_ci_result_conditions` (5342),
  `TREE_DIFFERS`/`CI_BASIS_APPENDICES` (5380–5383), `_appendix_ci_refusal`
  (5444), `_ci_job_suite_run` (5526), `_ci_job_run` (5557).
- SPEC 01M6TRKY1A41QSZMCXY9TKYXG7 (требование 3, условия 3а–3з);
  SPEC 01M5XZSKK8GZTECA2KWAFHE029 (итог задания CI).
