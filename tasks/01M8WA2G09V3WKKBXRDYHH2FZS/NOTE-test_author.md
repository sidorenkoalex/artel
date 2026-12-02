# Записка test_author — 01M8WA2G09V3WKKBXRDYHH2FZS

## Выяснено
- Прошлая попытка шага не оставила ни одного файла.
- По SPEC все AC долгоживущие: AC-1..4, AC-6 → новый tests/test_artifact_branch.py, AC-5 → новый tests/test_auto.py. Оба написаны (в рабочей копии кода, не закоммичены — коммитит пульт).
- На базе: 29 тестов, все красны провалом `assert hasattr(...)`. Временный стаб реализации (artifact_branch + 8 строк в auto._auto_cycle сразу после проверки stop) — все 29 зелёные; стаб откачен `git checkout`. На стабе проверены мутации AC-5: «since=0» → 0 шагов (красный), «проверка не вызвана» → второй шаг роли / второй опрос CI (красный).
- AC-5 стоит на фикстуре `light_transition` + monkeypatch `runner.cmd_run`, `ci.verifying_status`, `auto.time` → `TimeWithSleep`. В `in_dev` без PLAN предварительный advance отказывает, и цикл доходит до шага роли.
- БЛОКЕР: guard отклоняет оба файла признаком «git-модуль» (`scripts/guard.py:4135` `_GIT_MODULES` = gitcmd, artifact_branch; `:4277–4279`; ADR-0020 п.2). Тест модуля artifact_branch без его импорта невозможен. Эскалация — пометки `# AC-1..6: escalate` в acceptance_tests/test_escalation.py (варианты и дефолт — в докстринге файла).
- Переход обрабатывает пометки escalate раньше ошибок долгоживущих файлов (fsm_advance.tests_writing: escalations до `if errors`).

## Не сработало
- Составные bash с `sed -i` требуют подтверждения — правка через Edit.

## Где остановился
- Эскалация сдана. После ответа Оператора: при варианте 1 (снять признак) — снять test_escalation.py (`task-rm`) и сдать файлы tests/ как есть; при варианте 2 — перенести тесты в acceptance_tests/ разовыми файлами.
- docs/codebase-map.md не регенерирована (вне прав test_author).

## Чего не хватило
- Предпроверку стоило запустить сразу после первого файла: запрет импорта artifact_branch/gitcmd в долгоживущих файлах нигде в задании роли не назван для случая «тест модуля artifact_branch».
