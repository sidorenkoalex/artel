# Записка developer — 01M8W8RHPJDDJJDB2XF663V843

## Выяснено
- Код (orchestrator/mutation_run.py: profile_refusal, run_command, _reported_component) — в коммите 95a6aeead; 12/12 долгоживущих зелёные в среде роли.
- Отказ гейта (AC-4 «контрольный прогон — итог неизвестен») — среда: гейт гоняет долгоживущий файл
  интерпретатором pyenv 3.13.12 без pytest-timeout (в выводе гейта «Unknown config option: timeout»,
  «[stack] venv не найден»). Внутри теста config.VENV_DIR — песочница, stack._main_copy_root() из
  worktree проекта даёт .artel/projects/artel/repo (там нет .artel/venv) → sys.executable = pyenv →
  внутренний pytest с `-p timeout -p xdist` не стартует → отчёта нет → «итог неизвестен».
- Воспроизведено в шаге: подмена stack.pytest_python_executable на /usr/bin/python3 даёт тот же текст провала.
- Внешний прогон гейта идёт pyenv-питоном потому, что запись пульта теперь компонент с report
  (_run_full_suite_reported берёт `python3` команды как есть, по PATH пульта), а не через _pytest_command.

## Не сработало
- Починить в зоне нельзя: run_command обязан отдавать ["python3","-m","pytest"] (AC-1), канал прогона —
  acceptance._pytest_command (вне зон, требование 4/«Не входит»).

## Где остановился
- PLAN status: escalate с батчем вопросов Оператору.

## Чего не хватило
- Лога контрольного прогона гейта (во временном каталоге, удалён) — пришлось воспроизводить подменой интерпретатора.
