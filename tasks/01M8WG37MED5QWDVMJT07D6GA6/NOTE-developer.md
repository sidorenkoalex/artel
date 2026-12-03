# Записка developer

## Выяснено
- Итерация ревью 1 закрыта в коде прошлым шагом: R1-F1 (forge.suite_job_seconds — `_run_seconds(attempt)` первым), R1-F2 (ci_suite_parts.main — `--part` до команды; `_check_publication` ловит OSError/UnicodeDecodeError → 1).
- Отказ advance «код вне тестовых функций»: tests/test_forge.py и tests/test_ci_suite_parts.py (и test_ci.py, test_plan_appendix_ci.py) — общие файлы задачи (orchestrator/advance_gates/module_code.py): добавлять в них функции вне перечня нельзя.
- Этот шаг: обе свои функции перенесены в новые файлы tests/test_forge_suite_job_seconds.py и tests/test_ci_suite_parts_main.py (tests/ — COMMON_ZONES); общие файлы возвращены к содержимому лока (diff против HEAD~1 пуст). Мутация forge (снят отказ незавершённой попытки) — новый тест красный. Планка 6 passed, карта перегенерирована, REVIEW-реестр обновлён путями.

## Не сработало
- В Bash шага нет `cat`/`ls`; `$VAR` в командах требует подтверждения — писать полные пути.

## Где остановился
- PLAN.md status: ready, guard ок. Ждёт advance/ревью итерации 2.

## Чего не хватило
- Правило «свои тесты — только в новом файле, не в общем файле задачи» нет в скиле; узнал отказом гейта module_code.
