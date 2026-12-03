## Выяснено
- Факты ТЗ сверены с кодом: `record_criterion` — acceptance.py:597 (rsplit по sep без снятия хвоста), `node_test_name` — :611 (split по первой `[`), `branch_criterion_problems` — :683.
- Возврат с гейта SPEC (решения 1–2) внесён: AC-1 + вход `test_ac1_x[a::b[c]` → 1 (ловит снятие хвоста с последней `[`); требование 1 — хвост снимается только у файла без метки (`not cfile.labelled`) и не pult-vitest; AC-3 + вход `suite [x]::AC-5: тест` у файла с меткой в junit-xml → 5 (зелёный на базе).
- Условие «и отчёт не pult-vitest» оставлено рядом с `not labelled`, чтобы не нарушить требование 2: у vitest-файла `labelled` бывает False, когда `long_lived_rule` даёт None (project_profile.py:745).
- guard ок, status: ready, budget_usd 25.

## Не сработало
- guard из рабочего каталога через `cd … && …` отклонён песочницей («simple_expansion»); абсолютный путь к scripts/guard.py работает.

## Где остановился
- SPEC.md status: ready, правки по решениям гейта внесены.

## Чего не хватило
- Связь «метка AC-<n>: ⇔ компонент» — project_profile.plank_rule (:721–737).
