---
task: 01M8WMQPD5MA0KSA4B7MV2QRZM
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

Основание: повторный отказ гейта неослабления задачи 01M8WMQPD5MA0KSA4B7MV2QRZM после ANSWER-1 — осталась одна функция `tests/test_01m5wdb7jy0vjghvkcaba2qc5t_role_author.py::test_ac9_role_env_carries_commit_author`: её находки идут через два помощника (`make_project_repo` из tests/sandbox.py и локальный `word` той же фикстуры `project`), поэтому мандат ANSWER-1 на путь tests/sandbox.py их не покрывает. Файл теста не менялся; находки — сдвиг сквозной нумерации литералов фикстуры тем же изменением `make_project_repo`. Права этапа (решение Оператора 02.12, подтверждено «Да, обеим»); строка матрицы — «свойство сохраняется». Этот ответ несёт только мандат тестов.

1. Что разрешено. Только признание находок этой функции, вызванных правкой `make_project_repo` (ANSWER-1); правок самого файла теста нет и не разрешается.

## Мандат

Ослабление тестов разрешено: tests/test_01m5wdb7jy0vjghvkcaba2qc5t_role_author.py::test_ac9_role_env_carries_commit_author

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_01m5wdb7jy0vjghvkcaba2qc5t_role_author.py::test_ac9_role_env_carries_commit_author — фикстура `project` получает стенд `make_project_repo` копией шаблона; файл теста не меняется | окружение роли несёт автора коммитов проекта (tests/test_01m5wdb7jy0vjghvkcaba2qc5t_role_author.py:83) | да — утверждения функции и фикстуры прежние, стенд тот же | tests/test_01m5wdb7jy0vjghvkcaba2qc5t_role_author.py::test_ac9_role_env_carries_commit_author без изменений (зелёная на ветке); tests/test_sandbox.py::SandboxFixtureBuildersTest::test_ac2_template_stand_equals_fallback_stand | ок |

Независимая проверка: тот же проверяющий (03.12), что по ANSWER-1: файл role_author.py не менялся; три находки «помощник word» — сдвиг нумерации литералов фикстуры `project` (гейт `_FixtureRecords._data` нумерует литералы сквозным счётчиком по помощникам) после ухода литералов из `make_project_repo`; функция зелёная на ветке (прогон 47 passed вместе с tests/test_sandbox.py). Матрица подтверждена.
