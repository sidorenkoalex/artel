# Записка developer — 01M8WMQPD5MA0KSA4B7MV2QRZM

## Выяснено
- Шаг 4 (после ANSWER-3): AC-3 краснел из-за сдвига чужой
  refs/artifacts/01M8WG37… пультом между снимками, не из-за кода. На голове
  544efafa1: plank-run — 13 passed (код 0), test_sandbox.py — 17 passed.
  Код не менялся; PLAN.md: шаг 4, ready, guard ок.
- Шаг 3 (после ANSWER-2): мандат на role_author.py::test_ac9_role_env_carries_commit_author
  (сдвиг нумерации литералов фикстуры). Код не менялся; test_sandbox.py +
  role_author.py — 19 passed, 11 subtests. PLAN.md: шаг 3, ready, guard ок.
- Шаг 2 (после ANSWER-1): отказ гейта неослабления — перенос литералов git
  из тела `make_project_repo` в построение шаблона; Оператор дал мандат
  `Ослабление тестов разрешено: tests/sandbox.py`. Код не менялся.
- На голове 40c864ca7: tests/test_sandbox.py — 17 passed, 11 subtests;
  plank-run — 13 passed. PLAN.md дополнен шагом 2, status: ready, guard ок.
- Реализация (шаг 1): `_stand_env_key`, `_project_stand_template`,
  `_gitignore_template`, `_synced_origin_template` + рецепты
  `_init_project_stand`/`_push_synced_origin`/`_commit_gitignore` в
  tests/sandbox.py.
- `git diff main...HEAD` показывает чужие файлы (prune.py и др.) — локальный
  ref `main` в worktree устарел, они пришли подтяжкой main.

## Не сработало
- `pytest -n 6` в шаге роли — воркеры xdist падают «node down».

## Где остановился
- Шаг завершён, сдано.

## Чего не хватило
- —
