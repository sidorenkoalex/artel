# Записка spec_auditor (визит по SPEC 80febfc7)

## Выяснено
- Номера строк SPEC по main 4a90f245 сходятся: acceptance.py 1370 (RULE), 1382, 1630, 1684, 1815, 1872, 1917, 1933, 2018, 4346-4347, 5113; project_checks.py:748 (origin/main :768).
- Решения гейта 1–10 перенесены в SPEC полностью; 16 исходов AC-4 сверены.
- Отклонение 1: отказы второго `config --no-interpolate` (предел/код/не JSON) и нечитаемый/не UTF-8 compose_file не утверждаются ни одним AC (в AC-4 — только уборка) — fail-open не ловится.
- Отклонение 2 (обход): env_file/шаблон под no_paths, но неотслеживаемый (.env.local в .gitignore) — роль кладёт его в рабочую копию; гейт зон (fsm_advance.py:852) видит только коммиты, прогон гейта внешнего проекта — на рабочей копии (advance_gates/acceptance.py:535-540).
- Отклонение 3: не проверено, что `config --no-interpolate` проходит при `${VAR}` в типизированных полях (ports, cpus).
- Существующие тесты: второй config их не ломает (configs[0], len>=1); include/extends в песочницах нет.

## Не сработало
- `docker`, `which`, составные команды с grep/awk — отклоняются песочницей; работает `git grep -n ... <rev> -- файл` и `git show rev:файл | sed -n`.

## Где остановился
- SPEC-AUDIT.md записан: verdict concerns, status ready, guard ок.

## Чего не хватило
- Опыта с Docker (запрещён в шаге) — утверждения о Compose v2.39.4 приняты по решению 5.
