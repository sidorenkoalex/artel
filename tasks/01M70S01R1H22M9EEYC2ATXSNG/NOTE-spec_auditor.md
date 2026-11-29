# Записка spec_auditor — 01M70S01R1H22M9EEYC2ATXSNG

## Выяснено
- Все ссылки SPEC на код верны на HEAD ветки: `COMPOSE_OVERRIDE_RULE` acceptance.py:1370-1379 (литерал тождествен a3b4fc004:830-839), комментарий :1367-1369, `_compose_override` :1797-1810, `up -d --wait` :1975, `run --rm -T` :1992, общий файл `compose.json` :1965/:1969 для up и run.
- Подменённый docker файла ядра снимает содержимое `-f` в момент вызова (`files` в calls.jsonl) — канал AC-1..3 рабочий.
- Сверки файла перекрытия целиком в tests/ нет; test_ac10 (tree_bounds:731) и test_ac15 (compose_run:1723) от версии 3 с `+init` не краснеют.
- Честный FAIL_TO_PASS (tests_writing.py:1270, in_outcome_bounds) для артели не действует — AC-3, зелёный до кода, гейт не роняет.
- Импорт `Stand`/фикстуры из файла ядра разрешён (guard `_LOCAL_PACKAGES` включает tests; признак «номер задачи» — только свой id).
- Вердикт: pass, замечания без отклонений.

## Не сработало
- Составные команды bash с sed/process substitution отклоняются — читать Read, grep по одному.

## Где остановился
- SPEC-AUDIT.md написан, guard прогнан.

## Чего не хватило
- Где правило «тест обязан быть красным до кода» для артели — нашёл в advance_gates/acceptance.py:214 in_outcome_bounds.
