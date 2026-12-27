---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-10: ответ Оператора

## Ответы

Решение Оператора по PLAN из a2eca228c35403eda33b4c665e210d66cfd3cfe3. Вариант Б. Противоречие устранено до возврата разработчику. Пульт уже закрепил исправление только AC-19 через amend-tests. Продолжить реализацию на c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4 в рамках SPEC, рабочий порог 3. Не менять никакие тесты или стенды, SPEC и единственное приложение PLAN оставить неизменными. Обновить текст PLAN по результату. Не запускать отдельную задачу авторизации.

Это решение заменяет предположение ANSWER-9 об отсутствии самостоятельной записи открытия. При третьем changes_requested в проверяемой истории сохраняются один реальный переход, одно открытие в публичном журнале и одно уведомление. Сохранять обе существующие записи аудита с достоверными данными. Отдельный факт review accepted не дублирует открытие. Сохранять данные и их координаты, не маскировать журнал и не различать правила для стендов.

| Контроль | Результат сверки |
|---|---|
| AC-19 и обе адаптации | Ровно одно review checkpoint opened от fsm на advance до первого чтения, совпадают задача, ID и маршрут review. Проверяются обе обязательные причины. Снимок может дополнительно содержать диагностику недоступности версии. Проверяется также отдельное принятие того же номера и статуса при наличии. |
| Обрывы, публикация, approve | Вся история по окончании advance неизменна, дальнейшие открытия и принятия запрещены. Остальные ограничения действий сохранены. Уведомление, расход, единственность перехода, запрет запуска, родитель, путь, содержание и SHA проверяются как прежде. |
| Проверка совместимости | 4 положительных и 28 отрицательных контролей журнала, два варианта AC-19 на временной модели успешны. На реальном коде обе адаптации с восемью подтестами прошли. Оба AC-19 теперь проходят место конфликта и падают дальше на прежней проверке неизменности причин после публикации (строка 246). |

## Остаток реализации

Закрыть вместе AC-9 (два docs_sha), AC-13 (Git-объект SPEC вместо SHA-256 текста), AC-19 (две публикации) и риски восстановления из ANSWER-9. Для AC-19 собственная доказанная публикация не добавляет ложный внешний сдвиг в reasons и не меняет исходные версии. В detail публикации остаётся путь, SHA привязан к подтверждённой публикации и текущему ID, не к случайной голове. Исходные данные и реальные внешние сдвиги сохранить. Координата события должна указывать на его реальную запись, не предшествующую. Сверить полноту истории и независимые причины. Проверить оставшиеся требования и различающие мутации в изоляции. Операторская сессия повторит контроль окружения и смену версий на изолированных копиях, без смены рабочего пина. Доказательства на прежнем коде не считать результатом на новом.

## Актуальная выписка пульта

По БД и git на момент ответа tests_locked_sha = a06bfdaa484317ea80c0e7c59ecc1ef48253bb65, код c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4, база 89adfdbecdccf74f720674857c9c6c6289b8474d. Файл acceptance_tests/test_review_checkpoint_git.py теперь имеет SHA-256 03aba7fec6725ccae054a6bbc93b0e6f0ce4ebaf507e16538814c224f5e91d5e. Остальные файлы приёмки и все три перечня из ANSWER-9 побайтово совпадают с новым локом. Адаптированные два метода не входят ни в один из перечней и не подлежат дальнейшим правкам. Проверены исходники и привязка к новому локу. Данные ниже относятся к этому локу.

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
