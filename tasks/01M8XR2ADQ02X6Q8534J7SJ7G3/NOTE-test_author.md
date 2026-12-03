## Выяснено
- Все AC-1…AC-7 — долгоживущие функции, дописаны в конец tests/test_ci.py
  (test_ac1_… … test_ac7_main_line_pattern_event_divergence_phrase); планка
  acceptance_tests/ пуста — тестов в ней нет, критерии покрыты функциями файла модуля.
- В файле уже были test_ac7_/test_ac8_ другой задачи — имена мои уникальны.
- На базе все 7 красны `AssertionError: функции ещё нет` (hasattr первой строкой).
- Стаб (re.split `\$\{\{.*?\}\}` + re.escape + `[^\n]+` + fullmatch; замена :1902,
  :1778, :1794) — все 12 тестов файла зелёные; мутация «:1778 и :1794 точным
  равенством» — красны AC-5 и AC-7. Стаб убран, orchestrator/ci.py не изменён.
- Используется существующий помощник модуля `check(name, status, conclusion)`.

## Не сработало
- preflight отказал на `https://github.com/...` в details_url (инвариант 35: в tests/
  только localhost). Заменил хост на `http://localhost/o/r/actions/runs/<id>/job/1` —
  `_RUN_URL_RE` хост не смотрит; отступление от буквы AC-5/AC-7 названо в докстринге AC-5.
- heredoc с `${{` в Bash отклоняется («expansion obfuscation») — правка через Edit.

## Где остановился
- preflight пройдена; шаг закончен.

## Чего не хватило
- SPEC задаёт github.com-адрес, а инвариант 35 его запрещает в tests/ — аналитику стоит
  писать адреса фикстур на localhost.
- Карту `scripts/codebase_map.py` не регенерировал (правка вне tests/ откатится) — разработчику.
