---
task: 01MA7VEN29F5072CE2XSTFDHV3
type: plan
author_role: developer
status: escalate
schema_version: 5
question: Нужны независимый контроль ANSWER-10 и процессное доказательство нового дерева через ANSWER; команды и суммы в разделе «Эскалация».
---

# PLAN: Остановка ролей канарейки и сохранение расходов при прерывании

## Подход

Причина возврата ANSWER-10 исправлена в рабочем коде. На исходном HEAD `4424df20f0df73ad41933ae755936f96da609f0b` разовая проба воспроизвела повторное снятие suite, два JSON и потерю резерва. На новом дереве тот же контроль и обе пробы TERM проходят: одно снятие, одно сообщение, одна попытка SQL, резерв восстанавливается даже при недоступной БД. Старое процессное доказательство ANSWER-9 относится только к неизменному 4424df20 и не переносится на сдаваемое дерево. Текущий статус escalate обусловлен запросом нового процессного опыта, а не незавершённой правкой кода.

`_CleanupRun.finalization_started` (canary.py:1173) устанавливается под `_SignalDeferral` перед первым входом в `_save_drive_report`. Повторный вход в `_finalize_drive_report` (canary.py:2743) после доставки сигнала из release уже не повторяет чтение/выбор кандидата, остановку suite, отправку pipe и SQL. Защёлка принадлежит одному запуску и паре, не серии или всей жизни процесса. Сохранены первый кандидат, резерв до SQL и прежняя рабочая атомарная операция store.finalize_canary_run. Декодер резервного канала не превращён в фильтр дублей.

Неуспешная запись нового начатого задания отличается от сохранённой строки: `result_pending` передаётся с CanaryInterrupted (canary.py:2522). В обеих командах (canary.py:3846, :4405) он запрещает только подмену этого итога легаси-диагностикой с пустым ID и нулём. `result_saved`/`writer.handled` по-прежнему означают только insert/keep. Без успешной записи пара остаётся защищённой; параллельный резерв становится доступен после выхода ребёнка. Ошибка SQLite печатается до release, чтобы сигнал не скрывал причину несохранённого итога. До начала задания skip остаётся несохранённым и не запрещает прежнюю диагностику отказа.

## Шаги

1. Однократная финализация и различение незаписанного нового итога/легаси-диагностики — выполнено в canary.py. Сроки и тесты не менялись.
2. Три случая ANSWER-10 и соседние ветви — выполнено: 14 разовых проб, сравнение двух дефектных случаев с исходным HEAD и повтор 16 проб ANSWER-8. Пробы сохранены в журнале suite-run вне постоянной регрессии.
3. Доступная регрессия, карта, guard и пакет передачи — выполнены; процессное доказательство новой версии и независимый контроль Оператора ожидаются через ANSWER. Полный CI обязателен на следующем этапе; developer полный suite не запускает.

## Покрытие требований

| Требование SPEC | Шаг, реализация и проверка |
|---|---|
| 1 | 1–3: повтор не начинает suite/запись заново; первый TERM даёт 143, следующий HUP его не меняет; очередь прекращается |
| 2 | 3: производственный источник принадлежности, HeldChild и повторное наблюдение ОС не изменялись; процессное доказательство передано |
| 3 | 3: учёт создания роли и runner ACTIVE сохранены; новые обычные вызовы runner не затронуты |
| 4 | 1–3: канал подтверждения и cleanup_decision сохранены, неподтверждённая пара удерживается и после резервной записи |
| 5 | 1–3: выбор первого кандидата сохраняет 3.75; чтение spent_usd через store не менялось |
| 6 | 1–3: ошибка БД не превращается в новую строку None/0; skip, неизвестность и частичные снимки держат прежние пробы |
| 7 | 1–3: один JSON перед SQL; финальная запись видна новым соединением, при отказе пара сохраняется |
| 8 | 1–3: один штатный вызов, настоящий резерв после выхода и поздний keep; неизменный итог не заменяется аварийным |
| 9 | 1–3: suite → pipe → SQL → допустимая уборка; failed commit запрещает удаление до успешного резерва |
| 10 | 3: history_row/history_view не менялись; малые AC-4/8 и прежний ANSWER-8 зелёные |
| 11 | 1–3: ненулевой код и отсутствие зачёта при TERM/ошибке; нормальная строка первого завершённого задания сохраняется; AC-11 зелёный |
| 12 | 2–3: воспроизводимый комплект, суммы, исходы и границы подмен сохранены; текущий процессный опыт запрошен |

## Влияние на систему

Изменены только orchestrator/canary.py и автоматически регенерированная docs/codebase-map.md. В карте изменился только built_at_sha. Runner, canary_drive, canary_interruption, store, схема, liveness, защищённые пути, лимиты и тесты не менялись. Сигнатуры и формат каналов сохранены. Откат — revert кодового checkpoint шага; исторические строки БД не переписываются.

Прежнее правило повторяло эффекты финализации после первого отложенного сигнала; новое сохраняет начатую финализацию при возврате в аварийную ветвь. Ответственными остаются внешний последовательный писатель/run-task и резерв родителя после выхода ребёнка. Новый признак pending не даёт права на удаление, зачёт или фиктивную запись, не заменяет подтверждение остановки и не ослабляет атомарность store. При первой неудачной записи без родителя остаются диагностическая пара и ненулевой исход, автоматическая новая попытка вне этой задачи не вводится.

Это внутренняя правка существующего действия; инструкции ролей, команды и обязанности не меняются. Маршрут developer из миссии и coding-standards, раздел «Тесты», соблюдён: явные модули pytest, штатный plank-run, без полного suite. Постоянная новая регрессия по SPEC принадлежит test_author; тесты и код вне их функций не правились, новых постоянных проверок нет. Дополнительная выписка лока по порядку additional-test-checks для такой правки не требуется. Разовые пробы прямо требуются ANSWER-10; они не являются новой планкой и не подменяют независимую приёмку.

