---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: plan
author_role: developer
status: escalate
schema_version: 5
question: Нужен актуальный опыт дерева с неизменным приложением и шестью мутациями через Оператора из-за запрета создания временного worktree в песочнице.
---

# PLAN: Остановка платных шагов при возврате после третьего ревью

## Подход

Единая поставка: чистые H/D/N, отдельная подтверждённая история, устойчивый
ID пересмотра, атомарное принятие отрицательного вердикта и контроль выдачи.
Третье approved без возврата сохраняет бесплатные гейты; права продолжить
текущий ID и нового баланса нет. Новые малые тесты доставлены автором тестов,
дубли не добавлялись.

ANSWER-10 устранил конфликт AC-19 через amend-tests: лок
`a06bfdaa484317ea80c0e7c59ecc1ef48253bb65`, код
`c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4`, база
`89adfdbecdccf74f720674857c9c6c6289b8474d`. Show перед записью:
in_dev, нужная ветка, 80.98/100 USD. Состав трёх перечней ниже подтверждён
ANSWER-10 без изменения. Тесты, стенды, SPEC и приложение не меняются.
В этом шаге исправляются версии документов/SPEC, подтверждённая публикация
ответа, координаты журнала и консервативность восстановления. Затем —
адресные проверки и мутации. Итоговый опыт приложения/среды при недоступности
передаётся Оператору с актуальными доказательствами.

## Шаги

1. Сверить через ответ Оператора действующий лок и доставленные перечни с
   текущими кодом и базой. Подтвердить применимость двух узких допусков,
   неизменность зафиксированных проверок и отсутствие перекрытия адаптаций
   с новым закреплением. Дальнейшие шаги зависят от этой сверки.
2. Реализовать публичные чистые history/decision/answer_notice по SPEC.
   Добавить хранение принятых событий и постоянной остановки в store.py/schema.py.
   Нормализовать номера, сохранить конфликт/неполноту; миграция принимает
   только подтверждённую историю. Чтение не фиксирует чужую транзакцию.
3. Подключить принятие всех трёх вердиктов после предварительных проверок
   в fsm_advance.py. Согласовать фиксацию события, счётчики, вопрос,
   answer_baseline, остановку, FSM и единственную запись return пары.
   Подключить содержательные возвраты fsm.py, verify.py, pull.py,
   fsm_merge_gate.py; сохранить независимые лимиты и все причины.
4. Подключить запрет до zone.claim, в auto и перед каждым процессом под lease
   в runner.py, включая прямой вход и технический повтор после паузы.
   Поздний отказ снимает только новый собственный захват. Approve из escalated
   применяет resume; CLI отвергает неподдержанный/двусмысленный --review-once.
   Сохранить штатные повторы и учёт состоявшейся работы до остановки.
5. Согласовать status/show/watch по одному снимку: count, последний номер,
   неопределённость, ID, причины, версии, расходы и безопасный следующий шаг.
   Подключить N только к тексту события/подсказке answer, сохранив публикацию
   и обычную эскалацию. В двух регламентах закрепить семь частей разбора,
   отдельное решение Оператора и отсутствие платного продолжения текущего ID.
6. Адаптировать только метод пары из ANSWER-2: два независимых детерминированных
   подслучая same/next, без изменения общих помощников. Подготовить одно
   приложение PLAN только для метода счётчиков: истории А–Г, исходный цикл,
   реальные рабочие 3 и локальные 5 исключительно в разрешённом подслучае.
   Проверить применимость приложения на базе и сдаваемом дереве; зафиксировать
   суммы и свидетельство проверки дерева с приложением через допустимый маршрут.
7. Прогнать доставленные малые тесты, адресные тесты затронутых модулей и
   штатный plank-run. Проверить различающие мутации адаптаций: сброс счёта,
   продолжение серии пары, потерю/удвоение return, неверный рабочий порог.
   Регенерировать карту после Python-правок, проверить guard и итоговый diff.
   Полный tests/ оставляется CI/приёмке. При недоступной проверке приложения
   передать пакет доказательств Оператору; неподтверждённый результат не
   объявлять зелёным и не ставить ready.

## Покрытие требований

