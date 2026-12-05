# Записка test_author

## Выяснено
- Долгоживущие AC-1…AC-6, AC-11 — 7 функций, дописанных в конец
  tests/test_scenario_limit.py (имена test_ac<n>_* ТА1а там заняты — новые
  уникальны; импорты локальные; AC-5 — фикстура light_transition, AC-6 —
  ModuleSandbox в теле с finally doCleanups()).
- Планка (разовые): _stand.py (сборка на ModuleSandbox), test_ac7_in_dev_gate,
  test_ac8_gate_states, test_ac9_spec_gate_record, test_ac10_diff_scope,
  test_ac12_code_branch_boundary.
- AC-7: стенд ModuleSandbox.advance_in_dev, поле fixtures: [tmp_path] — без
  гейта ветка доходит до verifying (real_git в песочнице нет, приёмка красна),
  поэтому вызов гейта вне `if _run_gates` виден по состоянию.
- approve при испорченном targets.yaml на базе проходит; «Рамка: тридцать» в
  «Деление» — отказ approve. Кодовая ветка «нет в git» — `git worktree remove`
  + `git branch -D` в песочнице.

## Не сработало
- В Bash нет ls/cat; task-rm не удаляет каталоги (пустой stub_backup/ остался
  в каталоге документов — не файл, в git не попадает).

## Где остановился
- Готово: база — 21 failed планки и 7 failed долгоживущих, все провалом
  проверки (hasattr / перехват ValueError); preflight — все пройдены.
- Стаб-валидация: временный стаб (5 файлов кода) — 23 passed долгоживущих,
  21 passed планки; мутации «гейт вне code_diff» (AC-12) и «гейт вне
  _run_gates на in_dev» (AC-7) пойманы. Код возвращён из копий, git status —
  только tests/test_scenario_limit.py.

## Чего не хватило
- Дольше всего искал, как стенд перехода из in_dev доходит до verifying и чем
  его остановить (real_git нет в наборе песочницы → взял tmp_path).
