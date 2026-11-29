# Записка analyst — 01M8MJWNEHMJXQ8GK74QWF2NDB

## Выяснено
- ANSWER-1: вариант A (зоны + `orchestrator/store.py`; ключевой признак `set_state` только для `killed`), мандат на три метода, условия 3.1–3.7, рамка $45.
- Возврат с гейта SPEC 30.11 (решения 1–8 по П-1…П-8) внесён в SPEC: AC-6 — `tasks.fixed_sha` задачи и запись «sha зафиксирован» (store.py:1453), не `latest_fixed_sha` (он по target); источники значений записи журнала — `rev-parse` до досылки, `ls-remote` после (`gitcmd.remote_ref_state`); запись после `state -> killed`; признак действует только при `drift is None`; AC-3 — свой `sleep` ≤ 30 с + `addCleanup(os.killpg)`; AC-2а — `break_origin`.
- Новые AC-15 (пустая опорная точка: нет push, предупреждение с `docs --fetch-all`) и AC-16 (не-fast-forward, ловит `--force`). AC-11 дополнен: `unsynced_kill_resend("", "", X)` — False.

## Где остановился
- SPEC.md переписан, 16 AC, status ready, guard ок. Добавлен раздел «Решения Оператора на гейте SPEC 30.11.2026» с привязкой решений к критериям.

## Чего не хватило
- Ничего существенного: все утверждения возврата сверены с кодом за один проход.
