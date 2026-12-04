# Записка аудитора SPEC (круг 3, SPEC 24ef759f)

## Выяснено
- Решения Оператора 1–3 перенесены в SPEC: AC-1 (max_variants 1, "2", 2.0), AC-4 (test_k/test_l), AC-11 (только *.py).
- Факты кода сверены: test_lint.py:243 _changed_functions (top_level_functions, все функции, не только test_), guard.py:1390/1393/1481/1500 (пустой [] → метка и variants=()), guard.py:597 section_body, :171 AC_ITEM, :1164 qualified_test_methods, tests_writing.py:938, _base.py:10, config.py:687/704, COMMON_ZONES содержит docs/codebase-map.md (config.py:993).
- Существующие обходы orchestrator/*.py (сторож DEFAULT_TARGET, db_readonly, unsupported_project, observation_freshness, bare_python3, dead_definitions) — чистый модуль их не задевает.
- Вердикт concerns, 5 мелких пробелов проверяемости: правило «судится по импортам своего модуля» не отличимо (AC-2/AC-3); псевдонимы pytest не проверяются; variant_count смесь литерал+неопределённая марка; формы тире «–»/«-» и строки предела вариантов (без обоснования, дважды); число судимых при изменённой не-тестовой функции.

## Не сработало
- cd + git в одной команде и `for … $f` в Bash отклоняются — абсолютные пути, без переменных.

## Где остановился
- SPEC-AUDIT.md написан; guard прогнан.

## Чего не хватило
- Нет.
