# Записка test_author

## Выяснено
- Планка (разовые): acceptance_tests/test_ac2_size_code_removed.py (AC-2, красен), test_ac3_size_rule_off.py (AC-3, Зелёный с рождения), test_ac6_sandbox_source_path_moved.py (AC-6, красен: tests/test_size_marks_sources.py ещё есть).
- Долгоживущие (закоммичены пультом, cc89de37c): tests/test_targets.py (AC-1), в tests/test_test_lint.py — test_sandbox_source_path (перенос), test_ac4_pytest_alias_main_found, test_ac5_every_subprocess_call_name_found.
- Отказ FAIL_TO_PASS шага 1: в литерале образца AC-3 был метод `def test_ac1_sample` — гейт текстом принял его за тест AC-1 в файле «Зелёный с рождения». Переименован в `test_sample`; файл больше не упоминает чужих критериев.

## Не сработало
- `_pult.CODE_ROOT` — строка, не Path.
- preflight не проверяет FAIL_TO_PASS — его ловит только переход.

## Где остановился
- Правка AC-3 внесена, plank-run: 2 failed (AC-2, AC-6 — AssertionError), 1 passed (AC-3); preflight пройден. Шаг сдан.

## Чего не хватило
- Гейт ищет `def test_ac<n>` и внутри строковых литералов — нигде не сказано.
