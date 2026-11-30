# Записка spec_auditor — 01M8NKD6GPKEXYKSN6N7GSSGPY (пятый аудит, SPEC 3220c521)

## Выяснено
- Решение гейта №4.1 перенесено: требование 1 (третий текст warn), AC-2 (з), (и), AC-6 (з). Факты по origin/main 30496b05 сходятся: gitcmd.py:2066, :1492; fixation.py:175/189–193/196; ignored_artifacts.py:56; cli.py:120/247/248/330/334/335/359; artifact_branch.py:573–592.
- Опыт git 2.50.1: for-each-ref refs/heads/<нет> — код 0, пусто; rev-parse --verify --quiet — ненулевой.
- Существующие тесты с cmd_doctor(fix=True) не ломаются (refixation:568 сверяет наличие инцидента; origin_sweep охранён флагом sweeping).

## Не сработало
- Bash с `$VAR`, `$?`, `cd …; grep` требует подтверждения — использовал `cd … && git show origin/main:<файл> | sed`.

## Где остановился
SPEC-AUDIT.md сдан: verdict concerns, status ready, guard ок. Отклонения: (1) порядок «строка "голова не прочитана" только после исключений» не закреплён AC-2 (и); (2) AC-2 (и) без образца безопасного перехвата git. Справочно: AC-6 (з) вторая половина — повторяемая запись DOCS_REF_UNREAD_ACTION.

## Чего не хватило
Рабочая копия на 35 коммитов позади origin/main — номера строк надо сверять через git show origin/main.
