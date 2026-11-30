# Записка spec_auditor — 01M8Q1735WY8TKFDH80NARSAMM

## Выяснено
- Четвёртый аудит (spec_sha f538837…): решение №3.1 перенесено в AC-7; адреса :1125, :1299-1306, :1325-1328, :1821-1823, :1835, :1838 верны.
- `skipped` не в `_CI_PENDING_STATUSES` (:1065) → голова `skipped` даёт `_Prepare` → `escalated` на verifying; точка `skipped` у `ci_base: branch` → `_journal_base_job` + `_Prepare` (:1327-1333). Утверждения AC-7 об исходах верны.
- Отклонение AC-7: на verifying прежний переход `set_state(... "escalated")` (store.py:1330-1339) коммитит паспорт `tasks/<id>/PASSPORT.md` в `refs/artifacts/<id>` (store.py:1338 → artifact_branch.py:1057-1072, `commit_files` :314) и пишет запись журнала «sha зафиксирован» (store.py:1478). Утверждение «голова refs/artifacts/<id> не изменилась» ложно на verifying-случаях; песочница заводит ссылку документов (outcome_gate_sandbox.py:657, :668, :708).
- Опыт git (прошлые аудиты): `diff --name-only` по умолчанию — перенос только новым путём, кириллица в кавычках; `--no-renames -z` — оба пути и настоящее имя.

## Не сработало
- Bash: `cd … && git`, `ls`, цепочки с `;` и `$VAR` в нескольких командах — отклоняются; читать через Read/grep одним вызовом.

## Где остановился
- SPEC-AUDIT.md: status ready, verdict concerns (одно отклонение — AC-7, паспорт/фиксация на verifying).

## Чего не хватило
- Побочные эффекты `store.set_state` (паспорт в ссылку документов, «sha зафиксирован») — store.py:1274-1344.
