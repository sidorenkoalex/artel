---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Остановка платных шагов при возврате после третьего ревью

## Подход

Единая поставка: чистые H/D/N, отдельная подтверждённая история, устойчивый
ID пересмотра, атомарное принятие отрицательного вердикта и контроль выдачи.
Третье approved без возврата сохраняет бесплатные гейты; права продолжить
текущий ID и нового баланса нет. Новые малые тесты доставлены автором тестов,
дубли не добавлялись.

Текущий шаг закрывает единственную регрессию CI по ANSWER-15 на HEAD
`9d05bcaba7b5bb669c78ee5620d65450d3e8fd08`. План: перенести ровно один
JSON review_checkpoint внутрь _status_line перед merge_wait/deps_wait/delivery,
убрать добавление JSON из line(r), затем проверить status зависимостей,
токенов и зон, регенерировать карту и проверить guard/diff. Остальной
порядок полей сохраняется. Тесты и единственное приложение не меняются;
проверяемое свойство уже держат существующие проверки status.

Предыдущий шаг завершил PLAN по ANSWER-14: недоступный опыт получен
на точном автокоммите пакета ANSWER-13, прежняя эскалация закрыта.

Предыдущий шаг закрывал пакет регрессий ANSWER-13 на HEAD
`4163cbb805f0d612162ef9c655a21c4f855e78ea`, база
`89adfdbecdccf74f720674857c9c6c6289b8474d`. Перед записью show подтвердил
in_dev, ветку задачи и 92.71/100 USD; дерево чистое, REVIEW отсутствует.
Исправляются только реализация и карта. Тесты, SPEC и единственное приложение
сохраняются; дополнительные тесты не добавляются, свойства уже покрыты
перечнем регрессий ANSWER-13 и закреплёнными проверками.

План предыдущего пакета ANSWER-13: (1) сохранить одну строку status с JSON;
(2) отделить ранний запрос открытого пересмотра и расчёт истории от чтения
Git-версий, сохранить контроль перед процессом; (3) вернуть reject под
штатный lease и прежнюю диагностику состояний без роли;
(4) использовать fsm.TERMINAL_STATES; (5) выполнить адресную регрессию,
закреплённые проверки, карту и guard. Исторические результаты ниже
не считаются результатами нового дерева.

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
одним DDL и для создания, и для миграции схемы. Восстановление и регрессия проверены в пределах матрицы SPEC по ANSWER-11;
результаты не объявляются полным прогоном tests/ или доказательством
всех возможных исторических случаев.

Откат кода допустим только после остановки платных выдач и сверки Оператора:
старый пин не знает нового запрета. Сохранённые факты и расходы удалять
нельзя. Физическая проверка пинов остаётся у сессии Оператора.

### Предварительная сверка закрепления по ANSWER-11 (предыдущий шаг)

Источник актуальной сверки — ANSWER-11: подтверждённая Оператором
выписка БД и объектов неизменного лока. Show перед записью текущего шага:
in_dev, ветка task/01matgd13c8x7d7bw7zc8avfze-peresmotr-posle-tretego-revyu,
89.02/100 USD. REVIEW.md отсутствует. HEAD
`357ca071494f4fd35d3f872ace13321c97132af3`, база
`89adfdbecdccf74f720674857c9c6c6289b8474d`, tests_locked_sha
`a06bfdaa484317ea80c0e7c59ecc1ef48253bb65`. Рабочее дерево кода чистое.
Предварительная сверка прежней реализации была выполнена по ANSWER-10
на c7a74d9; текущий HEAD — её автокоммит с исправлениями. Новых правок
тестов в этом шаге нет.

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
её исполнение подтверждено опытами ANSWER-11, приведёнными ниже.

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

