# Записка аналитика

## Выяснено
- ТЗ достаточно, вопросов нет; SPEC пишется (status: ready).
- Входы AC-1…AC-4 поданы в `mandate.coverage_refusals` на коде базы (eaecdcb7) через помощники `tests/test_mandate.py` (`answer`, `TEST_A`, `WEB`, `BY_ID`) — ответы совпадают с ТЗ дословно:
  1: «строка данных 1: «tests/test_a.py:3» — входит в ослабляемые этим мандатом (элемент «tests/test_a.py::K»)»;
  2: «… в файле есть ослабляемый тест «web:src/a.test.ts::блок > тест» — назовите покрывающий тест по имени»;
  3: «… входит в ослабляемые этим мандатом (элемент «src/a.test.ts»)»;
  4: «в файле нет теста «test_missing»» и «в файле 11 строк, строки 999 нет» (две строки данных в одном ответе).
- `tests/test_config.py` есть (одна функция `test_ac8_…`, импорт `from orchestrator import config`).
- `cmd_zone_release` — `orchestrator/zone_lock.py:729`, `ZoneLockTest` — `tests/test_zone_lock.py:20` (наследник `TaskSeededTmpRootTest`).
- Раздел SPEC «Долгоживущие сценарии» действует (`orchestrator/advance_gates/scenario_limit.py`, SECTION), форма пункта «AC-<n> — <связка>», имя сценария `test_ac<n>_…`.

## Не сработало
- Ничего.

## Где остановился
- SPEC написан, status: ready, `scripts/guard.py` — «ок». Разбор разделов функциями гейта: `tests_writing.green_list` → {1,2,3,4,5}; `scenario_limit.spec_declaration` → «AC-6 — …», ошибок нет.
- budget_usd 40 по калибровке (6 AC, 4 файла) при рамке ТЗ $30 — сигнал ≥$30, в SPEC обоснование монолита; Оператор может снизить на гейте.

## Чего не хватило
- Правило скила «модуль поверхности в зонах ТЗ» против ТЗ, где `mandate.py` и `config.py` — только чтение: решено строкой поверхности на неизменяемую функцию с пояснением в критерии, без вопроса.
