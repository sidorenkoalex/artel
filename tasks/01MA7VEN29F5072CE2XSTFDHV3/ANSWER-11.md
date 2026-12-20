---
task: 01MA7VEN29F5072CE2XSTFDHV3
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-11: ответ Оператора

## Ответы

1. Вариант А. На исправленном дереве обе группы зелёные и четыре разовых сравнения с прошлой версией прошли. По неизменному коду перенести новые факты с исполнителем в PLAN, сохранить историю и при выполнении всех требований сдать PLAN ready. Не требуется повторять запрещённый ps из роли. Никаких изменений проверок.

20.12.2026 UTC, macOS, Python 3.13.12, сессия Оператора. Штатная рабочая копия задачи 01MA7VEN29F5072CE2XSTFDHV3. Проверенные модули ведущего и внешнего кода b5739d815a4b2cae805acb7488531dacf20e1281, CLI plank-run 2ad8627a7ba9ce31ab957c54721d04a7b965741d, документы 4a334f498b275fb50eb9c8c5f51729110c01bf8f. 17 сумм версии PLAN в коде и документах совпали (без файлов журналов/проб роли), планка совпадает с 420898dd0b990c1c521b7fc403b836022d754f5a, приложений нет. Git status до и после чист. Только синтетические временные данные и собственные процессы без платных запусков, отдельные группы, предел 600 секунд на команду.

Проверка оператором четырёх контрпримеров на изолированных выгрузках модулей двух версий. На c732be6f → b5739d81 повторный вход после unknown при запросе из release: stopped → unconfirmed; TERM, затем отложенный HUP: 129 → 143; завершение 1 с успешным словарём в подменённом чтении: кандидат green → red; до создания при skip флаг result_handled True → False. Никакого реального допуска пина или записи в рабочую БД.

