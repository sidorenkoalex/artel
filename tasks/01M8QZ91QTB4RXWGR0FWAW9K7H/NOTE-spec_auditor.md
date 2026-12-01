# Записка spec_auditor

## Выяснено
- Итерация 2 (spec_sha a3306876…): прежние находки закрыты — канал TARGETS_SOURCE (треб. 2–3, AC-5), форма перехватчика (аудит-хук open, AC-2), 900 vs 1500 (AC-3 обе формы).
- Опыт: модуль tests/test_full_suite_profile_timeout.py на `"targets:\n"+sandbox.artel_target_entry()` — 5/5 зелёные; аудит-хук open не видит открытий настоящего targets.yaml за прогон, контрольное чтение видит.
- tests/test_invariants.py не проверяет «лишние» исключения — устаревшее исключение test_ac18 (:2340) ничего не краснит.
- Линт живых файлов (orchestrator/test_lint.py:186-189) флагует само построение `__file__`…/"targets.yaml"; config.TARGETS / config.ROOT/"targets.yaml" — не флагует.
- docs/codebase-map.md в config.COMMON_ZONES (config.py:983).

## Где остановился
Вердикт pass, SPEC-AUDIT.md написан, guard прогнан.

## Чего не хватило
Ничего существенного; инструменты cat/ls в оболочке шага отсутствуют — читать через Read/grep/sed.
