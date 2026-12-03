# Записка test_author — 01M8WJQ9266BZ64G4H5N3N86R9

## Выяснено
- Тесты обоих AC — долгоживущие, новый файл модуля `tests/test_advance_gates_acceptance.py` (в базе его нет; путь назван в zones SPEC). Каталог acceptance_tests/ пуст — планки нет.
- 6 функций без parametrize: 5 × test_ac1_* (по паре вход→выход), 1 × test_ac2_*. Первая строка каждой — `assert hasattr(acceptance, "node_test_name")`.
- `CriterionFile` хэшируется (frozen dataclass) — профиль должен быть хэшируемым: в тесте `namedtuple("Profile", "component report")`; `file_records` читает только `profile.component`.
- На базе: 6 failed, все AssertionError. На временном стабе (`full_name.split("[", 1)[0]` + вызов в сравнении acceptance.py:637): 6 passed; стаб откачен `git checkout`.
- `artel.py preflight`: все проверки пройдены.

## Не сработало
- `ls` в Bash недоступен (command not found); составные команды с `cd … ;` и относительными путями Bash отклоняет — давай абсолютные пути.

## Где остановился
- Шаг завершён. Карта кода (`scripts/codebase_map.py`) не регенерирована: правка вне tests/ у test_author откатывается — регенерировать разработчику.

## Чего не хватило
- Ничего существенного.