## Риски

Производственный observe_group по-прежнему вызывает `/bin/ps -axo pid=,ppid=,pgid=,stat=` с отдельной сессией и timeout=1. Запрет этой операции в песочнице роли установлен в прежних PLAN/NOTE и ANSWER-6; новых оснований повторять отказ или менять привилегии нет. Текущая правка не меняет этот источник. Разовые пробы используют подменный завершившийся ведущий и подтверждение stopped; они доказывают финализацию/резерв, но не остановку живой группы. Поэтому требуется новый опыт по ANSWER-10 и docs/operator-session.md#verification-handoff. Полный CI и успех текущих AC-5/6/7/10/12 пока не заявляются.

## Проверки

### Текущая сдача по ANSWER-10

Исполнитель доступной части — developer, 20.12.2026 UTC; Darwin, Python 3.13.12 штатного venv. До правок дерево чистое, HEAD `4424df20f0df73ad41933ae755936f96da609f0b`; база SPEC `09cf54a3a9fff578f19fdad44fb6ddf7541c3ffd`. Сдаётся этот HEAD плюс незакоммиченный diff двух файлов, коммитит Пульт. Приложений PLAN нет. Штатный show подтвердил in_dev/artel/собственную ветку перед первой записью, REVIEW отсутствует. ANSWER-10 доставлен брифом, SHA256 `f09a098533ff109a98493933eefed66cbaf9fed2fc591eaceecc8b09186bec80`.

Команды из worktree:

```text
python3 -m pytest tests/test_canary_parallel.py tests/test_canary_run_task.py tests/test_canary_drive.py tests/test_canary_codex_clone_auth.py tests/test_canary_interruption.py -k 'not ac5_sequential and not ac6_parallel' -q -p no:cacheprovider -p timeout -o timeout=120
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3 test_ac11_preserved_contract.py
python3 /Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-probes.py --base
python3 /Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-probes.py
python3 /Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-probes.py
python3 scripts/codebase_map.py
git diff --check
python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA7VEN29F5072CE2XSTFDHV3/PLAN.md
```

- Модули: rc=0, **146 passed, 4 deselected, 144 subtests passed**, 27.57 с. Четыре deselected — только процессные AC-5/6, требующие запрещённого ps; это не их положительный результат. Тесты всех остальных названных модулей выполнены целиком.
- AC-11: rc=0, **2 passed**, итог Пульта 2.40 с (внутренняя строка 3.26 с), внутри **77 passed**, 1.87 с. Два doctor сохранили защищённую пару, удалили обычную сироту и собрали владельца. Выкладка убрана штатно.
- Разовые пробы ANSWER-10: rc=0, **14/14**. На исходном HEAD контроль зелёный, обе пробы TERM дают именно ожидаемое AssertionError по журналу повторённых эффектов; оболочка сравнительного опыта rc=0, это не зелёный результат двух исходных случаев.
- Прежние пробы ANSWER-8: rc=0, **16/16** — жизненный цикл, первый сигнал, отрицательные вердикты/нормальный контроль, skip до bind и прежняя диагностика сохранены.
- Карта и diff --check: rc=0. Guard окончательного PLAN: rc=0, «GUARD: ок (1 файлов)». Полный suite, реальные канарейки, платные роли и мерж не запускались.

### Доказательство границы записи и резерва

В новом стенде настоящие `_interrupt_on_signal`, `_run_task_in_ephemeral_clone`, `_finalize_drive_report`, `_save_drive_report`, `_collect_recovery`, `_recover_child`, `_finish_child`, `_finalize_recovery`, cleanup_decision и history_view. В основной записи обёртка вызывает настоящий store.finalize_canary_run, кроме явно управляемой ошибки SQLite; резерв и поздний повтор всегда проходят настоящую операцию с новым соединением временной файловой БД. Основные три случая проверены непосредственно на фазе, дополнительными входами выполнены настоящие cmd_canary_run_task и последовательная cmd_canary. Сигналы TERM и затем HUP доставляются только собственному Python-процессу через raise_signal.

Подменены запуск завершившегося ведущего, его результат и окончательное подтверждение, подготовка временного клона, счётчик остановки suite, источники набора/целевого SHA и ненужные для малого опыта внешние операции. Реальные роль/потомок/сосед не создаются. Локальный pipe читает настоящий сборщик в потоке, поток завершается по EOF и join с пределом 3 секунды; все дескрипторы, соединения и временные каталоги убираются finally/контекстами. Режим --base только читает canary.py исходного HEAD через git show и загружает его в память собственного процесса; дерево не мутирует. Неуспешные красные пробы также проходят эту уборку.

| Случай | Исход исходного HEAD | Исход сдаваемого дерева |
|---|---|---|
| Без сигнала | suite/pipe/SQL по одному; green; читаемый резерв | то же; код 0; настоящий резерв keep сохраняет строку |
| TERM перед commit, успешный SQL | два suite/pipe/SQL, кандидаты green затем red, 2 JSON, резерв None | по одному; один green/3.75/True первого завершённого задания; код 143; резерв читается, строка неизменна |
| TERM перед SQL, OperationalError | два suite/pipe/SQL, 2 JSON, резерв None | одна попытка SQL; один прежний green-кандидат/3.75/True передан; код 143, result_saved=False, пара сохранена; родитель после выхода пишет ровно одну строку |

Один green-кандидат последнего случая относится к уже нормально завершившемуся учебному заданию; неуспешный внешний прогон не засчитывается: `_finish_child` возвращает False при коде 143/1. Переписывания его нормальной строки красной нет. Сроки завершения и правила допуска остались прежними.

