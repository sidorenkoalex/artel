# Записка spec_auditor (аудит 4, SPEC d83caaa4)

## Выяснено
- Решения гейта №3 (1–3) перенесены: 2а — «путь от `__file__`» только голое имя и `tests`/`tests.<имя>`; `walk` — только os.walk и метод пути; адреса возврата 2 исправлены (subtest_failures.py:670, bare_python3_guard.py:94-95 — верны).
- Факты кода (test_lint.py:104,148-238,355-393,606-654; test_form.py:22-123) без изменений, подтверждены.
- AST-скан обходов от `__file__` по базе: новая форма ложной находки — `tests/test_01m4s0jvb85w9ty1esgnbh97fp_importers.py:15,46` (`PACKAGE = Path(__file__).resolve().parent.parent / "orchestrator"`, затем `PACKAGE.rglob("*.py")`): 2а не говорит, входят ли литералы привязки имени в «литералы пути»; AC-1 не закрепляет; треб. 8 исправлять не обязывает (не временная песочница).
- Скан списков запуска pytest: `tests/test_fsm_advance_tests_writing_test_groups.py:210,218` — `tmp = Path(tempfile.mkdtemp())`, `cwd=tmp`: прямое присваивание от вызова tempfile в перечне «связанных имён» 2в(1) явно не названо; замер треб. 8 это поймает (временная песочница), но AC-3 образца нет.
- Вердикт concerns.

## Не сработало
- Запись в /tmp и `$VAR`/`for` в bash отклоняются — скрипт скана клал в каталог документов (scan_tmp.py), убираю task-rm.

## Где остановился
- SPEC-AUDIT.md записан (status ready, verdict concerns, 2 пункта), guard ок; scan_tmp.py убран task-rm.

## Чего не хватило
- Готового перечня форм корня/обхода в tests/ — собирал своим AST-сканом.
