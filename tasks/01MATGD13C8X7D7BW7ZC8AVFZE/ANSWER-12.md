---
task: 01MATGD13C8X7D7BW7ZC8AVFZE
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-12: ответ Оператора

## Ответы

Команда Оператора по отказу формы tests от 27.12. Только входы AC-10 в tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py::SuspendedPairCommandsTest::test_ac10_returns_before_resume_do_not_count_as_consecutive. Применить ровно приведённую правку в коде, обновить сведения в тексте PLAN, сохранить ready и единственное приложение PLAN побайтово. Никаких изменений продукта, setUp, общих помощников, тестов вне указанных строк, SPEC, порогов, условий и патчей. Не повторять переданные дорогие прогоны. Достаточно сверить хеш и выполнить один изменённый метод и guard. Завершить коротко, код коммитит пульт.

```diff
--- a/tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py
+++ b/tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py
@@ -898,13 +898,12 @@
         возврат после снятия сразу снова приостанавливает пару; сброс счёта задачи,
         потеря/удвоение return или рабочий порог 4 не дают ожидаемую остановку."""
         from orchestrator import review_checkpoint
-        for index, variant in enumerate(("same", "next")):
+        for variant, seed in (("same", 267322349), ("next", 882466511)):
             with self.subTest(variant=variant):
                 case = type(self)("test_ac10_returns_before_resume_do_not_count_as_consecutive")
-                random_state = random.getstate()
                 try:
-                    random.seed(20261227 + index)
-                    case.setUp()
+                    with mock.patch.object(random, "randrange", return_value=seed):
+                        case.setUp()
                     model = case.rnd.choice(SET_MODELS)
                     name, task_a = case.suspend_by_returns(model)
                     self.assertIsNotNone(store.active_pair_suspension(store.db(), "developer", model))
@@ -936,7 +935,6 @@
                                           f"{variant}: возврат после pair-resume")
                 finally:
                     case.doCleanups()
-                    random.setstate(random_state)
 
 
 
```

Выписка пульта по БД и Git. Текущие tests_locked_sha a06bfdaa484317ea80c0e7c59ecc1ef48253bb65, код 357ca071494f4fd35d3f872ace13321c97132af3, база разработки 89adfdbecdccf74f720674857c9c6c6289b8474d, документы до ответа 8d4693fd52130db99142f225924d77243663c30f, пин 2ad8627a7ba9ce31ab957c54721d04a7b965741d. Прежний узкий мандат ANSWER-2 на этот метод действует. Все три перечня и закреплённая планка с ANSWER-11 без изменений. Этот файл и метод не закреплены в этих перечнях, метод входит в отдельный согласованный допуск. Остальные ограничения прежние.

| Свойство | Проверенный результат до запуска |
|---|---|
| Оба независимых сценария | На данном Python первые randrange(1 << 30) для 20261227 и 20261228 равны 267322349 и 882466511. Фиксируем именно их при setUp, затем штатный case.rnd использует прежние последовательности. |
| Неослабление | AST всех 13 вызовов утверждений и кода вне метода совпал. Обе ветки, порядок, очистка, return, состояние, счёт, отсутствие приостановки и алерта сохранены. form_findings по тексту базы и кандидата дал ноль вместо трёх. |
| Переданная проверка текущего кандидата | Исходный файл SHA256 39ddda821b4f5348a412ac7fa1facff1fa24c4abed32e5e0308cb1cd8462813e. После правки файл должен иметь SHA256 3f6d206d47cc42c3c86d9b351d87034947b5ee290396fe876631141a2cf4e6ae. Сумма приложения f810684f2f2fba1d6694d21113ff1cd34cd8dd0af7b8adcd802f04009ae0107d. |

Сессия исполнила опыт под suite-lock на изолированной копии git archive 357ca071494f4fd35d3f872ace13321c97132af3 с этим точным файлом и указанным приложением. Один процесс pytest, timeout=120, no:xdist, no:cacheprovider. Два метода вместе прошли, 2 passed и 8 subtests passed. Затем метод AC-10 обнаружил каждый из 6 патчей PLAN отдельно. 001 и 002 — вместо escalated получен in_dev, 003 и 004 — вместо одного возврата 0 и 2, 005 — ложная приостановка/алерт, 006 — пропала история. Лог /Users/al.sidorenko/projects/artel/.artel/reports/d1-review-b-2ad8627-01MA8X3SPD9DBHJQE048BVFF5G/01MATGD13C8X7D7BW7ZC8AVFZE/lock-repair-bd1d719/ac10-inputs/trial.log, SHA256 c21d1e522cbc670efa724e52f02f584651ab8dbd6187afed3210a6b388787cf8. Исходные данные ANSWER-11 (полная матрица, смена версий, ps, штатный mutation-run №2) относятся к версии до этой правки. После автокоммита сессия сверит итоговую версию и дополнит доказательства до ревью. Зачёт старых запусков за новые не требуется.

Подтверждённые перечни на текущем локе, неизменные по сравнению с ANSWER-11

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
