# Записка spec_auditor (01M937CKM7PQARC36DT4VAC25E)

## Выяснено
- Круг 2 (SPEC sha 40fb2525…): О-1…О-9 первого круга закрыты по существу.
- Главная новая находка: `tests/test_01m5n8asj63zkf3m9etc7a3p5v_plank_layout_names.py::PrivateAccessScanTest::test_ac6_no_pult_module_reaches_private_acceptance_names` запрещает обращения к `acceptance._*` из любого модуля orchestrator/ (EXCEPTIONS только `_last_full_suite_metrics`). SPEC требует `acceptance._pytest_command` и `_place_env` (SPEC.md:169), зона — только measure.py. Опыт: `private_accesses` на таком исходнике даёт `[(3,'_pytest_command'),(4,'_place_env')]`. Публичные двойники есть: `acceptance.place_env`, `acceptance.place_command(None, *args)` (= `_pytest_command`), acceptance.py:5733-5747, :144.
- Опыт: `git reset --hard` один возвращает и правку, и удаление отслеживаемого файла → AC-8 не ловит «сброс без clean».
- Опыт: два упрямых pytest-подобных процесса, ждущих поток: снятие по очереди 6,05 с, параллельно 3,06 с → AC-9(г) различает.
- Опыт: непойманный SIGINT → код −2 (SPEC пишет «код 1», мутация всё равно ловится).
- `Job.cost` (поле, по умолчанию 0) и «цена задания = сумма цен тестов + 8» — два определения; AC-1 не задаёт cost.
- Вердикт concerns, отклонения в SPEC-AUDIT.md.

## Не сработало
- `cd` в составной команде и `$VAR`/цикл for в Bash отклоняются; опыты — `python3 -c` с os.chdir внутри.

## Где остановился
- SPEC-AUDIT.md записан, guard прогнан.

## Чего не хватило
- Перечня тестов-сканеров исходников orchestrator/ (кто что запрещает) — нашёл через поиск `rglob("*.py")` в tests/.
