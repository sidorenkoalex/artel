# Записка analyst — 01M8Y3AMYESVF3JK1AK4KX18KQ

## Выяснено
- Факты ТЗ сверены по коду ветки: `orchestrator/acceptance.py` — `_ci_job_run` (5557) зовёт `_ci_result_conditions` (5570) без `appendix_refusal`; режим `local` (5316–5320) передаёт `appendix_refusal=lambda head: _appendix_ci_refusal(conn, task_id, repo, head, base)`; `TREE_DIFFERS` подставляется в 5368; `CI_BASIS_APPENDICES` — константа 5383.
- В `_ci_job_run` база записи уже вычислена: `entry.get("base") or config.MAIN_BRANCH` (5571) — её же отдавать в `_appendix_ci_refusal`.
- Исход «не начат» = `FULL_SUITE_NOT_STARTED` («прогон не начат»), текст причины — `итог задания CI <job> не принят: <причина>`.
- SPEC: 3 AC, поверхность — публичная `acceptance_suite`. AC-3 вынесен в «Зелёный с рождения»: на базе `_appendix_ci_refusal` в режиме `ci` вообще не вызывается.
- budget_usd 25: 3 критерия, 3 файла зоны (рамка ТЗ $40 — это верхняя граница, калибровка даёт ~25).

## Не сработало
- grep с `cd` в составной команде отклонён правилом чтения — читал файл через Read по абсолютному пути.

## Где остановился
- SPEC.md написан со `status: ready`, guard: ок.

## Чего не хватило
- Ничего существенного.
