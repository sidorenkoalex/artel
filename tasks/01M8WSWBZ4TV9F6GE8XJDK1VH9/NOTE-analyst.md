## Выяснено
- Факты ТЗ сверены с кодом: `record_criterion` — acceptance.py:597 (rsplit по sep без снятия хвоста), `node_test_name` — :611 (split по первой `[`), `branch_criterion_problems` — :683.
- Решения гейта 1–2 (первый возврат) внесены раньше: AC-1 + `test_ac1_x[a::b[c]` → 1; AC-3 + `suite [x]::AC-5: тест` (файл с меткой, junit-xml) → 5.
- Третий круг (решение гейта №1 второго возврата): требование 1 переписано — хвост снимается только при двух условиях вместе: `not cfile.labelled` И отчёт не pult-vitest; требование 2 — vitest не меняется ни у файла с меткой, ни без метки. AC-3 + вход файла без метки в pult-vitest `d [x] > test_ac4_y` → 4 (на базе 4: _PYTEST_LABEL_HEAD на сегменте `test_ac4_y`), строка мутации добавлена; «Зелёный с рождения» обновлён.
- Файл без метки в vitest: long_lived_rule → None ⇒ labelled=False (acceptance.py:541–542, 567–568) — подтверждено чтением кода.
- guard ок, status: ready, budget_usd 25.

## Не сработало
- guard через `cd … && …` отклоняется песочницей; абсолютный путь к scripts/guard.py работает.

## Где остановился
- SPEC.md status: ready, правка по решению гейта внесена.

## Чего не хватило
- Связь «метка ⇔ компонент» — project_profile.plank_rule/long_lived_rule (:721–745).
