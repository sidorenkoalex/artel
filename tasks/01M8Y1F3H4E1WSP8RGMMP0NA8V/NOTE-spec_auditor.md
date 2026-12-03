# Записка spec_auditor (аудит 3, spec_sha 1637f5ed)

## Выяснено
- Решение гейта №2.1 (требование «приспособление существующих тестов»: перечень, зоны tests/sandbox.py, tests/merge_outcome_sandbox.py + 10 файлов, мандат) в SPEC отсутствует: zones SPEC.md:7 — прежние 9 файлов; SPEC.md:177 «Прочие существующие тесты не меняются»; SPEC.md:519 sandbox «только чтение». Подтверждено кодом: tests/test_approve_acceptance_full_suite.py:135 ждёт merge_gate у задачи без планки. Вердикт fail.
- AC-12/13 подменяют approve_refusal, но SPEC не обязывает approve_refuses звать её через атрибут; pending не подменён (concerns).
- Законность пустой планки в коде — guard.requires_ac_markup (pull.py:651, fsm.py:1462), SPEC — только skip_tests (concerns).
- Все прочие адреса фактов ТЗ/SPEC сверены — верны.

## Где остановился
- SPEC-AUDIT.md: verdict fail, status ready, guard ок.

## Чего не хватило
- Опыт без запуска: решение №2.1 уже опиралось на прогон аудита 2; повторного прогона полного набора не делал, проверил один файл чтением.
