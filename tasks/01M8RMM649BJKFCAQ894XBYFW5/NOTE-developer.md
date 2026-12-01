# Записка developer

## Выяснено
- Реализация: acceptance.long_lived_targets/long_lived_texts/_function_span/_node_criterion_file, CriterionFile.problem; pull.py и fsm_autogate._plank_sources на новых функциях; plank_run._long_lived_arg(arg, t, task_id, target); guard.module_test_files, guard.indented_ac_marker_hits.
- Долгоживущие файлы задачи: module_test_files и targets_texts — 24 зелёных; advance_runs — AC-4, AC-5 зелёные.
- AC-2 (test_ac2_in_dev_run_takes_shared_function_nodes, оба случая) красен из-за гейта «код вне тестовых функций» (orchestrator/advance_gates/module_code.py, задача 01M8RMM0E4VHEF5CDCE1NREY70, влит в main и подтянут в ветку 7b5000fb0 уже после записи тестов): S в сцене новый на ветке и несёт модульный код и чужую функцию. advance_in_dev песочницы этот гейт не подменяет. С mock fsm_advance.module_code_gate оба случая зелёные → эскалация (правка теста — amend-tests).
- Тексты ошибок автогейта «перечень долгоживущих файлов не прочитан…» / «долгоживущий файл планки не прочитан…» держит models._PULT_BLAME_STARTS — начала сохранены.
- Запуск pytest из python -c: сторож conftest требует sys.argv вида pytest <файлы>.

## Не сработало

## Где остановился
- Тесты затронутых модулей, карта, эскалация по AC-2.

## Чего не хватило
- Знания, что гейт Т6а-1 уже в main и ломает сцену AC-2 (нашёл только прогоном).
