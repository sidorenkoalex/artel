---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: plan
author_role: developer
status: escalate
schema_version: 5
question: Требуется согласовать запрет отдельного события открытия в AC-19 с обязательностью этого события в двух адаптациях, которые ANSWER-9 запрещает менять.
---

# PLAN: Остановка платных шагов при возврате после третьего ревью

## Подход

Единая поставка: чистые H/D/N, отдельная подтверждённая история, устойчивый
ID пересмотра, атомарное принятие отрицательного вердикта и контроль выдачи.
Третье approved без возврата сохраняет бесплатные гейты; права продолжить
текущий ID и нового баланса нет. Новые малые тесты доставлены автором тестов,
дубли не добавлялись.

ANSWER-9 подтвердил продолжение на c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4
в пределах 100 USD. Планировалось исправить связь фактов с реальным переходом,
подтверждённые версии документов/SPEC и публикацию ответа. До правок
найден конфликт обязательных проверок; новый батч приведён в эскалации. Тесты, стенды
и единственное приложение ниже остаются неизменными. Опыт среды на
итоговом дереве передаётся Оператору; прежний успешный прогон не заменяет его.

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
оплату текущего ID. Семантическая проверка документации ещё не выполнена.

Запись SQLite объединена локальной транзакционной обвязкой store; вложенные
записи используют то же соединение, их commit не публикует половину факта.
Чистое чтение не коммитит чужую транзакцию. Две новые таблицы добавлены
одним DDL и для создания, и для миграции схемы. Полнота восстановления всех
исторических случаев и отсутствие регрессий ещё не доказаны.

Откат кода допустим только после остановки платных выдач и сверки Оператора:
старый пин не знает нового запрета. Сохранённые факты и расходы удалять
нельзя. Физическая проверка пинов остаётся у сессии Оператора.

### Предварительная сверка закрепления

Источник: ANSWER-8, подтверждённая Оператором выписка БД и объектов лока.
Штатный show перед записью подтвердил in_dev, нужную ветку и рамку
100 USD (расход 70.15). REVIEW.md отсутствует. HEAD
79805869c41f979edbe2c7c8268dff2ad1e62bc2, база
89adfdbecdccf74f720674857c9c6c6289b8474d, tests_locked_sha
bdeef0be135e08c414d8204166a029b52c45b6a8. HEAD и база в этом шаге не менялись.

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
матрица, подтверждённые ANSWER-8. Исходные суммы на старте совпали:
счётчики d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6,
пара fcb6ba4439236000c291f95711056917641bee707c8194c1870c4d8e029a5c3b.
Менялся только разрешённый метод пары; общий стенд и соседи не менялись.
Защищённый tests/test_invariants.py остался исходным, адаптация — только
единственным приложением ниже. Матрица SPEC/ANSWER-2 остаётся обязательной;
её исполнение целиком ещё не подтверждено.

### Сделано и результаты предыдущего шага (до ANSWER-9)

- H/D/N: 2211 passed командой `python3 -m pytest tests/test_review_checkpoint.py -q -p no:cacheprovider -p timeout -o timeout=120`.
- routes: итоговый адресный plank-run — 45 passed. Ранние/поздние отказы,
  возвраты verify-fail и конфликтов подготовки, независимые лимиты,
  неизменность повторов и сохранение захвата проверены этим прогоном.
- recovery: первый адресный plank-run — 33 passed, 7 failed. Шесть падений
  проекции известной цены и одно NameError в watch исправлены после прогона,
  повтор ещё не выполнен. Обрывы/независимые читатели/конкуренция в том
  прогоне прошли. Эти результаты не означают зелёность текущего файла целиком.
- git: первый адресный plank-run — 3 passed, 4 failed. Два падения AC-19
  связаны с закрытым перечнем журнала (эскалация ниже). Два AC-9 показывают
  несовпадение ожидаемой опоры кода; это отдельная незакрытая ошибка
  реализации, не оправдываемая блокером теста.