### Проверки реализации в предыдущем шаге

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
В том шаге наложение и pytest дерева с приложением не были доступны роли.
Все шесть mutation-001.diff–mutation-006.diff прошли git apply --check;
исполнение тогда остановил отказ среды. Недостающие опыты завершены
Оператором на автокоммите этих исправлений и переданы в ANSWER-11 ниже.
Карта регенерирована `python3 scripts/codebase_map.py`, exit 0.
`python3 scripts/guard.py <документы>/PLAN.md <документы>/NOTE-developer.md`:
GUARD: ок (2 файлов), exit 0. `git diff --check`: exit 0.

## Риски

Блокер недоступного CLI-теста закрыт ANSWER-14 на автокоммите
9d05bcaba7b5bb669c78ee5620d65450d3e8fd08. Область переданных проверок
зафиксирована в разделе завершения ниже; полный tests/ и зелёный CI этим
шагом не заявляются. Ревью и согласование слияния ANSWER-14 не выдаёт.
Последующий текст этого раздела относится к предыдущим шагам.


Блокер исполнения приложения, мутаций, проверки ps и смены версий закрыт
ANSWER-11 на текущем HEAD. Полный tests/ и CI остаются проверками пульта;
2310 адресных вариантов не выдаются за полный набор. Рабочий пин не менялся.
Старый пин не обеспечивает новый запрет: откат требует остановки выдач и
сверки Оператора с сохранением истории и расходов. Правка входов AC-10 по ANSWER-12 имеет отдельное доказательство кандидата
и локальный адресный прогон. После автокоммита сессия Оператора сверит
итоговую версию и дополнит доказательства до ревью; старые запуски
не засчитываются как новые.

## Предложения системе

- ANSWER-13: тест unsupported_project::test_ac3_run_refuses_before_agent_and_git[gitlab]
  остановлен защитой «run/auto: песочница Codex без сети и записи вне каталога»
  до реализации; результат этого входа требует опыта сессии Оператора.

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
  В ANSWER-11 опыт в среде с доступным ps прошёл; сторож сохранён.

- По ANSWER-11 `mutation_run._prepare` пина 2ad8627 при `--ref head`
  не накладывает приложение PLAN. Нужен штатный учёт приложения в этом
  режиме; сессия Оператора сохранила отдельное свидетельство опыта с
  приложением. По ANSWER-14 штатный прогон №4 также не наложил патчи 1–2
  после смены контекста STATES; нужен явный учёт неприменимых патчей в
  отчёте. Отдельный опыт с обновлённым контекстом не считается результатом
  штатной команды.

- В текущем окружении роли `sed` отсутствует в PATH (exit 127); адресное
  чтение выполнено через python3. Уточнить доступные команды чтения в описании среды.

## Завершение по ANSWER-11 (предыдущий шаг)

Прежняя эскалация среды закрыта вариантом А. Источник результатов —
ANSWER-11 (SHA256
`aeb9217d0774ba23363748bedc2b5d1f0999e74f62c038a534a41642e26b398e`),
переданный Оператором для завершения PLAN. Повтор исполнения не требуется:
код после проверки не менялся. В текущем шаге локально подтверждены HEAD,
чистота worktree и совпадение сумм семи файлов реализации, обоих файлов
адаптаций, SPEC, исходного PLAN, ANSWER-11 и приложения. Diff c7a74d9..HEAD
имеет прежний SHA256
`cb44c18992100041978758af9ed038956e1c2f920db0e122e3a8660c819f3708`.

### Версии опыта

- Код: `357ca071494f4fd35d3f872ace13321c97132af3`.
- База: `89adfdbecdccf74f720674857c9c6c6289b8474d`.
- Пин пульта исполнения: `2ad8627a7ba9ce31ab957c54721d04a7b965741d`.
- Исходные PLAN и патчи: документы `771df39791046d1cabf990ad912598767c6e834e`.
- Лок: `a06bfdaa484317ea80c0e7c59ecc1ef48253bb65`; полные перечни и их
  суммы выше подтверждены ANSWER-11 без изменения.
- SPEC SHA256: `d7686f0bf2828e670438d89944d9deba9ff6e9f08877eb511d0c5d5f7f72b47b`.
- Единственное приложение SHA256:
  `f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d`.
