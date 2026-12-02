# Записка analyst — 01M8WG2WDARPD4T1A32PAVNYN4

## Выяснено
- Адреса ТЗ сверены по worktree: reference_cache.py — OVER_LIMITS :62, _absent :216, branch_commit :291, _read_commit :317–330 (сначала файлы, затем объём, строгое `>`), _list_tree :345, фильтр BLOB_MODES/MAX_BLOB_BYTES :374–376. config.py :1180–1191 пределы справочника; SUITE_COST_*_RATIO :316–317.
- Образец строки и алерта — orchestrator/doctor/suite_cost.py (`_leveled`, `_alert_message` без чисел; `alerts.raise_alert` дедуп по (target, kind, source, message) среди неподтверждённых — после ack заводит заново сам).
- Регистрация — doctor/cli.py, после `check_project_conventions(name)` (стр. ~225), до `recovery_check`. Фасад doctor/__init__.py импортирует check_* подмодулей (стр. ~194, ~223).
- Триггер №34 в docs/triggers.md свободен (последний — №33, стр. 54).
- Арифметика AC-1 проверена: 0.75·2^25 = 25165824 ровно; 0.85·2^25 = 28521267.2; 2000·0.85 = 1700.0. Доля AC-2: 27053261/33554432 = 80.625…% → «80.6».
- Бюджет: калибровка по 8 зонам ТЗ даёт $85, но 3 из них общие зоны (config, два файла tests/); по 5 необщим файлам и 5 AC — уровень $45. Рамка ТЗ $15 ниже пола $25. Выбрано $45.

## Где остановился
- SPEC.md написан (status: ready, 6 AC, budget $45), guard — ок.
- Сверх ТЗ по форме ADR-0032 добавлен AC-6 — критерий подключения строки к `doctor.all_checks`; в AC-2 явно сказано, что проверка берёт `source_volume`/`branch_commit` атрибутами модуля `reference_cache` в момент вызова (иначе подмена в долгоживущем тесте не действует); в AC-3 добавлен случай «несуществующий sha → VolumeUnavailable» (следствие требования 1а ТЗ).
- В «Оценке объёма» — обоснование монолита, прогноз диффа 16 КиБ.

## Чего не хватило
- Как guard считает сигнал «число файлов» (по путям `orchestrator/*.py` во всём тексте SPEC, не по полю zones) — scripts/guard.py `_zone_paths`, `split_signal_names`.
