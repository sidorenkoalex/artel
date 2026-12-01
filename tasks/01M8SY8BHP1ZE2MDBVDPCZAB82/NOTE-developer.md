# Записка developer — 01M8SY8BHP1ZE2MDBVDPCZAB82

## Выяснено
- Правка только в orchestrator/ci.py: `main_check_verdict` (бывш.
  `_verdict_of_runs`, имя оставлено ссылкой) на `check_finished`;
  селекторы подписей в `_main_line_runs` на `check_finished`; в
  `main_line_status` список `reread` по проверкам с не-None вердиктом,
  `note = _with_reread(итог, reread)`.
- docs/codebase-map.md регенерирована (новая публичная функция).
- Зелёные: оба долгоживущих файла задачи, test_main_ci_line,
  test_01m46d5…_ci_event, test_01m6trm…_main_ci_wait (42 passed, 2 мин).

## Не сработало
- —

## Где остановился
- PLAN.md status: ready, guard ок. Код не закоммичен — коммитит пульт.

## Чего не хватило
- Ничего.