| Требование SPEC | Шаг |
|---|---|
| 1 — подтверждённые вердикты, дедупликация, доказательства | 2, 3, 7 |
| 2 — порог, содержательный возврат, бесплатный зелёный путь | 2, 3, 7 |
| 3 — атомарность, устойчивый ID, независимые причины | 2, 3, 7 |
| 4 — миграция, пробелы, консервативное восстановление | 2, 4, 7 |
| 5 — все границы выдачи, lease и собственный захват | 4, 7 |
| 6 — отсутствие права продолжения и обхода CLI | 4, 5, 7 |
| 7 — прежние лимиты, повторы и фактическая цена | 3, 4, 6, 7 |
| 8 — проекции, уведомление и опубликованный ответ | 5, 7 |
| 9 — семь частей разбора и решение Оператора | 5, 7 |
| 10 — единая поставка, SQL, два узких допуска | 1–7 |

AC-1/4/6/12: H и восстановление; AC-3/5/7/8/10: D и входы FSM;
AC-13/19: N и проекции; AC-14–18: командные подключения.
AC-2 остаётся отдельным положительным контролем success. AC-9/11/12 и
30 проб проверяются доставленными routes/recovery/git/observation;
адаптации AC-10/11 проверяются отдельно в пределах двух мандатов.

## Влияние на систему

До изменения новые платные поручения ограничивались прежними лимитами.
Добавлен постоянный запрет после пересмотра, независимо от состояния,
версии и роли. Старые бюджеты, лимиты, очередь, lease и обязанность ответа
не отменяются. Расходы не очищаются; неизвестная цена не считается нулём.

Действие сессии Оператора описано в новых разделах «Пересмотр после третьего
принятого ревью» docs/operator-session.md и docs/operator-gates.md: семь
частей разбора, отдельное решение, анализ/сверка/пауза/безопасное закрытие
либо отдельно согласованная новая задача. Решение «доработать» не разрешает
оплату текущего ID. Семантическая сверка выполнена: docs/operator-session.md:1908 и
docs/operator-gates.md:961 содержат все семь частей и явно запрещают
платное продолжение текущего ID даже по решению «доработать».

Запись SQLite объединена локальной транзакционной обвязкой store; вложенные
записи используют то же соединение, их commit не публикует половину факта.
Чистое чтение не коммитит чужую транзакцию. Четыре новые таблицы добавлены
одним DDL и для создания, и для миграции схемы. Полнота восстановления всех
исторических случаев и отсутствие регрессий ещё не доказаны.

Откат кода допустим только после остановки платных выдач и сверки Оператора:
старый пин не знает нового запрета. Сохранённые факты и расходы удалять
нельзя. Физическая проверка пинов остаётся у сессии Оператора.

### Предварительная сверка закрепления

Источник: ANSWER-10, подтверждённая Оператором выписка БД и объектов лока.
Show перед записью подтвердил in_dev, нужную ветку, 80.98/100 USD.
REVIEW.md отсутствует. HEAD c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4,
база 89adfdbecdccf74f720674857c9c6c6289b8474d, tests_locked_sha
`a06bfdaa484317ea80c0e7c59ecc1ef48253bb65`. HEAD и база не менялись.

Целые файлы не закреплены. Полный перечень отдельных функций приведён ниже;
единственный путь — tests/test_review_checkpoint.py. Код вне функций:
`27dd4a4f545c9117942ea01edb02523a480a5a6c6d031c46d16503fe2f7e2030 -  tests/test_review_checkpoint.py`.
Знак «-» подтверждает отсутствие файла в базе. Закреплённые функции,
окружение файла и планка не изменены.

