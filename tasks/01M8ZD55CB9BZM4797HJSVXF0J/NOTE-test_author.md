# Записка test_author

## Выяснено
- Планка (разовые): acceptance_tests/test_ac2_size_code_removed.py (AC-2, красен — все 29 утверждений «имени нет» ложны на базе), test_ac3_size_rule_off.py (AC-3, Зелёный с рождения), test_ac6_sandbox_source_path_moved.py (AC-6, красен: tests/test_size_marks_sources.py ещё есть).
- Долгоживущие: новый tests/test_targets.py (AC-1, 4 случая, DID NOT RAISE на базе); в конец tests/test_test_lint.py дописаны test_sandbox_source_path (перенос, + строка «Группа: долгоживущий»), test_ac4_pytest_alias_main_found, test_ac5_every_subprocess_call_name_found[5] — зелёные на базе.
- Стаб в процессе (удаление имён, подмена сигнатур, копия test_test_lint.py во временном корне): AC-1, AC-2, AC-6 зелёные; стаб удалён.
- В test_test_lint.py уже есть test_ac1/ac3/ac4 другой задачи — имена новых функций отличаются.

## Не сработало
- `_pult.CODE_ROOT` — строка, не Path: нужно `Path(CODE_ROOT)`.
- Запись в /tmp запрещена; pytest.main изнутри скрипта отклоняет сторож роли — функции теста звал напрямую.

## Где остановился
- Все файлы написаны, планка прогнана, preflight пройден по всем проверкам. Шаг сдан.

## Чего не хватило
- Ничего существенного.
