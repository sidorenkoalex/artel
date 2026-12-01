# Записка spec_auditor (аудит 3, spec_sha 1cf5cfda)

## Выяснено
- Строки SPEC верны: ci.py:18/2005/2027/2033/2047/2050/2054(2069 return), config.py:222 (GH_TIMEOUT_SEC=60 на :181), ci_rerun.py:119-126/315; гейт мержа зовёт trigger_rerun на fsm_merge_gate.py:373.
- time.* в ci.py — только monotonic в gh_bytes (:156-182); gh_bytes зовёт только forge.py:629. Подмена ci.time безопасна.
- Существующие тесты с настоящим trigger_rerun: watch отвечает кодом 0 либо HTTP 502 рубит путь раньше (rerun/run list) — новый цикл их не тронет, настоящих пауз не будет.
- docs/codebase-map.md в config.COMMON_ZONES (:983) — регенерация карты в зонах.
- Решения №1 и №2 гейта отражены в SPEC.

## Где остановился
SPEC-AUDIT.md: concerns, 3 мелких отклонения: (1) AC-1 без ложного случая «rate limit … (HTTP 403)»; (2) итог «повторы, затем не временный отказ» без критерия; (3) равенство timeout остатку при дробном остатке (gh: timeout int) не задано.

## Чего не хватило
Опыта с настоящим gh run watch при 5xx (stderr против stdout) — без сети не проверить.