```text
4b5e4552574e8971651809da60e56f299e67dc5c2d7ce12653d925bb0c996f74  tests/test_review_checkpoint.py::test_ac10_old_high_iterations_are_facts
498a86547fefc315b3f12ab9eee05a7f02289e29043cd465d0e95fb3a3b551ac  tests/test_review_checkpoint.py::test_ac12_empty_confirmed_history
ed3eb9b61e3febb9491cb7392de182e0edf851264d89004b84ce623913cbecc0  tests/test_review_checkpoint.py::test_ac12_snapshot_completeness
94379db9c58b9d052a664013887fc517f87ee6c72832d883501b99326a108a7f  tests/test_review_checkpoint.py::test_ac13_answer_notice
a78143098812f15c3aa1cddc3497b1032c199418bedc8dbd22f590bb788aaa0d  tests/test_review_checkpoint.py::test_ac13_answer_notice_invalid_contract
afd61b8ffc9e8a49dce1762c355c09bde0acd4875f2be1b3401570d108eb5f59  tests/test_review_checkpoint.py::test_ac1_sparse_confirmed_history
60019a68fe213e188aa23a7ff96b7f78fd0b9b1fd10a73e1c2bef1ec2b71ed9e  tests/test_review_checkpoint.py::test_ac3_return_threshold
46bfc30f6c0b1457c84b0463d24bb06b38b5bd214d234e3041ec502f831993d0  tests/test_review_checkpoint.py::test_ac4_all_accepted_verdicts
2fd8482fe6aa6bbc63c4cfaa4d715ccd88d4e71d61e539936365a67d3cf6eb17  tests/test_review_checkpoint.py::test_ac5_decision_invalid_contract
4fc7609bfa20d2be730529abfcd6912d3d9b2b63c6345b4dd61fa95369543f34  tests/test_review_checkpoint.py::test_ac5_decision_order
7f8845c7f7676431ade6ea2e4d31fb525db9359017824087803917be14605067  tests/test_review_checkpoint.py::test_ac6_conflicting_statuses
d37397d970823f81f1fbfa48b1146248b40c6794631c0cf3ec2bfd9038037916  tests/test_review_checkpoint.py::test_ac6_corrupt_accepted_event
a7a0a4dcb65f393dcc0c69b7f834085a2fd788aaeed9dccd1310547e29da19fe  tests/test_review_checkpoint.py::test_ac6_history_invalid_contract
899f623b70da707ebacc87793da1d21bcb1316b980d3cf9048c6e1eb96a2c105  tests/test_review_checkpoint.py::test_ac6_normalized_deduplication
9907a832d85c9c7647812514036ee1eecf48a7c349d6a0dd96ba0c0ec615431c  tests/test_review_checkpoint.py::test_ac7_paid_opened_in_any_state
84170e1813eebf917006cdc42f8e9bf1ac428356c215fc411fc748cc1bc3d169  tests/test_review_checkpoint.py::test_ac8_resume_cannot_clear_opened
```

Суммы перечней:

| Перечень | SHA256 |
|---|---|
| long_lived.sha256.txt | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| long_lived_functions.sha256.txt | 04fad486f03c63aa312a7d07bec2ebaf0423aa17f4ffcdc17d18cdca74158a8d |
| long_lived_module_code.sha256.txt | b14aa4b52e3c0fa7d518fa9df614dd8f4e85d4fadf56d66b41f1f4ecff799884 |

Два метода не входят ни в один перечень; мандат только ANSWER-2 и его
матрица, подтверждённые ANSWER-10. Исходные суммы на старте совпали:
счётчики d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6,
пара fcb6ba4439236000c291f95711056917641bee707c8194c1870c4d8e029a5c3b.
Метод пары адаптирован в предыдущем шаге; в текущем шаге ни он, ни
общий стенд, ни соседи не менялись.
Защищённый tests/test_invariants.py остался исходным, адаптация — только
единственным приложением ниже. Матрица SPEC/ANSWER-2 остаётся обязательной;
её исполнение целиком ещё не подтверждено.

### Реализация по ANSWER-10

- `review_checkpoint.evidence`: SPEC читается из полного commit SHA документов;
  сохраняется Git blob, либо подтверждённый чтением commit с путём SPEC.
  SHA-256 текста больше не обозначает версию Git. Ошибка чтения остаётся
  неопределённостью. Открытие получает актуальную опору после собственного
  коммита паспорта; версии принятого вердикта не переписываются.
- `store.record_accepted_review`: step_id указывает на собственную строку
  `review accepted`, не на предыдущую. Сохраняются отдельные настоящие
  принятие, переход и открытие; число открытий и уведомлений не увеличено.
- `review_transitions` связывает бесплатный повтор перехода с прежним
  принятием. Сверка полноты сравнивает журнал с подтверждёнными фактами;
  наличие одного нового события не закрывает старый пробел. Технический
  переход не объявляется новым вердиктом.
- `answer._commit_answer` передаёт SHA результата подтверждённой публикации.
  `review_answer_publications` хранит task/ID/commit/parent/path/step_id
  атомарно со строкой публикации. Detail остаётся ровно путём ANSWER.
  Только цепочка собственных публикаций от исходной опоры исключается из
  диагностики внешнего сдвига; внешний коммит и исходные версии сохраняются.
- Сохранены независимая причина лимита ревью и текст отказа Оператора.
  Новый содержательный отказ восстановленной задачи возвращает её в
  escalated с прежним ID, маршрутом и прежними причинами.

### Проверки текущего дерева

