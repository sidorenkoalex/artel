# Записка spec_auditor (аудит 2, spec_sha 1cee5c8d)

## Выяснено
- Факты SPEC о коде подтверждены заново: notes.py:185-189,250,419,543-572,695,896,1129,1654-1657; fsm.py:38,1228-1231; schema.py:276; catalog.py:1171; artel.py:2610; misc_checks.py:37; git_hooks.py:363-377; branch_freshness.py:43-54; repo_context.py:78-82 (clone_path без заведения).
- Пять пунктов возврата 1 закрыты в SPEC.
- Новые находки: (1) AC-3 не держит передачу удержанных записей в подключении (pending=[] в check_backlog_task_rows проходит все AC); (2) AC-4 не требует строки длиннее 80 знаков с ключом в последней ячейке — сравнение ключа с усечённым `row` проходит; (3) порядок `parts` не задан, а AC-3 требует равенства текста; (4) AC-6(г) «во всех вызовах AC-3, AC-5» читается и как all_checks, который пишет БД (orphans/leases/map_growth) и fetch-ит клон (branch_freshness); (5) требование 5 сужает «строки файла» ТЗ до строк таблиц.
- Существующие тесты с all_checks (test_doctor — подмножества; gitlab_doctor_probe:264-274 — разность near/far; project_area:793 — фильтр hooksPath) от новой строки не ломаются.

## Не сработало
- Опыт git во /tmp не разрешён песочницей (запись вне рабочих каталогов).

## Где остановился
SPEC-AUDIT.md: verdict concerns, status ready.

## Чего не хватило
Формат удержанной записи — notes.py:336-351 `_hold_pending` (json request: kind/key/text).
