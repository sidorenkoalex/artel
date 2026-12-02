# Записка developer

## Выяснено
- Реализовано: `reference_cache.VolumeUnavailable`, `source_volume`, `source_fill_level`; доли в `config.py`; подмодуль `doctor/core_reference_volume.py` (фасад импортирует `reference_cache` и функцию); вызов в `doctor/cli.py` сразу за `check_project_conventions`; строка №34 в `docs/triggers.md`.
- `_read_commit` не тронут (требование 2 — переиспользование не обязательно).
- Долгоживущие 14/14, планка 13/13 зелёные; 15 файлов тестов doctor/справочника — 372 passed.

## Не сработало
- `pytest -n 8` в шаге роли: воркеры xdist падают «node down» (предел процессов роли) — гонять без `-n`.
- `ls` и `cd …; grep` с относительным путём в bash отклоняются — абсолютные пути.

## Где остановился
- Шаг завершён: карта регенерирована, guard, PLAN `ready`.

## Чего не хватило
- Ничего существенного.