Среда: macOS, Python 3.13.12, pytest 9.1.1, pytest-timeout 120 секунд.
Модели, сеть, merge, полный tests/ и переключение пина не запускались.
Тесты и стенды не изменены; новые проверки в tests/ не добавлялись:
свойства уже держат закреплённая планка, H/D/N и две разрешённые адаптации.

Команда адресной регрессии:

```text
python3 -m pytest tests/test_review_checkpoint.py tests/test_answer.py tests/test_store_schema_migration_parity.py tests/test_agent_failure.py tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive -q -p no:cacheprovider -p timeout -o timeout=120
```

Итог: **2256 passed, 2 subtests passed**, exit 0, 21.85 s.
Лог: `.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE-developer-answer10-regression-final.log`.

Планка — только штатной командой:

```text
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MATGD13C8X7D7BW7ZC8AVFZE
```

Итог: **99 passed**, exit 0, 89.69 s (88.82 s в сводке пульта).
Все пять файлов планки прошли; штатный plank-run завершился. Лог:
`.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE-developer-answer10-plank-final.log`.
История диагностики: первый Git — 5 passed/2 failed; первый полный прогон
планки — 89 passed/10 failed; адресный recovery после исправлений —
39 passed/1 failed (повтор бесплатного перехода). Причины разобраны и
исправлены; эти промежуточные результаты не выдаются за итоговые.

`git apply --check /tmp/artel-checkpoint-answer10-invariants.patch`: exit 0
на сдаваемом worktree и на временной копии файла базы 89adfdbec.
Приложение единственное, побайтно сохранено:
`f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d`.
Наложение и pytest дерева с приложением ещё не выполнены этой ролью.
Все шесть mutation-001.diff–mutation-006.diff также прошли git apply --check
на текущем дереве; сами мутации не исполнялись из-за отказа среды.
Карта регенерирована `python3 scripts/codebase_map.py`, exit 0.
`python3 scripts/guard.py <документы>/PLAN.md <документы>/NOTE-developer.md`:
GUARD: ок (2 файлов), exit 0. `git diff --check`: exit 0.

## Риски

Недоступны итоговый опыт приложения и различающие мутации в изоляции:
штатная команда отказала до создания временного дерева. Прежнее доказательство
Оператора не относится к исправленному коду. Регрессия предупреждения ps
из предыдущего шага остаётся для среды Оператора; одинаковый запрет не
повторялся. Физический опыт смены версий из ANSWER-10 — также у Оператора.
До актуального ответа результат не объявляется ready.

## Предложения системе

- Штатный version показал отдельное расхождение CLI: установленная claude
  2.1.358 против config.CLI_VERSION_PIN 2.1.283. Это наблюдение среды,
  не причина красноты проверок данной задачи; изменение пина вне роли.


- Текущий mutation-run №1 отказал до тестов: `fatal: could not create
  directory of '.git/worktrees/base': Operation not permitted`. Штатная
  команда роли требует записи в git-dir вне песочницы. Нужен доступный
  изолированный маршрут опыта приложения/мутаций либо исполнение сессией
  Оператора; обход не предпринимался. Лог:
  `.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE/01MATGD13C8X7D7BW7ZC8AVFZE-mutation-run-1.log`.


- tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold
  ловит предупреждение о запрете ps в песочнице вместо бюджетного свойства.
  Передать опыт в среду с доступным чтением процессов, не ослабляя сторожа.

## Эскалация

- **Вопросы** — один блокирующий батч: подтвердить исполнение недоступного
  опыта на окончательном дереве этого шага с неизменным приложением.
  Вариант А (предпочтительный): сессия Оператора исполняет штатный
  mutation-run по шести доставленным патчам, контрольный прогон приложения,
  адресный тест ps и изолированную смену версий из ANSWER-10; передаёт
  актуальные результаты/версии через ANSWER. Вариант Б: Оператор даёт
  роли штатно доступную среду для того же опыта без изменения проверок.
  Дефолт при молчании — сохранить исправления и status escalate, не
  заявлять ready и не обходить запрет файловой системы.
- **Контекст** — конфликт прежнего шага закрыт ANSWER-10 и исправлениями
  продукта. Планка 99 passed, регрессия 2256 passed/2 subtests. Новый
  блокер — исполнение приложения и мутаций: mutation-run №1 отказал
  до создания временной копии, код тестов не исполнялся. Диагностика:
  `fatal: could not create directory of '.git/worktrees/base': Operation not permitted`.
  Лог: `/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE/01MATGD13C8X7D7BW7ZC8AVFZE-mutation-run-1.log`;
  таблица с входными суммами — соседний
  `01MATGD13C8X7D7BW7ZC8AVFZE-mutation-run-1.mutations.tsv`.
  Повышения привилегий, ручного worktree/прогона в обход команды не было.
