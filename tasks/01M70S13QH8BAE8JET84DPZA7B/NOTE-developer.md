# Записка developer

## Выяснено
- Реализовано в `orchestrator/acceptance.py`: `compose_protection_refusal`, `compose_key_refusal`,
  `compose_env_file_refusal`, класс `_ComposeGit` (треб. 9–13), `_compose_paths_refusal` (до копии/docker),
  `_compose_env_files_refusal` (после второго `config --no-interpolate`), `_compose_stand_run` — часть
  после копии шаблона; уборка копии — `finally` в `_compose_report_run`. Версия правила «4: …».
- `doctor`: `_compose_paths_problems` в `project_checks.py`, после `skip` роли и до `find_docker`.
- ANSWER-2 отработан: п. 1 — копия шаблона через `tempfile.mkstemp` + `os.replace` (не идёт по ссылке);
  п. 2, 3 — уже были в коде, сверка записана в PLAN. Сторож — `tests/test_compose_env_copy.py`.
- Прогоны после ANSWER-2: все файлы compose зелёные (см. PLAN).

## Не сработало
- `pytest -n 8` в шаге роли: воркеры xdist падают («node down») — гонять последовательно.
- `unlink` + `open(target, "xb")` для копии: параллельные прогоны одного дерева сталкиваются
  (`test_ac9_consecutive_and_concurrent_runs_get_distinct_names` красный) — заменено на `os.replace`.

## Где остановился
- Шаг завершён: PLAN `ready`, карта регенерирована.

## Чего не хватило
- Ничего существенного.
