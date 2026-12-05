# Записка аналитика 01M937CKM7PQARC36DT4VAC25E

## Выяснено
- ТБ1а-1 слита: `orchestrator/measure.py` (547 строк, `test_outcome`, PASSED/FAILED/TIMEOUT/SKIPPED) и `orchestrator/measure_plug.py` (env ARTEL_MEASURE_IDS/PATHS/RECORDS/SEED/MAP; записи kind start/stage/collect-error/map) на месте.
- Все адреса «Фактов» ТЗ сверены с кодом ветки: совпадают (suite_lock.acquire:99, holder:149, release:191, describe:359, POLL_SEC=1.0; suite_hold.limit_bound:47 = FULL_SUITE_LOCK_WAIT_SEC − FULL_SUITE_TIMEOUT_SEC; liveness.GROUP_TERMINATE_GRACE_SEC=3.0; acceptance._pytest_command:40, _place_env:155; suite_run._base_copy:565; gitcmd.read:1750 с timeout; stack.PER_TEST_TIMEOUT_SEC=120).
- Замок лежит в `config.LOGS/suite-run/lock.json` (`suite_lock.path()` — функция), подмена `config.LOGS` в разовых тестах работает.
- ТЗ достаточно; SPEC пишется, имена полей `measure.Job`, вид окна и форма возвратов выбраны в SPEC (ТЗ это поручает составителю).
- Бюджет $70 — рамка Оператора из ТЗ; ≥ $60 — сигнал деления, в SPEC обоснование монолита (зона — один модуль).

- Контракты, выбранные в SPEC (требование 1): поля `measure.Job` (key, paths, ids, select_paths, group, seed, record_map, env, cost, test_costs, limit, overlay с None = удаление); `measure.Window` (taken_at, deadline, clock, close()); возвраты run_job/job_status/run_queue/estimate — словари с названными ключами; файлы состояния `<key>.records.jsonl` / `<key>.status.json`; `measure.NOT_RUN`, `measure.CopyFailed`, `measure.DirtyCopy` введены SPEC.
- Порядок статусов job_status в SPEC: DONE > CUT > COLLECT_ERROR > NO_RECORDS (ТЗ не говорило, что брать, если задание снято после последнего teardown, — выбрано DONE).

## Не сработало
- guard отклонил первую редакцию: упомянут путь стенда `orchestrator/__init__.py` без классификации — добавлен в «Не входит».

## Где остановился
- SPEC.md написан, status: ready, guard ок. Merge_after нет (в ТЗ нет строки «Порядок: после …»; «Условие старта» про ТБ1а-1 уже выполнено).

## Чего не хватило
- Ничего существенного; дольше всего выбирал форму окна для подставных окон AC-5 (нужны clock и close()).
