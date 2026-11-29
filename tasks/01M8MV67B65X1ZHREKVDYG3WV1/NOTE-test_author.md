# Записка test_author

## Выяснено
- Все AC — в долгоживущих файлах: `tests/test_01m8mv67b65x1zhrekvdyg3wv1_open_alert_rule.py` (AC-1, small; dict и sqlite3.Row, random с зерном) и `tests/test_01m8mv67b65x1zhrekvdyg3wv1_map_growth_check.py` (AC-2..AC-4, medium; фикстура tmp_root, `store.now` подменён счётчиком +1 с). В acceptance_tests/ планки нет.
- Указание Оператора: п.1 — второе измерение AC-2 растит `scripts` вместо `orchestrator`; п.2 — `test_ac4_foreign_open_alert_does_not_block_growth_alert` (параметры same_target_other_source / other_target_same_source); п.3 — имена в нижнем регистре; п.4 — AC-1 на dict и Row.
- До кода красны: AC-1 (нет атрибута has_open_alert), AC-2 и AC-3 (два открытых оповещения; AC-3 начинается сценарием AC-2). AC-4 зелен с рождения.
- Стаб (has_open_alert = any(target и source) + проверка перед raise_alert в _map_growth_check) — всё зелено, включая MapGrowthCheckTest. Мутанты «без проекта»/«без источника» ловятся. Стаб удалён, git status — только два новых файла.

## Не сработало
- Bash с `$VAR`/цепочками команд отклоняется разрешениями — команды по одной.

## Где остановился
- preflight: все проверки пройдены. plank-run отказал «планки нет» (в acceptance_tests/ нет test_*.py — ожидаемо, все тесты долгоживущие); долгоживущие файлы прогнаны pytest напрямую: 16 failed / 3 passed до кода (красны AC-1..AC-3, AC-4 зелен).

## Чего не хватило
- нет
