# Записка developer — 01M8SE352G4BYM2TDH4GHYYN86

## Выяснено
- Долгоживущие тесты: tests/test_01m8se352g4bym2tdh4ghyyn86_{appended_rule,module_exit,module_checkpoint}.py (не править).
- Проводка выхода: orchestrator/fsm_advance.py:544 tests_writing — словарь long_lived из _tests_writing_code_diff идёт в покрытие (values), в _tests_writing_long_lived_gate, в extra сухого сбора (sorted keys) и в _tests_writing_manifest_gate (paths).
- guard: _parse_python_bytes :5147, code_outside_tests_digest :5217, test_function_occurrences :5241, long_lived_function_digests :5093, _group_of :4063, long_lived_sign_hits :4328.
- Т6б: advance_gates/acceptance.py _function_span/_function_text (правило строк Т5).

- Сделано: guard (appended_test_functions, function_plank_group, appended_function_shape_errors, appended_function_errors, qualified_function_text, module_imports_text, __test__=False) — appended_rule 63/63; tests_writing (_task_zones/_module_files, code_diff ключи-узлы, гейт, перечни, подсказка) — module_exit 41/42 (кроме AC-9 предпроверки); checkpoint (_test_author_own_paths + base_file_bytes) — AC-6 11/11.
- Сторож test_01m4p4zp37wv81410ytzhkqc8d_preflight.py::test_ac9_transition_guard_calls_equal...: функции guard в ТЕЛЕ _tests_writing_long_lived_gate == функции guard, названные в preflight.py — preflight обязан звать те же (module_test_files, appended_test_functions, module_imports_text, appended_function_errors, qualified_function_text).
- test_form нельзя импортировать в tests_writing на уровне модуля (цикл test_form→test_integrity→two_sided→tests_writing) — импорт внутри гейта.

## Не сработало
- pytest -n 8 (xdist) в шаге валится «node down» — гонять с -p no:xdist.

- runner.own_long_lived_test и preflight._module_files готовы; все 3 долгоживущих файла задачи зелёные (63+42+15). Карта регенерирована. PLAN.md (status draft) с 4 приложениями skills/*, git apply --check прошёл (собран python-скриптом через difflib + строка diff --git).

## Где остановился
- Шаг 2 (01.12): код уже закоммичен пультом (73b4c277c). Долгоживущие задачи 120/120 зелёные; long_lived_transitions/step_end_to_end/dry_collect/test_groups/manifest/advance_runs — 49 зелёных; guard по PLAN — ок. Соседние тесты (282) зелёные. PLAN.md — status: ready, guard ок. Шаг завершён; в worktree незакоммичен только built_at_sha карты.
- Прогон 17 файлов одним вызовом не укладывается в 10 минут — делить по 6–8 файлов.

## Чего не хватило
- Пачка тестов labelled_gates+preflight тяжёлая (>5 минут) — заранее не видно.
