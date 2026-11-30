# Записка test_author

## Выяснено
- Раскладка планки:
  - tests/test_01m8q2fwd0gregwqvfg44az8nn_state_changes.py — AC-1 (medium): 17 вариантов + «без изменений» + ссылка repo -> root. Зелёный с рождения, 19 тестов, ~21 с.
  - tests/test_01m8q2fwd0gregwqvfg44az8nn_scope_rule.py — AC-3, правило на `pytest_style_errors_from_files` (small). Красен: старый текст.
  - tests/test_01m8q2fwd0gregwqvfg44az8nn_size_rules.py — AC-4, правило на `long_lived_errors_from_files` (small). Зелёный с рождения.
  - tests/test_01m8q2fwd0gregwqvfg44az8nn_mechanism_removed.py — AC-5 (small). Красен: механизм на месте.
  - acceptance_tests/test_snapshot_users_untouched.py — AC-2 (разовый): `changed_paths()` + `pytest.main` в процессе. Зелёный.
  - acceptance_tests/test_kept_shared_state_rules.py — AC-3/AC-4 (разовый): статика тел AC-1 файла правил + вызов его тестов по меткам parametrize + мутации обёрткой публичных функций guard (monkeypatch). AC-3 красен, AC-4 зелёный.
- `store.db()` при открытии мигрирует схему и сеет `task_counters` — варианты БД в AC-1 идут через `sqlite3.connect(config.DB)` + backup/restore.
- Мутации AC-1 проверены в памяти дочернего процесса: всегда []→17 красных; без origin→origin_push; размер без содержимого→2 same_length; os.stat и followlinks=True→вариант ссылки; подмена «индекс»→«HEAD»→index.
- Стаб (одна строка текста отказа в guard.py + правка AC-1 и пар файла правил) → планка 13/13, долгоживущие 91/91; стаб откатан `git checkout`. AC-5 стабом не проверялся (стаб = вся реализация).
- Мутации AC-3 (правило снято / чужой уровень / отказ на любой scope) роняют нужные тесты scope_rule.
- Сторож роли отказывает `pytest.main` из `python -c` без пути файла в `sys.argv`.
- «Заменяет: tests/…shared_readonly.py::…» не написано: AC-5 ищет `shared_readonly` и в новых файлах задачи — замена названа словами.
- Неалитерал scope: допускаются необязательные обратные кавычки вокруг выражения (сейчас guard их ставит).

## Где остановился
Готово: plank-run (до стаба) — 6 failed (только AC-3), 7 passed; preflight — все пункты пройдены.

## Чего не хватило
Сведений о том, что `store.db()` пишет в БД при открытии (seed task_counters): нашёл только по провалу варианта.
