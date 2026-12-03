## Выяснено
- Вторая редакция SPEC (sha 2b36a46…): решения гейта 1–4 перенесены; факты `ci.py:549`, `:1500-1516`, `acceptance.py:5472`, `tests/test_ci_publication_parse.py:97` подтверждены.
- Существующие тесты (`test_ci_publication_parse.py:97,130`, стенд `test_01m6trky…_ci_result.py:370-379`) подают только completed/success — не ломаются.
- Все AC красны на базе (текст базы без «исполненных»); зелёных с рождения нет.
- Вердикт concerns, одно отклонение: AC подают только `success`, мутация отбора `conclusion == "success"` (как в `_unexecuted_full_suite`, ci.py:866-870) проходит все AC; пара failure+success должна давать отказ «…2».

## Не сработало
- Составные команды Bash с `$?` отклоняются («simple_expansion») — запускать без них.

## Где остановился
- SPEC-AUDIT.md готов (status ready, verdict concerns), guard ок.

## Чего не хватило
- Ничего существенного.
