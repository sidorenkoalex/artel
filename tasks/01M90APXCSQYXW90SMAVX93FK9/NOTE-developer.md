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
- Свой тест в общем tests/test_notes_module.py: advance отказал («тестовая функция добавлена веткой вне перечня задачи», гейт module_code).

## Где остановился
Итерация 2: свой тест перенесён в tests/test_operator_commit_window.py (фикстура tmp_root + create_schema), tests/test_notes_module.py байт в байт как в коммите test_author (88ceb3512). Мутация with_canary=True снова ловится. PLAN.md обновлён.

## Чего не хватило
Правила «в общий файл модуля с долгоживущими функциями свои тесты не дописывать» — его нет в скиле явно.