- **Блокирует** — доказательство матрицы двух адаптаций и итоговый ready.
  Основание передачи: coding-standards «Тесты» и
  docs/operator-session.md:215 (verification-handoff). Проверка
  применимости приложения не заменяет исполнения. Старые результаты
  Оператора на c7a74d9 без текущего diff не подходят.

### Точный пакет передачи

Код: HEAD `c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4`, база
`89adfdbecdccf74f720674857c9c6c6289b8474d`, незакоммиченный
`git diff --binary` SHA256 `cb44c18992100041978758af9ed038956e1c2f920db0e122e3a8660c819f3708`.
Итоговое содержимое изменённых файлов:

```text
b7f35228ab938db2848d6132449cd52a93470209bbd93ef4980980da2aa95241  docs/codebase-map.md
8df7d9d54bc500020e53ab222fdabd9fffb29539a63438cc5628fa3e55e31487  orchestrator/answer.py
0398f42277dc03bc257cfc300d5c961e878fdf8f567d0b3267c777164b6a3d2a  orchestrator/fsm.py
82dc18baf37eda34d7a9255bebecc50261c572ca32b9e9e3b8be5025213e88de  orchestrator/fsm_advance.py
c399d908614f2c60a7bd750e3f29e0987469a0ea61efa1e172375e6dad2a79d1  orchestrator/review_checkpoint.py
34180b5465949f0cadc07180392f40bc0fb274a7bebedab683f6092df4fa1cfd  orchestrator/schema.py
4658c95843477ae83f70114d62d1bc62610d9a9ad2a4d9864b50d61bd15afa2a  orchestrator/store.py
```

Это идентификация содержимого, не вымышленный SHA Git-дерева. Код оставлен
пульту для автокоммита. Временное дерево mutation-run не создано; SHA дерева
с наложением отсутствует. Нужный опыт — зафиксированный пультом текущий код
с единственным приложением ниже, затем каждый из шести патчей отдельно.
SHA кода пульта исполнения будущего опыта нужно вернуть вместе с ANSWER;
git в каталоге пульта роль не вызывала. Среда текущего отказа: macOS,
Python 3.13.12, git 2.51.0, codex 0.157.1, workspace-write, approval never.

Лок: `a06bfdaa484317ea80c0e7c59ecc1ef48253bb65`; SPEC SHA256
`d7686f0bf2828e670438d89944d9deba9ff6e9f08877eb511d0c5d5f7f72b47b`.
SHA256 исполняемых файлов планки:

```text
03aba7fec6725ccae054a6bbc93b0e6f0ce4ebaf507e16538814c224f5e91d5e  test_review_checkpoint_git.py
5bf7f5fd7075cd9aaad5e8e34d01f48186d49a6e80a698d3cef80e1ec28b8027  test_review_checkpoint_observation.py
42591821c7854338212302c1ed073d064cd0c0c5645e30eccbe82bffe031bdae  test_review_checkpoint_recovery.py
22d0024ff38daece0835ec265bf8f0f79477e748989ba9bdcd0e91673ac3b9ca  test_review_checkpoint_routes.py
593ea673ccfcfe1530a13b888ef5e0739e26bf2c321bd2ee293b081c00847f2f  test_review_checkpoint_success.py
```

Единственное приложение SHA256
`f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d`;
защищённый исходник счётчиков SHA256
`d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6`;
файл адаптированной пары SHA256
`39ddda821b4f5348a412ac7fa1facff1fa24c4abed32e5e0308cb1cd8462813e`.
Приложение, SPEC, тесты и общие стенды не менялись в этом шаге.

Мутации: 001/002 — рабочий порог 4/5; 003/004 — потеря/удвоение return
при остановке; 005 — продолжение прежней серии пары; 006 — сброс истории
задачи после pair-resume. Все меняют только временную копию продукта:

