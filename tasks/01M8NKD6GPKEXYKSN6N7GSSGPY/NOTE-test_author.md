# Записка test_author — 01M8NKD6GPKEXYKSN6N7GSSGPY

## Выяснено
- Все 6 AC покрыты долгоживущими файлами (требование 8), каталог acceptance_tests/ пуст — прецедент 01M8MNQ40V4ZF1T3B41RBMZQBV; `plank-run` при пустой планке отказывает «планки нет», это норма.
  - tests/test_01m8nkd6gpkexyksn6n7gssgpy_unsent_rules.py — AC-1, AC-4 (малый, чистые функции `unsent.branch_problem`/`ref_resend_decision`, импорт в теле теста).
  - tests/test_01m8nkd6gpkexyksn6n7gssgpy_unsent_doctor.py — AC-2, AC-3, AC-5, AC-6 (средний, `origin_real_git`, настоящий `doctor.cmd_doctor`/`all_checks`).
- Запуски git «проверки/досылки» тест отличает по кадру стека модуля `orchestrator.doctor.unsent` (AC-2 (и), AC-3): код проверки и досылки обязан жить в unsent.py (требование 7), иначе счёт/подмена его не увидят.
- Имя строки — `task-branch-sync`; строки вывода ищутся regex `[метка] имя:`.
- Клон артели в RealGitSandbox — symlink на root: [FIX] clone-hooks/git-hooks печатаются в КАЖДОМ прогоне `--fix` (перетирают core.hooksPath), AC-6 (д) вычитает строки [FIX] прогрева.
- RealGitSandbox не зовёт isolate_orphan_sweep — файл зовёт сам.
- Стаб-валидация: 48/48 зелёные, 17 мутаций стаба ловятся; стаб удалён, cli.py возвращён git checkout.
- Красная фаза: 43 красных по отсутствию модуля/строк; 5 зелёных с рождения (AC-6 б, в, г, з, к — «чего команда не делает»).

## Не сработало
- ls/cat/sed не в PATH или требуют подтверждения — /bin/ls, Read, python-скрипт.

## Где остановился
Готово: preflight пройдена. Карту кодовой базы (scripts/codebase_map.py) не регенерировал — правка docs/ вне права test_author; регенерирует разработчик/пульт.

## Чего не хватило
Как отличить запуски git одной проверки внутри настоящего all_checks — ушло на разбор; решено кадром стека модуля.
