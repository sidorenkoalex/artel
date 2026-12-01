# Записка developer

## Выяснено
- Реализация: notes.py (backlog_link_check, apply_expected_state, closing_backlog_state, hold_backlog_state, hold_task_backlog_states, backlog_link_refusal, linked_backlog_keys, ExpectedStateMismatch в _build_for, _drop_mismatched в _flush_batch, _refresh_known_tip при пустом --flush); catalog.cmd_new(backlog=) — проверка сразу после unsupported_reason, до ensure_clone; cleanup.commit_closing публичная, _commit_closing — обёртка; kill-ветка unsynced удерживает сама.
- Все 3 долгоживущих файла задачи зелёные (105 тестов; flow-файл ~3 мин, xdist нет). Соседние модули (notes, batch_flush, kill_cleanup, unsynced_kill, docs_ref_refixation, canary_window, new_argv, invariants, merge_gate_ci_wait, multitarget, one_push) — 433 passed.
- Приложение PLAN (CLAUDE.md, skills/conventions-core.md) — `git apply --check` прошёл.

## Не сработало
- `-n 4` — xdist не установлен, сторож роли валит узлы.

## Где остановился
- Сдано: PLAN.md status: ready, guard ок, карта регенерирована.

## Чего не хватило
- —
