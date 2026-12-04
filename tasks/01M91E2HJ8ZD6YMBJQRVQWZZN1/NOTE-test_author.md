# Записка test_author

## Выяснено
- Все AC (1–5) — долгоживущие, дописаны методами: AC-1…AC-4 в конец класса
  `RoleLogPoolLeakCheckTest` (tests/test_doctor_canary_pool.py), AC-5 в конец
  `DoctorCommandTest` (tests/test_doctor.py). Каталога acceptance_tests/ нет.
- `store.green_canary_runs` сортирует по `created_at DESC`: «нечитаемая-дата»
  (кириллица) идёт первой — реализация обязана её пропустить (AC-3).
- Красная фаза: все 5 падают на первом `assert hasattr(...)` (AssertionError);
  прочие 130 тестов обоих файлов зелёные.
- Стаб корректной реализации (константа в config, функция в canary_pool,
  экспорт в __init__, строка после canary-trigger в cli.all_checks) зеленил
  все 5; мутация `>=` вместо `>` ловится AC-2. Стаб удалён, `git status` —
  только два файла tests/.
- preflight: все проверки пройдены.

## Не сработало
- `cat`/`ls` в Bash недоступны (command not found) — Read/grep.

## Где остановился
- Шаг завершён.

## Чего не хватило
- Нет.
