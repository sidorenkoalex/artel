# Записка developer

## Выяснено
- Код задачи готов (шаг 1): `reference_cache.VolumeUnavailable`/`source_volume`/`source_fill_level`, доли в config, `doctor/core_reference_volume.py`, вызов в `doctor/cli.py`, №34 в triggers.md. Долгоживущие 14/14, планка 13/13 на `43d57f529`.
- Отказ advance «AC-1 — теста нет в отчёте прогона ветки» — ложный, дефект гейта: `orchestrator/advance_gates/acceptance.py:637` (`file_records`) сравнивает узел долгоживущей функции с полным именем записи точно; у параметризованного AC-1 имя в junit — `test_ac1_…[0-0-ok]` (`reporters/outcome._junit_location` хвост не срезает) → ноль записей. AC-2 не параметризован — проходит.
- Отказ «push не удался … (failed)» — похоже разовый: `origin/task/…` сейчас указывает на голову `43d57f529`.

## Не сработало
- `pytest -n` в шаге роли (node down); `gh`, `ls` и `$(...)` в bash требуют подтверждения — абсолютные пути, grep.

## Где остановился
- PLAN.md `status: escalate`, раздел «Эскалация»: варианты A (Оператор чинит гейт, дефолт), B (мандат на зону гейта), C (amend-tests без параметризации).

## Чего не хватило
- Искал, откуда AC-1 «пропадает»: ключ — сравнение узла в `file_records` и перечень `acceptance_tests/long_lived_functions.sha256.txt`.
