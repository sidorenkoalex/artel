# NOTE-analyst

## Выяснено
- Шаг 2 (возврат с гейта SPEC, решения 1–7): SPEC переписан, guard: ок, status: ready, budget_usd 30.
- Сверено с кодом: `fsm_merge_gate.py:268` — `mkdtemp` + `git worktree add --detach` (есть `.git`); `projects._backup_copy`:1050 — имя `targets-<stamp>[-<n>].yaml`, суффикс с 1; классы `tests/test_prune.py` на `TmpRootTest` (:28) / `InitializedTmpRootTest`.
- Куда легли решения: 1 → требования 4 и 8 (ограничение carpentry в docs/retention.md); 2 → требование 3в + случай `-2`/`-10` в AC-3; 3, 4 → AC-1 (метод класса, `f.txt` mtime 3000 lstat, `.g.tmp`; ожидание [`.g.tmp`, `a.txt`, `c.json`]); 5 → AC-3 (сверка с `aged_files`, подкаталог, ссылки, `.x.tmp`, сбой `OSError`); 6 → AC-4 (цель `l` mtime 1000); 7 → Материалы (мандат — ANSWER задачи на гейте SPEC) и потолок $30.
- Потолок $30 включает сигнал «budget_usd ≥ $30» — он назван в «Оценке объёма».

## Не сработало
- Bash с `$15`/`$?` (даже в кавычках heredoc) отклоняется песочницей («simple_expansion») — правки с `$` делать инструментом Edit.

## Где остановился
- Готово. Мандат на `tests/sandbox.py` Оператор подаст отдельным ответом на следующем гейте SPEC.

## Чего не хватило
- Ничего существенного.