Остальные 11 входов: TERM после commit; во время снятия suite; во время записи pipe; во время ожидания ведущего; первого чтения результата; при ненулевом коде ведущего; без подтверждения уборки; при started=False/skip; ошибка БД без сигнала; ошибка БД с TERM через настоящую cmd_canary_run_task; тот же случай без резервного канала через настоящую cmd_canary с очередью из двух заданий. В последнем единственный ведущий запущен, второй отсутствует, легаси-вставка запрещена наблюдателем, итог неизвестен и пара удерживается. До результата кандидат red/3.75/False, первые TERM сохраняют 143 после HUP. При ненулевом ведущем и неподтверждённом протоколе также red; без подтверждения пара сохраняется даже после успешного резерва. Skip не становится saved/handled. `_recover_child` до заданного завершения дублёра всегда None; после EOF/выхода передаёт точный первый candidate. Резерв и поздний повтор нового соединения сохраняют строку целиком, без дубля; отсутствие раннего удаления проверено в момент SQL и до восстановления.

### Состав сдаваемого дерева и воспроизводимого комплекта

Все 15 неизменённых сумм (четыре прочих модуля, постоянный тест и десять файлов планки) сверены с предыдущим PLAN и совпали. Из прежних 17 изменились только canary.py и карта. Лок планки по доставленному ANSWER-9 — `420898dd0b990c1c521b7fc403b836022d754f5a`; закрепление не переписывалось. Свой новый доступ к БД/ссылке лока не заявляется. Последний подтверждённый SHA внешнего Пульта — `2ad8627a7ba9ce31ab957c54721d04a7b965741d` из ANSWER-9; исполнитель нового опыта фиксирует фактический SHA своего CLI отдельно.

| Файл | SHA256 |
|---|---|
| orchestrator/canary.py | `d58f1c5286a641371dc99985b1b0013022b5137a5efd94866d3b0868ed990bba` |
| orchestrator/canary_drive.py | `ad2beb1dd9c3c5c1633a1ec253535e7849d52ba14bb7e15ab9bc3fe9f5c748a7` |
| orchestrator/canary_interruption.py | `8eec2e8d61f054d2e64b807b4d5bbbcdd2b9613a3555504406933498a7d3606a` |
| orchestrator/runner.py | `2a53be5eef59bef746aaee4fb0f4df30dfffb10143bdc2b0d118326c2dfe224e` |
| orchestrator/store.py | `4a5816964f40dba7c6c4d6b3b1439deb650db19bef3a2bf05dda1758ce8c3641` |
| docs/codebase-map.md | `dc214095d0df3f83a1f886f22a48a517e1649c845ce97f151ce137654bc12f99` |
| tests/test_canary_interruption.py | `350cebcc94395b754319f3c6c1b961732ed2a10d04a528ece7bd507aec22b051` |

| Файл | SHA256 |
|---|---|
| acceptance_tests/_source_driver.py | `cf18eebc03adac944a05c77ee68fd59907d86fe8c238aa3c0802d607f4077575` |
| acceptance_tests/_source_probe.py | `f6a53ff54580325f67ee48934f3a58ebfe2570604b80ddae3f85de368bf95e87` |
| acceptance_tests/_validate_safety.py | `a182a7423107f4b6e64d5ac087c56a6dfcc74285347eab7ddd404e2dd290024f` |
| acceptance_tests/long_lived.sha256.txt | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| acceptance_tests/long_lived_functions.sha256.txt | `8de649ccde6425de613f73926627f88ebf2983654f8323243f775fe2c436e064` |
| acceptance_tests/long_lived_module_code.sha256.txt | `1e86c8225f0bd152c4d156a04fcb32d8746d776ac45c01b8b1e48c8b5391cb83` |
| acceptance_tests/markers.py | `92c7c79a46a13133c5646a257dae60e4e49666c3ead1c5dcefa7943057072772` |
| acceptance_tests/test_ac10_source_contract.py | `a79b7fe9e1eafe2f1247994509345c1ef7989216a1d118cf79e82967ec1b5a52` |
| acceptance_tests/test_ac11_preserved_contract.py | `b6dc3f0deccee33e9d5ede5d92f253652a7c876896abba84316ce1a7289cb237` |
| acceptance_tests/test_ac7_final_channel.py | `47ba4b48563ac1334eb0ce50142672af9a2e06ce86b77ae746c2cf7e69e3c4e3` |

Десять файлов планки имеют прежнюю сумму перечня `d03baa974b93826d414c3c2015385e545f74e1d1b5b84d16dd98eb0495a30d43` (имя пробел SHA256, лексикографический порядок, LF без конечного LF). REPRODUCTION_CHECKLIST.txt имеет прежнюю сумму `a3fd21d7e6bc04562eb0141dd1ff0d995eb7c4b963a8a03b1abfe4b6c9f71387`.

Следующие файлы находятся в `/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/`. code.diff — снимок свидетельства, **не приложение PLAN**. probes.py использует соседний неизменный answer8-probes.py; оба сохранены и указаны по суммам. Это разовая диагностика ANSWER-10, не новая постоянная регрессия.

| Файл | SHA256 |
|---|---|
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-probes.py | `e5b87e74c215f6ac62ded898388248a83eba97d8dc5dd71295aefb39d7b3829c` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-probes.log | `2e8ac22d5cf3d06b0d50f05b7dc646a70d7de94bf93a24412d3e2a24eabf4774` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-base.log | `c27635b38be6d970a4d022780c4c9b8a9015159b69e94e59ca8e22689d700ddc` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-modules.log | `fbebac6d69b86468bf244743acec8847c570f3442da9f132e21f171f67982071` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-ac11.log | `66b5e5dab178389a28ca3104b62ba6751db6d31232512a654d6038637c525960` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-answer8.log | `a01a7d700681875a24c46c6bef0e57ba79aee6dfbfd831165ae5b14ddd3fb0d0` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-code.diff | `aeb80f9fb03ef49b4b14990352682b3ff63e6050caa9e5f84b22f180352f7f3a` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-probes.py | `835f9a86b5dc7951551e8780e39bfa71cdbf21fd71040f6bc2feb6757484e46a` |

