# Записка test_author

## Выяснено
- Прошлая попытка не оставила ни файлов, ни записки; отказ — трассируемость всех AC.
- AC-1…7, AC-10 — новый файл модуля tests/test_mandate.py (pytest, 58 случаев).
- AC-8, AC-9 — новый долгоживущий tests/test_01m91e2c2jaw3xzk81f2xk1nay_answer_coverage.py (pytest, фикстура real_git). SPEC называет tests/test_answer.py, но тот классовый unittest на RealPultGitTest без внешнего проекта; импорты и помощники в нём test_author трогать нельзя, а сценарий AC-9 требует записи проекта pult-vitest — поэтому второй законный путь задания.
- Захват lease («lease взят», actor=lease) пишет запись журнала при каждом answer до проверок — прежний механизм; «новых записей журнала нет» в AC-8/AC-9 проверяется по записям не от lease.
- Валидация стабом (mandate.coverage_refusals/coverage_warning + подключение в _read_checked_answer_file): всё зелёное; мутации «профиль None», «outcome_bounds=False», «дерево из main» краснят сценарии. Стабы откатаны git checkout.
- Порядок импорта: `answer` первым в `from orchestrator import (...)`, иначе цикл импорта checkpoint→fixation→artifact_branch.

## Не сработало
- `cat`/`ls` в шелле нет; правки кода — через python3 -c.

## Где остановился
- Готово: preflight пройдена по всем пунктам; на базе 60/60 красны утверждением «функции ещё нет». Каталог acceptance_tests/ пуст (вся планка долгоживущая), plank-run отвечает «планки нет» — это ожидаемо.

## Чего не хватило
- Явного правила в SPEC, что запись «lease взят» не считается записью журнала answer.
