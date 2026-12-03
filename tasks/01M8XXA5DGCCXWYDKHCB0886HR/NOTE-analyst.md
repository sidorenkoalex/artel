# Записка analyst

## Выяснено
- ТЗ достаточно, пишу SPEC (3 критерия, зоны orchestrator/appendix_tree.py, tests/test_appendix_tree.py, $25).
- `suite_tree` — orchestrator/appendix_tree.py:236-292; holder = mkdtemp на :272, уборка :289-292.
- Опыт (временный каталог, macOS): `git worktree add` по пути `<tmp>/link/tree` (link — ссылка на real) пишет в `worktree list` настоящий путь `/private/...real/tree`; `git worktree remove --force <link>/tree` — rc=0, каталог дерева удалён, после prune записи нет. `shutil.rmtree(link, ignore_errors=True)` на ссылке молча ничего не делает (остаётся ссылка и пустой real). Поэтому AC-3 (нет каталога дерева и записи worktree) проходит на базе — внесён в «Зелёный с рождения».

## Не сработало
- Bash с `$(...)`/`;` отклоняется песочницей — опыт гонял через `python3 -c`.

## Где остановился
- SPEC написан, guard прогнан.

## Чего не хватило
- Ничего существенного.