- Защищённый исходник счётчиков SHA256:
  `d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6`.
- Файл адаптированной пары SHA256:
  `39ddda821b4f5348a412ac7fa1facff1fa24c4abed32e5e0308cb1cd8462813e`.

Дерево опыта — изолированная копия git archive указанного кода с наложением
единственного приложения указанной суммы; git apply --check на базе и коде
успешен. SHA Git-дерева с наложением в ANSWER-11 не указан и здесь не
выдумывается: содержимое определено точным коммитом и патчем. Результаты и
суммы переданы Оператором; его каталог отчётов роль не читала.

### Подтверждённые результаты

| Опыт Оператора | Результат |
|---|---|
| Матрица SPEC без модели | 2310 вариантов, все AC-1–19 и 30 проб, без пропусков, 86,75 с; включая 99 проверок приёмки |
| Контроль приложения, пары и адресной проверки ps | 3 passed, 8 subtests passed, 6,10 с |
| AC-12, отдельные процессы старой и новой версии на временной SQLite | 2 passed, 1,81 с |
| Контроль двух адаптированных методов с приложением | 2 passed, 8 subtests passed |
| Шесть мутаций | Все обнаружены в обоих опытах ниже |

Адресная проверка ps:
`tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold`.
Контроль приложения проведён одним pytest с `-p no:xdist -p no:cacheprovider
-o timeout=120` под suite-lock.

В AC-12 старый пин настоящим отдельным процессом записал номер 1 или 2 и
восстановил in_dev после открытия на 3 на той же временной SQLite. Новый
код выявил неопределённость и удержал выдачу при недоступной версии. После
восстановления снимка и двух повторных открытий БД сохранены ID, счёт 3,
расход, ноль захватов и процессов. Первая проба попала в git_spy и не
засчитана; результат относится к исправленному стенду с подтверждённым
исполнением старой версии. Рабочий пин не переключался.

### Различающие мутации двух адаптаций

Первый опыт — штатный mutation-run №2 на head только с файлом пары,
`--patches 1-6 --workers 1`. Его таблица:
`/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE/01MATGD13C8X7D7BW7ZC8AVFZE-mutation-run-2.mutations.tsv`.
Второй опыт — изолированное дерево точного кода с приложением, suite-lock,
оба адаптированных метода по полным nodeid. После зелёного контроля каждый
патч применён отдельно; обратное применение подтверждено точным
возвращением файлов. Это два отдельных опыта, а не единый mutation-run
на двух файлах. Все шесть патчей обнаружены в обоих опытах.

| Патч | Проверка с приложением и обнаруженное нарушение |
|---|---|
| 001, 002 | Счётчики: 4/5 вместо 3; пара: in_dev вместо escalated |
| 003, 004 | Пара: 0/2 вместо одного return |
| 005 | Пара: ложная приостановка и алерт после pair-resume |
| 006 | Пара: после потери истории шаг не состоялся, в другой ветке 0 вместо 2 |

Мутации 001–006 сохранены, их суммы подтверждены Оператором:

```text
53a0c29c2b6c3a21d1743ffa3861557aafc2281b5a98ab37e19956714ac15476  mutation-001.diff
5f5408eb923b1d04d87972b0d22a56a1c22101985d3193eed26f4a136e962b92  mutation-002.diff
93bb4117c9154cbbd1e12ee1842c3c1baa18eb00a47a0cf5cb4d1f5d7588b960  mutation-003.diff
308a9d052a6d9ceacc708aa82074be54bcb05accbd5ec8943558a4394586af09  mutation-004.diff
9e2aa4b04fdbeed3c27d9faec07f0ecec96605dcea6a47274cb1de9b38023fd4  mutation-005.diff
879a23b4d4fc5480563e879d13ae01e6953ee553a0474af91d5586f4f94a7ac0  mutation-006.diff
```

### Суммы переданных доказательств

