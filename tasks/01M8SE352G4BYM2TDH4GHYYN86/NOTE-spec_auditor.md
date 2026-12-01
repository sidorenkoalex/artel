# Записка spec_auditor — 01M8SE352G4BYM2TDH4GHYYN86 (аудит 3-й редакции, spec_sha c8f8e638)

## Выяснено
- Факты третьей редакции подтверждены на f22235abb: guard :1059, :4042, :4063, :4328, :4612/:4851, :5030, :5093, :5217, :5241; checkpoint _wip_checkpoint :219 → _test_author_checkpoint :273 (таймаут :289, авария :735, pause :787), успех :924; tests_writing :539, :542, :671.
- pytest: `__test__=False` у функции исключает её из сбора (_pytest/python.py pytest_pycollect_makeitem).
- code_outside_tests_digest не видит комментарии (guard.py:5225) → запись M без ошибок и без добавленных функций — состояние без текста отказа (В-3).
- Покрытие в fsm_advance (:574-608) идёт раньше долгоживущего гейта (:631) (В-4).
- long_lived_sign_hits разрешает имена по импортам самого текста (_import_bindings :4175) — на тексте функции привязки модуля теряются (В-2).
- tests/test_network_address_gate.py:192 зовёт _tests_writing_long_lived_gate напрямую без строки задачи в БД — зоны читать лениво.

## Не сработало
- pytest на файле вне tests/ отклоняет сторож роли (conftest.py:89-95); cd+grep по относительному пути и $VAR в Bash отклоняются.

## Где остановился
- SPEC-AUDIT.md записан: verdict concerns (В-1…В-5), status ready, guard ок; exp_audit/ убран task-rm.

## Чего не хватило
- Как guard разрешает имена в признаках (привязки импорта) — пришлось читать _import_bindings/_call_signs.
