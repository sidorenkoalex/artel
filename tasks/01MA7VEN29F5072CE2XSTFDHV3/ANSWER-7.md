---
task: 01MA7VEN29F5072CE2XSTFDHV3
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-7: ответ Оператора

## Ответы

1. Запрошенный опыт варианта А выполнен, обе команды зелёные. Продолжай по исходному SPEC и действующим ANSWER. Перенеси факты и хеши в PLAN с явным указанием исполнителя. При неизменности кода, планки, устранении всех замечаний и выполнении остальных требований можно сдать PLAN в ready. Если изменится исполняемое дерево, этот результат нельзя перенести. Не менять проверки. Не требуется заново воспроизводить запрет ps в роли.

20.12.2026 UTC. Сессия Оператора, macOS, Python 3.13.12, рабочее дерево задачи 01MA7VEN29F5072CE2XSTFDHV3. Исполняемые код и ведущий c732be6fc75b205bae2cd43cec34a19bb4fe53a9, документы 997a714f58f713c302e28c992d7064e312f7b44b, CLI Пульта 2ad8627a7ba9ce31ab957c54721d04a7b965741d. Планка 420898dd0b990c1c521b7fc403b836022d754f5a, отличий в acceptance_tests нет. Проверены 17 хешей таблицы версии PLAN (файлы дерева, без журналов роли), совпали. Нет приложений PLAN, дерево чистое до и после. Локальные временные источники и собственные имитаторы без запуска платных ролей, реальные дочерние процессы. Команды в worktree задачи, собственные группы, предел каждой 600 секунд.

02:25:48–02:26:32. python3 -m pytest tests/test_canary_interruption.py -q -p no:cacheprovider -p timeout -o timeout=120 -vv -rP --tb=short. rc=0, 75 passed in 44.05s. permanent.log SHA256 c904ef0e02c057946567713d3b72b6bb29509f5279a32199e92b4919f45fe793.
AC-5, серии 20261220T022548Z и 20261220T022553Z, run_id b4a40f75b6974ed4ad334cd545be6d8d и 4d7025edb02f474daaae0fd772a7f289. task_created, committed (1,25 и ещё 2,50, накоплено 3,75), before_publication, role_ready, publication_allowed. Группа 58949 TERM без KILL, 59164 SIGHUP ведущего, TERM группы и descendant_term, свежая сверка, затем KILL своей группы. После завершения empty, driver_done, подтверждён stopped. До удаления видна строка id=1, 3,75/False. Живой сосед, второго запуска нет.
AC-6, default, внешняя временная .artel/state.db и базы временных копий, A=01HF7YAT000000000000000001, B=01HF7YAT000000000000000002. SIGINT 20261220T022603Z, код 130, tmp7zec4gid, A run_id a2bf427244884f97a8eb48d192e4e6dc, attempt_id e4b6fd78284d42f584ce5c6c01c963c6, группа 59917. Таймаут 20261220T022618Z, код 1, tmpaoamno80, A run_id 9aeb1efae97e434d846a79d71caf023f, attempt_id 19398f92ee76445c913083dab711c3fa, группа 60819. Обе группы TERM, ответ потомка, KILL, driver_done. В обеих пробах две готовности, ожидание A, normal_pending, parent_stopping либо timeout_reached, normal_written B до candidate_ready и writer_lost A. Никакого C. Штатный insert B row_id=1, green, 2,00/True, независимое чтение. У A roles_stopped=[True], writer_exit_code=86, early_reserve=False, резерв 3,75/False, конкуренты insert и keep с тем же row_id=2, одна строка red, причина SIGTERM для прерывания и «таймаут ведущего» для второй пробы. Независимое чтение 5,75/False, U=None/False и V=0/False проверены тестом. На каждом удалении своя запись видна и role_stopped=True. Сосед отвечает. В обеих пробах CHILD_REAPED alfa 86 и bravo 143, WITNESS_EOF. Аргументы, события и пути приведены ниже по реальным логам.
before deletion [('artel-canary-h128p_5h', True, [1]), ('artel-canary-origin-q5hs7842', True, [1])]
before deletion [('artel-canary-m03l89uu', True, [1]), ('artel-canary-origin-yr9u3t_z', True, [1])]
before deletion [('artel-canary-a23dfkju', True, [1, 2]), ('artel-canary-origin-7cukd1f7', True, [1, 2]), ('artel-canary-is4l631c', True, [1, 2]), ('artel-canary-origin-eybtnyye', True, [1, 2])]
reserve {'run_id': 'a2bf427244884f97a8eb48d192e4e6dc', 'clone': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmp7zec4gid/.artel/local-temp/artel-canary-a23dfkju', 'origin': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmp7zec4gid/.artel/local-temp/artel-canary-origin-7cukd1f7', 'task_id': '01HF7YAT000000000000000001', 'attempt_id': 'e4b6fd78284d42f584ce5c6c01c963c6'} {'known_usd': 3.75, 'complete': False} [('insert', 2), ('keep', 2)]
rows [('20261220T022603Z', 'bravo', '01HF7YAT000000000000000002', 1, 2.0, 'green', 'killed', 'default'), ('20261220T022603Z', 'alfa', '01HF7YAT000000000000000001', 2, 3.75, 'red', 'оборвана сигналом SIGTERM', 'default')]
order ['driver_ready', 'driver_ready', 'drive_waiting', 'normal_pending', 'parent_stopping', 'normal_written', 'decision', 'child_done', 'candidate_ready', 'writer_lost']
before deletion [('artel-canary-b_74o9i8', True, [1]), ('artel-canary-7q41r6o_', True, [1, 2]), ('artel-canary-origin-erqyim7i', True, [1, 2]), ('artel-canary-b_74o9i8', True, [1, 2]), ('artel-canary-origin-mjej40ut', True, [1, 2])]
reserve {'run_id': '9aeb1efae97e434d846a79d71caf023f', 'clone': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmpaoamno80/.artel/local-temp/artel-canary-7q41r6o_', 'origin': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmpaoamno80/.artel/local-temp/artel-canary-origin-erqyim7i', 'task_id': '01HF7YAT000000000000000001', 'attempt_id': '19398f92ee76445c913083dab711c3fa'} {'known_usd': 3.75, 'complete': False} [('insert', 2), ('keep', 2)]
rows [('20261220T022618Z', 'bravo', '01HF7YAT000000000000000002', 1, 2.0, 'green', 'killed', 'default'), ('20261220T022618Z', 'alfa', '01HF7YAT000000000000000001', 2, 3.75, 'red', 'таймаут ведущего', 'default')]
order ['driver_ready', 'driver_ready', 'drive_waiting', 'normal_pending', 'timeout_reached', 'normal_written', 'decision', 'removal', 'child_done', 'candidate_ready', 'writer_lost']

