---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-16: ответ Оператора

## Ответы

Подтверждённая выписка для независимого ревью. Состояние сведений на коде 7515f6b95d88a00e3a5ef1a6dd2861d1f339427c, база 89adfdbecdccf74f720674857c9c6c6289b8474d, пин пульта 2ad8627a7ba9ce31ab957c54721d04a7b965741d. Проверить всю задачу самостоятельно по SPEC, PLAN, решениям ANSWER и итоговому diff, не ограничивая ревью последним изменением. Свести замечания за один проход. Заново запускать переданные проверки в том же объёме не требуется.

Источник — БД пульта и git-объекты на текущем tests_locked_sha a06bfdaa484317ea80c0e7c59ecc1ef48253bb65. Документы на момент проверки efd0e50e681d8c67c606ed16e18a9f7bb8f34999. Сверена неизменность SPEC и полного acceptance_tests от закрепления до этих документов. Единственное приложение PLAN для счётчиков SHA256 f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d, применимо на базе и ветке. Метод пары из ANSWER-2 адаптирован в ветке, по решению Оператора ANSWER-12 только его два входа фиксированы литералами. Шаги и все 13 вызовов утверждений неизменны против 357ca071. После 4163cbb исправлены пять модулей оркестратора и обновлена карта. От 9d05bcab до проверяемого кода только перестановка JSON в catalog.py и обновление карты. Состав тестов не изменён. Сверить риск побочных эффектов раннего отказа и повторного reject, полноту фиксации версий, прямые входы и восстановление.

## Проверки Оператора после последнего изменения

Успешный CI pull_request 52080805794 на 7515f6b9 с базой 89adfdb, проверены все четыре журнала, дерево слияния 88b9408, публикация f9f52e94220180dbcc65cb2fd5afd0d96adceff6 с applied и совпадающим дайджестом приложения. 15479 passed, 4 skipped. Дополнительный локальный полный suite-run прежней версии 9d05bcab ограничен таймаутом и к этой голове не относится. В независимой копии финальной версии выборка status прошла по 71 методу из 31 файла (77 passed, 1106 subtests passed). Проверка сравнения пройдена для всех 13 прежних тестов, включая варианты из CI.


Временная копия git archive 7515f6b95d88a00e3a5ef1a6dd2861d1f339427c, git apply приложения, точечная проверка nice -n 15, один процесс pytest, timeout=120, xdist и cacheprovider выключены. Все 2310 вариантов по AC-1–19, все 30 строк матрицы прошли, без пропусков. Отдельно методы счётчиков, пары и проверки системного предупреждения — 3 passed, 8 subtests passed. Смена версий на двух временных деревьях (пин, код) и общей тестовой БД — 2 passed. Пин записал старый счёт 1 или 2 и in_dev после остановки на 3, повторные открытия новым кодом сохранили ID, запрет, число принятых вердиктов и расход, без захвата и запуска. Рабочий пин не изменялся.

Адресная проверка исходных 13 тестов CI (16 падений, включая вложенные случаи) прошла после исправления. Проверка status включает все 71 отобранный метод из 31 файла, в том числе test_ac13_status_suffix_lists_unfinished_and_disappears_after_done. На предыдущей версии 9d05bcab штатный mutation-run №4 обнаружил 3–6, патчи 1 и 2 не наложились из-за контекста STATES. В отдельном опыте с приложением PLAN обнаружены все 6, для 1 и 2 обновлён только контекст, идентичность дельты 3→4 и 3→5 проверена. Подробности в ANSWER-14. Файлы свидетельств в /Users/al.sidorenko/projects/artel/.artel/reports/d1-review-b-2ad8627-01MA8X3SPD9DBHJQE048BVFF5G/01MATGD13C8X7D7BW7ZC8AVFZE/lock-repair-bd1d719/status-ci-9d05bcab, роли не требуется доступ туда.

- status.xml SHA256 87d717965793cc213326f04c2f74a778e65b937042a5913e72152402156b5e5b
- ci.xml SHA256 9b4de3dd1fe5ac646070755204801940143298ad29397282a47189b8d12b068d
- matrix.xml SHA256 5821fc7394c93984af8939cd2e107cfbe76e37a0c82855d108f2837ef6a62603
- regression.xml SHA256 46333857414ad18e41f209e042c7c24686b4cef0546175c6dd12e16d8185562a
- pins.xml SHA256 0d8cf41ccd43149ad48b9061cdd3adab2828c334ddb662d58971ddd4988c65ce
- mutations.tsv SHA256 c744f3c008307b29a83d1b5eb2203c91d5cc659a01534094e01dd8ea02574591

## Текущий состав закрепления

- tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter — не входит в перечни задачи, хеш файла кода d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6, базы d489fb419a5e1198b2bf6457d346562f671f0eec699d55fe0e836fa6be4740c6. Узкие допуски и ограничения ANSWER-2 сохранены.
- tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive — не входит в перечни задачи, хеш файла кода 3f6d206d47cc42c3c86d9b351d87034947b5ee290396fe876631141a2cf4e6ae, базы fcb6ba4439236000c291f95711056917641bee707c8194c1870c4d8e029a5c3b. Узкие допуски и ограничения ANSWER-2 сохранены.

acceptance_tests/long_lived.sha256.txt SHA256 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
Пусто.

acceptance_tests/long_lived_functions.sha256.txt SHA256 04fad486f03c63aa312a7d07bec2ebaf0423aa17f4ffcdc17d18cdca74158a8d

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

acceptance_tests/long_lived_module_code.sha256.txt SHA256 b14aa4b52e3c0fa7d518fa9df614dd8f4e85d4fadf56d66b41f1f4ecff799884

```text
27dd4a4f545c9117942ea01edb02523a480a5a6c6d031c46d16503fe2f7e2030 -  tests/test_review_checkpoint.py
```

Остаток пульта на ревью $7,14, шаг один. Использовать предоставленные результаты, адресно проверять сомнения, сохранить независимость вердикта. Не повторять полный набор и не запускать тяжёлые параллельные проверки. Только штатные артефакты внутри задачи. Внешние комментарии, отзывы и действия с PR не разрешены.