- Адресная регрессия `tests/test_step_cost.py tests/test_agent_failure.py
  tests/test_answer.py` тем же pytest с timeout=120: 107 passed,
  1 failed, 23 subtests passed. Единственный отказ — предупреждение среды
  `/bin/ps: Operation not permitted` и недоступный kern.maxprocperuid в
  CmdRunCostTest.test_no_warning_below_the_threshold.
- Разрешённый метод пары: 1 passed, 2 subtests passed. Две независимые
  фикстуры с воспроизводимым зерном; same даёт 3/escalated/одно открытие,
  next даёт 1/in_dev/без открытия и 2 в старой задаче. Возврат нужной пары
  ровно один, модель реального тестового шага, pair-resume, алерт и
  доступность набора проверены. Различающие мутации ещё не выполнены.
- observation/success в этом шаге не запускались; полный tests/, CI,
  настоящие модели, merge и смена пина не запускались.
- Приложение: `git apply --check /tmp/artel-checkpoint-invariants.patch`
  прошло на сдаваемом worktree и на временной копии исходного файла базы
  89adfdbec (оба exit 0). SHA256 приложения с завершающим переводом строки:
  f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d.
  Выполнена только проверка применимости; дерево с приложением не прогонялось,
  сторож и мутации в нём не проверены. Действующий файл не изменён.
- Карта регенерирована `python3 scripts/codebase_map.py` (exit 0).
- `python3 scripts/guard.py <документы>/PLAN.md <документы>/NOTE-developer.md`: GUARD: ок (2 файлов), exit 0; записка штатно пропущена. `git diff --check`: exit 0.

Все plank-run использовали только штатную команду
`python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MATGD13C8X7D7BW7ZC8AVFZE <файл>`;
каждый завершился штатно с итогом и уборкой выкладки. Вручную планка не
копировалась и не менялась.

Логи сохранены в `/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/`,
имена `01MATGD13C8X7D7BW7ZC8AVFZE-developer-20261227-{routes,recovery,git,regression,pair}.log`.
Среда: macOS, Python 3.13.12, pytest 9.1.1; timeout=120 на тест,
без повышения привилегий. Запрет ps повторно не проверялся.

### Историческая версия частичного дерева до автокоммита c7a74d9

Незакоммиченный diff относительно HEAD выше; SHA256 `git diff --binary`:
18101675185171ea6338b54df311ec90cefc2ceb6a49b833c8db9bd14d93608f. Новый модуль ещё не отслеживается и учтён
отдельно в перечне. Это идентификаторы содержимого, не вымышленный SHA
коммита/дерева. Пульт сохраняет код после шага.

