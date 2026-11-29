# Записка analyst

## Выяснено
- ТЗ достаточно; пишу SPEC без вопросов. AC-1..AC-7 — из ТЗ, все размера «средний», без поверхности решения (правило — sh-хук, Python-функции нет, так велит ТЗ).
- `scripts/git-hooks/` не защищённый путь (`orchestrator/config.py:861`), хуки там правит разработчик сам.
- Обход в существующих хуках: `[ "${ARTEL_PULT_GIT:-}" = "1" ]`, текст «обход по решению Оператора: ARTEL_PULT_GIT=1» (`scripts/git-hooks/pre-push:14,27`).
- `commit_files` — `orchestrator/artifact_branch.py:314`, `deferred_sends` — :560, `ensure_clone` — `orchestrator/workspace.py:187`.
- Сигналы деления: budget_usd 40 ≥ 30; зона задевает механизм записи 25 `docs/invariants.md` (ссылка документов) — дан монолит.

## Не сработало
- `ls` в оболочке шага нет (command not found) — пользоваться grep/Read.

## Где остановился
- SPEC написан со status: ready, `scripts/guard.py` — «ок». QUESTIONS.md не создавался.

## Чего не хватило
- Ничего существенного.
