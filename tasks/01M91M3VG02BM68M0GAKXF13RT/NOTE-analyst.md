# Записка analyst

## Выяснено
- Шаг 2 (возврат с гейта SPEC, решения 1–6 Оператора по SPEC-AUDIT О1–О6) — все закрыты правкой SPEC:
  - Р1: добавлен «## Матрица неослабления» — 18 строк (класс ProgramSpendTest + его 4 помощника и 7 функций;
    ProgramSpendAcrossTargetsTest — spend_step, events, test_threshold_sums_two_different_targets поимённо;
    test_doctor 1 функция; 2 функции test_runner_role_model). Основание инварианта 23 — ADR-0010 :77 и :88.
    Проверено: `mandate.matrix_refusals(SPEC, <18 элементов>)` → [] .
  - Р2: в test_multitarget_invariants.py снимается только импорт `budget`, `spend` остаётся.
  - Р3: AC-3 — разовый тест на `_MultitargetInvariantsTmpRootTest`, литералы 30.0/50.0 + шаг 2.0 → 82.0;
    в «Зелёном с рождения»; без manual/skip; долгоживущий сторож — правленый класс разработчика.
  - Р4: имена двух функций test_runner_role_model не меняются.
  - Р5: адрес ADR → docs/adr/0033-test-suite-rules.md.
  - Р6: budget_usd 45 (≤ $60), обоснование в «Оценке объёма».
- guard: ок.

## Не сработало
- `ls ...; echo; cat` составной командой требует подтверждения — читать Read-ом.

## Где остановился
- SPEC.md готов, status: ready.

## Чего не хватило
- Формат матрицы искал в orchestrator/advance_gates/mandate.py::matrix_refusals (токены, «нет…» = не остаётся).
