# Записка developer

## Выяснено
- Код: `orchestrator/role_prompt.py` — `long_lived_author_note(task_ref, long_lived, artel)` (публичная, бывшая `_long_lived_author_note`), пункт 2 «в стиле pytest … функция test_ac<n>_...», бюджет аналитика «в пределах потолка ролей, в обе стороны … командой `budget`».
- Эталоны поправлены по мандату ANSWER-2 в трёх файлах; `point_2a` получил `artel=False` по умолчанию.
- Прогоны: 5 затронутых файлов — 67 passed; планка — 6 passed; 16 прочих файлов тестов миссий — 165 passed.

## Не сработало
- —

## Где остановился
- Всё сделано, PLAN.md status: ready, карта регенерирована.

## Чего не хватило
- Имя функции чекпоинта, берущей дописанные функции своими: `checkpoint._test_author_own_paths`.
