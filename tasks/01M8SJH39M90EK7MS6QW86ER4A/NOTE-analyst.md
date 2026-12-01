# Записка analyst

## Выяснено
- Факты ТЗ сверены с main: `Scene.__init__` строки 171–173 (name `p…`, base `base-…`, slot `<name>-token`), фикстура `hosting` подменяет `forge.branch_pipeline` на `fake.branch_pipeline` (строка 125), проверки 617 и 688 — как в ТЗ; ok-текст ci-token — `orchestrator/doctor/project_checks.py:1140-1142`; `check_project_token` зовётся по глобальному имени (строка 70).
- SPEC написан, guard ок. Имя нового файла выбрано: `tests/test_01m8sjh39m90ek7ms6qw86er4a_gitlab_gh_word.py` (в нём `github_word_found`).
- budget_usd 25 (рамка ТЗ $15 ниже планки $25).

## Не сработало
- —

## Где остановился
- SPEC status: ready сдан.

## Чего не хватило
- Ничего существенного; мандат и матрица — в ANSWER Оператора, в SPEC только материал для неё.
