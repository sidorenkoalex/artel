# Записка developer

## Выяснено
- Тесты критериев — tests/test_test_lint.py (AC-1..AC-4 ч.1) и tests/test_test_form.py (AC-4 ч.2, AC-5), залочены, зелёные; acceptance_tests/ нет.
- Правило — test_lint.suite_subject_findings: _SuiteModule + _SuiteScope; отбор по базе — общий _changed_functions.
- Итерация ревью 1 закрыта: R1-F1 — образец QUIET_CHILD_ARTEL дополнен "suite-run", "tests/test_other.py"; мутация (снят pytest_only=True на test_lint.py:1147) краснит quiet-child-artel, код возвращён. R1-F2 — замер по a42d71d: 20 находок, строка …01m8xxa5…:136 — «известная ложная находка».
- Реестр в REVIEW.md размечен fixed; 130 passed по 8 затронутым файлам; карта регенерирована (только built_at_sha).

## Не сработало
- Длинный heredoc и цепочки через `;` в Bash роли — отказ/запрос подтверждения; правки-мутации делаются Edit.

## Где остановился
- PLAN status: ready, раздел «Ответ на ревью (итерация 1)» добавлен.

## Чего не хватило
- Ничего существенного.
