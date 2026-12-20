---
task: 01MA7VEN29F5072CE2XSTFDHV3
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-9: ответ Оператора

## Ответы

1. Вариант А. На исправленном дереве обе группы зелёные и четыре разовых сравнения с прошлой версией прошли. По неизменному коду перенести новые факты с исполнителем в PLAN, сохранить историю и при выполнении всех требований сдать PLAN ready. Не требуется повторять запрещённый ps из роли. Никаких изменений проверок.

20.12.2026 UTC, macOS, Python 3.13.12, сессия Оператора. Штатная рабочая копия задачи 01MA7VEN29F5072CE2XSTFDHV3. Проверенные модули ведущего и внешнего кода 4424df20f0df73ad41933ae755936f96da609f0b, CLI plank-run 2ad8627a7ba9ce31ab957c54721d04a7b965741d, документы 557c60d315997e1ee6dfc3233014577049d68f19. 17 сумм версии PLAN в коде и документах совпали (без файлов журналов/проб роли), планка совпадает с 420898dd0b990c1c521b7fc403b836022d754f5a, приложений нет. Git status до и после чист. Только синтетические временные данные и собственные процессы без платных запусков, отдельные группы, предел 600 секунд на команду.

Проверка оператором четырёх контрпримеров на изолированных выгрузках модулей двух версий. На c732be6f → 4424df20 повторный вход после unknown при запросе из release: stopped → unconfirmed; TERM, затем отложенный HUP: 129 → 143; завершение 1 с успешным словарём в подменённом чтении: кандидат green → red; до создания при skip флаг result_handled True → False. Никакого реального допуска пина или записи в рабочую БД.

