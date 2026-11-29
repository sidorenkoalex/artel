# Записка spec_auditor

## Выяснено
- Номера строк SPEC в acceptance.py (1813-1843, 1839, 1915, 1971, 2004-2013, 1823-1826) и project_checks.py:748 совпадают с кодом.
- tests/test_01m6tr3q3sqss1znga4t7v39rw_role_requests.py: compose-проект с no_paths: [] (:84), шаблон deploy/env.template (:97); test_ac2 (:950) требует docker run от исполнителя — после требования 1 краснеет; файла нет ни в мандате, ни в зонах.
- test_doctor_compose_stands.py (только check_compose_stands) и role_env_compose.py (только role_env) от требований 1–2 не краснеют — утверждение SPEC ложно, мандат безвреден.
- _compose_config_refusal не ограничивает environment/env_file — compose_file (незащищённый) даёт тот же обход.
- Ключ итога (acceptance.py:4342-4345) не меняется от нового правила — сохранённые до мержа итоги переиспользуются.
- AC-5 не ловит проверку только в ветке docker is None.

## Не сработало
- grep с `cd ... &&` и `$VAR`, ls — отклоняются песочницей; нужны абсолютные пути без переменных.

## Где остановился
- SPEC-AUDIT.md записан (verdict concerns, status ready), guard ок.

## Чего не хватило
- Списка тестов, гоняющих раннер compose через исполнителя запросов (role_requests), — нашёл grep'ом по compose_service в tests/.
