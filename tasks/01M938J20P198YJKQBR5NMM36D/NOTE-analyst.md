# Записка analyst — 01M938J20P198YJKQBR5NMM36D

## Выяснено
- Факты ТЗ сверены с кодом worktree: `zone_lock.py:729` `cmd_zone_release(task_id, reason=None)`, отказ на строке 746 (`sys.exit`); `config.py:489` `LEASE_HEARTBEAT_PERIOD_SEC = 300`; `mandate.py:892–914` `_weakened_reason` — места мутаций М-1 (911), М-2 (906), М-3 (900) совпадают.
- `tests/test_mandate.py`: `TEST_A` :30, `WEB` :61, `API` :67, `answer` :74, `refused` :99. `tests/test_config.py` — pytest, `from orchestrator import config`. `tests/test_zone_lock.py:20` `ZoneLockTest`, `import inspect` внутри метода на :772.
- Раздел SPEC «Долгоживущие сценарии» действует: `orchestrator/advance_gates/scenario_limit.py:25,566` (`spec_declaration`), форма пункта «AC-<n> — <связка>», предел по умолчанию 2.
- Сигнал бюджета деления — `SPLIT_SIGNAL_BUDGET_USD = 60` (не 30); ориентир калибровки для 6 AC / 4 файлов — $40, рамка Оператора $30 — не ниже 2/3 ориентира, предупреждения нет. В SPEC взят $30 по рамке ТЗ.

## Не сработало
- Bash с `cd …;` и цепочками команд требует подтверждения — только одиночные команды с абсолютными путями.

## Где остановился
- SPEC.md написан (status: ready), guard — см. ниже.

## Чего не хватило
- Модуль поверхности AC-1…AC-4 (`mandate.py`) в ТЗ «только чтение», не в зонах; правило скила «модуль поверхности в зонах» тут читал как относящееся к меняемой функции — поведение существующее, зелёное с рождения.
