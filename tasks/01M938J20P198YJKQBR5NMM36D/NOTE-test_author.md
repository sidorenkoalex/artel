# Записка test_author — 01M938J20P198YJKQBR5NMM36D

## Выяснено
- Все критерии — долгоживущие, дописаны в файлы модулей (планки в acceptance_tests/ нет):
  - tests/test_mandate.py: test_ac1_line_in_weakened_class_refused, test_ac2_ts_file_reference_with_weakened_id_refused, test_ac3_id_reference_in_weakened_whole_file_refused, test_ac4_profile_py_reference_tail_checked (parametrize: missing-name, missing-line); read — существующий WEB_TEXTS.get / dict.get.
  - tests/test_config.py: test_ac5_lease_heartbeat_period_is_300.
  - tests/test_zone_lock.py: ZoneLockTest.test_ac6_cmd_zone_release_requires_reason_argument.
- На базе: AC-1…AC-5 зелёные (раздел «Зелёный с рождения»), AC-6 красен первым утверждением (`default` = None).
- Опыт мутаций (временные правки, откачены): M-1 (`found == name`), M-2 (`ref.line is None` для не-.py → None), M-3 (`and ref.name is None`), M-4 (`_profile_refs` без `_with_tail`, обе половины), 301 — каждый роняет свой тест; снятие `= None` у `reason` делает AC-6 зелёным.
- preflight пройдена.

## Не сработало
- heredoc `cat >> … <<EOF` с f-строками отклоняется песочницей Bash («brace with quote») — дописывал через Edit.

## Где остановился
- Тесты написаны и проверены, шаг готов к сдаче. Карту кода (scripts/codebase_map.py) не регенерировал — правка docs/ вне зоны автора тестов; это шаг разработчика.

## Чего не хватило
- Ничего существенного.