02:26:32–02:27:21. python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3. rc=0, 18 passed, строки 48,61 и 47,99 с, итог Пульта 47,99 с. AC-11 внутри 77 passed in 1.68s. plank.log SHA256 027cb31d70b592cf212475962237b3d17f662906283c55a3283d5667a5ac6b2c.
AC-7/10: neighbour и generation без сигналов, late_generation только TERM до смены поколения, пары удержаны. control и window TERM/KILL, term_exit только TERM, no_roles без сигналов, положительные подтверждения разрешили удаление. foreign_source/run/clone/origin — отказ удаления unconfirmed. Проверки старого протокола и отсутствия lease прошли. doctor 1 и 2: pair retained, ordinary removed, owner reaped. В журнале SOURCE_WITNESS_EOF. Архив сессии confirmed-c732be6fc-3, не читать его из роли. После обеих команд ps по PID/группам 58803 и 61299, меткам и путям стендов чист, lsof по временным путям и меткам чист. Зафиксированы полные журналы, не переносить объёмный сырой лог в PLAN. Это процессное доказательство, не самостоятельная приёмка.

## Матрица неослабления

| Что меняется | Свойство | Сохранение | Проверка | Решение |
|---|---|---|---|---|
| Наблюдение и остановка | Собственные процессы, до удаления доказаны остановка и итог | Да | AC-5/6/7/10, события выше | Сохранить |
| Допуск очереди и учёт | Нет C, независимая B, учёт A один раз | Да | AC-6, 130 и 1 | Сохранить |
| Планка и прежние сроки | Прежние ограничения и все проверки | Да | Хеши и AC-11 | Не менять |
