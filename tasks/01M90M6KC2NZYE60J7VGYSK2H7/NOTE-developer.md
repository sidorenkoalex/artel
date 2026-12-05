# Записка developer

## Выяснено
- Долгоживущие тесты: tests/test_measure.py (AC-1…11), tests/test_measure_plug.py (AC-12…15) — 15 passed; разовый AC-16 через plank-run — 1 passed.
- Состояние плагина (`_state`) живёт между тестами одного процесса: unconfigure и logfinish его сбрасывают.
- Патчи mutation_patch принимает `git apply --check`; patch_targets(mutation_patch(...)) возвращает строку места (сверено на orchestrator/test_lint.py).
- Карта docs/codebase-map.md регенерирована.

## Не сработало
- `echo rc=$?` в Bash отклоняется («simple_expansion») — гонять команды без `$?`.

## Где остановился
- Шаг завершён: код в worktree (не закоммичен — коммитит пульт), PLAN.md status: ready, guard ок.

## Чего не хватило
- нет.