## Предложения системе

1. Сохраняется прежнее наблюдение: процессная задача требует /bin/ps, запрещённого песочницей роли; полезно доставлять ограничение в брифе явно.
2. Прежний отказ tests/test_canary_cleanup_contract.py при отсутствии ps/sh диагностировался как symlink_to(None); штатный AC-11 проходит, явная диагностика отсутствующего инструмента полезнее.
3. Бриф доставляет последний ANSWER, хотя некоторые действующие решения заданы ранними ответами; полезна доставка всего действующего набора ссылок.

## История до ANSWER-10

Весь следующий блок — свидетельства прежних шагов и прежние формулировки PLAN. «Текущий» в нём относится к соответствующей прежней сдаче. Он не закрывает новый возврат и не доказывает новое дерево; действующий запрос находится в последнем разделе «Эскалация».

### Историческое свидетельство ANSWER-9 на 4424df20

Исполнитель процессного опыта — **сессия Оператора**, 20.12.2026 UTC, macOS, Python 3.13.12. Источник — `ANSWER-9.md`, SHA256 `3edc241acf3dd6a158d0598c4655e5702a07d58226ba99b334ddf41dc46cb2c6`. Разработчик сверил доставленный ответ, HEAD и 17 сумм файлов с таблицами предыдущей сдачи ниже; все совпали. Проверенные модули ведущего и внешнего кода — `4424df20f0df73ad41933ae755936f96da609f0b`; CLI plank-run — `2ad8627a7ba9ce31ab957c54721d04a7b965741d`; документы опыта — `557c60d315997e1ee6dfc3233014577049d68f19`. Планка по свидетельству совпала с локом `420898dd0b990c1c521b7fc403b836022d754f5a`. Приложений нет, рабочее дерево было чистым до и после опыта и при сверке разработчиком. REVIEW отсутствует. Штатный `show` перед записью подтвердил in_dev, artel и ветку задачи.

Использованы только синтетические временные данные, отдельные собственные группы и процессы, без платных запусков. Команды исполнялись в worktree задачи с внешним пределом 600 секунд каждая. Это фактические результаты рабочего кода, не стаба автора тестов и не повтор из песочницы роли:

| Команда | Время UTC | Результат | SHA256 журнала |
|---|---|---|---|
| `python3 -m pytest tests/test_canary_interruption.py -q -p no:cacheprovider -p timeout -o timeout=120 -vv -rP --tb=short` | 02:53:13–02:53:57 | rc=0, 75 passed, 43.58 с | permanent.log: `c2a5b91a400c5db8c9048fe9bed48f8bee5df2792e2028634a9808b63ea15d10` |
| `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3` | 02:53:57–02:54:46 | rc=0, 18 passed; итог Пульта 47.45 с, также строка 48.06 с; внутри AC-11 77 passed за 1.63 с | plank.log: `3fb5c773f2e75b573ab99660c4c9957325df20d36272f6dfa18437f46535974e` |

AC-5: серии `20261220T025314Z` и `20261220T025318Z`, run_id `3d9acacfeeeb40de971366aba4c5afa8` и `4bea5863ff0242478e5376d4034503c4`. Создание задачи, commit и готовность роли предшествуют прерыванию. Имитация записывает spent_usd 1.25, затем 3.75 (прирост 2.50); прямой вызов charge не заявляется. В первом варианте группа 1153 остановлена TERM; во втором потомок группы 1230 пережил TERM, затем получен KILL. SIGHUP получает внешний исполнитель, ведущий останавливает роли по SIGUSR1. После наблюдения пустоты и driver_done канал даёт stopped/confirmed; перед удалением обеих пар видна своя строка id=1 с 3.75/False. Пары `artel-canary-q9u5_n6y` / `artel-canary-origin-516us2t7` и `artel-canary-msophnl4` / `artel-canary-origin-0dvcahgn` относятся к временным стендам. Сосед отвечает, очередь прекращена.

AC-6: только задания alfa и bravo, C отсутствует. Временные источники — `.artel/state.db` внешнего стенда и клона, набор default; A=`01HF7YAT000000000000000001`, B=`01HF7YAT000000000000000002`.

| Вариант | run_stamp | run_id A / attempt_id A | Временный корень, пара A, группа | Итог |
|---|---|---|---|---|
| SIGINT | 20261220T025329Z | `afc50857e5c0479aa37b5149c581441d` / `7b0850dd6309458d9cee3a95c6c88daf` | tmp7f5ll4fc; artel-canary-9x6v3m6q / artel-canary-origin-z3s4sbsd; 1678 | код 130, 5.75/False |
| timeout | 20261220T025343Z | `326670d245674265890f5a559feb109d` / `e3521f76d5494f5f95a2bebec994ae0f` | tmplls5ufd0; artel-canary-gr1mt93q / artel-canary-origin-ypf6cm7w; 2280 | код 1, 5.75/False |

