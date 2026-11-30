# Записка spec_auditor — 01M8NKD6GPKEXYKSN6N7GSSGPY (третий аудит, SPEC 14583230)

## Выяснено
- Номера SPEC по origin/main верны (cli.py:247/334/335/359; в рабочей копии ветка на 16 коммитов позади — там 330/331/355). artifact_branch.py:573 _send, :592 _last_send_failed, :512, :93; parallel_limit.py:24–36; lease.py:419; config.py:483; fsm.py:38/42; store.py:602 — совпадают.
- Опыт (git 2.50.1, /tmp): `fetch -q origin main` двигает refs/remotes/origin/main; хук pre-receive → `[remote rejected] … (pre-receive hook declined)`; ls-remote на несуществующий путь — rc 128.
- Существующие тесты с cmd_doctor(fix=True): unsynced_kill — только killed; artel_predicate — done; docs_ref_refixation/DoctorFixOrderTest — all_checks подменён / conn=None. Ломающихся не нашёл.
- Новая находка: досылка не сверяет голову ссылки с фиксацией (fixation.ref_drift) — сдвинутую мимо пульта голову эскалированной задачи --fix отправит в origin, а CI читает PLAN из origin (scripts/plan_appendix_ci.py:192, :207).
- На уровне команды нет случая «головы ссылки равны» (AC-6) и «ahead не посчитан» (AC-2).

## Не сработало
- Bash с `$f`/`;`/xargs требует подтверждения — писать одной командой без переменных.

## Где остановился
SPEC-AUDIT.md сдан: verdict concerns, status ready, guard ок. Отклонения: 1) досылка без fixation.ref_drift; 2) нет случая «головы равны» в AC-5/6; 3) нет `ahead=None` в AC-2.

## Чего не хватило
Где CI берёт PLAN (plan_appendix_ci.remote_docs_refs) — нашёл не сразу.