03:13:09–03:13:56. python3 -m pytest tests/test_canary_interruption.py -q -p no:cacheprovider -p timeout -o timeout=120 -vv -rP --tb=short. rc=0, 75 passed in 46.23s. permanent.log SHA256 9c4a957157751a12b6d58547694c87a76ba8d7892578b91a2b1c10621be57348. AC-5 в сериях 20261220T031310Z и 20261220T031315Z: обычный выход потомка после TERM и переживший TERM потомок с последующим KILL. SIGHUP получает внешний исполнитель, ведущий по SIGUSR1 останавливает роли. После наблюдения пустоты, завершения и учёта 3,75/False удаляется пара, сосед отвечает. Прирост в имитации от 1,25 до 3,75. AC-6 в порядке SIGINT и таймаут: коды 130 и 1. Только alfa и bravo, без C. На временных .artel/state.db внешнего стенда и клона для default законченная B 2,00/True до утраты писателя A, нет раннего резерва. writer_exit_code 86, единственная строка A 3,75/False через insert и keep, поздние повторы не дублируют. Независимое чтение 5,75/False, U=None/False и V=0/False. При удалении своя запись видна, роль остановлена. Сосед жив. В выдержке ниже parallel: row_id B, действие, сумма, early_reserve, writer_exit_code, neighbour_alive, roles_stopped. Сырые журналы хранит сессия в confirmed-b5739d815-5, из роли не читать.
decision 01beff2c37104cd3b86af7dcbfe6417f stopped {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-vj7o46cf', True, [1]), ('artel-canary-origin-vawrirtj', True, [1])]
events ['task_created', 'committed', 'before_publication', 'role_ready', 'publication_allowed', ('signal_attempt', 15, 30534), 'term_sent', 'descendant_term', 'driver_returned', 'driver_done']
decision caf6628471594444b5bed4284f5fd50d stopped {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-dmu_ueo2', True, [1]), ('artel-canary-origin-d705i3pp', True, [1])]
events ['task_created', 'committed', 'before_publication', 'role_ready', 'publication_allowed', ('signal_attempt', 15, 30759), 'term_sent', 'descendant_term', ('signal_attempt', 9, 30759), 'driver_returned', 'driver_done']
decision 823621b3c70a449a855f108e15b21a8b never_started {'remove': True, 'reason': 'confirmed'}
decision 823621b3c70a449a855f108e15b21a8b never_started {'remove': True, 'reason': 'confirmed'}
decision cd9cf6be9c5f4791934c30747ae04b70 stopped {'remove': True, 'reason': 'confirmed'}
decision 823621b3c70a449a855f108e15b21a8b never_started {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-ruozazux', True, [1, 2]), ('artel-canary-origin-6_9kgqal', True, [1, 2]), ('artel-canary-6gmqjv8d', True, [1, 2]), ('artel-canary-origin-1ss0cqge', True, [1, 2])]
parallel 1 insert {'known_usd': 2.0, 'complete': True} False 86 True [True]
reserve {'run_id': 'cd9cf6be9c5f4791934c30747ae04b70', 'clone': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmpsvc_k3nb/.artel/local-temp/artel-canary-ruozazux', 'origin': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmpsvc_k3nb/.artel/local-temp/artel-canary-origin-6_9kgqal', 'task_id': '01HF7YAT000000000000000001', 'attempt_id': '451247a468ea4328aa2ef85c58d96c47'} {'known_usd': 3.75, 'complete': False} [('insert', 2), ('keep', 2)]
rows [('20261220T031326Z', 'bravo', '01HF7YAT000000000000000002', 1, 2.0, 'green', 'killed', 'default'), ('20261220T031326Z', 'alfa', '01HF7YAT000000000000000001', 2, 3.75, 'red', 'оборвана сигналом SIGTERM', 'default')]
order ['driver_ready', 'driver_ready', 'drive_waiting', 'decision', 'normal_pending', 'parent_stopping', 'normal_written', 'decision', 'child_done', 'candidate_ready', 'writer_lost']
events [('signal_attempt', 15, 31321), 'term_sent', 'descendant_term', ('signal_attempt', 9, 31321), 'driver_returned', 'driver_done']
events ['task_created', 'merge_gate', 'driver_returned', 'driver_done']
decision 7ca174c7a8fe458f9c4fbd65d89d9777 never_started {'remove': True, 'reason': 'confirmed'}
decision 7ca174c7a8fe458f9c4fbd65d89d9777 never_started {'remove': True, 'reason': 'confirmed'}
decision 760198b05d0f4f4fab43fe19449669f2 stopped {'remove': True, 'reason': 'confirmed'}
decision 7ca174c7a8fe458f9c4fbd65d89d9777 never_started {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-fpixsiwr', True, [1]), ('artel-canary-xhiyco3z', True, [1, 2]), ('artel-canary-origin-c8i6bem4', True, [1, 2]), ('artel-canary-fpixsiwr', True, [1, 2]), ('artel-canary-origin-xkx9mx8j', True, [1, 2])]
parallel 1 insert {'known_usd': 2.0, 'complete': True} False 86 True [True]
reserve {'run_id': '760198b05d0f4f4fab43fe19449669f2', 'clone': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmplvwx3b9l/.artel/local-temp/artel-canary-xhiyco3z', 'origin': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmplvwx3b9l/.artel/local-temp/artel-canary-origin-c8i6bem4', 'task_id': '01HF7YAT000000000000000001', 'attempt_id': 'c69c34cbb4d6461d94c1390a7cbe2966'} {'known_usd': 3.75, 'complete': False} [('insert', 2), ('keep', 2)]
rows [('20261220T031341Z', 'bravo', '01HF7YAT000000000000000002', 1, 2.0, 'green', 'killed', 'default'), ('20261220T031341Z', 'alfa', '01HF7YAT000000000000000001', 2, 3.75, 'red', 'таймаут ведущего', 'default')]
order ['driver_ready', 'driver_ready', 'drive_waiting', 'decision', 'normal_pending', 'timeout_reached', 'normal_written', 'decision', 'removal', 'child_done', 'candidate_ready', 'writer_lost']
events [('signal_attempt', 15, 32222), 'term_sent', 'descendant_term', ('signal_attempt', 9, 32222), 'driver_returned', 'driver_done']
events ['task_created', 'merge_gate', 'driver_returned', 'driver_done']

03:13:56–03:14:48. python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3. rc=0, 18 passed, строки 51,26 и 50,38 с, итог Пульта 50,38 с. В AC-11 также 77 passed in 1.90s. plank.log SHA256 9ffdf6569c425386836aa4dd556bcb343fd65a4320152d3fde56ecc82be24153. Прежний протокол и отсутствие lease пройдены. Два doctor: pair retained, ordinary removed, owner reaped. WITNESS_EOF и SOURCE_WITNESS_EOF, CHILD_REAPED. После обеих команд ps по процессам/группам 30478 и 33024, меткам и путям и lsof по временным путям стендов чисты.
source neighbour {'remove': False, 'reason': 'unconfirmed'} []
source generation {'remove': False, 'reason': 'unconfirmed'} []
source late_generation {'remove': False, 'reason': 'unconfirmed'} [(15, 33132)]
source control {'remove': True, 'reason': 'confirmed'} [(15, 33139), (9, 33139)]
source window {'remove': True, 'reason': 'confirmed'} [(15, 33326), (9, 33326)]
source term_exit {'remove': True, 'reason': 'confirmed'} [(15, 33447)]
source no_roles {'remove': True, 'reason': 'confirmed'} []
source control {'remove': True, 'reason': 'confirmed'} [(15, 34009), (9, 34009)]
source no_roles {'remove': True, 'reason': 'confirmed'} []
source foreign_source {'remove': False, 'reason': 'unconfirmed'} [(15, 34126), (9, 34126)]
source foreign_run {'remove': False, 'reason': 'unconfirmed'} [(15, 34233), (9, 34233)]
source foreign_clone {'remove': False, 'reason': 'unconfirmed'} [(15, 34353), (9, 34353)]
source foreign_origin {'remove': False, 'reason': 'unconfirmed'} [(15, 34466), (9, 34466)]

Независимая сверка ANSWER-10 в изолированной выгрузке текущего кода. Сессия Оператора, собственный интерпретатор и группа, предел 40 с. Реальные обработчики, _run_task_in_ephemeral_clone, штатная финализация и передача, локальный pipe, _collect_recovery, _recover_child. Подменены вход с готовым штатным результатом ведущего, получение параметров, снятие suite на счётчик, SQL на счётчик с сигналом либо ошибкой. Читаемость проверена до условной успешной резервной записи. Отдельно вызваны cmd_canary_run_task и _finish_child с проверкой кода выхода, подмена _run_one_task делегировала в настоящий путь фазы 1. Это проверка сигнала на границе записи и кода выхода, не опыт реальной конкуренции БД, последняя проверена AC-6. На 4424df20 в обоих случаях TERM было по два JSON, резерв нечитаем. На b5739d81 во всех трёх случаях одно снятие suite, один JSON, одна попытка основного SQL, читаемый резерв нормального завершившегося задания 3.75/True. Контроль без сигнала exit=0 passed=True. TERM внутри успешного SQL и TERM с OperationalError — оба exit=143 passed=False. Положительный кандидат завершившегося задания и отсутствие зачёта прерванного процесса различены. Хеши проверок и логов:


channel-check-real.py cc45d1bd5135c8636e0e5fd6834d121f3e3f7812709017cd33cf5a8983a26c9f
channel-5.log 1ceeee00c2859de65e6ab9aa62bd2c9c3f89a9dd1c143985c7081bb068f5e0aa
command-check.py 5bc40195e5e8c9430fb4bd4f8075be0b5bd2ff6f121047a9bd1ac9f727362b30
command-5.log 0004e33f1a119852c404c88c07d60db755fb91ae162a08a3c8d218b7c157f69d
counterexample-real.py 04bb7faec57fc7f24946361353bcceb689d59710991ecd4cbc98b4fbeea08e69
probe-5.log c6bfc2fca6ec853c474477d85649ec9cf9493bbf10af014f21f0dba8c1b57ae5

## Матрица неослабления

| Что меняется | Свойство | Сохранение | Проверка | Решение |
|---|---|---|---|---|
| Сигналы и повторный вход | Неизвестность не даёт удаления, первый сигнал сохраняется | Да | AC-5/6/7/10 и две разовые пробы | Сохранить |
| История и ошибки | Ошибка не даёт допуск, прежние строки и диагностика остаются | Да | Сравнение двух версий, старые тесты, повтор CI обязателен | Сохранить |
| Планка | Прежние сроки, проверки, учёт | Да | Хеши, AC-11 и обе группы | Не изменять |
| Передача при сигнале | Только один резерв, ненулевой выход прерванной команды | Да | 3 пробы выше | Сохранить |
