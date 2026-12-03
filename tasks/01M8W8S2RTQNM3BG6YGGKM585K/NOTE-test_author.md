# Записка test_author — 01M8W8S2RTQNM3BG6YGGKM585K

## Выяснено
- Все AC — долгоживущие (SPEC: tests/test_01m8w8s2rtqnm3bg6yggkm585k_*.py); каталог acceptance_tests/ пуст, plank-run отвечает «планки нет» — ожидаемо.
- Файлы: `_random_rule.py` (AC-1..AC-4, малые на `test_lint.random_input_findings`), `_form_node.py` (AC-5 узел `form_findings`, AC-6 `form_gate` с подменой gitcmd, tmp_root), `_no_repeats.py` (AC-7, FunctionsSandbox, настоящий git, large).
- Свои файлы без `import random` (только в строковых образцах).
- AC-5: «прежние находки» считаются в тесте прежним составом узла через guard.lint_errors_from_files (кроме tests/sandbox.py) + guard.pytest_style_errors_from_files с базой тройки — значит правило НЕ должно попадать в guard.lint_errors_from_files, только прибавляться в узле.
- Строка находки в AC-1/AC-3 сверяется по метке `# <-tag` в образце: для имени уровня модуля — строка ЧТЕНИЯ в функции (для декоратора — строка декоратора).
- На базе: 45 красных (43 — «функции ещё нет», AC-7 — эскалация «тест зависит от случайного зерна»). Со стабом (правило + узел + условие `is_canary or not is_artel` перед `_seed_repeats_escalate`) — 45 passed; стаб снят.
- preflight: все проверки пройдены.

## Не сработало
- `cat`/`ls` в шелле недоступны — запись через Edit/python.

## Где остановился
- Шаг завершён. Карту кода (scripts/codebase_map.py) не регенерировал: правка вне файлов задачи откатывается пультом.

## Чего не хватило
- Ничего существенного; дольше всего — выбор, как считать «прежние находки узла» в AC-5.
