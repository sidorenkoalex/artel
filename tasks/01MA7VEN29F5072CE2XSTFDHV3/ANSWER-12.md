---
task: 01MA7VEN29F5072CE2XSTFDHV3
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-12: ответ Оператора

## Ответы

1. Вариант А. На исправленном дереве обе группы зелёные и четыре разовых сравнения с прошлой версией прошли. По неизменному коду перенести новые факты с исполнителем в PLAN, сохранить историю и при выполнении всех требований сдать PLAN ready. Не требуется повторять запрещённый ps из роли. Никаких изменений проверок.

20.12.2026 UTC, macOS, Python 3.13.12, сессия Оператора. Штатная рабочая копия задачи 01MA7VEN29F5072CE2XSTFDHV3. Проверенные модули ведущего и внешнего кода a7b2a009794b74f26ce778b5896abee765da6f48, CLI plank-run 2ad8627a7ba9ce31ab957c54721d04a7b965741d, документы 93eba26f568e297b99f72ac10dc13abc537be11f. 17 сумм версии PLAN в коде и документах совпали (без файлов журналов/проб роли), планка совпадает с 420898dd0b990c1c521b7fc403b836022d754f5a, приложений нет. Git status до и после чист. Только синтетические временные данные и собственные процессы без платных запусков, отдельные группы, предел 600 секунд на команду.

Проверка оператором четырёх контрпримеров на изолированных выгрузках модулей двух версий. На c732be6f → a7b2a009 повторный вход после unknown при запросе из release: stopped → unconfirmed; TERM, затем отложенный HUP: 129 → 143; завершение 1 с успешным словарём в подменённом чтении: кандидат green → red; до создания при skip флаг result_handled True → False. Никакого реального допуска пина или записи в рабочую БД.

Дополнительно к ANSWER-11. Сессия Оператора на изолированных выгрузках b5739d81 и a7b2a009. При фактическом b×40 две известные цели a×40 и c×40 до исправления дали тождественные строки, после него различные. Рабочий путь timeout раньше завершался с 1 без вызова exit_decision, теперь с 1 и ровно одним вызовом (timeout, None, False). В изолированном повторе части пробы разработчика с дополнительной сверкой резервного канала обе цели сохраняются и в резерве и после открытия БД новым соединением с 3,75/False, фактическим b×40, идентичностью и причиной. Подстановка кода выхода 71 реально меняет код выхода. Обычное завершение не ставит отметку остановки очереди, таймаут ставит, родитель перед запуском видит её и заканчивается с 1. Синтетический SIGINT у родителя даёт 130 через exit_decision. По коду оба командных маршрута, ведущий и нормальное завершение используют общее решение. Остальные пробы разработчика с вызовами через обёртку остаются его свидетельствами.

03:39:22–03:40:06. python3 -m pytest tests/test_canary_interruption.py -q -p no:cacheprovider -p timeout -o timeout=120 -vv -rP --tb=short. rc=0, 75 passed in 43.76s. permanent.log SHA256 88a43275dbc87e8808af24d81767a6424f685f4411dfdde1cf18b24e1804a2db. AC-5 в сериях 20261220T033922Z и 20261220T033927Z: обычный выход потомка после TERM и переживший TERM потомок с последующим KILL. SIGHUP получает внешний исполнитель, ведущий по SIGUSR1 останавливает роли. После наблюдения пустоты, завершения и учёта 3,75/False удаляется пара, сосед отвечает. Прирост в имитации от 1,25 до 3,75. AC-6 в порядке SIGINT и таймаут: коды 130 и 1. Только alfa и bravo, без C. На временных .artel/state.db внешнего стенда и клона для default законченная B 2,00/True до утраты писателя A, нет раннего резерва. writer_exit_code 86, единственная строка A 3,75/False через insert и keep, поздние повторы не дублируют. Независимое чтение 5,75/False, U=None/False и V=0/False. При удалении своя запись видна, роль остановлена. Сосед жив. В выдержке ниже parallel: row_id B, действие, сумма, early_reserve, writer_exit_code, neighbour_alive, roles_stopped. Сырые журналы хранит сессия в confirmed-a7b2a0097-6, из роли не читать.

