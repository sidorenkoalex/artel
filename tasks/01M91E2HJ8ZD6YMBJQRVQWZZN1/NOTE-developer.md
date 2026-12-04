# Записка developer

## Выяснено
- Реализация: `CANARY_ESCALATION_MAX_AGE_DAYS = 14` в config.py (после
  `CANARY_MAX_MERGES_SINCE_GREEN`); `CANARY_ESCALATION_CHECK` и
  `check_canary_escalation_template` в doctor/canary_pool.py; экспорт в
  doctor/__init__.py; вызов в cli.all_checks сразу за `check_canary_trigger`.
- Долгоживущие тесты: tests/test_doctor_canary_pool.py + tests/test_doctor.py —
  135 passed. Карта регенерирована. Планки (acceptance_tests) нет — plank-run
  отказывает «планки нет», это ожидаемо.
- Свои тесты не добавлял: AC-1…AC-5 покрывают все свойства.

## Не сработало
- Нет.

## Где остановился
- PLAN.md status: ready, guard ок. Шаг завершён.

## Чего не хватило
- Нет.