| Файл отчёта из ANSWER-11 | SHA256 |
|---|---|
| matrix.xml | c19c918d141f3cead7cee47bcd11718519f390527d27a594f353b8372c26b8fc |
| regression.xml | 5333f357b607b61d9396ea2faecaeb8209aeb0f9a51198b2be16ff21fdac2502 |
| pins.xml | fabf18761d40dc53b920438e3296c334150fcaaef91b3f40941a04bf614f3dd8 |
| mutations.tsv | 4b23d5273fe9d3bbaf81435295d484a48513b29e976317c7b4666a132ae6e8dd |
| overlay.log | 0fdd0a50cacb223e7f8c4071dbbc9c36e73046c1ce5e0852f659ba65d333093b |
| test_invariants.diff | f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d |

### Проверка сдачи предыдущего шага

PLAN переведён в ready; поле question и прежний блокирующий батч сняты.
Guard PLAN/NOTE-developer выполнен успешно. Приложение осталось единственным,
его SHA256 f810684f… совпал до и после редактирования. Кодовое рабочее дерево
чистое, git diff --check без ошибок. Python-файлы в этом шаге не менялись,
повторная регенерация карты не требуется. Мерж и коммиты роли не выполнялись.

## Завершение по ANSWER-12

До записи артефактов штатный show подтвердил in_dev, ветку задачи и
90.80/100 USD. HEAD `357ca071494f4fd35d3f872ace13321c97132af3`, база
`89adfdbecdccf74f720674857c9c6c6289b8474d`; исходное дерево чистое,
REVIEW.md отсутствует. Источник сверки закрепления — ANSWER-12 SHA256
`90c02fa97f92ac6476a61ed96234ff8f93f574e4405a4de56e305668d8a81bf6`:
лок `a06bfdaa484317ea80c0e7c59ecc1ef48253bb65`, пустой перечень целых
файлов, все 16 функций tests/test_review_checkpoint.py и единственная
строка кода вне функций с суммами приведены выше и не изменились.
Метод AC-10 не закреплён этими перечнями; действует узкий мандат ANSWER-2
и точная правка ANSWER-12. Исходный PLAN SHA256
`3dd98a7ccba558a7cdf8da3f6b5934588fe82ad737c08f8c4bc2472611d38c57`.

В tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py изменены
только входы test_ac10_returns_before_resume_do_not_count_as_consecutive:
вариант same получает 267322349, next — 882466511 через локальную подмену
random.randrange при case.setUp. Штатный case.rnd далее использует прежние
последовательности. Утверждения, оба сценария, очистка и код вне метода
сохранены. Это устраняет три отказа формы без изменения проверяемых свойств.
Нового теста или сценария нет. Инструкции ролей и пользовательские маршруты
не меняются. Откат этой адресной правки возвращает прежний отказ формы.

SHA256 файла до правки:
`39ddda821b4f5348a412ac7fa1facff1fa24c4abed32e5e0308cb1cd8462813e`;
после — точно ожидаемый из ANSWER-12:
`3f6d206d47cc42c3c86d9b351d87034947b5ee290396fe876631141a2cf4e6ae`.
Защищённый исходник счётчиков сохранён с суммой d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6.
Единственное приложение побайтово сохранено с SHA256
`f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d`.

Локальный прогон текущего кандидата:

```text
python3 -m pytest tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive -q -p no:xdist -p no:cacheprovider -p timeout -o timeout=120
```

Итог: **1 passed, 2 subtests passed**, exit 0, 1.93 s.
Отдельно ANSWER-12 передал опыт точного кандидата с неизменным приложением:
2 passed, 8 subtests passed; каждый из шести патчей обнаружен методом AC-10.
SHA256 лога Оператора:
`c21d1e522cbc670efa724e52f02f584651ab8dbd6187afed3210a6b388787cf8`.
Это переданное свидетельство кандидата; прежние полная матрица, смена версий,
ps и mutation-run №2 остаются результатами версии до текущей правки.
По ANSWER-12 сверку итоговой версии после автокоммита выполнит сессия
Оператора до ревью. Дорогие прогоны, планка и мутации здесь не повторялись.