Полные пути под временным корнем ОС сохранены в ANSWER-9. В обоих вариантах driver_ready двух участников → drive_waiting → normal_pending → parent_stopping либо timeout_reached → normal_written B → candidate_ready → writer_lost A. Нормальная B видна до потери писателя A: row_id=1, insert, green, killed, 2.00/True. У A writer_exit_code=86, early_reserve=False, roles_stopped=[True]. Резерв разрешён после завершения дочернего; настоящая конкуренция вернула insert/keep с общим row_id=2, единственная red-строка A имеет 3.75/False и причину SIGTERM либо таймаута. Поздние повторы сохраняют обе строки без дублей. Независимое чтение даёт 5.75/False и различает U=None/False и V=0/False. TERM, ответ потомка, KILL и driver_done подтверждают остановку собственных групп; при удалении каждой пары своя строка видна и роль остановлена. Сосед жив.

AC-7/10: neighbour и generation дают unconfirmed без попытки сигнала; late_generation получает только TERM (группа 2814), затем unconfirmed. Control (2821, а в проверке канала 4057) и window (3017) получают TERM/KILL и confirmed; term_exit (3134) — только TERM; no_roles — confirmed без сигналов. Чужие source/run/clone/origin сохраняют пару с unconfirmed, хотя собственные группы этих проб остановлены. Прежний протокол, отсутствие lease, снимки расходов и обычный запуск вне canary-контекста прошли в составе планки. AC-11: обе проверки doctor сохранили защищённую пару, убрали обычную сироту и собрали владельца.

AC-12: получены WITNESS_EOF, SOURCE_WITNESS_EOF и CHILD_REAPED. По свидетельству Оператора после обеих команд ps по процессам/группам 1120 и 2784, меткам и путям стендов, а также lsof по временным путям чисты. Сырые журналы сохранены сессией Оператора в `confirmed-4424df20f-4`; разработчик архив не открывал. Историческая подготовка уже запрещала удалять неподтверждённую пару; данный опыт дополнительно подтверждает остановку отдельной роли и сохранение расходов на текущем checkpoint.

Четыре разовых сравнения Оператора на изолированных выгрузках c732be6f → 4424df20 также прошли: повтор после unknown при запросе из release — stopped → unconfirmed; TERM с отложенным HUP — код 129 → 143; завершение 1 при успешном словаре — кандидат green → red; skip до создания — result_handled True → False. Реального допуска пина или записи в рабочую БД в этих пробах не было.

Запрос предыдущей эскалации закрыт этим свидетельством и совпадением содержимого. В текущем шаге код и тесты не менялись, дополнительные проверки не добавлялись, поэтому повтор процессного опыта, мутаций, регенерации карты и полного suite не требуется. Суммы и версии проверены локально; полный CI не запускался и его успешность не заявляется. Повтор CI из матрицы ANSWER-9, независимое ревью и ручная приёмка AC-12 остаются соответствующим последующим этапам.

