# Записка spec_auditor (01M937CKM7PQARC36DT4VAC25E)

## Выяснено
- Факты SPEC о коде верны (suite_lock, suite_hold.limit_bound, liveness, acceptance._pytest_command/_place_env, suite_run._base_copy, mutation_run._reset, gitcmd.read, плагин).
- Опыт: terminate_process_group на группе pytest — 0,01 с, если процесс ждёт поток; 3,02 с, если зомби не забран. Отсюда AC-7(г) не ловит «сторож по очереди» (run_job и так снимает группу в срок окна).
- Старт pytest venv пульта ~0,17 с; фраза pytest-timeout «from pytest-timeout» есть.
- Копии `_base_copy` лежат в tempfile `artel-suite-base-*`, не в tmp_path стенда → проверка AC-8 «процессов с путём стенда нет» пустая.
- Задание с select_paths: ids = записи начала → ложный JOB_DONE при снятии между тестами и при ошибке сбора.
- Вердикт fail, 9 отклонений (О-1…О-9) в SPEC-AUDIT.md; guard ок.

## Не сработало
- В Bash нет `ls`/`cat` в PATH, `$VAR` в команде отклоняется — читать Read, опыт — `python3 -c`.

## Где остановился
- Аудит завершён, SPEC-AUDIT.md status: ready, verdict: fail.

## Чего не хватило
- Нет правила, как SPEC оформляет критерий «сверка чтением» (manual или разовый тест) — искал в skills/test-authoring.md.