PLAN сохраняет ready согласно ANSWER-12. Карта регенерирована командой
`python3 scripts/codebase_map.py`, exit 0: изменился только built_at_sha.
`python3 scripts/guard.py <документы>/PLAN.md <документы>/NOTE-developer.md` —
GUARD: ок (2 файлов), exit 0. `git diff --check` — exit 0. Итоговый diff
содержит только точный патч метода и служебную строку карты. Код оставлен
для автокоммита пульта; мержа нет.

## Исправление пакета ANSWER-13

Код опыта: HEAD `4163cbb805f0d612162ef9c655a21c4f855e78ea` плюс текущий
незакоммиченный diff; база `89adfdbecdccf74f720674857c9c6c6289b8474d`.
SHA256 `git diff`: `42ddaace9c8745d2f3498e5734578016098836fd7caa2ef3b8fe34fe0ebc3d93`;
только `git diff -- orchestrator/`:
`0dc356506d4e1ec96256049752bb49a21489ab5672d6a3948afea28d7688fba6`.
Дерево включает пять модулей и регенерированную карту. Тесты, SPEC,
пороги и приложение не менялись. REVIEW отсутствует, разметка реестра
не требуется. Дополнительные проверки в tests/ не добавлялись.

### Изменения и сохранённые свойства

- catalog.cmd_status: JSON review_checkpoint остаётся в той же строке,
  что прежние токены и суффикс зоны; одна строка на задачу.
- store.review_checkpoint_opened: скалярный SELECT EXISTS по task_id
  на переданном соединении; ранний refuse_opened больше не загружает
  историю. Ошибки SQL не подавляются, признаков тестовой среды нет.
- review_checkpoint.snapshot: расчёт запрета без опоры вердикта/остановки
  не читает Git. История по-прежнему проверяется по журналу, неполнота
  удерживает выдачу. При наличии опоры версии сверяются; открытие и
  принятие сохраняют доказательства. Операторские проекции по умолчанию
  сохраняют чтение текущих версий даже при пустой истории.
- runner._cmd_run: прежние проверки неподдержанного проекта и отсутствия
  роли выполняются до полного расчёта пересмотра. Ранний открытый stop,
  проверка до zone.claim и поздняя граница каждого процесса сохранены.
- fsm.cmd_reject: новые причины и восстановленное состояние обрабатывает
  _cmd_reject под lease.run_task_command. Точный повтор уже сохранённых
  причин в escalated распознаётся чтением до lease; если появилась новая
  диагностика версий, причина или другое состояние, выполняется путь
  под lease. Служебное событие lease не размножается на пустом повторе.
- decision/answer_notice/hold используют STATES и TERMINAL_STATES из fsm;
  импорты отложены, отдельного списка окончательных состояний больше нет.

Роли и их инструкции не меняются: это восстановление прежних контрактов
команд в рамках ANSWER-13. Нового права продолжить платный шаг нет.
Согласованность проверена прежними тестами команд, H/D/N и планкой.
Откат именно этого пакета вернёт регрессии ANSWER-13; откат всей поставки
по-прежнему требует остановки выдач и сверки Оператора, как описано выше.

### Фактические проверки

Среда: macOS, Python 3.13.12 из .artel/venv, pytest 9.1.1,
pytest-timeout 120 секунд, один процесс pytest, без xdist. Все прогоны
последовательные. Полный tests/, CI, модели, merge и смена пина не запускались.

Первый адресный прогон: 2235 passed, 27 subtests passed, один отказ среды,
4.87 s. Отказ:
`tests/test_01m5w27cy7k7nr9347nkd8f0nx_unsupported_project.py::test_ac3_run_refuses_before_agent_and_git[gitlab]`.
CLI остановил run/auto до проверяемой реализации: «песочница Codex без сети
и записи вне каталога не позволяет вести цикл». Зерно 269370012, код 1.
Выписка фактического вывода:
`/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE-answer13-environment.log`.
Повтор с обходом ограничения не выполнялся.

