# Записка test_author

## Выяснено
- Все три AC — долгоживущие, два новых файла в tests/ (неотслеживаемые, коммитит пульт):
  - tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py — AC-1, AC-2; красны на базе AssertionError (итог «не начат» с TREE_DIFFERS).
  - tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_equal_trees.py — AC-3, «Зелёный с рождения» (раздел SPEC), отдельный файл.
- Стенд: light_transition + запись внешнего проекта full_suite: ci, база из (develop, trunk, stable, release), monkeypatch ci.head_sha / ci.job_full_suite / acceptance.suite_tree_hash / acceptance.gitcmd.is_ancestor / acceptance.full_suite / acceptance._appendix_ci_refusal (последняя подмена названа SPEC; guard ловит только patch/patch.object закрытых, monkeypatch.setattr — нет, прецеденты в tests/).
- Стаб (передача appendix_refusal=lambda head: _appendix_ci_refusal(conn, task_id, repo, head, entry.get("base") or config.MAIN_BRANCH) в `_ci_job_run`) — 3 passed; мутация «база config.MAIN_BRANCH» ловится AC-1. Стаб убран, acceptance.py чист.
- preflight: все проверки пройдены. Планка acceptance_tests/ пуста, поэтому plank-run отказывает «планки нет» — это ожидаемо.

## Не сработало
- Дописывать функции в файлы зон tests/test_01m5xzskk8…_ci_full_suite.py / test_01m6trky…_ci_result.py: `guard.module_test_files` исключает долгоживущие файлы других задач (имя начинается с id задачи), трассируемость их не видит. Правку откатил.
- `cat`/`ls` в Bash недоступны (command not found) — Read/find/Edit.

## Где остановился
- Готово. docs/codebase-map.md не регенерировал (вне зоны test_author; правку откатил) — карту с новыми файлами tests/ регенерирует разработчик.

## Чего не хватило
- Правила «файл модуля из зон ≠ долгоживущий файл другой задачи» (guard.py:5031 module_test_files) в скиле test-authoring.
