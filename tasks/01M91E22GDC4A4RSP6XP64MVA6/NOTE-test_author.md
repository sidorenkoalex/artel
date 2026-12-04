# Записка автора тестов

## Выяснено
- Все AC — долгоживущие, дописаны методами в существующие классы unittest:
  AC-1, AC-5 → tests/test_pin.py::AlreadyAtRunShaTest; AC-2, AC-3 →
  tests/test_pin.py::PinToShortGreenShaTest (ConnRealGitSandbox); AC-4 →
  tests/test_pin_update_stale_cycles.py::CycleCommandTest.
- Импорты, которых нет в шапке файла (doctor, canary, capture, sqlite3,
  datetime), — локально в теле метода: шапку файла модуля трогать нельзя.
- doctor.Check — namedtuple(name, status, detail): текст — поле `detail`.
- На базе: AC-1..AC-4 красные AssertionError, AC-5 зелёный (раздел SPEC
  «Зелёный с рождения»).

## Не сработало
- grep с `cd … &&` и относительными путями — запрос подтверждения; только абсолютные пути.

- Валидация стабом (latest_green_ancestor_run + вызов в cmd_pin_to,
  _report_stale_cycles с параметром заголовка, момент после reset, IN
  (pin обновлён, pin откатан) в check_stale_cycles): все 16 тестов двух
  файлов зелёные; стаб откатан `git checkout --`.
- preflight: все проверки пройдены. plank-run отказывает «планки нет» —
  ожидаемо: acceptance_tests/ пуст, все тесты долгоживущие.

## Где остановился
- Шаг завершён: тесты написаны, краснота объяснена, preflight зелёный.

## Чего не хватило
- Правило, куда в классовом файле дописывать малый тест без песочницы, искал в скиле.
