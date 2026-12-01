# Записка developer

## Выяснено
- `tests/test_full_suite_profile_timeout.py`: добавлен `TARGETS_SOURCE = "targets:\n" + artel_target_entry()`; `setUp` читает глобал в момент вызова (`original = TARGETS_SOURCE`), остальное без изменений.
- `test_ac18`: источник — `module.TARGETS_SOURCE`, варианты доставляются `mock.patch.object(module, "TARGETS_SOURCE", …)`; убраны неиспользуемые импорты `tempfile`, `Path`, `config`.
- Три файла (два правленых + долгоживущий задачи) — 13 passed; `tests/test_invariants.py -k "exceptions or live or lint"` — 8 passed. Карта регенерирована. Guard PLAN — ок.

## Не сработало
- `$?` в bash-команде отклоняет песочница («simple_expansion») — использовать `&& echo OK`.

## Где остановился
PLAN status: ready, код в worktree незакоммичен (коммитит пульт).

## Чего не хватило
—
