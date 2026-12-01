# Записка spec_auditor

## Выяснено
- Факты SPEC о местах в коде сходятся: ci.py:2005 trigger_rerun, :2047 watch, :2054 rerun_started, :2027 _pipeline_project, :18 import time; config.py:222.
- Сигнатура на main: trigger_rerun(branch, run_id="", repo=None) — строка поверхности SPEC без repo и без умолчания.
- AC-5 зелен на текущем коде: старый итог «запущен, ожидание завершения: HTTP 502» -> rerun_started истинно, подделанный статус зелёный -> «стал зелёным». Ловимой мутации нет.
- AC-2/AC-4 проверяют предел только сверху («не больше остатка»): мутация «второй watch с timeout=60» проходит, а это ровно случай 01.12.
- Существующие тесты с настоящим trigger_rerun отдают watch код 0 — не ломаются.
- docs/codebase-map.md и tests/ — в COMMON_ZONES (config.py:983).

## Где остановился
SPEC-AUDIT.md: вердикт concerns.

## Чего не хватило
Формулировок итога (число повторов, истёкший потолок) и имён функций часов (monotonic/sleep) в SPEC — тест пишется до кода.
