# Записка developer

## Выяснено
- Правка — одна: `orchestrator/acceptance.py::_ci_job_run` передаёт
  `appendix_refusal=lambda head: _appendix_ci_refusal(conn, task_id, repo, head, base)`,
  `base = entry.get("base") or config.MAIN_BRANCH`.
- 4 файла (два долгоживущих задачи + два файла зон) — 82 passed.
- docs/codebase-map.md регенерирована (новые файлы tests/ от test_author).
- guard на PLAN.md — ок; PLAN status: ready.

## Не сработало
- guard.py на каталог задачи целиком — «Is a directory»; гонять по файлу.

## Где остановился
- Готово, сдано в ready.

## Чего не хватило
- Ничего существенного.
