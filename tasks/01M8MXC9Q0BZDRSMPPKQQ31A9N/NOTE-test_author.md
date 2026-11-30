# Записка test_author

## Выяснено
- Все AC — свойства кода → только долгоживущие файлы, планка `acceptance_tests/` пуста (plank-run отвечает «планки нет» — это ожидаемо):
  - `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_rule.py` (малый): AC-1 (`notes.backlog_task_rows`), AC-2 и AC-4 (`misc_checks.backlog_task_rows_verdict`), п.2 и п.7 указания Оператора.
  - `tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py` (средний): AC-3, AC-5, AC-6, п.1 (`test_ac4_held_record_reaches_check_line`), п.5 (`test_ac5_clone_dir_not_a_repository_is_skip_like_no_clone`, песочница `tmp_root`).
- Песочница: `real_git` + `clone_artel_from_origin(origin)`; правки origin — из отдельного клона-толкателя; главная копия несёт документ-обманку (ловит чтение главной копии). «Без записи» — `tests.sandbox.shared_state_snapshot` до/после каждого вызова `check_backlog_task_rows`.
- Удержанная запись note — JSON `{"kind": "set-state", "key", "text"}` в `config.ROOT/.artel/notes-pending/*.json` (notes.py:239,336).
- Сравнение текста строки с выводом verdict (п.3) — множеством слов без краевых знаков препинания (`parts()`).
- Команда исправления в тестах проверяется вхождением (`'note --set-state "в задаче X" --text "закрыто X"' in command`), не равенством — префикс `artel.py` допустим.
- Слова неоднозначности ищутся подстрокой «неоднознач» (без учёта регистра); вид `divided` — «задача поделена на», `absent` — «задачи нет в базе».

## Не сработало
- (нет)

## Где остановился
Тесты написаны, красны (AttributeError) — 81 шт.; стабом корректной реализации все 81 зелёные; мутации «pending=[] в подключении», «чтение рабочего дерева клона», «ключ удержанной записи по усечённой строке» ловятся. Стаб откачен (git checkout), код не тронут. preflight — все проверки пройдены.

## Чего не хватило
- Карта `docs/codebase-map.md` не регенерирована: test_author правит только свои файлы tests/ — регенерировать разработчику.
