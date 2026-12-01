# Записка analyst — 01M8QZ91QTB4RXWGR0FWAW9K7H

## Выяснено
- ТЗ достаточно; SPEC.md написан, status: ready, guard ок. AC-1..AC-4 (AC-3 ТЗ разбит на два: предел → AC-3, разбор → AC-4).
- Источник записи песочницы: `tests/sandbox.py:1133` ARTEL_TEST_PROFILE (4 пробела `    test_profile:`, без full_suite_timeout_sec), `:1160` artel_target_entry, `:1180` declared_without_profile — пример `"targets:\n" + запись`.
- Чтения настоящего файла: `tests/test_full_suite_profile_timeout.py:20` (config.TARGETS в setUp), `tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py:24` (корень/targets.yaml).
- budget_usd 25 (рамка ТЗ $15 ниже планки калибровки $25).

## Не сработало
- Guard без секции «Оценка объёма» отказал: маска зоны `tests/test_01m8qz91..._*.py` и нет прогноза диффа считаются сигналами; добавлены «Прогноз диффа: 8 КиБ» и обоснование монолита.

## Где остановился
- SPEC готов, дальше — аудит SPEC / гейт Оператора (мандат + матрица неослабления в ANSWER; черновик матрицы — в «Материалах» SPEC).

## Чего не хватило
- Bash с `cd …;` и цепочками блокируется запросом подтверждения — читать файлы через Read/одиночный grep.
