# Записка spec_auditor

## Выяснено
- Круг 2 (spec_sha 8a112a0c). Решения 1–6 Оператора перенесены в SPEC: AC-4 успешный путь + код 2; AC-5 — четыре метода WorkflowErrorsTest; AC-12 + branch_status; AC-11 + отказ; 5г отказ при частях в чужом suite; AC-3 попытка 10, AC-2 errors, --root «.».
- Адреса ci.py/forge.py/plan_appendix_ci.py прежние (ci.py:818, :1145, :1341, :1404; forge.py:410, :542, :839).
- plan_appendix_ci.main игнорирует аргументы (:459) — AC-5 красен поведенчески.
- parse_junit_times принимает ZIP (forge.py:716 _junit_xml) — AC-4 «на его содержимом» требует обёртки в архив.
- AC-12: _commit_workflow_runs (ci.py:641) зовёт настоящий gh, если у проверок есть check_suite.id/details_url — подменены только head_sha и check_runs.
- AC-4 код 2: argparse бросает SystemExit(2), а поверхность — main -> int; форма не задана.
- Мандата (ANSWER-n) по-прежнему нет — главное отклонение; вердикт concerns.

## Не сработало
- Составные команды Bash (`;`) требуют подтверждения — по одной команде.

## Где остановился
- SPEC-AUDIT.md сдан (круг 2): status ready, verdict concerns, guard — ок. Шаг завершён.

## Чего не хватило
- Пакета OPERATOR-CR1-ci-split.md (форма ci.yml частей) — снова нет в каталоге документов.
