# Записка developer

## Выяснено
- Реализовано в `orchestrator/acceptance.py`: `compose_protection_refusal`, `compose_key_refusal`,
  `compose_env_file_refusal`, класс `_ComposeGit` (треб. 9–13), `_compose_paths_refusal` (до копии/docker),
  `_compose_env_files_refusal` (после второго `config --no-interpolate`), `_compose_stand_run` — часть
  после копии шаблона; уборка копии — `finally` в `_compose_report_run`. Версия правила «4: …».
- `doctor`: `_compose_paths_problems` в `project_checks.py`, после `skip` роли и до `find_docker`.
- `repo_context` в acceptance импортируется лениво (на верхнем уровне его нет — NameError).
- Записи песочниц: правлены compose_run, tree_bounds, record_line, compose_docker, role_requests
  (`no_paths` = compose_file + шаблон); role_env_compose и doctor_compose_stands не тронуты (не нужно).
- Прогоны: protection_rules 48/48, compose_paths 145/145, compose_fifo 2/2; смежные файлы compose — зелёные.
- Мутации `--full-tree` и уборки копии пойманы долгоживущими тестами.

## Не сработало
- `pytest -n 8` в шаге роли: воркеры xdist падают («node down») — гонять последовательно.

## Где остановился
- Код и тесты готовы, карта регенерирована; PLAN.md, guard.

## Чего не хватило
- Ничего существенного.
