# Записка developer

## Выяснено
- Тесты критериев — tests/test_test_lint.py (AC-1..AC-4 ч.1) и tests/test_test_form.py (AC-4 ч.2, AC-5), залочены, зелёные; acceptance_tests/ нет.
- Правило — test_lint.suite_subject_findings: _SuiteModule + _SuiteScope; отбор по базе — общий _changed_functions.
- Замер по tests/ базы: 19 находок, ложных нет (таблица в PLAN).
- Шаг 5 (после обрыва ECONNREFUSED): код не менялся; карта перегенерирована после подтяжки main; 112 passed по затронутым модулям.
- Отказ «AC-n — теста нет в отчёте прогона ветки» (advance_gates/acceptance.py:705) — про отчёт прогона ветки пульта; у задачи нет suite-run (`--wait` отказывает), кодом ветки не чинится.

## Не сработало
- Длинный heredoc в Bash роли — «Parser aborted».

## Где остановился
- PLAN status: ready, раздел «Повторная сдача» добавлен.

## Чего не хватило
- Источника/sha отчёта в тексте отказа «теста нет в отчёте прогона ветки».