Первый plank-run: 96 passed, 3 failed, 85.64 s. Три отказа относились к
повтору reject: recovery::test_ac9_repeat_and_fresh_connections_keep_checkpoint,
recovery::test_ac9_concurrent_returns_and_restart_keep_one_opening,
routes::test_ac3_second_rejection_of_history_b_preserves_all_reasons.
Причина — лишняя запись lease при точном повторе, исправлена read-only путём.
Адресные повторы штатным plank-run: recovery 40 passed (21.89 s),
routes 45 passed (22.79 s). После этого уточнено сохранение версий в проекции.

Финальная адресная регрессия: **2279 passed, 27 subtests passed**, exit 0,
23.30 s. Все доступные тесты списка ANSWER-13 входят; единственный
недоступный вход выше повторно не запускался. Дополнительно проверены
закреплённые H/D/N и модули answer, agent_failure, store_schema_migration_parity.
Отчёт:
`/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE-answer13-regression.xml`.

```text
python3 -m pytest tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py::DirectCallsTest::test_ac7_direct_calls_are_not_refused tests/test_catalog_status_log.py tests/test_01m5mhvrs39cdp5v4hbwy4k7wk_run_task_command.py::CommandsDelegateTest::test_ac4_commands_delegate_wrapping_to_run_task_command tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_terminal_literal_guard.py tests/test_catalog_zone_overlap.py::ZoneForecastSuffixTest::test_status_line_carries_the_suffix tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package tests/test_runner_cli_journal.py::test_ac4_role_provider_sequence_with_unavailable_codex tests/test_lease_run_task_command.py tests/test_analyst_role.py::RunWithoutAgentTest::test_other_roleless_state_keeps_the_old_generic_message tests/test_review_checkpoint.py tests/test_agent_failure.py tests/test_answer.py tests/test_store_schema_migration_parity.py -q -p no:xdist -p no:cacheprovider -p timeout -o timeout=120 --junitxml=/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE-answer13-regression.xml
```

Финальный прогон неизменяемого дерева:

```text
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MATGD13C8X7D7BW7ZC8AVFZE
```

Итог: **99 passed**, exit 0, 86.56 s (85.71 s в сводке пульта).
Штатные выкладка, прогон и уборка завершены. Полный лог:
`/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE-answer13-plank.log`.
Карта регенерирована `python3 scripts/codebase_map.py`, exit 0.
`git diff --check` — exit 0. Проверка артефактов:
`python3 scripts/guard.py <каталог документов>/PLAN.md <каталог документов>/NOTE-developer.md` — GUARD: ок (2 файлов), exit 0.

Единственное приложение сохранено побайтно, SHA256
`f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d`.
Приложение в этом шаге не накладывалось; прежние результаты его исполнения
не выданы за новые. По ANSWER-13 общий прогон и независимую матрицу
на новом SHA выполнит сессия. Сумма SPEC остаётся
`d7686f0bf2828e670438d89944d9deba9ff6e9f08877eb511d0c5d5f7f72b47b`.

Состав текущей доставленной планки, SHA256:

```text
a86e6a4b49064c44071bddb0c385ef7993535d3eccebc323861316b2a7048559  _checkpoint_git.py
8e521087b6ac6cd70a95f4591c09401de5f5498bfeca7859d0089ace0a300b98  _checkpoint_stand.py
08ca250d2fc9c867d8d299fe084189b298fdf750c37b14f41a2521c905b4c863  markers.py
03aba7fec6725ccae054a6bbc93b0e6f0ce4ebaf507e16538814c224f5e91d5e  test_review_checkpoint_git.py
5bf7f5fd7075cd9aaad5e8e34d01f48186d49a6e80a698d3cef80e1ec28b8027  test_review_checkpoint_observation.py
42591821c7854338212302c1ed073d064cd0c0c5645e30eccbe82bffe031bdae  test_review_checkpoint_recovery.py
22d0024ff38daece0835ec265bf8f0f79477e748989ba9bdcd0e91673ac3b9ca  test_review_checkpoint_routes.py
593ea673ccfcfe1530a13b888ef5e0739e26bf2c321bd2ee293b081c00847f2f  test_review_checkpoint_success.py
```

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

