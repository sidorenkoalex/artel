# Записка spec_auditor (аудит 2, SPEC d21139e3)

## Выяснено
- Решения Оператора 1–5 перенесены в SPEC (2в(1) cwd, 2б последний сегмент, AC-2 исключения, 2а parents[k], 2в(2) loadTestsFromTestCase); адреса решений сверены с кодом — верны.
- Факты SPEC о коде (test_lint.py:104,148-238,355-393,606-654; test_form.py:22-123; fsm_merge_gate.py:211; tests_writing.py:722; preflight.py:199) подтверждены.
- Существующие тесты гейта формы и test_lint новым правилом не меняются (в образцах нет обхода/pytest/импорта tests.test_*).
- Разовый AST-скан tests/ по 2в(1): ложные находки по букве — subtest_failures.py:677 (cwd=holder, holder от `with tempfile.TemporaryDirectory() as raw` — связь не присваиванием), ci_full_suite.py:168 и github_ci_report.py:358 (`rng.choice(('full-suite','pytest','tests'))`).
- Вердикт: concerns, три отклонения + пути обхода.

## Не сработало
- `for f in …; do … $f` в bash отклоняется (simple_expansion) — перечислять файлы явно.

## Где остановился
- SPEC-AUDIT.md записан, guard прогнан.

## Чего не хватило
- Готового перечня вызовов «список с pytest» в tests/ — собирал своим AST-сканом.