02:53:13–02:53:57. python3 -m pytest tests/test_canary_interruption.py -q -p no:cacheprovider -p timeout -o timeout=120 -vv -rP --tb=short. rc=0, 75 passed in 43.58s. permanent.log SHA256 c2a5b91a400c5db8c9048fe9bed48f8bee5df2792e2028634a9808b63ea15d10. AC-5 в сериях 20261220T025314Z и 20261220T025318Z: обычный выход потомка после TERM и переживший TERM потомок с последующим KILL. SIGHUP получает внешний исполнитель, ведущий по SIGUSR1 останавливает роли. После наблюдения пустоты, завершения и учёта 3,75/False удаляется пара, сосед отвечает. Прирост в имитации от 1,25 до 3,75. AC-6 в порядке SIGINT и таймаут: коды 130 и 1. Только alfa и bravo, без C. На временных .artel/state.db внешнего стенда и клона для default законченная B 2,00/True до утраты писателя A, нет раннего резерва. writer_exit_code 86, единственная строка A 3,75/False через insert и keep, поздние повторы не дублируют. Независимое чтение 5,75/False, U=None/False и V=0/False. При удалении своя запись видна, роль остановлена. Сосед жив. В выдержке ниже parallel: row_id B, действие, сумма, early_reserve, writer_exit_code, neighbour_alive, roles_stopped. Сырые журналы хранит сессия в confirmed-4424df20f-4, из роли не читать.
decision 3d9acacfeeeb40de971366aba4c5afa8 stopped {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-q9u5_n6y', True, [1]), ('artel-canary-origin-516us2t7', True, [1])]
events ['task_created', 'committed', 'before_publication', 'role_ready', 'publication_allowed', ('signal_attempt', 15, 1153), 'term_sent', 'descendant_term', 'driver_returned', 'driver_done']
decision 4bea5863ff0242478e5376d4034503c4 stopped {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-msophnl4', True, [1]), ('artel-canary-origin-0dvcahgn', True, [1])]
events ['task_created', 'committed', 'before_publication', 'role_ready', 'publication_allowed', ('signal_attempt', 15, 1230), 'term_sent', 'descendant_term', ('signal_attempt', 9, 1230), 'driver_returned', 'driver_done']
decision 73aceaccce284422934fd223f35d1185 never_started {'remove': True, 'reason': 'confirmed'}
decision 73aceaccce284422934fd223f35d1185 never_started {'remove': True, 'reason': 'confirmed'}
decision afc50857e5c0479aa37b5149c581441d stopped {'remove': True, 'reason': 'confirmed'}
decision 73aceaccce284422934fd223f35d1185 never_started {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-8wt6x45k', True, [1]), ('artel-canary-9x6v3m6q', True, [1, 2]), ('artel-canary-origin-z3s4sbsd', True, [1, 2]), ('artel-canary-8wt6x45k', True, [1, 2]), ('artel-canary-origin-vfr_un9r', True, [1, 2])]
parallel 1 insert {'known_usd': 2.0, 'complete': True} False 86 True [True]
reserve {'run_id': 'afc50857e5c0479aa37b5149c581441d', 'clone': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmp7f5ll4fc/.artel/local-temp/artel-canary-9x6v3m6q', 'origin': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmp7f5ll4fc/.artel/local-temp/artel-canary-origin-z3s4sbsd', 'task_id': '01HF7YAT000000000000000001', 'attempt_id': '7b0850dd6309458d9cee3a95c6c88daf'} {'known_usd': 3.75, 'complete': False} [('insert', 2), ('keep', 2)]
rows [('20261220T025329Z', 'bravo', '01HF7YAT000000000000000002', 1, 2.0, 'green', 'killed', 'default'), ('20261220T025329Z', 'alfa', '01HF7YAT000000000000000001', 2, 3.75, 'red', 'оборвана сигналом SIGTERM', 'default')]
order ['driver_ready', 'driver_ready', 'drive_waiting', 'decision', 'normal_pending', 'parent_stopping', 'normal_written', 'decision', 'removal', 'child_done', 'candidate_ready', 'writer_lost']
events [('signal_attempt', 15, 1678), 'term_sent', 'descendant_term', ('signal_attempt', 9, 1678), 'driver_returned', 'driver_done']
events ['task_created', 'merge_gate', 'driver_returned', 'driver_done']
decision 06f62d8a8869400ea1fec270e7356e29 never_started {'remove': True, 'reason': 'confirmed'}
decision 06f62d8a8869400ea1fec270e7356e29 never_started {'remove': True, 'reason': 'confirmed'}
decision 326670d245674265890f5a559feb109d stopped {'remove': True, 'reason': 'confirmed'}
decision 06f62d8a8869400ea1fec270e7356e29 never_started {'remove': True, 'reason': 'confirmed'}
before deletion [('artel-canary-gr1mt93q', True, [1, 2]), ('artel-canary-origin-ypf6cm7w', True, [1, 2]), ('artel-canary-p73gy564', True, [1, 2]), ('artel-canary-origin-tm5fyllg', True, [1, 2])]
parallel 1 insert {'known_usd': 2.0, 'complete': True} False 86 True [True]
reserve {'run_id': '326670d245674265890f5a559feb109d', 'clone': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmplls5ufd0/.artel/local-temp/artel-canary-gr1mt93q', 'origin': '/private/var/folders/4_/y_4xfkg56gd1d_zvk99ntvx00000gq/T/tmplls5ufd0/.artel/local-temp/artel-canary-origin-ypf6cm7w', 'task_id': '01HF7YAT000000000000000001', 'attempt_id': 'e3521f76d5494f5f95a2bebec994ae0f'} {'known_usd': 3.75, 'complete': False} [('insert', 2), ('keep', 2)]
rows [('20261220T025343Z', 'bravo', '01HF7YAT000000000000000002', 1, 2.0, 'green', 'killed', 'default'), ('20261220T025343Z', 'alfa', '01HF7YAT000000000000000001', 2, 3.75, 'red', 'таймаут ведущего', 'default')]
order ['driver_ready', 'driver_ready', 'drive_waiting', 'decision', 'normal_pending', 'timeout_reached', 'normal_written', 'decision', 'child_done', 'candidate_ready', 'writer_lost']
events [('signal_attempt', 15, 2280), 'term_sent', 'descendant_term', ('signal_attempt', 9, 2280), 'driver_returned', 'driver_done']
events ['task_created', 'merge_gate', 'driver_returned', 'driver_done']

02:53:57–02:54:46. python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3. rc=0, 18 passed, строки 48,06 и 47,45 с, итог Пульта 47,45 с. В AC-11 также 77 passed in 1.63s. plank.log SHA256 3fb5c773f2e75b573ab99660c4c9957325df20d36272f6dfa18437f46535974e. Прежний протокол и отсутствие lease пройдены. Два doctor: pair retained, ordinary removed, owner reaped. WITNESS_EOF и SOURCE_WITNESS_EOF, CHILD_REAPED. После обеих команд ps по процессам/группам 1120 и 2784, меткам и путям и lsof по временным путям стендов чисты.
source neighbour {'remove': False, 'reason': 'unconfirmed'} []
source generation {'remove': False, 'reason': 'unconfirmed'} []
source late_generation {'remove': False, 'reason': 'unconfirmed'} [(15, 2814)]
source control {'remove': True, 'reason': 'confirmed'} [(15, 2821), (9, 2821)]
source window {'remove': True, 'reason': 'confirmed'} [(15, 3017), (9, 3017)]
source term_exit {'remove': True, 'reason': 'confirmed'} [(15, 3134)]
source no_roles {'remove': True, 'reason': 'confirmed'} []
source control {'remove': True, 'reason': 'confirmed'} [(15, 4057), (9, 4057)]
source no_roles {'remove': True, 'reason': 'confirmed'} []
source foreign_source {'remove': False, 'reason': 'unconfirmed'} [(15, 4260), (9, 4260)]
source foreign_run {'remove': False, 'reason': 'unconfirmed'} [(15, 4383), (9, 4383)]
source foreign_clone {'remove': False, 'reason': 'unconfirmed'} [(15, 4503), (9, 4503)]
source foreign_origin {'remove': False, 'reason': 'unconfirmed'} [(15, 4624), (9, 4624)]

## Матрица неослабления

| Что меняется | Свойство | Сохранение | Проверка | Решение |
|---|---|---|---|---|
| Сигналы и повторный вход | Неизвестность не даёт удаления, первый сигнал сохраняется | Да | AC-5/6/7/10 и две разовые пробы | Сохранить |
| История и ошибки | Ошибка не даёт допуск, прежние строки и диагностика остаются | Да | Сравнение двух версий, старые тесты, повтор CI обязателен | Сохранить |
| Планка | Прежние сроки, проверки, учёт | Да | Хеши, AC-11 и обе группы | Не изменять |
