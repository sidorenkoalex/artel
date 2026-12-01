# Записка spec_auditor

## Выяснено
- Второй аудит (spec_sha 8069cef7…): решения Оператора 1–6 перенесены в SPEC,
  их утверждения о коде подтверждены (acceptance.py:339-344, :83-84;
  pull.py:735-740; plank_run.py:102, :298; orchestrator/acceptance.py:3338,
  :3508; tests/test_fsm_autogate_long_lived.py:15-35).
- Остаток: у `criterion_files` (подпись без t/conn) не задан канал имени
  кодовой ветки для `gitcmd.show(branch, rel, repo=)` — store.db() или "HEAD"
  в run_cwd (run_cwd в бою — рабочая копия или временный worktree
  appendix_tree.suite_tree:272-288, оба — git). Риск теста AC-3,
  навязывающего канал.
- `CriterionFile` строится позиционно 6 аргументами в
  tests/test_guard_plank_bans.py:105-106; узел-проблема в результате
  `criterion_files` требует поля с умолчанием (profile None уронит
  file_records :465).
- `_long_lived_arg` тесты не зовут (grep) — смена подписи безопасна.

## Не сработало
- `ls` нет в шелле; циклы `for` с `$f` отклоняются — один grep -E.

## Где остановился
- SPEC-AUDIT.md сдан: verdict concerns (О-1 канал ветки в criterion_files,
  О-2 поле CriterionFile с умолчанием, О-3 имена/отсутствующая функция),
  status ready, guard ок. Аудит завершён.

## Чего не хватило
- Канал «голова кодовой ветки» внутри функций без строки задачи — искал,
  откуда `criterion_files` взял бы имя ветки (store.task_branch требует conn).
