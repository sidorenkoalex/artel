# Записка test_author

## Выяснено
- Прошлый шаг ничего не записал (отказ трассируемости по всем AC-1..6).
- AC-1 → tests/test_reference_cache.py (новый, путь из зон SPEC); AC-2 → tests/test_doctor_core_reference_volume.py (новый, в зонах).
- AC-3..6 → acceptance_tests/test_ac3_…_ac6_*.py (разовые). AC-6 гоняет doctor.all_checks в initialized_tmp_root, subprocess — только git без сети (образец tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py).
- Включённый справочник в песочнице — дописать к artel_target_entry() блок `core_reference: modules: [orchestrator/store.py]`.
- VolumeUnavailable в тестах строится через __new__ + reason (конструктор SPEC не задаёт).
- На базе все тесты красны провалом assert (find_spec/hasattr).

## Не сработало
- `ls`/`cat` в bash недоступны — Read/grep.

- Стаб реализации (source_volume через _list_tree, source_fill_level умножением, подмодуль doctor, строка в cli.py после check_project_conventions с `conn, name, entry`): 14/14 долгоживущих и 13/13 планки зелёные; стаб откатан (git checkout + task-rm).
- Предпроверка: `assert` в помощнике фикстуры (git() в AC-3) — отказ «утверждение в фикстуре»; заменён на RuntimeError.

## Где остановился
- Шаг завершён: preflight пройден, на базе всё красное провалом assert.
- Карта кодовой базы (scripts/codebase_map.py) не регенерирована: правка docs/ вне tests/ в этом шаге откатывается пультом.

## Чего не хватило
- Образец прогона all_checks в песочнице нашёлся в tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py::doctor_lines — искал дольше всего.
