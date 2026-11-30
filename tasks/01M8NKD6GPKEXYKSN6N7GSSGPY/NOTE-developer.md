# Записка developer — 01M8NKD6GPKEXYKSN6N7GSSGPY

## Выяснено
- Реализация: orchestrator/doctor/unsent.py (branch_problem, ref_resend_decision, live_lease_tasks, check_task_branch_sync, _fix_unsent_open_refs); подключение — cli.py (all_checks после check_branch_freshness; cmd_doctor --fix после _fix_unsent_closed_refs), фасад __init__.py (+ parallel_limit). Карта регенерирована.
- Живой lease — parallel_limit.busy_other_tasks(conn, "") (пустой id: своя задача не исключается).
- Голова кодовой ветки — for-each-ref с точным сравнением refname (код 0 и пусто — ветки нет, иначе «не прочитана»).
- Оба долгоживущих файла задачи: 48/48 зелёные; тесты требования 8 и соседние doctor-тесты (239) зелёные.

## Не сработало
- pytest -n 4 — сторож роли считает это полным прогоном; гонять файлы последовательно.

## Где остановился
Готово, PLAN.md status: ready.

## Чего не хватило
—
