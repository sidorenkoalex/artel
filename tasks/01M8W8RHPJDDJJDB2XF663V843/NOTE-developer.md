# Записка developer — 01M8W8RHPJDDJJDB2XF663V843

## Выяснено
- Реализация в orchestrator/mutation_run.py: `_reported_component` (поля единственного компонента
  с `report` из targets.target), `profile_refusal` (мульти/чужой раннер — как прежде; у компонента
  с отчётом — отказ при непустом workdir/install/env/tools/report_args/select, report не junit-xml,
  команде не pytest), `run_command` (список `command` компонента, иначе suite_run._profile_command).
  `_profile_refusal` — синоним. Карта регенерирована.
- Долгоживущий файл задачи: 12/12 зелёные (6.8 с).
- tests/test_01m5pwfg…_mutation_run_texts.py, tests/test_01m6yhh8…_poll_step.py — зелёные.

## Не сработало
- tests/test_01m5npkp…_mutation_run.py в среде роли: 17/17 таймаут (и тест регистрации команды) —
  среда (обёртка git роли), не правка; проверять CI/suite-run.

## Где остановился
- PLAN ready, guard прогнан. Шаг сдан.

## Чего не хватило
- Способа прогнать песочницы RealGitSandbox в среде роли без зависания.
