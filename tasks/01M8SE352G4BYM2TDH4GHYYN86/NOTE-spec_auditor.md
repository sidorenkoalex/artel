# Записка spec_auditor — 01M8SE352G4BYM2TDH4GHYYN86 (аудит 2-й редакции, spec_sha 78d15746)

## Выяснено
- Адреса guard подтверждены: plank_file_group :4042, _group_of :4063, _is_test_function :1059, module_test_files :5030, long_lived_function_digests :5093, code_outside_tests_digest :5217, test_function_occurrences :5241.
- Опыт: BOM и одиночный \r — long_lived_function_digests отдаёт ошибку, code_outside_tests_digest считает (решение 9 верно).
- Опыт: метод с многострочной строкой с колонки 0 после textwrap.dedent не разбирается; long_lived_sign_hits на нём молча даёт [] (В-1).
- Детали отказа гейта склеиваются «; » (tests_writing.py:671); долгоживущий гейт стоит раньше гейта перечня, _run_gates стоп на первом отказе.
- _test_author_checkpoint зовут _wip_checkpoint (таймаут/авария/pause --now, checkpoint.py:271-274) и commit_success_checkpoint (:924) — AC-6 называет только успех (В-3).
- Добавление функции верхнего уровня в файл классового стиля даёт STYLE_MIXED (guard.py:4850).

## Не сработало
- Heredoc и $VAR в Bash отклоняются песочницей; запись в /tmp — тоже. Опыт — скриптом в каталоге документов, потом task-rm.

## Где остановился
- SPEC-AUDIT.md записан: verdict concerns, status ready, guard ок.

## Чего не хватило
- Список всех команд, где чекпоинт test_author принимает решение, пришлось искать по коду checkpoint.py.
