# Записка test_author — 01M8MQWSR7VTXQMD7MDRAWWPQ4

## Выяснено
- Все AC — свойства кода; планка `acceptance_tests/` пуста, только долгоживущие файлы:
  - tests/test_01m8mqwsr7vtxqmd7mdrawwpq4_secret_rule.py (small, AC-1..4; AC-4 — шесть частей × {None, профиль пульта}, `with place_env(cmd) as env`);
  - tests/test_01m8mqwsr7vtxqmd7mdrawwpq4_launch_places.py (medium, AC-5, real_git; равенство «os.environ без секретных + служебные места»);
  - tests/test_01m8mqwsr7vtxqmd7mdrawwpq4_suite_cleanup.py (large, AC-6..8; зеркало в tmp_path, свежие pytest/python, группа процессов + killpg).
- Красная фаза: 8+42+8 красны по правильной причине (секреты доходят / нет is_secret_env_name). Стаб (функция в stack.py, фильтр в _pytest_env, очистка в конце tests/__init__.py) — 58 passed за ~4 с; стаб удалён, git status — только три новых файла.
- В шаге роли ARTEL_ROLE в окружении: xdist-рабочий в зеркале отказал бы сторож conftest — в зеркальных запусках ARTEL_ROLE снят.
- `request.getfixturevalue(` запрещён guard — второй пробный тест AC-7 ставит секрет на уровне модуля пробного файла (вариант указания Оператора).
- preflight: все проверки пройдены. plank-run отказывает «планки нет» — ожидаемо при пустой планке; сухой сбор гейта берёт долгоживущие файлы через `extra`.

## Не сработало
- `$VAR`, `cd X; cmd`, `env|...` в Bash отклоняются — только абсолютные пути и `cd X && cmd`.

## Где остановился
- Шаг завершён; карту docs/codebase-map.md не регенерировал (вне tests/ — пульт откатил бы), это шаг разработчика.

## Чего не хватило
- Не нашёл явного правила, допустима ли пустая планка при только долгоживущих файлах; судил по `_tests_writing_dry_collect_gate` (extra).
