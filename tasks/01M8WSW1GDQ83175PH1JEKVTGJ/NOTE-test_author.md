# Записка test_author

## Выяснено
- Планка: acceptance_tests/_docs_plank.py (помощники: build_commit через Popen, git_argv_spy, tree_files, disk_files); test_ac1_ac5_fewer_git_calls.py (разовый, красный — 5 failed на базе провалом assert); test_ac6_ac7_reference_equivalence.py (разовый, Зелёный с рождения — 119 passed на базе). Долгоживущий tests/test_docs_batch.py (AC-8, AC-9; 2 failed по find_spec).
- AC-5: B на базе 97c8d1f3 = 44 запуска git (литерал BASE_RUNS_S), L = 33. Стаб реализации дал зелёный AC-5 (оценка ≈ 28).
- AC-1 на базе — 8 запусков (rev-parse, ls-tree, шесть show), как в SPEC.
- Стаб корректной реализации (docs_batch, read_files, write_commit через `update-index -z --index-info`, record_fixation с artifact_sha = sha) — все 126 тестов зелёные; мутации (без проверки stderr update-index, без запасного show, сбой ls-tree как пустой список) ловятся. Стаб откачен (`git checkout --`, task-rm docs_batch.py).
- `update-index --index-info` на пути `tasks/<id>/../x.md` выходит кодом 0 со stderr — проверка stderr обязательна (AC-6 dotdot).
- AC-7 (б)–(д): голова пинится подменой gitcmd.branch_head_sha + обёрткой gitcmd.git на `rev-parse … ^{commit}`; в (б)/(д) ещё ls_tree_files.
- AC-8: добавлен третий ответ (`missing` пути с пробелом перед blob) — иначе заявленная в AC мутация «missing из 3+ слов неразобран» не ловится; AC-9: добавлен вход `docs/dd` против `docs/d` — ради заявленной мутации префикса.
- preflight: все проверки пройдены.

## Не сработало
- Bash `cd … && …` с относительными путями и `$f`-циклы отклоняются — только абсолютные пути, по одной команде.

## Где остановился
- Шаг завершён; карту docs/codebase-map.md не регенерировал (правка вне tests/ у роли откатывается).

## Чего не хватило
- Ничего существенного.
