---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-11: ответ Оператора

## Ответы

Доказательства Оператора для завершения PLAN. Эскалация среды разрешена по варианту А. Все проверки ниже выполнены после коммита пульта. Содержательной доработки, изменений продукта, тестов, стендов, приложения PLAN, SPEC, патчей и порогов не требуется. Задача текущего шага — отразить проверенные результаты в PLAN, при выполнении требований поставить ready и завершить сдачу. Не повторять переданные прогоны и запрет среды. Сохранить единственное приложение побайтово. Не тратить время на повтор уже проведённых исследований.

Источник — карточка и БД пульта, git и переданные артефакты. Код 357ca071494f4fd35d3f872ace13321c97132af3, база 89adfdbecdccf74f720674857c9c6c6289b8474d, пин пульта 2ad8627a7ba9ce31ab957c54721d04a7b965741d, исходный PLAN и патчи 771df39791046d1cabf990ad912598767c6e834e, tests_locked_sha a06bfdaa484317ea80c0e7c59ecc1ef48253bb65. Семь файлов по таблице PLAN и git diff --binary от c7a74d9bff41db43e9e4bdcf6b984541d9f70dc4 сверены, SHA-256 diff cb44c18992100041978758af9ed038956e1c2f920db0e122e3a8660c819f3708. SPEC, девять проверяемых исходников, три перечня и шесть мутаций по SHA-256 совпали. Действующий лок с ANSWER-10 не менялся. Оба адаптированных метода на новой голове те же, что при ANSWER-10. Сохраняются все прежние ограничения. После проверки код не менялся.

## Опыт и матрица

Изолированная копия git archive кода, единственное приложение PLAN f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d, git apply --check на базе и на коде успешен, затем git apply на копии кода. Один процесс pytest, -p no:xdist -p no:cacheprovider -o timeout=120, под suite-lock. Путь отчётов сессии /Users/al.sidorenko/projects/artel/.artel/reports/d1-review-b-2ad8627-01MA8X3SPD9DBHJQE048BVFF5G/01MATGD13C8X7D7BW7ZC8AVFZE/lock-repair-bd1d719/recheck (содержимое и результаты переданы здесь, роль не должна читать каталог).

- Все 2310 вариантов без модели за 86,75 с, все AC-1–19 и 30 строк, без пропусков. В том числе 99 проверок приёмки. Контроль с приложением, тест пары и tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold — 3 passed, 8 subtests passed за 6,10 с. Проверка ps прошла.
- AC-12. Два отдельных дерева версий кода 357ca071494f4fd35d3f872ace13321c97132af3 и пина 2ad8627a7ba9ce31ab957c54721d04a7b965741d. В процессе старого пина на той же временной SQLite записан номер 1 или 2 и восстановлен in_dev после открытия на 3. Новый код выявил неопределённость, при недоступном коде запретил выдачу. После восстановления снимка и двух повторных открытий БД сохранил ID, счёт 3, расход, ноль захватов и ноль процессов. 2 passed за 1,81 с. Первая проба стенда попала в git_spy, не засчитана. Повтор с действительным процессом старой версии проверил его исполнение и результат. Рабочий пин не менялся.
- На этом пине mutation-run --ref head не накладывает приложение PLAN (mutation_run._prepare). Поэтому контроль проведён в двух частях. Штатный mutation-run №2 на head с файлом пары, --patches 1-6 --workers 1, таблица /Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MATGD13C8X7D7BW7ZC8AVFZE/01MATGD13C8X7D7BW7ZC8AVFZE-mutation-run-2.mutations.tsv. Вторая часть на точном дереве с приложением — suite-lock, изолированная копия, оба метода по полным nodeid, зелёный контроль 2 passed и 8 подтестов, каждый патч git apply по отдельности, обратное применение с проверкой точного возвращения файлов. Не представлять это как единый вызов mutation-run на двух файлах. Все шесть патчей обнаружены и там и там.

| Патч | Сработавшие проверки с приложением |
|---|---|
| 001, 002 | Счётчики выявили 4 или 5 вместо 3, пара выявила in_dev вместо escalated |
| 003, 004 | Пара выявила 0 или 2 вместо одного return |
| 005 | Пара выявила ложную приостановку и алерт после pair-resume |
| 006 | После потери истории пара выявила несостоявшийся шаг и 0 вместо 2 в другой ветке |

SHA-256 доказательств

- matrix.xml c19c918d141f3cead7cee47bcd11718519f390527d27a594f353b8372c26b8fc
- regression.xml 5333f357b607b61d9396ea2faecaeb8209aeb0f9a51198b2be16ff21fdac2502
- pins.xml fabf18761d40dc53b920438e3296c334150fcaaef91b3f40941a04bf614f3dd8
- mutations.tsv 4b23d5273fe9d3bbaf81435295d484a48513b29e976317c7b4666a132ae6e8dd
- overlay.log 0fdd0a50cacb223e7f8c4071dbbc9c36e73046c1ce5e0852f659ba65d333093b
- test_invariants.diff f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d

## Актуальные перечни лока на проверенном коде 357ca071

Отсутствуют оба адаптированных файла и их функции. Их суммы на ветке не изменились с предыдущей выписки.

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
