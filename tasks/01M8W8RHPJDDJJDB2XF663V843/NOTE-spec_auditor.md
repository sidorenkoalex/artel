# Записка spec_auditor — 01M8W8RHPJDDJJDB2XF663V843 (аудит 2, SPEC 62a27fcf)

## Выяснено
- Ссылки SPEC сверены: mutation_run.py:380-395, :398-400 (`_command`), :515-519, :563, :926; suite_run.py:333-361; project_profile.py:547-557; acceptance.py:4272-4276; targets.py:104, :110, :114, :1681-1688; repo_context.py:189-190 — верны.
- Решения Оператора 1–3 перенесены в SPEC (требование 1, 2; AC-1, AC-3).
- Пустые значения: `select`, `report_args` — вид list0 (targets.py:143-144, :2009-2015), пустой список годен; `tools: {}` годно (:1876-1883); `install` у test_profile — list0 (:67), в песочнице 01m5npk `install: []` у КАЖДОЙ записи (тест:102). SPEC «не задано ни одно из полей» не говорит, считается ли пустое значение заданным → реализация «ключ есть — отказ» роняет AC-2/существующие тесты, если её применить к test_profile. Отклонение concerns.
- compose: AC-3 без случая compose, но запись compose всегда несёт workdir (targets.py:1389) — отказ дублирован; замечание, не отклонение.

## Где остановился
- SPEC-AUDIT.md: verdict concerns.

## Чего не хватило
- Виды полей компонента — targets.COMPONENT_FIELDS (:136) и _profile_value_error (:2009).
