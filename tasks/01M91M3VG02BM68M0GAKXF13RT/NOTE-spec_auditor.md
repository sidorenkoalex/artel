# Записка spec_auditor — 01M91M3VG02BM68M0GAKXF13RT (круг 2, spec_sha 023b4f00)

## Выяснено
- Решения 1–6 гейта SPEC отражены в SPEC; О1–О6 прошлого круга сняты.
- `mandate.matrix_refusals(SPEC, 7 элементов мандата)` → `[]`: форма матрицы годна.
- AC-3 опытом на базе: `_MultitargetInvariantsTmpRootTest`, artel 30.0 + sled 50.0 (через `update_task`), `spend.charge_step` 2.0 на sled → `total_spent` 82.0; зелёный с рождения подтверждён.
- `store.insert_task` (store.py:577) не принимает `spent_usd` — формулировка AC-3 «заведены insert_task с тратами» буквально неисполнима, траты ставятся `update_task`.
- Класс `ProgramSpendTest` — tests/test_multitarget.py:550, а не :548 (матрица SPEC).
- CI-джоб свежести карты — только на main (ci.yml:396): ветку задачи не красит.
- Гейт заявки мутации (advance_gates/review.py:321) требует «Ловит мутацию» и у новой функции правленого класса.

## Не сработало
- —

## Где остановился
- SPEC-AUDIT.md: verdict concerns (3 мелких отклонения), status ready.

## Чего не хватило
- Нет механической проверки, что правленый долгоживущий тест (пишет разработчик) ловит мутации критерия — только заявка и ревью.
