# Записка spec_auditor (аудит 2, spec_sha 6b46c67c)

## Выяснено
- Номера строк SPEC верны: ci.py:18/2005/2027/2033/2047/2054, config.py:222, ci_rerun.py:119-126/238/315. Гейт мержа зовёт trigger_rerun на fsm_merge_gate.py:373 (ТЗ: :312 — устарело).
- time.* в ci.py только в gh_bytes; gh использует subprocess timeout — подмена ci.time безопасна.
- Существующие тесты с настоящим trigger_rerun отдают watch код 0; подделки с HTTP 502 обрывают путь до watch — ничего не ломается.
- Журнал 01.12 согласуется: текст 502 был в stderr.

## Где остановился
SPEC-AUDIT.md: concerns, 3 мелких отклонения: AC-1 не покрывает «connection refused»/«TLS handshake timeout»/«unexpected EOF»; текст итога при «gh молчал» последнего watch не задан; итог одиночного не временного отказа не закреплён тестом.

## Чего не хватило
Опыта с настоящим gh (stderr против stdout) — без сети не проверить.
