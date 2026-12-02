# Записка developer — 01M8WA2G09V3WKKBXRDYHH2FZS

## Выяснено
- Реализация: `orchestrator/artifact_branch.py` — PUSH_REASON_HOOK, PUSH_HOOK_ADVICE, classify_push_failure (+ псевдоним), hook_refusal_text, repeated_hook_refusal, journal_push_outcome. `orchestrator/auto.py` — `_hook_refusal_stop`, вызов сразу после проверки stop.
- Ревью итерация 1 закрыта: R1-F1 — новый долгоживущий `tests/test_auto.py::test_auto_stops_on_second_hook_refusal` (light_transition, без импорта artifact_branch/gitcmd, литералы журнала; случаи in_dev-2-1, in_dev-0-2, verifying-1-0), мутации проверены — красный на каждой. R1-F2 — импорт auto.py переразбит. Реестр REVIEW размечен fixed.
- Проверки guard для файла тестов можно звать прямо из python: `guard.test_functions_without_mutation_claim`, `lint_errors_from_files`, `pytest_style_errors_from_files`, `network_address_errors_from_files`, `long_lived_errors_from_files` — все пусто.

## Не сработало
- `pytest -n 4` в шаге роли падает (node down) — гонять последовательно.
- Шелл-функции, циклы с `$var` и `&&`-цепочки с cp/sed в Bash отклоняются — мутации делал через Edit.

## Где остановился
- Шаг завершён, PLAN ready; код не закоммичен (закоммитит пульт). Карта регенерирована.

## Чего не хватило
- Знания о сторожевом тесте AC-7 (tests/test_01m3xtfjcc5tg63fhw907gqm4d_launch_hint.py): любая строка «artel.py auto/run <id>» вне cycle_hint запрещена.