```text
53a0c29c2b6c3a21d1743ffa3861557aafc2281b5a98ab37e19956714ac15476  mutation-001.diff
5f5408eb923b1d04d87972b0d22a56a1c22101985d3193eed26f4a136e962b92  mutation-002.diff
93bb4117c9154cbbd1e12ee1842c3c1baa18eb00a47a0cf5cb4d1f5d7588b960  mutation-003.diff
308a9d052a6d9ceacc708aa82074be54bcb05accbd5ec8943558a4394586af09  mutation-004.diff
9e2aa4b04fdbeed3c27d9faec07f0ecec96605dcea6a47274cb1de9b38023fd4  mutation-005.diff
879a23b4d4fc5480563e879d13ae01e6953ee553a0474af91d5586f4f94a7ac0  mutation-006.diff
```

Команда воспроизведения недоступного опыта (после автокоммита выбрать head
вместо worktree, приложению остаться в опубликованном PLAN):

```text
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py mutation-run 01MATGD13C8X7D7BW7ZC8AVFZE --ref worktree --tests tests/test_invariants.py,tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py --patches 1-6 --workers 1 --wait 0
```

Ожидается зелёный контроль дерева с приложением и красный соответствующий
сторож для каждого патча. Проверить, что каждый патч убит именно указанными
двумя методами, а не случайной ошибкой. Пределы штатной команды: один worker,
pytest-timeout 120 s, управление очередью/временной копией — Пульт.
Два файла — адресный опыт, полный tests/ разработчик не запускал.
Отдельно недостаёт актуального результата
`python3 -m pytest tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold -q -p no:cacheprovider -p timeout -o timeout=120`
в среде с доступным ps и изолированного опыта смены версий по ANSWER-10.
Ожидается сохранение истории/расходов/ID без новой выдачи и без смены рабочего пина.

## Приложение: адаптация счётчиков по ANSWER-2