```text
0432451697cf07c55a5366defe24afe45f4713fa0b9e0cd981ef5bd3d1767d2c  docs/codebase-map.md
d8ac2c58c553974cf72c867564e0f2cdb81ff823560833d0fcfc3561c6652fd5  docs/operator-gates.md
289271a8ef18acef7e6065bfd60a90c392aa19d230391f346e24aa3ca5228485  docs/operator-session.md
904722b261a05356197d00c017df4979eae6c93791a40184c74c3230395ee121  orchestrator/answer.py
0068501cc6075a8f219a884972b519aa77ae9c1a65af8efb3dd10bcd0ffb5e9a  orchestrator/artel.py
ecafc68b8eac10beee48ad9efc20a5bca325869d3bf8deb099c9d9cb0e831420  orchestrator/auto.py
f243b93032c378cc9c00ec0055505b82f55ca7a8c6d23b3f3fa331d9f5e18b03  orchestrator/catalog.py
bf8676c5a19b6a38b461dbe3ae03869c64f459463090b5e7e840e2080df488ef  orchestrator/fsm.py
6b5e82df9c79507a029d1143f07979638766102fc30544a981343a35c9c413be  orchestrator/fsm_advance.py
eb1a9a6710b4ee515aa8c6822921dcc6c560b1c96653bf504f6103581db75d98  orchestrator/fsm_merge_gate.py
201baa4a5ab5b3d2e6b7ce4ac3d6cb2a059d3842c50ee2c2a8e8f9627ee1b75e  orchestrator/pull.py
a14952f82bd80c9fce01b130da56d523bd622c0436baa35df3a862e9208c1f9f  orchestrator/review_checkpoint.py
7a0251db1315d2083fd45bfb4826d00fae4535ba6c68c313a78b6f3a16f7b56a  orchestrator/runner.py
0c96330977d995d9bd0c61f32d53e778855d5f6479b0dab7f72cbb1a4af262d9  orchestrator/schema.py
6511f106746f89693ea17168ce505fc3dbe3691509c6b0e48d0a2945207c896b  orchestrator/store.py
846c64b522385e385ffc273c3f0f4f574b2253c8087c3be8e3b69f7c2517b2de  orchestrator/verify.py
e20f5519452b80674c59df62e27458b9ef9783e77d697fd1e898642366b06382  orchestrator/watch.py
39ddda821b4f5348a412ac7fa1facff1fa24c4abed32e5e0308cb1cd8462813e  tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py
```

## Риски

Реализация частичная. Не закрыты два Git-падения по версиям, проверка
исправленной проекции стоимости, регрессия в полноценной среде, применение
и испытание приложения, мутации, observation/success и итоговая сверка
всех входов/миграции. Положительные результаты отдельных файлов не являются
приёмкой единого инварианта. Код оставлен без отката согласно escalation-rules.

## Предложения системе

- ANSWER-9 одновременно сохраняет приложение/адаптацию пары и требует
  журналирование, отвергаемое их точными assert по action. Перед мандатом
  «не менять тесты» сверять весь совмещённый пакет, включая утверждения
  приложений. Совместный прежний прогон уже имел 5 failed; 3 passed
  адаптаций отдельно не доказывают согласованность с AC-19.

- Бриф developer раньше не доставил подтверждённую версию tests_locked_sha;
  ANSWER-8 закрыл это. Включать версию и состав лока в бриф после amend-tests.
- Закреплённый AC-19 ограничивает новые названия действий журнала, хотя
  SPEC/ANSWER-3 оставляют хранение фактов свободным. Проверять число открытий,
  уведомлений и отсутствие выдачи, не закрытый набор всех сопутствующих записей.
- tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold
  ловит предупреждение о запрете ps в песочнице вместо бюджетного свойства.
  Передать опыт в среду с доступным чтением процессов, не ослабляя сторожа.

## Эскалация

- **Вопросы** — один блокирующий вопрос: согласовать проверки одного
  наблюдаемого открытия при третьем `changes_requested`. ANSWER-9 запрещает
  менять тесты, стенды и приложение и предписывает связать принятие/открытие
  с одним реальным переходом без маскировки. Однако две уже адаптированные
  проверки требуют отдельного действия `review checkpoint opened`, которое
  Git-планка AC-19 прямо запрещает. Вариант А (предпочтительный): Оператор
  выдаёт узкий мандат на согласование двух адаптаций с единственным реальным
  переходом, сохраняя все проверки ID, количества открытий, return пары,
  счётчиков, расходов, запрета процессов и мутаций; приложение обновляется
  только после такого мандата. Вариант Б: Оператор уточняет контракт
  наблюдаемого открытия и согласует AC-19 через amend-tests, сохраняя одно
  уведомление и все отрицательные контроли. Дефолт при молчании: не менять
  ни одну проверку, не выбирать журналирование по особенностям стенда,
  не ставить ready. Код причины: `тест-навязывает-устройство` / противоречие
  обязательных проверок.
