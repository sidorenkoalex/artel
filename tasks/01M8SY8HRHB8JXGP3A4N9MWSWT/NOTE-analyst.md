# Записка analyst

## Выяснено
- ТЗ достаточно, вопросов нет — пишу SPEC.md.
- `orchestrator/budget.py:302` `epic_spent(conn, epic_id)` — сумма `spent_with_estimate` без округления; `:309` `epic_envelope_warning(spent, envelope)` — `spent >= EPIC_ALERT_RATIO * envelope` в дробных долларах.
- Отказ первого шага: `orchestrator/runner.py:480` `_first_step_refusal`, сравнение `spent >= envelope`, текст «исчерпан конверт эпика …».
- Песочница теста исчерпания: `tests/test_01m5tbcy7wtn121s136xp2c6sr_envelope_run.py:154` фикстура `pult(light_transition)`, помощники `exhausted_epic`, `assert_envelope_refusal`.
- Литералы AC-2 проверены арифметикой (центы×100 против центов×80).

## Не сработало
- —

## Где остановился
- SPEC написан, status: ready, guard ок.
- Guard сработал сигналом «число файлов» от путей «только чтение» в тексте (`_zone_paths` считает пути текста, не поле zones) — добавлена секция «Оценка объёма» с прогнозом 6 КиБ и обоснованием монолита; Оператору решить на гейте.

## Чего не хватило
- «Рамка: $15» в ТЗ ниже пола калибровки $25 (`config.BUDGET_CALIBRATION_FLOOR_USD`); поставлен budget_usd 25 по полу.
