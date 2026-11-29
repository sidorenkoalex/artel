# Записка test_author — 01M70S01R1H22M9EEYC2ATXSNG

## Выяснено
- Все AC — долгоживущие, в tests/ кодовой ветки, двумя файлами по размеру:
  - `tests/test_01m70s01r1h22m9eeyc2atxsng_compose_init.py` (medium): AC-1, AC-2 (parametrize tests/dependency/both), AC-3. Фикстура `stand` и помощники импортированы из `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py` (guard разрешает).
  - `tests/test_01m70s01r1h22m9eeyc2atxsng_override_rule.py` (small): AC-4.
- Файл перекрытия наблюдается по снимку `files` подменённого docker у вызовов `up` и `run` (последний `-f`, имя `compose.json`).
- Красная фаза: AC-1/AC-2/AC-4 красны (нет `init`, версия «2: »), AC-3 зелёный с рождения.
- Валидация стабом (`dict(..., init=True)` в `_compose_override`, строка «3: services -ports +labels +init; …»): 78 passed вместе с файлом ядра compose_run. Стаб откачен, `git status` — только два новых файла.
- preflight: все проверки пройдены.

## Не сработало
- Составные bash-команды (`ls; cat`) отклоняются — по одной.

## Где остановился
- Шаг завершён; acceptance_tests/ пуст (все AC покрыты долгоживущими методами).

## Чего не хватило
- Ничего существенного.
