# Записка developer — 01M8MS8D27A5M0VFN8Y2BHMCBR

## Выяснено
- `report_suite_result_key` уже был публичным псевдонимом (блок псевдонимов в конце `orchestrator/acceptance.py`).
- Правка: `_compose_targets` (полный прогон — без целей, `--ignore` выкладки остался);
  `compose_full_suite_refusal` + `_compose_full_suite_check` (lld вне workdir → причина);
  подключение в `_compose_report_run` после `outcome.verdict` только при `subset is None` и GREEN;
  `COMPOSE_FULL_SUITE_RULE` в `data["compose"]["full_suite"]` ключа.
- Тесты задачи + compose_run: 109 passed. Карта регенерирована.

## Не сработало
- `tests/test_01m56kcvctw5bv9twth54tw9q9_own_run_path.py`: 5 subtest падений в месте
  `two_sided._run_side` («pytest не позван») — ветка pytest-own, диффом не затронута;
  сверить на базе в шаге не удалось (подмена файла требует подтверждения).

## Где остановился
PLAN.md status: ready, guard ок. Код не закоммичен — коммитит пульт.

## Чего не хватило
Способа прогнать тест на коде базы из шага роли без подмены файла в worktree.