Локальная проверка документов после переноса свидетельства: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA7VEN29F5072CE2XSTFDHV3/PLAN.md` — rc=0, «GUARD: ок (1 файлов)»; `git diff --check` — rc=0; `git status --short` пуст. Повторная сверка 17 сумм — совпадение. Frontmatter содержит ready без question, активной секции эскалации нет.

### История: доступные проверки разработчика перед ANSWER-9

Следующие результаты и описание незакоммиченного дерева относятся к предыдущему шагу ANSWER-8. Его diff уже вошёл в текущий checkpoint 4424df20; сейчас незакоммиченных изменений кода нет.

Исполнитель доступной части — developer, 20.12.2026; Darwin, Python 3.13.12 из .artel/venv. HEAD до правки и при сдаче: `c732be6fc75b205bae2cd43cec34a19bb4fe53a9`. База SPEC: `09cf54a3a9fff578f19fdad44fb6ddf7541c3ffd`. Дерево было чистым, сейчас содержит незакоммиченные правки трёх файлов; их коммитит Пульт. Штатный show до записей подтвердил in_dev, проект artel и собственную ветку; REVIEW отсутствует. Приложений PLAN нет. Полный suite и мерж не запускались.

Окончательные команды из рабочего каталога:

```text
python3 -m pytest tests/test_01m5keyg8g1wxhsr4bdkbsh6jp_canary_runs.py tests/test_canary_codex_clone_auth.py tests/test_canary_parallel.py tests/test_canary_run_task.py tests/test_canary_runs.py tests/test_canary_drive.py tests/test_canary_interruption.py -k 'not ac5_sequential and not ac6_parallel' -q -p no:cacheprovider -p timeout -o timeout=120
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3 test_ac11_preserved_contract.py
python3 /Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-probes.py
python3 scripts/codebase_map.py
git diff --check
```

- Модули: rc=0, **159 passed, 4 deselected, 166 subtests passed**, 26.06 с. Оба указанных в ANSWER-8 файла выполнены целиком, включая обе phase_one. Четыре deselected — только процессные варианты AC-5/6, для которых нужен запрещённый ps; их успех здесь не заявлен.
- AC-11: rc=0, **2 passed**, внутри **77 passed** за 1.69 с; итог Пульта 2.12 с. Оба doctor сохранили защищённую пару, удалили обычную сироту и собрали владельца. Выкладка убрана штатно.
- Разовые пробы: rc=0, **16/16**, созданных процессов 0. Реальные обработчики, signal.raise_signal только своему Python-процессу и настоящая запись/чтение временной SQLite через store. Временные соединения, pipe и каталоги закрыты finally; подменены только внешние источники, ОС/часы и ненужные для малого опыта операции. Содержимое рабочего кода не подменялось стабом результата; finalize_canary_run, history_view и green_canary_runs настоящие.
- Карта и diff --check: rc=0. `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA7VEN29F5072CE2XSTFDHV3/PLAN.md`: rc=0, «GUARD: ок (1 файлов)». Все 17 сумм кода/карты/планки и SHA256 diff повторно сверены перед сдачей; совпадают.

Первый промежуточный прогон дал 158 passed/1 failed: строка NULL ошибочно показывала `$0.00`. Ошибка исправлена в отображении строки; адресный повтор дал 84 passed/4 deselected/22 subtests, затем окончательный прогон выше — 159 passed. Эти промежуточные результаты не выдаются за результат окончательного дерева.

### Проверка каждого пункта ANSWER-8

| Пункт | Проверка и фактический результат |
|---|---|
| 1 | Полный test_01m5keyg8g1wxhsr4bdkbsh6jp_canary_runs.py, test_canary_runs.py и малые AC-4/8 зелёные; обычный NULL — прочерк/нулевой вклад, новые частичные нули и старые обрывы различены |
| 2 | Полный test_canary_codex_clone_auth.py зелёный; оба test_phase_one_* прошли, close на None больше не маскирует результат |
| 3 | lifecycle unknown_at_release: реальный canary_drive.main получает SIGUSR1 из poll при release; confirmed уже False, сигналов группе 0, итог unconfirmed/143. term_request: запрос из TERM доставлен после остановки; ровно TERM/KILL на исходном сроке 13 при старте 10. generation_after_term: только TERM, затем unconfirmed. reentry_after_term: принудительный выход после TERM, повтор через finish даёт один KILL на том же сроке, без второго TERM |
| 4 | mixed_waiting и mixed_after_wait: настоящий _interrupt_on_signal, _run_one_task, чтение и finalize. Первый TERM приходит во время ожидания либо первого чтения после него; HUP при чтении аварийного снимка и перед SQL не меняет 143. Одна red-строка, ID synthetic-task, 3.75/False и причина SIGTERM |
| 5 | nonzero с полным успешным JSON: одна red-строка/3.75, green_canary_runs пуст. missing_confirmation, incomplete, malformed_result также red; wrong_sha не допускается. normal даёт green, ceiling сохраняет прежний ceiling. kept_normal: поздний ненулевой исход сохраняет прежнюю нормальную строку побайтно, второй строки нет |
| 6 | before_bind_sequential/recovery: настоящий canary_drive.main с ошибкой catalog.cmd_new даёт started=False и task_id=None; insert_task запрещён наблюдателем. Настоящий finalize возвращает skip без строки, затем штатный путь/резерв _finish_child пишет одну прежнюю drive_failed/red/0.0 без ID. Повтор резерва дубля не создаёт |

### История: версия дерева при передаче процессного опыта

Это HEAD c732be6f **плюс diff**, а не неизменный c732be6f. Сохранённый diff лежит в `/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-code.diff`; это снимок свидетельства, не приложение PLAN. Его SHA256: `c9230331ca211b260201cd223937e86c47e26fc70c372e27808dffb691d00015`. Пульт может создать новый checkpoint; исполнитель сверяет все суммы ниже после него. Последний подтверждённый SHA внешнего Пульта из ANSWER-7 — `2ad8627a7ba9ce31ab957c54721d04a7b965741d`; новый исполнитель должен зафиксировать свой фактический SHA, он не выводится из версии CLI. Штатная version сейчас подтверждает Python 3.13.12, Codex CLI 0.157.1, git 2.50.1.

| Файл | SHA256 |
|---|---|
| orchestrator/canary.py | `616f4075c1ecaaa574c698cbfe67041fa0d343894f10fe24643ad4799f4231e1` |
| orchestrator/canary_drive.py | `ad2beb1dd9c3c5c1633a1ec253535e7849d52ba14bb7e15ab9bc3fe9f5c748a7` |
| orchestrator/canary_interruption.py | `8eec2e8d61f054d2e64b807b4d5bbbcdd2b9613a3555504406933498a7d3606a` |
| orchestrator/runner.py | `2a53be5eef59bef746aaee4fb0f4df30dfffb10143bdc2b0d118326c2dfe224e` |
| orchestrator/store.py | `4a5816964f40dba7c6c4d6b3b1439deb650db19bef3a2bf05dda1758ce8c3641` |
| docs/codebase-map.md | `072c4db66e9294420e293c6261b8e86cf3d46d0fb79523413f08710b14f004f2` |
| tests/test_canary_interruption.py | `350cebcc94395b754319f3c6c1b961732ed2a10d04a528ece7bd507aec22b051` |


Все десять файлов планки совпадают с доставленным закреплением `420898dd0b990c1c521b7fc403b836022d754f5a` из ANSWER-7. Разработчик закрепление не переписывал; чтение собственной ссылки документов не использовалось как новое разрешение на правку тестов.

| Файл | SHA256 |
|---|---|
| acceptance_tests/_source_driver.py | `cf18eebc03adac944a05c77ee68fd59907d86fe8c238aa3c0802d607f4077575` |
| acceptance_tests/_source_probe.py | `f6a53ff54580325f67ee48934f3a58ebfe2570604b80ddae3f85de368bf95e87` |
| acceptance_tests/_validate_safety.py | `a182a7423107f4b6e64d5ac087c56a6dfcc74285347eab7ddd404e2dd290024f` |
| acceptance_tests/long_lived.sha256.txt | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| acceptance_tests/long_lived_functions.sha256.txt | `8de649ccde6425de613f73926627f88ebf2983654f8323243f775fe2c436e064` |
| acceptance_tests/long_lived_module_code.sha256.txt | `1e86c8225f0bd152c4d156a04fcb32d8746d776ac45c01b8b1e48c8b5391cb83` |
| acceptance_tests/markers.py | `92c7c79a46a13133c5646a257dae60e4e49666c3ead1c5dcefa7943057072772` |
| acceptance_tests/test_ac10_source_contract.py | `a79b7fe9e1eafe2f1247994509345c1ef7989216a1d118cf79e82967ec1b5a52` |
| acceptance_tests/test_ac11_preserved_contract.py | `b6dc3f0deccee33e9d5ede5d92f253652a7c876896abba84316ce1a7289cb237` |
| acceptance_tests/test_ac7_final_channel.py | `47ba4b48563ac1334eb0ce50142672af9a2e06ce86b77ae746c2cf7e69e3c4e3` |


Сумма перечня десяти файлов: `d03baa974b93826d414c3c2015385e545f74e1d1b5b84d16dd98eb0495a30d43` (имя пробел SHA256, лексикографический порядок, LF без конечного LF). REPRODUCTION_CHECKLIST.txt: `a3fd21d7e6bc04562eb0141dd1ff0d995eb7c4b963a8a03b1abfe4b6c9f71387`.

Журналы и воспроизводимая программа малых проб сохранены в `/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/`; программа запускается из worktree командой выше. Это разовые свидетельства ANSWER-8, не новая постоянная регрессия.

| Файл | SHA256 |
|---|---|
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-final.log | `a9a2aca931be24d815891c53a4e40a0e584c483e6e312a8cf097ba6f1d6448e0` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-ac11-final.log | `71f26f8765f9b65b38f8cc835cd9bef8efdfd3387aaffa754c3479734ca97811` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-probes.py | `835f9a86b5dc7951551e8780e39bfa71cdbf21fd71040f6bc2feb6757484e46a` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-probes.log | `8cce67a7dfc06008e8b2b752d7dda008af04c466891d140e4780334195bb6c6d` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-regression.log | `0f950b519370525cb577c933e5b7fa54144296b85b4f6f0c10a40431641ac526` |
| 01MA7VEN29F5072CE2XSTFDHV3-developer-answer8-history.log | `ac7750cc303dd8988e2db86d8e037be25a9b9c5a8250315acdc65543f2e52157` |


### История: процессное доказательство ANSWER-7 только для c732be6f

Ни один результат следующего блока не переносится на новое дерево. Уточнение ANSWER-8 учтено: SIGHUP получал внешний исполнитель, ведущему посылался SIGUSR1; имитатор записывал spent_usd 1.25 и затем 3.75, прямой вызов charge не заявляется.

Исполнитель — **сессия Оператора**, 20.12.2026 UTC, macOS, Python 3.13.12; источник — ANSWER-7.md, SHA256 `c82c5687b77974f26edbdf0070fca3cf3c409c350d664aecb88a4eff91c70942`. Разработчик сверил доставленное свидетельство с запросом прежней эскалации и суммами прежней сдачи; собственный повтор не заявляется. Документы опыта: `997a714f58f713c302e28c992d7064e312f7b44b`, лок планки: `420898dd0b990c1c521b7fc403b836022d754f5a`. По ANSWER-7 все 17 сумм совпали, acceptance_tests без отличий, дерево чистое до и после, приложений PLAN нет. Локальные временные источники, собственные имитаторы и реальные дочерние процессы; платные роли и реальная канарейка не запускались. Внешний предел каждой команды — 600 секунд.

| Команда в worktree задачи | Время UTC | Фактический результат | SHA256 журнала |
|---|---|---|---|
| `python3 -m pytest tests/test_canary_interruption.py -q -p no:cacheprovider -p timeout -o timeout=120 -vv -rP --tb=short` | 02:25:48–02:26:32 | rc=0, 75 passed, 44.05 с | permanent.log: `c904ef0e02c057946567713d3b72b6bb29509f5279a32199e92b4919f45fe793` |
| `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3` | 02:26:32–02:27:21 | rc=0, 18 passed, итог Пульта 47.99 с; внутри AC-11 77 passed за 1.68 с | plank.log: `027cb31d70b592cf212475962237b3d17f662906283c55a3283d5667a5ac6b2c` |

AC-5: серии `20261220T022548Z` / `20261220T022553Z`, run_id `b4a40f75b6974ed4ad334cd545be6d8d` / `4d7025edb02f474daaae0fd772a7f289`. Готовность, создание задачи и записи spent_usd=1.25, затем 3.75 (прирост 2.50) предшествовали прерыванию. Прямой вызов charge имитатором не заявляется. В варианте SIGHUP сигнал получал внешний исполнитель, ведущему передавался SIGUSR1. Группа 58949 завершена TERM без KILL; после запроса SIGUSR1 ведущему у группы 59164 потомок пережил TERM, свежая сверка разрешила KILL собственной группы. Затем empty, driver_done и подтверждение stopped. Перед удалением обеих пар видна строка id=1 с 3.75/False; сосед жив, следующего запуска нет.

AC-6: набор default, временная внешняя `.artel/state.db` и БД копий; задачи A=`01HF7YAT000000000000000001`, B=`01HF7YAT000000000000000002`. Два запуска:

| Вариант | run_stamp | run_id A | attempt_id A | Временный корень / группа | Итог серии |
|---|---|---|---|---|---|
| SIGINT | 20261220T022603Z | a2bf427244884f97a8eb48d192e4e6dc | e4b6fd78284d42f584ce5c6c01c963c6 | tmp7zec4gid / 59917 | код 130, 5.75/False |
| timeout | 20261220T022618Z | 9aeb1efae97e434d846a79d71caf023f | 19398f92ee76445c913083dab711c3fa | tmpaoamno80 / 60819 | код 1, 5.75/False |

Пары A: `artel-canary-a23dfkju` / `artel-canary-origin-7cukd1f7` и `artel-canary-7q41r6o_` / `artel-canary-origin-erqyim7i` под `.artel/local-temp/` соответствующих временных корней. Полные пути и аргументы сохранены в ANSWER-7 и журналах. В обеих пробах две готовности → drive_waiting → normal_pending → parent_stopping либо timeout_reached → normal_written B → candidate_ready → writer_lost A. Задание C не стартовало. TERM, ответ потомка, KILL и driver_done подтверждают остановку собственных групп.

Штатный B записал insert, row_id=1, green, 2.00/True; отдельное чтение подтвердило видимость и последующую неизменность. У A roles_stopped=[True], writer_exit_code=86, early_reserve=False; резерв вызван после завершения A. Настоящие конкуренты вернули insert/keep с общим row_id=2, единственная red-строка A сохранила 3.75/False и причину «оборвана сигналом SIGTERM» либо «таймаут ведущего». Независимое чтение подтвердило 5.75/False, различимость U=None/False и V=0/False и сохранность поздних повторов. На каждом разрешённом удалении собственная строка видна и role_stopped=True; сосед отвечает. Обе пробы завершили CHILD_REAPED alfa 86, bravo 143 и WITNESS_EOF.

AC-7/10: neighbour и generation не получили сигналов; late_generation получил только TERM до смены поколения, пары удержаны. control и window прошли TERM/KILL, term_exit — только TERM, no_roles — без сигналов; допустимые собственные подтверждения разрешили удаление. foreign_source/run/clone/origin дали unconfirmed и сохранили пары. Пробы старого протокола, отсутствия lease, снимков и обычного запуска вне контекста прошли в составе планки. AC-11: оба doctor сохранили защищённую пару, удалили обычную сироту и собрали владельца; SOURCE_WITNESS_EOF получен.

AC-12: полный журнал до уборки сохранён сессией Оператора в архиве `confirmed-c732be6fc-3`; роль его не открывала. В ANSWER-7 зафиксированы версии, временные identity/серии/БД, аргументы и исходы писателей, остановка до окончательного итога и удаления, ответы соседа, EOF и сбор детей. После обеих команд ps по PID/группам 58803 и 61299, меткам и путям стендов чист; lsof по временным путям и меткам чист. Это свидетельство исполнения реализации на c732be6f. Красная база и страховка уборки автора тестов остаются историческими материалами acceptance_tests/VALIDATION.txt; успех его стаба за результат реализации не принят. Подготовка уже сохраняла неподтверждённую пару; новый опыт дополнительно подтверждает остановку отдельной роли и сохранение расходов. Независимая сверка ревьювером и приёмка Оператором остаются последующими этапами.


## Эскалация

**Вопросы**

1. Выполнить независимый контроль ANSWER-10 и процессный комплект на новом checkpoint с точными суммами текущей таблицы и вернуть актуальное доказательство через ANSWER? Вариант А (рекомендуемый): сессия Оператора выполняет команды ниже с доступным системным ps, временными источниками и собственными имитаторами. Вариант Б: отдельным решением предоставить роли штатную разрешённую среду для того же опыта. Дефолт при молчании — оставить escalate; прежний ANSWER-9 и малые подменные наблюдения не засчитывать за новое процессное подтверждение.

**Контекст**

ANSWER-10 прямо требует после изменения кода передать недостающее доказательство «по тому же порядку, суммы и команды как в PLAN перед ANSWER-9». Источник ограничения — ранее подтверждённый запрет /bin/ps в этой песочнице (ANSWER-6, прежние PLAN/NOTE); docs/operator-session.md#verification-handoff запрещает повторять такой отказ без нового основания. Исправление не меняет observe_group, его системный вызов и среду; запрет не повторялся, привилегии не повышались. Уполномоченный исполнитель проверяет новое дерево, а не старую зелёность 4424df20. Приложений нет. Код остаётся незакоммиченным для штатного checkpoint Пульта.

Команды из worktree задачи, в переднем плане, внешний предел каждой 600 секунд; pytest и Пульт сохраняют прежние таймауты:

```text
python3 /Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA7VEN29F5072CE2XSTFDHV3-developer-answer10-probes.py
python3 -m pytest tests/test_canary_interruption.py -q -p no:cacheprovider -p timeout -o timeout=120 -vv -rP --tb=short
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA7VEN29F5072CE2XSTFDHV3
```

Независимый контроль трёх случаев ANSWER-10: один suite/pipe/SQL в контроле и при первом TERM внутри записи, читаемый первый резерв при успешном commit и OperationalError, ненулевой код прерванного процесса и отсутствие зачёта; не подменять настоящий рабочий путь готовым итогом. Разовая программа выше даёт воспроизводимый вход, но независимая сверка сессии Оператора остаётся необходимой.

Для процессного опыта зафиксировать SHA ведущего и внешнего Пульта, 17 сумм текущего дерева/планки, отсутствие приложений, полные логи и их SHA256, rc/итоги, временные identity/БД/серии, готовность и остановку собственных групп до записи/удаления, 3.75/False и 5.75/False, неизменную нормальную B, отсутствие C, запрет раннего резерва, insert/keep и поздние повторы U/V, ответы соседа, два doctor, EOF/wait и отсутствие оставшихся собственных процессов/дескрипторов после безусловной уборки. Уточнение опыта AC-5: SIGHUP получает внешний исполнитель, ведущий — SIGUSR1; имитатор устанавливает spent_usd 1.25 и затем 3.75, прямой вызов charge не заявляется. Ожидается 75 постоянных и 18 разовых проверок, включая 77 прежних внутри AC-11; это ожидание, не результат данного дерева.

Полный CI следующей версии обязателен по причине возврата; developer его не запускает. Его зелёность не заменяет независимый контроль дефекта вне прежнего набора CI.

**Блокирует**

Сдачу PLAN ready до применимого к новому checkpoint свидетельства AC-5/6/7/10/12 и независимого контроля ANSWER-10. Кодовая причина возврата исправлена, доступные проверки выполнены. Новых прав на тесты, изменения зон, бюджета, сроков или допуска не запрашивается.
