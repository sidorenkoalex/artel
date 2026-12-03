# Записка developer — 01M8WMQPD5MA0KSA4B7MV2QRZM

## Выяснено
- Долгоживущие AC-1/AC-2 — в `tests/test_sandbox.py::SandboxFixtureBuildersTest`
  (последний класс), AC-3/AC-4 — в acceptance_tests.
- `isolate_keychain_and_role` в роли подменяет HOME на свежий tmp — поэтому
  в ключе шаблона только содержимое глобальных конфигов, не путь.
- Реализация: `_stand_env_key`, `_project_stand_template`,
  `_gitignore_template`, `_synced_origin_template` + рецепты
  `_init_project_stand`/`_push_synced_origin`/`_commit_gitignore` в
  tests/sandbox.py. test_sandbox.py 17 passed; plank-run 13 passed;
  выборка 13 файлов-потребителей + test_invariants — 307 passed.
- Карта регенерирована, PLAN.md ready, guard ок.

## Не сработало
- `pytest -n 6` в шаге роли — воркеры xdist падают «node down» (лимит
  процессов роли?); гонял последовательно (~8 мин).

## Где остановился
- Шаг завершён, сдано на ревью.

## Чего не хватило
- —
