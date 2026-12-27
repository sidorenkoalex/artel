---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-9: ответ Оператора

## Ответы

Решение Оператора для задачи 01MATGD13C8X7D7BW7ZC8AVFZE, до первого ревью. Продолжить на c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4 один цикл исправлений в пределах $100. Не менять SPEC, тесты, стенды и само защищённое приложение PLAN. Обновить текст статуса и отчёта PLAN, сохранить единственное приложение без изменения. Предыдущие два узких допуска ANSWER-2 уже реализованы в этих тестах. Оператор проверил их на совмещённом дереве. Сохраняются все требования, включая проверку различающими мутациями в изоляции. Авторизация в другой задаче.

1. Вопрос AC-19. Независимая проверка и Оператор разобрали суть. Запрет на вторичные наблюдаемые последствия охватывает публичный журнал, читаемый watch и командами, включая отсутствие второго открытия или уведомления. Дублировать то же принятие и открытие в нескольких сообщениях не требуется. Не подгонять внутреннее устройство к списку названий. Сохранить всю информацию об обоих фактах, связав их с одним реальным переходом в той же транзакции. Не маскировать действия, не фильтровать журнал, не терять аудит или историю. Конкретное хранение свободно. Самостоятельные структурированные факты допустимы. В store.py сейчас MAX(id) до перехода относится к предыдущей записи. Связь должна вести к фактической записи этого события. Сохранить исходный вердикт, причины, координаты и ID, независимый return пары, вопрос и обязательный маркер при escalate. Не создавать фиктивный переход при уже escalated. Два падения AC-19 до answer вызваны дополнительными наблюдаемыми действиями при changes_requested. Сохранить ровно одно наблюдаемое открытие и ровно одну подтверждённую публикацию.

2. Подтверждаю требуемый опыт среды. Пульт suite-lock, изолированный git archive указанного кода с единственным приложением PLAN из документов 5c67983536d498d8bbeeaeca5f9e991838dd69c1, SHA-256 diff f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d. git apply --check успешно и на базе 89adfdbecdccf74f720674857c9c6c6289b8474d, и на c7a74d9. pytest без xdist и cacheprovider, timeout=120. tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold, метод пары AC-10 и полный цикл счётчиков прошли. Итого 3 passed, 8 subtests passed in 6.29s. SHA-256 regression.log 74336c5a956e535c1787121029c4b0be84bcdd8adfcc6ce72d3a46136f9fe1e4. Среду роли и защиту процессов не менять. На итоговом коде уполномоченная сессия повторит этот опыт до ревью. Не считать повтор уже выполненным, указать передачу в PLAN.

## Единый пакет и матрица сохранения свойств

На том же дереве без модели выполнены все 2310 вариантов, 2305 passed, 5 failed за 83,86 с. Набор идентификаторов совпадает с исходным. Ни пропусков, ни ошибок сбора. В матрице 22 из 30 строк полностью зелёные, не закрыты 1, 8, 10–13, 25, 30. Нужны все строки и все AC. Два отказа AC-19 описаны выше.

| Свойство | Диагноз и ожидаемый результат без ослабления |
|---|---|
| AC-9, варианты False и True | Упал docs_sha в test_review_checkpoint_git.py:91, code_sha на предыдущей строке совпал. Сверить версию события и подтверждённую запись собственного паспорта при переходе. Не путать собственное продвижение с внешним сдвигом. Не затирать исходные координаты текущим HEAD. |
| AC-13 и следующая проверка AC-9 | test_review_checkpoint_observation.py:91 получил 64 символа вместо полного Git SHA. Нужен доказуемый Git-объект версии SPEC с нужным содержимым. digest текста и его обрезка не подходят. При недоступности сохранять неопределённость. |
| AC-19, публикация и восстановление | Дальше первой ошибки проверяются неизменность исходных координат и причин, путь в detail, точный родитель и содержимое, обрыв и повтор. Сохранить подтверждённый SHA публикации из результата операции, не случайную голову после неё. Привязать к открытому ID и факту публикации, исключить старый ответ. Сохранить путь в detail, отдельно сведения о версии. Отличать собственные подтверждённые записи от чужих. Не разрешать платный шаг. |
| AC-10–12, 18, риски из чтения кода | Наличие одной записи не подтверждает полноту. Сверять факты с подтверждёнными переходами, при утрате или конфликте удержать выдачу, не считать простые разрывы номеров пропуском. Не смешивать идентичный повтор с другим статусом, не откатывать счётчики, не терять исходную связь с вердиктом и все одновременные причины, включая лимит. Проверить обрывы и поздние входы. |

## Сверка на текущей версии

Карточка в БД пульта и три перечня в tasks/01MATGD13C8X7D7BW7ZC8AVFZE/acceptance_tests/ на действующем tests_locked_sha = bdeef0be135e08c414d8204166a029b52c45b6a8. Код c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4, база 89adfdbecdccf74f720674857c9c6c6289b8474d. Закрепление не менялось с ANSWER-8. В перечнях целых файлов, функций и кода вне функций нет ни одного из следующих двух файлов. Сверены исходники, правки тестов не требуются и не разрешены.
- tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter — SHA-256 файла на ветке d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6, на базе d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6.
- tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive — SHA-256 файла на ветке 39ddda821b4f5348a412ac7fa1facff1fa24c4abed32e5e0308cb1cd8462813e, на базе fcb6ba4439236000c291f95711056917641bee707c8194c1870c4d8e029a5c3b.
## Полные перечни на указанном SHA

long_lived.sha256.txt пуст, нет закреплённых целых файлов.

long_lived_functions.sha256.txt содержит ровно 16 записей.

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

long_lived_module_code.sha256.txt содержит единственную запись. Знак «-» означает отсутствие этого файла в базе.

```text
27dd4a4f545c9117942ea01edb02523a480a5a6c6d031c46d16503fe2f7e2030 -  tests/test_review_checkpoint.py
```


- long_lived.sha256.txt e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
- long_lived_functions.sha256.txt 04fad486f03c63aa312a7d07bec2ebaf0423aa17f4ffcdc17d18cdca74158a8d
- long_lived_module_code.sha256.txt b14aa4b52e3c0fa7d518fa9df614dd8f4e85d4fadf56d66b41f1f4ecff799884
