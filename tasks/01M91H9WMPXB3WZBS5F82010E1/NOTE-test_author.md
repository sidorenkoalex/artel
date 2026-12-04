# Записка test_author — 01M91H9WMPXB3WZBS5F82010E1

## Выяснено
- Все три AC — долгоживущие: AC-1/AC-2 дописываются методами в класс
  `ResolveSessionIdTest(TmpRootTest)` файла tests/test_lease.py (файл классового
  стиля — только методы существующего класса, импорты не трогать: sqlite3/schema/
  time/types импортируются внутри метода). AC-3 — новый файл tests/test_runner.py
  (pytest-стиль, фикстура `real_git` + add_synced_origin/use_catalog_fixture/
  use_role_map по образцу PytestJournalStepSandbox).
- Вывод FakeProc в AC-3 — только строка result (без итога pytest/Vitest) —
  указание Оператора на гейте SPEC.
- Первая попытка шага сдалась без тестов (отказ трассируемости).

## Не сработало
- `ls`/`cat` в Bash недоступны (command not found) — использовать find/Read/sed.

- Стаб корректной реализации (config/store/lease/runner) — все три теста
  зелёные; мутации «обёрнут и wait() без предела», «UPDATE без pid»,
  «touch пишет в журнал» — пойманы. Стаб убран, git status — только tests/.
- На базе все три падают AssertionError (проверки hasattr первой строкой).
- Каталог acceptance_tests/ пуст (все тесты долгоживущие) — preflight пройден
  целиком; plank-run отказывает «планки нет» — ожидаемо.

## Где остановился
Шаг завершён: test_ac1/test_ac2 в tests/test_lease.py (класс ResolveSessionIdTest),
test_ac3 в tests/test_runner.py.

## Чего не хватило
- Как трассируемость видит методы в tests/ без файлов в acceptance_tests/ — подтвердил только preflight.
