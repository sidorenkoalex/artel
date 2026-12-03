# Записка spec_auditor

## Выяснено
- Записан SPEC-AUDIT.md: verdict concerns, status ready, sha 832c30ab… совпал, guard ок.
- Отклонения: (1) 2в(1)/AC-3 «cwd= не смотрится» против треб. 3/8 — живой пример tests/test_fixtures_plugin_conditional.py:64-68 (pytest по tests/test_probe.py с cwd=tmp_path); (2) образец AC-2 wait_processes_gone не тестовое имя — исключение песочниц не проверяется (в tests/sandbox.py есть TmpRootTest :1881); (3) уровень корня parents[N] не задан (34 вхождения); (4) RealPultGitTest.setUp(self) — вызов атрибута импортированного класса-песочницы (module_code_gate.py:185); (5) loadTestsFromTestCase не в перечне (shared_fixtures.py:188-190).
- Адреса фактов SPEC в коде подтверждены; существующие тесты гейта формы новым правилом не ломаются.

## Не сработало
- В шелле шага нет cat/ls; cd в /tmp запрещён; `$f` в цикле bash отклоняется — писать команды без переменных.

## Где остановился
- Аудит завершён.

## Чего не хватило
- Перечня форм корня от __file__ в tests/ (parents[1] против parent.parent) — пришлось считать grep.
