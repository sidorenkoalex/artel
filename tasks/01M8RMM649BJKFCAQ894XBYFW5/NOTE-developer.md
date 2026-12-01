# Записка developer

## Выяснено
- Реализация завершена (коммит-чекпоинт 183634f15 + карта): acceptance.long_lived_targets/long_lived_texts/_function_span/_node_criterion_file, CriterionFile.problem; pull.py и fsm_autogate._plank_sources на новых функциях; plank_run._long_lived_arg(arg, t, task_id, target); guard.module_test_files, guard.indented_ac_marker_hits.
- Долгоживущие файлы задачи: module_test_files и targets_texts зелёные; advance_runs — AC-4, AC-5 зелёные; AC-2 (оба случая параметра) красен.
- Причина AC-2: гейт «код вне тестовых функций» (orchestrator/advance_gates/module_code.py, задача 01M8RMM0E4VHEF5CDCE1NREY70, подтянут в ветку 7b5000fb0 после записи тестов) отклоняет in_dev раньше прогона: S в сцене новый на ветке, несёт код вне функций и чужую функцию test_ac1_… вне перечня. С подменой fsm_advance.module_code_gate оба случая зелёные. Код задачи тут ни при чём → PLAN status: escalate, правка теста — amend-tests.
- Тесты затронутых модулей (15 файлов, autogate/plank_run/pull/long_lived/criterion/guard) — 130 passed.
- Начала текстов «перечень долгоживущих файлов не прочитан…» / «долгоживущий файл планки не прочитан…» держит models._PULT_BLAME_STARTS — сохранены.

## Не сработало
- pytest -n 4 в шаге: воркеры падают «node down» — гонять последовательно.

## Где остановился
- PLAN.md: status escalate с вопросом по AC-2.

## Чего не хватило
- Знания, что гейт Т6а-1 уже в main и ломает сцену AC-2 (нашёл только прогоном).
