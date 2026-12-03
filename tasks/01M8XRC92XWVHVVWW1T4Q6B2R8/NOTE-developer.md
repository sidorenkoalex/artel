# Записка developer

## Выяснено
- Тесты критериев — tests/test_test_lint.py (AC-1..AC-4 ч.1) и tests/test_test_form.py (AC-4 ч.2, AC-5), залочены, зелёные; acceptance_tests/ нет (plank-run: «планки нет»).
- Правило — test_lint.suite_subject_findings: _SuiteModule (разбор модуля один раз) + _SuiteScope на функцию; отбор по базе — общий _changed_functions (им же random_input_findings).
- Помощники получили параметры с прежним умолчанием: _mentions_file/_rooted(owner), _is_child_literal/_carries_child(pytest_only).
- Замер по tests/ базы: 19 находок, все — настоящие тесты о тестах, ложных нет (таблица в PLAN).
- Свой тест: tests/test_test_lint_suite_forms.py (мутация проверена).

## Не сработало
- Первая версия: модульные связывания считались на каждую функцию — замер по tests/ не укладывался в 2 мин; вынесено в _SuiteModule.
- Длинный heredoc в Bash роли — «Parser aborted»; перенаправление в путь с $VAR — отказ.

## Где остановился
- Всё сделано, PLAN status: ready, приложение skills проверено git apply --check.

## Чего не хватило
- Ничего существенного.
