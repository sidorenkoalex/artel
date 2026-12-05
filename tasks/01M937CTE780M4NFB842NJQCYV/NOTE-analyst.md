# Записка аналитика

## Выяснено
- ТА1а слита: `orchestrator/advance_gates/scenario_limit.py` несёт `record_rules`, `spec_declaration`, `declared`, `scenario_findings`, `counted_detail`, `gate_refusal`, константы `RECORD_FIELD`, `DECLARED_NONE`, три действия отказа; `tests/test_scenario_limit.py` есть.
- Адреса фактов ТЗ сверены на HEAD ветки: `fsm_advance.py:640/648/887/892`, `fsm.py:1450/1532/1550/1560`, `preflight.py:59`, `refusal_classes.py:109` — совпадают.
- ТЗ достаточно; SPEC написан со `status: ready`. Форма исходов `branch_verdict`/`gate_setup`/`approve_declaration` в ТЗ дана словами — в SPEC закреплена кортежами, согласованными с аргументами `gate_refusal`.
- Сработали сигналы объёма (6 зон, 10 критериев, бюджет 55) — в SPEC материал на монолит (ТЗ уже часть 2 из 2).

## Не сработало
- guard: строка, начинающаяся с «AC-3.» внутри текста AC-5 (перенос), считается повтором номера; пути, упомянутые в «Не входит» без «Только чтение:», — неклассифицированными. Исправлено.

## Где остановился
- SPEC написан со `status: ready`, `GUARD: ок`. Раздел «Долгоживущие сценарии» (AC-5, AC-6) разбирается `spec_declaration` без ошибок.

## Чего не хватило
- —