```diff
diff --git a/tests/test_invariants.py b/tests/test_invariants.py
--- a/tests/test_invariants.py
+++ b/tests/test_invariants.py
@@ -1715,52 +1715,162 @@
         self.step(f"вердикт {status} #{iteration}", fsm.cmd_advance, self.TASK)
 
     def test_no_transition_of_the_full_cycle_resets_a_counter(self):
-        """Требование 2.4: цикл с эскалациями, возвратами и лимитами."""
-        # ADR-0015: маршрут теперь in_dev -> verifying -> review ->
-        # acceptance — каждый возврат в in_dev перед новым вердиктом
-        # снова проходит через verifying, зелёный CI мокается один раз
-        # на весь сценарий (предмет теста — счётчики, не опрос CI).
-        self.set_ci(GREEN_CI)
-
-        self.verdict("changes_requested", 1)
-        self.assertEqual(self.state(), "in_dev")
-        self.step("in_dev -> verifying", fsm.cmd_advance, self.TASK)
-        self.step("verifying -> review", fsm.cmd_advance, self.TASK)
-
-        self.verdict("escalate", 2)
-        self.assertEqual(self.state(), "escalated")
-        # Вердикт REVIEW.md `status: escalate` — эскалация со
-        # структурированным вопросом роли (SPEC T075, AC-3): `approve`
-        # из escalated требует ANSWER-n.md, иначе отказывает.
-        self.write_answer(1)
-        self.step("возврат из эскалации", fsm.cmd_approve, self.TASK)
-        self.step("in_dev -> verifying", fsm.cmd_advance, self.TASK)
-        self.step("verifying -> review", fsm.cmd_advance, self.TASK)
-
-        self.verdict("approved", 3)
-        # ADR-0015: `verifying` уже пройден до `review` — approved ведёт
-        # прямиком в `acceptance`.
-        self.assertEqual(self.state(), "acceptance")
-        self.step("отказ приёмки", fsm.cmd_reject, self.TASK, "не то")
-        self.step("in_dev -> verifying", fsm.cmd_advance, self.TASK)
-        self.step("verifying -> review", fsm.cmd_advance, self.TASK)
-
-        self.verdict("approved", 4)
-        self.assertEqual(self.state(), "acceptance")
-        self.step("лимит отказов приёмки", fsm.cmd_reject, self.TASK,
-                  "снова не то")
-        self.assertEqual(self.state(), "escalated")
-        self.step("возврат из эскалации", fsm.cmd_approve, self.TASK)
-
-        self.step("поднятие бюджета", budget.cmd_budget, self.TASK, "42")
-        self.step("провал агента", self.failing_run)
-        self.assertEqual(self.state(), "escalated")
-        self.step("возврат из эскалации", fsm.cmd_approve, self.TASK)
-
-        row = self.task_row()
-        self.assertEqual(
-            (row["review_iters"], row["accept_rejects"], row["reviewed_iter"]),
-            (1, 1, 4), "счётчики прошли весь цикл без единого сброса")
+        """Монотонность четырёх значений до и после постоянного пересмотра.
+
+        Ловит мутацию: сброс любого счётчика/расхода, рабочий порог 4/5,
+        продолжение после stop, повтор неизвестной цены после stop.
+        """
+        from orchestrator import auto, review_checkpoint, zone_lock
+
+        def step(case, label, expected, fn, *args):
+            case.step(label, fn, *args)
+            self.assertEqual(case.state(), expected, label)
+
+        def review(case, status, number, expected):
+            case.write_review(status, number)
+            step(case, f"вердикт {status} #{number}", expected,
+                 fsm.cmd_advance, case.TASK)
+
+        def to_review(case):
+            step(case, "in_dev -> verifying", "verifying", fsm.cmd_advance, case.TASK)
+            step(case, "verifying -> review", "review", fsm.cmd_advance, case.TASK)
+
+        def resume(case):
+            step(case, "возврат из эскалации", "in_dev", fsm.cmd_approve, case.TASK)
+
+        def paid_failure(case):
+            before = case.counters()["spent_usd"]
+            procs = [FakeProc([json.dumps({"type": "result", "subtype": "error_during_execution",
+                        "is_error": True, "total_cost_usd": 0.125}) + "\n"], 1)
+                     for _ in range(config.AGENT_ATTEMPTS)]
+            with mock.patch.object(runner, "spawn_agent", side_effect=procs) as spawn:
+                step(case, "все оплаченные технические попытки", "escalated",
+                     runner.cmd_run, case.TASK)
+                self.assertEqual(spawn.call_count, config.AGENT_ATTEMPTS)
+            self.assertEqual(case.counters()["spent_usd"] - before,
+                             config.AGENT_ATTEMPTS * 0.125)
+            self.assertEqual(config.AGENT_ATTEMPTS * 0.125, 0.375)
+            resume(case)
+
+        def stopped(case, counters, reasons):
+            view = review_checkpoint.snapshot(store.db(), case.TASK)
+            self.assertTrue(view["opened"])
+            self.assertTrue(view["checkpoint_id"])
+            self.assertEqual(view["count"], 3)
+            self.assertTrue(set(reasons) <= set(view["reasons"]))
+            self.assertEqual(tuple(case.counters()[key] for key in self.COUNTERS[:3]), counters)
+            before = case.counters()
+            case.write_answer(99)
+            with mock.patch.object(runner, "spawn_agent") as spawn, \
+                    mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim) as claim:
+                commands = [
+                    ("advance 1", fsm.cmd_advance), ("advance 2", fsm.cmd_advance),
+                    ("approve с ответом", fsm.cmd_approve),
+                    ("approve без ответа", lambda tid: fsm.cmd_approve(tid, no_answer="разобрано")),
+                    ("run", runner.cmd_run), ("auto", auto.cmd_auto),
+                ]
+                for label, fn in commands:
+                    step(case, label, "escalated", fn, case.TASK)
+                    self.assertEqual(case.counters(), before)
+                    current = review_checkpoint.snapshot(store.db(), case.TASK)
+                    self.assertEqual(current["checkpoint_id"], view["checkpoint_id"])
+                    self.assertEqual(current["count"], view["count"])
+                    self.assertTrue(set(view["reasons"]) <= set(current["reasons"]))
+                self.assertEqual(spawn.call_count, 0)
+                self.assertEqual(claim.call_count, 0)
+            self.assertEqual(sum(r["action"] == "review checkpoint opened"
+                                 for r in store.task_steps(store.db(), case.TASK)), 1)
+
+        import json
+        self.assertEqual(review_checkpoint.THRESHOLD, 3)
+        # Каждый подслучай начинает с исходной фикстуры; состояния и журнал
+        # посреди маршрута создают только настоящие команды.
+        for history_name in ("А", "старый цикл", "Б", "В", "Г", "unknown"):
+            with self.subTest(history=history_name):
+                case = type(self)("test_no_transition_of_the_full_cycle_resets_a_counter")
+                try:
+                    case.setUp()
+                    case.set_ci(GREEN_CI)
+                    with contextlib.ExitStack() as patches:
+                        self.assertEqual(review_checkpoint.THRESHOLD, 3)
+                        if history_name == "старый цикл":
+                            patches.enter_context(mock.patch.object(review_checkpoint, "THRESHOLD", 5))
+                        if history_name != "В":
+                            review(case, "changes_requested", 1, "in_dev")
+                            to_review(case)
+                        if history_name in ("А", "Г", "старый цикл"):
+                            review(case, "escalate", 2, "escalated")
+                            step(case, "без ANSWER возврат запрещён", "escalated",
+                                 fsm.cmd_approve, case.TASK)
+                            case.write_answer(1)
+                            resume(case)
+                            if history_name == "Г":
+                                paid_failure(case)
+                            to_review(case)
+                            review(case, "approved", 4 if history_name == "Г" else 3, "acceptance")
+                            step(case, "первый отказ приёмки",
+                                 "in_dev" if history_name == "старый цикл" else "escalated",
+                                 fsm.cmd_reject, case.TASK, "не то")
+                            if history_name in ("А", "Г"):
+                                stopped(case, (1, 1, 4 if history_name == "Г" else 3),
+                                        ("review_checkpoint", "reject"))
+                                continue
+                            to_review(case)
+                            review(case, "approved", 4, "acceptance")
+                            step(case, "лимит отказов приёмки", "escalated",
+                                 fsm.cmd_reject, case.TASK, "снова не то")
+                            resume(case)
+                            step(case, "поднятие бюджета", "in_dev", budget.cmd_budget, case.TASK, "42")
+                            self.assertEqual(case.task_row()["budget_usd"], 42)
+                            before = store.task_steps(store.db(), case.TASK)
+                            step(case, "исходный сбой без цены", "escalated", case.failing_run)
+                            added = store.task_steps(store.db(), case.TASK)[len(before):]
+                            self.assertEqual(sum(r["action"] == "agent run started" for r in added),
+                                             config.AGENT_ATTEMPTS)
+                            self.assertTrue(review_checkpoint.snapshot(store.db(), case.TASK)["cost_uncertain"])
+                            resume(case)
+                            row = case.task_row()
+                            self.assertEqual((row["review_iters"], row["accept_rejects"], row["reviewed_iter"]),
+                                             (1, 1, 4), "счётчики прошли весь исходный цикл")
+                        else:
+                            review(case, "approved", 3 if history_name == "В" else 2, "acceptance")
+                            step(case, "первый отказ", "in_dev", fsm.cmd_reject, case.TASK, "не то")
+                            if history_name == "unknown":
+                                pauses = []
+                                def pause(seconds):
+                                    pauses.append(seconds)
+                                    to_review(case)
+                                    review(case, "changes_requested", 3, "escalated")
+                                with patch_sleep(runner, pause), \
+                                        mock.patch.object(runner, "spawn_agent",
+                                            return_value=FakeProc(["сбой без цены\n"], 1)) as spawn:
+                                    step(case, "остановка перед техническим повтором", "escalated",
+                                         runner.cmd_run, case.TASK)
+                                self.assertTrue(pauses)
+                                self.assertEqual(spawn.call_count, 1)
+                                self.assertTrue(review_checkpoint.snapshot(store.db(), case.TASK)["cost_uncertain"])
+                                stopped(case, (2, 1, 3), ("review_checkpoint", "changes_requested"))
+                                continue
+                            if history_name == "Б":
+                                paid_failure(case)
+                            to_review(case)
+                            review(case, "approved", 4, "acceptance")
+                            step(case, "второй отказ", "escalated", fsm.cmd_reject, case.TASK, "снова не то")
+                            if history_name == "Б":
+                                stopped(case, (1, 1, 4), ("review_checkpoint", "reject", "accept_rejects"))
+                            else:
+                                self.assertEqual(review_checkpoint.snapshot(store.db(), case.TASK)["count"], 2)
+                                self.assertFalse(review_checkpoint.snapshot(store.db(), case.TASK)["opened"])
+                                resume(case)
+                                step(case, "поднятие бюджета", "in_dev", budget.cmd_budget, case.TASK, "42")
+                                self.assertEqual(case.task_row()["budget_usd"], 42)
+                                paid_failure(case)
+                                self.assertEqual(tuple(case.counters()[key] for key in self.COUNTERS[:3]), (0, 1, 4))
+                    self.assertEqual(review_checkpoint.THRESHOLD, 3)
+                finally:
+                    case.doCleanups()
+                    self.assertEqual(review_checkpoint.THRESHOLD, 3)
+        self.assertEqual(review_checkpoint.THRESHOLD, 3)
 
     def failing_run(self) -> None:
         """Прогон, в котором агент падает все положенные попытки."""
```