permanent 88a43275dbc87e8808af24d81767a6424f685f4411dfdde1cf18b24e1804a2db
check seq errors []
decision 1e4c0b500c754a6fb1e237c4f1fbac82 stopped {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-8jbhy2_z', True, [1]), ('artel-canary-origin-pm0zaqoh', True, [1])]
events ['task_created', 'committed', 'before_publication', 'role_ready', 'publication_allowed', ('signal_attempt', 15, 82220), 'term_sent', 'descendant_term', 'driver_returned', 'driver_done']
last f2', 'group_state': 'empty', 'is_pult_group': False}, 'selected': {'group_id': 82220, 'generation': '4e96fcb701fb45e6a81dad9bace029f2', 'group_state': 'empty', 'is_pult_group': False}, 'phase': 'late'}]
check seq errors []
decision 707d3ab236164d00ba8abe4b644c81a7 stopped {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-mhgh5yqk', True, [1]), ('artel-canary-origin-_f9wf6o_', True, [1])]
events ['task_created', 'committed', 'before_publication', 'role_ready', 'publication_allowed', ('signal_attempt', 15, 82408), 'term_sent', 'descendant_term', ('signal_attempt', 9, 82408), 'driver_returned', 'driver_done']
last 4f', 'group_state': 'empty', 'is_pult_group': False}, 'selected': {'group_id': 82408, 'generation': '9b68e91fc6b9439e97a4f70a263a624f', 'group_state': 'empty', 'is_pult_group': False}, 'phase': 'late'}]
check 130 errors []
decision 9d357b23fde844f4858190ffd8cbbbdc never_started {'remove': True, 'reason': 'confirmed'}
decision 9d357b23fde844f4858190ffd8cbbbdc never_started {'remove': True, 'reason': 'confirmed'}
decision 1c7950e4651148e5901f7c4e799aad4a stopped {'remove': True, 'reason': 'confirmed'}
decision 9d357b23fde844f4858190ffd8cbbbdc never_started {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-b2gr_yrb', True, [1, 2]), ('artel-canary-origin-1fij0cj1', True, [1, 2]), ('artel-canary-ethakw0_', True, [1, 2]), ('artel-canary-origin-a51pzz8w', True, [1, 2])]
parallel 1 insert {'known_usd': 2.0, 'complete': True} False 86 True [True]
reserve {'run_id': '1c7950e4651148e5901f7c4e799aad4a', 'clone': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmpcn9kc07r/.artel/local-temp/artel-canary-b2gr_yrb', 'origin': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmpcn9kc07r/.artel/local-temp/artel-canary-origin-1fij0cj1', 'task_id': '01HF7YAT000000000000000001', 'attempt_id': '5a58be15886d47b586718d6aa7563e70'} {'known_usd': 3.75, 'complete': False} [('insert', 2), ('keep', 2)]
rows [('20261220T033937Z', 'bravo', '01HF7YAT000000000000000002', 1, 2.0, 'green', 'killed', 'default'), ('20261220T033937Z', 'alfa', '01HF7YAT000000000000000001', 2, 3.75, 'red', 'оборвана сигналом SIGTERM', 'default')]
order ['driver_ready', 'driver_ready', 'drive_waiting', 'decision', 'normal_pending', 'parent_stopping', 'normal_written', 'decision', 'child_done', 'candidate_ready', 'writer_lost']
events [('signal_attempt', 15, 82875), 'term_sent', 'descendant_term', ('signal_attempt', 9, 82875), 'driver_returned', 'driver_done']
last 20', 'group_state': 'empty', 'is_pult_group': False}, 'selected': {'group_id': 82875, 'generation': 'a3f856bd15d743aabb94a4523e5bc420', 'group_state': 'empty', 'is_pult_group': False}, 'phase': 'late'}]
events ['task_created', 'merge_gate', 'driver_returned', 'driver_done']
last []
check 1 errors []
decision 1081b28063e64473ae5ae007eb204aa7 never_started {'remove': True, 'reason': 'confirmed'}
decision 1081b28063e64473ae5ae007eb204aa7 never_started {'remove': True, 'reason': 'confirmed'}
decision cf066aa558da4d018e78faa1eb04365b stopped {'remove': True, 'reason': 'confirmed'}
decision 1081b28063e64473ae5ae007eb204aa7 never_started {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-q9rz8hlu', True, [1]), ('artel-canary-66inli4a', True, [1, 2]), ('artel-canary-origin-ovb0phh7', True, [1, 2]), ('artel-canary-q9rz8hlu', True, [1, 2]), ('artel-canary-origin-up742p8n', True, [1, 2])]
parallel 1 insert {'known_usd': 2.0, 'complete': True} False 86 True [True]
reserve {'run_id': 'cf066aa558da4d018e78faa1eb04365b', 'clone': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmpjzyuxbma/.artel/local-temp/artel-canary-66inli4a', 'origin': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmpjzyuxbma/.artel/local-temp/artel-canary-origin-ovb0phh7', 'task_id': '01HF7YAT000000000000000001', 'attempt_id': 'b81cfae0082f4e44987ed718f26c85ed'} {'known_usd': 3.75, 'complete': False} [('insert', 2), ('keep', 2)]
rows [('20261220T033952Z', 'bravo', '01HF7YAT000000000000000002', 1, 2.0, 'green', 'killed', 'default'), ('20261220T033952Z', 'alfa', '01HF7YAT000000000000000001', 2, 3.75, 'red', 'таймаут ведущего', 'default')]
order ['driver_ready', 'driver_ready', 'drive_waiting', 'decision', 'normal_pending', 'timeout_reached', 'normal_written', 'decision', 'removal', 'child_done', 'candidate_ready', 'writer_lost']
events [('signal_attempt', 15, 84095), 'term_sent', 'descendant_term', ('signal_attempt', 9, 84095), 'driver_returned', 'driver_done']
last b9', 'group_state': 'empty', 'is_pult_group': False}, 'selected': {'group_id': 84095, 'generation': 'ec638bb1ff024ded9b3f3105b85c7ab9', 'group_state': 'empty', 'is_pult_group': False}, 'phase': 'late'}]
events ['task_created', 'merge_gate', 'driver_returned', 'driver_done']
last []


03:40:06–03:40:56. python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3. rc=0, 18 passed, строки 48,62 и 47,95 с, итог Пульта 47,95 с. В AC-11 также 77 passed in 1.68s. plank.log SHA256 b61ea56a236735d883ab01ed6080d3320371f179de1143bde29146a39c55182d. Прежний протокол и отсутствие lease пройдены. Два doctor: pair retained, ordinary removed, owner reaped. WITNESS_EOF и SOURCE_WITNESS_EOF, CHILD_REAPED. После обеих команд ps по процессам/группам 82189 и 85068, меткам и путям и lsof по временным путям стендов чисты.

plank b61ea56a236735d883ab01ed6080d3320371f179de1143bde29146a39c55182d
source neighbour {'remove': False, 'reason': 'unconfirmed'} []
source generation {'remove': False, 'reason': 'unconfirmed'} []
source late_generation {'remove': False, 'reason': 'unconfirmed'} [(15, 85169)]
source control {'remove': True, 'reason': 'confirmed'} [(15, 85177), (9, 85177)]
source window {'remove': True, 'reason': 'confirmed'} [(15, 85302), (9, 85302)]
source term_exit {'remove': True, 'reason': 'confirmed'} [(15, 85421)]
source no_roles {'remove': True, 'reason': 'confirmed'} []
source control {'remove': True, 'reason': 'confirmed'} [(15, 86337), (9, 86337)]
source no_roles {'remove': True, 'reason': 'confirmed'} []
source foreign_source {'remove': False, 'reason': 'unconfirmed'} [(15, 86580), (9, 86580)]
source foreign_run {'remove': False, 'reason': 'unconfirmed'} [(15, 86867), (9, 86867)]
source foreign_clone {'remove': False, 'reason': 'unconfirmed'} [(15, 87177), (9, 87177)]
source foreign_origin {'remove': False, 'reason': 'unconfirmed'} [(15, 87369), (9, 87369)]


Независимая сверка ANSWER-10 в изолированной выгрузке текущего кода. Сессия Оператора, собственный интерпретатор и группа, предел 40 с. Реальные обработчики, _run_task_in_ephemeral_clone, штатная финализация и передача, локальный pipe, _collect_recovery, _recover_child. Подменены вход с готовым штатным результатом ведущего, получение параметров, снятие suite на счётчик, SQL на счётчик с сигналом либо ошибкой. Читаемость проверена до условной успешной резервной записи. Отдельно вызваны cmd_canary_run_task и _finish_child с проверкой кода выхода, подмена _run_one_task делегировала в настоящий путь фазы 1. Это проверка сигнала на границе записи и кода выхода, не опыт реальной конкуренции БД, последняя проверена AC-6. На 4424df20 в обоих случаях TERM было по два JSON, резерв нечитаем. На a7b2a009 во всех трёх случаях одно снятие suite, один JSON, одна попытка основного SQL, читаемый резерв нормального завершившегося задания 3.75/True. Контроль без сигнала exit=0 passed=True. TERM внутри успешного SQL и TERM с OperationalError — оба exit=143 passed=False. Положительный кандидат завершившегося задания и отсутствие зачёта прерванного процесса различены. Хеши проверок и логов:

review1-compare.py a94e510d8da98ddff58d1f818ae2cf76b39cc833f39389966295fd480d1e22bf
review1-before.log 47b8c667ca3cf5d223230b3d8fa552f6dcb45dba3cfea441b3179b1e44f342cd
review1-after.log 73e45906bda737a17b716f88cd8f7bbf83c9f7c4f6a3312f1c5a8e1b77874f61
review1-reserve.py 4a844fa9df4041450815990cbc355bc06a8bafdef295f34eee1fae658786950d
review1-reserve.log 56daf4f862b45a619b1bd7b265f21f4d429c785add4e135c10698af36bf851e3
channel-check-real.py cc45d1bd5135c8636e0e5fd6834d121f3e3f7812709017cd33cf5a8983a26c9f
channel-6.log 64fad7d772ca088c7eb50a71be65da7179b637538463a2cf0f48b43b5b72e92b
command-check.py 5bc40195e5e8c9430fb4bd4f8075be0b5bd2ff6f121047a9bd1ac9f727362b30
command-6.log ff223ca5d9318be3b07d4b3338364993f5e267ef5d0330be1a6bd9652d18647f
counterexample-real.py 04bb7faec57fc7f24946361353bcceb689d59710991ecd4cbc98b4fbeea08e69
probe-6.log df0a7f502f109f271d246347e909a68eec8afc6547f3c0b3e3d0e1bf90daa965

## Матрица неослабления

| Что меняется | Свойство | Сохранение | Проверка | Решение |
|---|---|---|---|---|
| Сигналы и повторный вход | Неизвестность не даёт удаления, первый сигнал сохраняется | Да | AC-5/6/7/10 и две разовые пробы | Сохранить |
| История и ошибки | Ошибка не даёт допуск, прежние строки и диагностика остаются | Да | Сравнение двух версий, старые тесты, повтор CI обязателен | Сохранить |
| Планка | Прежние сроки, проверки, учёт | Да | Хеши, AC-11 и обе группы | Не изменять |
| Передача при сигнале | Только один резерв, ненулевой выход прерванной команды | Да | 3 пробы выше | Сохранить |
| Целевая и фактическая версии | Обе версии восстанавливаются | Да | Сравнение и чтение БД и резерва | Сохранить |
| Единое решение о выходе | Сигнал, таймаут и нормальный исход | Да | Проба 71, AC-5, AC-6, AC-9, AC-10 | Сохранить |
