# Записка developer

## Выяснено
- Реализация — конец orchestrator/notes.py (блок `operator-commit`), регистрация и справка — orchestrator/artel.py. `_silence_window_reason` и новая `merge_window_reason` — обёртки общего `_window_reason(states, with_canary)`.
- Временная копия — `tempfile.mkdtemp(prefix="artel-operator-commit-")/tree`, `git worktree add --detach` в клоне; снимается в finally (remove --force, prune, rmtree).
- Предок `HEAD` копии `--from` сверяется в клоне артели (`merge-base --is-ancestor`), а не в `--from`: свежего sha в `--from` нет.
- Байты старого config.py — `gitcmd.read(... cat-file blob)` (in_repo текстовый).
- Журнал канарейки один за вызов — флаг `state["canary_journaled"]`.
- plank-run: 19/19, tests/test_notes_module.py -k test_ac: 14/14.

## Не сработало
- В оболочке шага нет `cat`/`ls` в PATH — дописывать файлы только Edit/Write.

## Где остановился
Шаг завершён: код, свой тест (проверен мутацией with_canary=True), карта регенерирована, PLAN.md status: ready, guard ок. test_notes_module + test_doc_commit_module — 202 passed; tests/test_artel*.py — 16 passed.

## Чего не хватило
—
