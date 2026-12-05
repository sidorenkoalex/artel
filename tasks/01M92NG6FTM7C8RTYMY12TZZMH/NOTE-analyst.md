## Выяснено
- ТЗ подробное, хватило для SPEC (status: ready, guard ок). 9 AC, 16 файлов зоны, budget_usd 45 из рамки ТЗ (калибровка формально даёт ~85, гейт предупредит «рамка ниже калибровки»); раздел «Оценка объёма» — обоснование монолита (части approve/zone-release делят artel.py, config.py, auto.py, docs/operator-session.md).
- Строка «Меняемое поведение» для tests/test_spec_audit_gate.py::AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag невозможна: «было» — имя spec_audit.ACCEPT_FAIL_FLAG, не литерал (guard.method_literal_keys даёт только 'вердикт fail'/'вердикт pass'); guard.assertion_changes классифицирует правку как «иная смена формы». Раздел не внесён, функция добавлена в перечень мандата (SPEC «Материалы» п.1–2).
- AC-5..7 держат правленые разработчиком функции (по ТЗ автор тестов их не трогает) — без строки поверхности, с пояснением.
- Номера строк config.py на текущем main сдвинуты относительно d9933fe6 (AUTO_STOP_ZONE_WAIT — 1131).

## Не сработало
- —

## Где остановился
- SPEC.md готов, guard ок. Шаг завершён.

## Чего не хватило
- Правило «Меняемое поведение только для литералов» против ТЗ, где «было» — константа модуля; проверял через scripts/guard.py (method_literal_keys, assertion_changes).