## Завершение по ANSWER-14

Единственный вопрос предыдущей эскалации закрыт вариантом А. Источник —
доставленный ANSWER-14, SHA256
`ec67d9c0dc29a57446c27f624e10399be8b631ca16d4de6dd20d71fae47b08f3`.
Перед записью штатный show подтвердил in_dev, ветку задачи и 99.50/110 USD.
REVIEW отсутствует; реестр замечаний не требует разметки.

Локально сверены код `9d05bcaba7b5bb669c78ee5620d65450d3e8fd08`, дерево
`8e315689f6ed80f550199233a293a00c8b843fb8`, родитель
`4163cbb805f0d612162ef9c655a21c4f855e78ea`. Рабочее дерево чистое.
База опыта — `89adfdbecdccf74f720674857c9c6c6289b8474d`, пин пульта
исполнения — `2ad8627a7ba9ce31ab957c54721d04a7b965741d`.
Суммы diff родитель..HEAD совпали с пакетом ANSWER-13:
полный `42ddaace9c8745d2f3498e5734578016098836fd7caa2ef3b8fe34fe0ebc3d93`,
orchestrator/ `0dc356506d4e1ec96256049752bb49a21489ab5672d6a3948afea28d7688fba6`.
Исходный PLAN имел SHA256
`1baaf0502b28f80a2ea9519793c685dd8788531cfc7ecf4781fd4f217f58fa9b`.
SPEC сохранил сумму d7686f0b… из раздела ANSWER-13. По ANSWER-14 лок
`a06bfdaa484317ea80c0e7c59ecc1ef48253bb65` и закреплённые тесты неизменны;
дополнительных правок тестов в текущем шаге нет.

### Переданный опыт недоступного теста

Оператор выполнил на чистом git archive этого кода до наложения приложения,
под suite-lock, macOS, Python 3.13.12 из .artel/venv, отдельный HOME,
без окружения роли, один процесс pytest, таймаут теста 120 секунд:

```text
/Users/al.sidorenko/projects/artel/.artel/venv/bin/python -m pytest 'tests/test_01m5w27cy7k7nr9347nkd8f0nx_unsupported_project.py::test_ac3_run_refuses_before_agent_and_git[gitlab]' -q -p no:xdist -p no:cacheprovider -p timeout -o timeout=120
```

Результат: **1 passed in 0.61s, exit 0**. Причина отказа неподдержанному
проекту напечатана и журналирована; вызовов spawn_agent и команд Git — 0.
Отчёт Оператора:
`/Users/al.sidorenko/projects/artel/.artel/reports/d1-review-b-2ad8627-01MA8X3SPD9DBHJQE048BVFF5G/01MATGD13C8X7D7BW7ZC8AVFZE/lock-repair-bd1d719/ci-recheck-4163cbb/handoff.log`,
SHA256 `5a2b44e0003f25bbc847fe2efd79a038a237bf64d012cdf1aeba905c85adbd0b`.
Роль не читала каталог отчётов и не повторяла опыт; это переданное
свидетельство ANSWER-14 на совпавшем сдаваемом дереве.

### Остальная область результатов ANSWER-14

Единственное приложение tests/test_invariants.py сохранено побайтно:
`f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d`.
Оператор подтвердил применимость на базе и голове. С приложением прошли
все 13 прежних регрессий CI и 20 вложенных случаев, включая названный
CLI-тест; также переданы все 2310 вариантов, 30/30 сценариев, отдельно
3 метода и 8 вложенных проверок, обе проверки смены пина. Эти результаты
не обозначают полный tests/ или зелёный CI нового SHA.

