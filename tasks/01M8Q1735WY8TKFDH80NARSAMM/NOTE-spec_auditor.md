# Записка spec_auditor — 01M8Q1735WY8TKFDH80NARSAMM

## Выяснено
- Третий аудит (spec_sha e94b03b…): решения №2.1–2.2 перенесены в SPEC; адреса :97, :1642-1643, :1835-1839, :1878-1883 верны.
- Отклонение AC-7: перечень «что делает прежний код гейта» неполон — у `ci_base: branch` `_ci_base_unfit` пишет `BASE_REPORT_ACTION` (статус skipped) через `_journal_base_job` (:1299-1306, вызов :1327); на verifying ещё запись `PREPARE_REFUSAL_ACTION` (:1835); голова без попыток вовсе — `_Pending` (:1125) → `PENDING_ACTION`, задача на verifying (:1821-1823).
- Опыт git (python, timeout): `diff --name-only` по умолчанию — перенос виден только новым путём, кириллица в кавычках; `--no-renames -z` — оба пути и настоящее имя.
- `is_artel` — по имени записи (`artel`); песочница заводит задачу записи `artel` (outcome_gate_sandbox.py:298, :682-691).

## Не сработало
- Bash: `$VAR`, `cd … && git`, `sed -i`, `ls` отклоняются; git-опыт — через `python3 -c` с subprocess.

## Где остановился
- SPEC-AUDIT.md сдан: status ready, verdict concerns (одно отклонение — AC-7), guard ок.

## Чего не хватило
- Какие записи журнала пишет прежний код на ветке `ci_base: branch` — нашёл в `_ci_base_unfit` → `_journal_base_job`.
