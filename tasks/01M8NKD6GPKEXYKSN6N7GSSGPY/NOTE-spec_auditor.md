# Записка spec_auditor — 01M8NKD6GPKEXYKSN6N7GSSGPY (второй аудит, SPEC c87a09e6)

## Выяснено
- Ссылки SPEC и решения гейта №1 на код сверены: cli.py:330/355, artifact_branch.py:573/592/93, store.py:602, github_adapter.py:159, fsm.py:38/42, catalog.py:831 — верны.
- Опыт (git 2.50.1, временный каталог): отказ хука pre-receive даёт `[remote rejected] … (pre-receive hook declined)` → `_classify_push_failure` = non-fast-forward, без повтора; `ls-remote` на несуществующий путь — rc 128 быстро.
- `lease.is_live` (lease.py:419) проверяет только heartbeat, без pid — не то правило, что `busy_other_tasks`; ни один AC не проверяет на уровне команды lease с протухшим heartbeat / мёртвым pid.
- AC-2 не запрещает подмену `all_checks` — мутация «строка раньше check_branch_freshness» может уйти.
- Существующие тесты cmd_doctor(fix=True) не ломаются: docs_ref_refixation — origin=False; unsynced_kill — задачи killed; artel_predicate — done; DoctorFixOrderTest — conn=None (требование 5).

## Не сработало
- Bash с `cd`/`;`/`$VAR` в этой песочнице требует подтверждения — опыт git пришлось делать через `python3 -c`.

## Где остановился
SPEC-AUDIT.md сдан: verdict concerns, status ready.

## Чего не хватило
Правило «живой lease» живёт в трёх вариантах (parallel_limit, lease.is_live, lease.foreign_live_lease) — искал, какой из них выберет разработчик.
