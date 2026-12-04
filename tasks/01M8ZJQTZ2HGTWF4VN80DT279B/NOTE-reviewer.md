# NOTE reviewer, итерация 1

## Выяснено
- Планки в refs/artifacts нет (plank-run: «нет файлов test_*.py») — тесты задачи только в tests/test_tests_writing.py (коммит test_author 96691c5; разработчик его не трогал).
- 10 файлов задачи (перечень PLAN) — 144 passed, 45 subtests, 7.5 мин.
- preflight: условие `is_artel(target) and not row["is_canary"]` совпадает с test_form.applies (target из той же строки, тот же дефолт).

## Не сработало
- plank-run (планки нет).

## Где остановился
- Готово: две временные мутации пойманы (AC-4 external, AC-3 both kinds), код возвращён; REVIEW.md iteration 1 — approved, реестр пуст.

## Чего не хватило
- Ничего существенного.