Штатный mutation-run №4 на head с одним процессом обнаружил патчи 3–6.
Патчи 1–2 не наложились из-за удалённого соседнего блока STATES. В отдельной
временной копии с приложением Оператор сверил дельту THRESHOLD = 3 → 4/5
и обновил только контекст локальных копий патчей 1–2. Без мутаций оба
метода зелёные; при каждой из шести подмен AC-10 падает по утверждению.
Это самостоятельное доказательство, не шесть успешных опытов штатной
команды. Исторические патчи задачи не менялись. Протоколы и evidence.sha256
находятся в том же каталоге Оператора; их суммы, не приведённые в ANSWER-14,
здесь не выдумываются.

### Сдача текущего шага

PLAN переведён в ready, поле question и закрытый батч эскалации сняты.
Изменены только PLAN и собственная NOTE-developer. Код, тесты, SPEC,
исходные патчи и приложение сохранены; Python-файлы не менялись,
регенерация карты не требуется. `python3 scripts/guard.py <документы>/PLAN.md <документы>/NOTE-developer.md`
завершился: GUARD: ок (2 файлов), exit 0; записка штатно пропущена как
свободный текст роли. `git diff --check` — exit 0, `git status --short`
пуст. Единственность и SHA256 приложения повторно подтверждены. Ревью, merge и переключение пина не выполнялись.

## Завершение по ANSWER-15

Перед записью show подтвердил in_dev, ветку задачи и 101.16/110 USD.
HEAD `9d05bcaba7b5bb669c78ee5620d65450d3e8fd08`, база
`89adfdbecdccf74f720674857c9c6c6289b8474d`; исходное дерево чистое,
REVIEW отсутствует. Исполнена ровно перестановка ANSWER-15:
`orchestrator/catalog.py:1542` формирует JSON review_checkpoint перед
merge_wait/deps_wait/delivery, а line(r) возвращает только _status_line.
Оба режима status сохраняют одну строку на задачу и один JSON. Прежний
порядок остальных полей сохранён; суффикс зависимостей снова заканчивает
строку при отсутствии следующего служебного сообщения доставки.

Влияние: меняется расположение уже существующего поля вывода status для
Оператора. Show/watch, правила пересмотра, роли и их инструкции, гейты,
лимиты и тесты сохранены. Совместимость подтверждена существующими
проверками зависимостей, токенов и зон. Дополнительные проверки в tests/
не добавлялись, закрепление не менялось. Откат этой перестановки возвращает
регрессию окончания строки из CI 52079312719.

Адресный прогон сдаваемого кода:

```text
python3 -m pytest tests/test_merge_after_module.py tests/test_catalog_status_log.py tests/test_catalog_zone_overlap.py -k status -q -p no:xdist -p no:cacheprovider -p timeout -o timeout=120
```

Результат: **16 passed, 70 deselected in 2.67s**, exit 0. Отбор -k status
применён только к трём названным модулям. Новых тестов и мутаций нет.
По ANSWER-15 общий suite-run, планка, матрица и прежний недоступный опыт
не повторялись; итоговые проверки всех потребителей, применение приложения
и полный CI нового SHA остаются у сессии Оператора.

Карта регенерирована `python3 scripts/codebase_map.py`, exit 0.
SPEC, тесты, остальные файлы реализации и единственное приложение
сохранены. SHA256 приложения:
`f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d`.
PLAN завершён со status: ready. Код оставлен для автокоммита пульта;
merge и переключение пина не выполнялись.

Проверка сдачи ANSWER-15: `python3 scripts/guard.py <документы>/PLAN.md <документы>/NOTE-developer.md` — GUARD: ок (2 файлов), exit 0; записка штатно пропущена. `git diff --check` — exit 0. Итоговый кодовый diff: только catalog.py (2 добавления, 2 удаления) и built_at_sha карты (1 замена).
