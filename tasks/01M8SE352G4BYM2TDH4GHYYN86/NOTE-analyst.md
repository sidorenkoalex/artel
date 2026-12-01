# Записка analyst — 01M8SE352G4BYM2TDH4GHYYN86

## Выяснено
- ТЗ достаточно: SPEC.md написан (status: ready), AC-1..AC-9 — из ТЗ дословно по смыслу, 13 требований (12 из ТЗ + абзац о неизменности существующих тестов).
- Имена из ТЗ на диске есть: guard.module_test_files :5030, long_lived_function_digests :5093, code_outside_tests_digest :5217, test_function_occurrences :5241 (атрибута __test__ у неё ещё нет); tests_writing.LONG_LIVED_ACTION :539; module_code.module_code_manifest_rel :32; acceptance.long_lived_targets/long_lived_texts — в orchestrator/advance_gates/acceptance.py:192,243 (не в orchestrator/acceptance.py); runner._has_own_long_lived_test :1602; checkpoint.commit_success_checkpoint :867; preflight.cmd_preflight :233.
- Строка ТЗ «Порядок: после …» не несла id — `new` заявки merge_after не записал (журнал). В поле добавлен 01M8RVD3ATST7NS041NSE3WMXF (Т6а-2, уже done) с разделом «Обоснование зависимостей мержа».
- Сигнал объёма: 5 файлов зоны (tests/ — общая). Дано обоснование монолита (Т6 уже поделена Оператором, решение Т6-4); решение — Оператору на гейте.
- budget_usd 45 (= рамка ТЗ; калибровка: ≤15 AC, ≤7 файлов).

## Не сработало
- Первый прогон guard: пути skills/* не классифицированы — добавлены в «## Материалы» как приложения PLAN.

## Где остановился
- SPEC готов, guard ок. Дальше — аудит SPEC / гейт.

## Чего не хватило
- ТЗ называет acceptance.long_lived_texts без модуля пакета — функции живут в orchestrator/advance_gates/acceptance.py.
