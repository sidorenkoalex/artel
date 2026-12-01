# Записка spec_auditor — 01M8SY8BHP1ZE2MDBVDPCZAB82

## Выяснено
- Места SPEC в коде верны: check_finished ci.py:519, _verdict_of_runs ci.py:1707, _main_line_runs ci.py:1723 (селекторы по status — 1746, 1750), main_line_status ci.py:1780 (вызов вердикта 1860), гейт fsm_merge_gate.py:693/755, pin.py:91/112. Строки ТЗ (1696, 1849, 632/694) устарели, SPEC их поправил.
- _event_divergence (ci.py:797) уже на check_finished — менять не нужно.
- Существующие тесты с in_progress на main (test_main_ci_line.py:176, test_01m3sf7d…_main_ci.py:105,130, test_invariants.py:990, test_01m46d5zz…_ci_event.py:146-158) дают completed_at=None/нет — новое правило их не ломает.
- docs/codebase-map.md в config.COMMON_ZONES (config.py:988) — регенерация карты в зонах.
- Прецедент безопасной формы теста ожидания CI main: виртуальные часы time.monotonic в tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py:133-139.

## Вердикт: concerns
Отклонения: AC-4 без безопасной формы красной фазы (18 мин цикл), AC-4 проходит вхолостую при раннем отказе гейта, AC-4 одна точка решения (нет red→сразу, нет pin-update), формулировка «единственное изменение» в треб. 4 ложна буквально, треб. 2 не уточняет, чьи строки «считаю завершённой» идут в note.

## Где остановился
SPEC-AUDIT.md записан, guard прогнан.

## Чего не хватило
Ничего существенного.
