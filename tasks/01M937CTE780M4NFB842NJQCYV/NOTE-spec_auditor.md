# Записка spec_auditor (аудит SPEC sha 3091f02c)

## Выяснено
- Адреса фактов SPEC сверены с кодом — совпадают (fsm_advance.py:640/648/887/892, fsm.py:1450/1532/1550/1560, preflight.py:59, refusal_classes.py:109, test_form.py:86, test_integrity.py:257, _base.py:21).
- Опыт: `guard.appended_function_errors` на функции с локальным `from orchestrator import gitcmd` даёт признак «git-модуль» (scripts/guard.py:4279); подмена строкой `monkeypatch.setattr("orchestrator.gitcmd.diff_base", …)` проходит без находок.
- Опыт: `targets.target` принимает поле `scenarios` (record_rules разбирает); `approve` на LightTransitionSandbox при испорченном targets.yaml проходит в tests_writing (факт 2 ТЗ верен); стенд даёт переписать config.TARGETS своей записью.
- Гейт FAIL_TO_PASS на выходе из tests_writing прогоняет и тесты планки (разовые) на базе: tests_writing.py:1366-1386; AC-10 на базе зелёный, раздела «Зелёный с рождения» в SPEC нет → отказ; skills/test-authoring.md:474-480 велит автору эскалировать.
- diff_base несуществующей ветки → None → «git не ответил»: гейт вне `if code_diff is not None` даст отказ задаче без кодовой ветки.
- refusal_class — точное совпадение ключа (refusal_classes.py:173-176).
- Сторожа предпроверки (test_01m4p4zp…_preflight.py:74-77, :790 `>=10`) от нового пункта не ломаются.

## Не сработало
- /bin/ls каталога документов и составные команды с `;`/`|` просят подтверждения — не использовать.

## Где остановился
- Вердикт concerns записан в SPEC-AUDIT.md.

## Чего не хватило
- Как планка (разовые тесты) участвует в FAIL_TO_PASS на выходе из tests_writing — искал в tests_writing.py:1461-1570 (criterion_files включает планку).