- **Контекст** — HEAD c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4,
  база 89adfdbecdccf74f720674857c9c6c6289b8474d. ANSWER-9 подтверждает
  tests_locked_sha bdeef0be135e08c414d8204166a029b52c45b6a8 и прежние
  перечни. Рабочее дерево кода чистое. Карточка show перед записью:
  in_dev, нужная ветка, 78.61/100 USD; REVIEW.md отсутствует.
  Обнаружено при адресной сверке, до изменения продукта:
  1. `acceptance_tests/test_review_checkpoint_git.py:182` принимает третье
     changes_requested; `verify_publication`, строки 222–225, разрешает
     в delta только реальный переход, публикацию, фиксацию, lease и отказ.
     Самостоятельное `review checkpoint opened` от actor=fsm не разрешено.
     Проверка вызывается уже до answer (строка 229).
  2. `tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:918–925`:
     same принимает третье changes_requested, требует escalated/count=3,
     затем ровно одну строку action=`review checkpoint opened`.
  3. Единственное приложение PLAN, строки 117–118 внутри diff, в stopped
     требует ровно одну такую строку. В подслучае unknown (строки 174–188
     внутри diff) третий changes_requested открывает stop перед повтором;
     затем вызывается тот же stopped. Общий assert также действует для А/Б/Г.
  Все три места читают нефильтрованный `store.task_steps`. Переименование
  actor в lease, фильтрация журнала, добавление события только при наличии
  пары/сбоя или фиктивный переход не являются допустимым согласованием.
  Это новый конфликт запрета правки двух адаптаций из ANSWER-9, а не
  повтор прежнего вопроса о допустимости структурированных фактов.
- **Блокирует** — единая реализация журналирования по ANSWER-9 и итоговая
  проверка всех обязательных свойств без изменения запрещённых тестов.
  По escalation-rules работа остановлена при обнаружении противоречия;
  код, тесты и приложение не изменены. Остальные известные дефекты версий
  и недоступная итоговая проверка среды остаются открыты. Прежние зелёные
  результаты Оператора не объявляются проверкой исправленного дерева.

### Матрица сохранения для решения Оператора

| Полезная проверка | Предлагаемая правка | Где удерживается свойство | Сохранение |
|---|---|---|---|
| Одно открытие и уведомление | Согласовать признак открытия с реальным переходом | AC-19, метод пары, stopped приложения | Остаётся точное количество 1, не «не меньше одного» |
| История same/next, модель, pair-resume, return, алерты и доступность пары | Только способ подсчёта открытия в строках 923–925 | Существующий метод пары | Все остальные действия и утверждения сохраняются |
| Четыре монотонных значения, истории А–Г, исходный цикл | Только способ подсчёта открытия в stopped | Единственное приложение PLAN | Переходы, точные значения и независимые истории сохраняются |
| Unknown перед повтором | Тот же согласованный признак открытия | Подслучай unknown приложения и recovery планки | Один процесс, неизвестность цены, запрет следующего процесса сохраняются |
| Публикация SHA/родитель/содержимое и отсутствие права | Без правки при варианте А | Закреплённый AC-19 | Все контроли остаются |

### Доказательства текущего шага

Сверка исходников, не новый pytest-прогон. Git-планка SHA256
`fc57198c96d8605e137579e6c3fbfe17a19109abd2d385b95d3fc011c42d2875`.
Метод пары находится в файле SHA256
`39ddda821b4f5348a412ac7fa1facff1fa24c4abed32e5e0308cb1cd8462813e`.
Приложение побайтно сохранено: SHA256
`f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d`.
PLAN и записка обновлены; новых результатов исполнения тестов нет.
`python3 scripts/guard.py <документы>/PLAN.md <документы>/NOTE-developer.md`:
GUARD: ок (2 файлов), exit 0. `git diff --check` и `git status --short`:
exit 0, рабочее дерево кода чистое.
Ни тестовые файлы, ни защищённый tests/test_invariants.py не изменены.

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
