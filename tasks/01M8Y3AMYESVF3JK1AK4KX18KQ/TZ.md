---
task: 01M8Y3AMYESVF3JK1AK4KX18KQ
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: итог задания CI принимается для дерева с приложениями PLAN в режиме full_suite ci

# ТЗ: итог задания CI принимается для дерева с приложениями PLAN и в режиме `full_suite: ci`

Источник: задача пульта 01M8XRC92XWVHVVWW1T4Q6B2R8 (CR-4) с приложениями PLAN к защищённым скилам не проходит автогейт приёмки и `approve` на `acceptance` 03.12: «полный набор tests/ не проверен — итог неизвестен: итог задания CI Синтаксис и тесты оркестратора не принят: дерево гейта отличается от дерева головного коммита [с приложениями PLAN: …]»; подсказка «повтори, когда машина освободится» ложная — локального прогона в режиме `ci` нет.

Факты (сверено на пине 182b6161):
1. Запись пульта — компонент `default` с `full_suite: ci` (`targets.yaml:64`, коммит Оператора a9909ccc).
2. `orchestrator/acceptance.py:5306` (`_acceptance_suite_run`) в режиме `ci`/`both` идёт в `_ci_job_suite_run` → `_ci_job_run` (`orchestrator/acceptance.py:5557`).
3. `_ci_job_run` зовёт `_ci_result_conditions` (`orchestrator/acceptance.py:5570`) без `appendix_refusal`, поэтому дерево гейта с наложенными приложениями PLAN всегда даёт причину `TREE_DIFFERS` (`orchestrator/acceptance.py:5368`).
4. Путь режима `local` (`orchestrator/acceptance.py:5316`) передаёт `appendix_refusal=lambda head: _appendix_ci_refusal(conn, task_id, repo, head, base)` — CI доказывает наложение тех же приложений (SPEC 01M6TRKY1A41QSZMCXY9TKYXG7, требование 3, условия 3а–3з), и итог принимается с основанием `CI_BASIS_APPENDICES`.
5. `orchestrator/fsm.py:1696` на исходе `FULL_SUITE_NOT_STARTED` печатает «повтори, когда машина освободится» — текст для замка полных прогонов, а не для непринятого итога CI.

Требуется:
1. `_ci_job_run` передаёт в `_ci_result_conditions` ту же проверку доказательства приложений, что режим `local`: `appendix_refusal=lambda head: _appendix_ci_refusal(conn, task_id, repo, head, <база записи>)`. Доказано — итог задания CI принимается, к записи добавляется основание `CI_BASIS_APPENDICES`; не доказано — прежний исход «неизвестно» с причиной проверки.
2. Остальное не меняется: условия 3а–3з, режим `local`, режим `both` (локальный прогон как прежде), гейт мержа.

Критерии:
- AC-1. Режим `ci`, дерево гейта с приложениями, доказательство CI есть (подмена `_appendix_ci_refusal` → `""`, подмена `ci.job_full_suite` → зелёный итог): `acceptance_suite` даёт зелёный исход, запись несёт основание приложений. Ловит мутацию: `_ci_job_run` без `appendix_refusal`.
- AC-2. Тот же стенд, доказательства нет (`_appendix_ci_refusal` → непустая причина): исход «не начат», в тексте — эта причина. Ловит мутацию: дерево с приложениями принимается без доказательства.
- AC-3. Деревья равны: поведение прежнее (`_appendix_ci_refusal` не вызывается). Ловит мутацию: проверка зовётся всегда.

Зоны: orchestrator/acceptance.py, tests/test_01m6trky1a41qszmcxy9tkyxg7_ci_result.py, tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py.
Не входит: targets.yaml, `orchestrator/fsm.py` (подсказка «повтори, когда машина освободится» при непринятом итоге CI — отдельно: файл в зоне задачи 01M8Y1F3), условия 3а–3з, гейт мержа, ci.yml.

Рамка: $40.
