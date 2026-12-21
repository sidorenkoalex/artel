---
task: 01MA8X3SPD9DBHJQE048BVFF5G
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-24: ответ Оператора

## Ответы

Вариант А по вопросу PLAN на документах ed6b5d7010c95fb394bffd7a32e1c775eefabc87 и коде 05cf4bf7bfe6b17897fca2f1e5257a62433997d7. Продолжение незаконченного пакета ANSWER-23. Разрешаю по правам этапа только интерфейс транзакционной записи для record_review_verdict и _suspend_pair в orchestrator/models.py. В PLAN сохранить прежние расширения и добавить этот путь. Другие зоны, ограничения старого сценария, защита остальных тестов и мандаты без изменений.

Расширение зон разрешено: orchestrator/models.py

1. Сохранить одну точку принятия решения в models. Вызов существующего обработчика после commit оставляет окно потери. Вызов внутри без адаптации преждевременно фиксирует часть транзакции. Передавать явно выбранный способ записи для общей транзакции. Записать подлинный принятый changes_requested как return ровно один раз вместе с историей и состоянием даже при удержании пересмотром, approved учесть как разрыв цепочки. Сохранить прежние условия допуска и исключения, не считать вопрос, отказ приёмки, не принятый или уже обработанный вердикт. Не удваивать запись старым хуком, сохранить прежние вызовы без review_event и автогейт.
2. В store (разрешён) достаточно внутренних операций в транзакции вызывающего. Для уведомления сохранить вид, проверку alerts.KINDS, target=task_id, прежние source и message и точный ключ open_alert_exists. Образец записи внутри store — record_rounds_alert, но не выполнять вложенный commit. Для журнала есть _journal_insert. Связанные приостановка, журнал и алерт при необходимости фиксируются вместе, печать только после успеха. Не менять общую семантику commit, отдельная очередь доставки не требуется. Не снижать порог и не обходить pair-resume.
3. Адресно проверить прежние тесты, обе ветви и мутации из ANSWER-23. Дополнительный разовый аварийный опыт берёт на себя сессия Оператора на итоговом SHA. Сбой до commit не оставляет частичных записей, повтор фиксирует один вердикт. Сбой после commit и повтор не дублируют его. В случае второго последовательного возврата ровно одна приостановка и один алерт. Для этого опыта не требуется дополнение лока разработчиком.
4. Довести оставшиеся пункты 1, 3, 4 и 5 ANSWER-23 вместе. Пункт 2 сохранить. Дополнительное наблюдение по цене на исходном 86ebdedb с настоящими runner и advance, выдача через FakeProc. После одобренной попытки $5, developer с готовым PLAN и rc=0 возвращает либо строку без итога (agent cost UNKNOWN), либо JSON результата без цены и токенов (UNCHARGED). В обоих случаях расход попытки остаётся 0 и выдаётся следующий платный reviewer. С известными $0,50 следующий шаг законен. Проверить реальную границу при завершении шага, неизвестность отличать от честной нулевой стоимости, подтверждённой оценки и отказа до старта. Не менять правила расчёта цены системы, лимит, защищённые тесты или полномочия. Опыты с временными дублёрами дополнительно проверю в этой сессии. Сохраняется запрет автоматически выдавать вторую завершённую стадию. Если обнаружится непреодолимое противоречие, свести одновременно все оставшиеся вопросы с конкретным воспроизведением и вариантами. Не выдавать неполную работу за ready.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит | Остаётся ли свойство после изменения | Чем покрыто после | Решение |
|---|---|---|---|---|
| orchestrator/models.py | Канарейка и другая модель исключены | Да | tests/test_pair_suspension_units.py:100, tests/test_pair_suspension_units.py:123 | Сохранить |
| orchestrator/models.py | Нет повторного алерта, одобрение рвёт цепочку | Да | tests/test_pair_suspension_units.py:142, tests/test_pair_suspension_units.py:164 | Сохранить |
| orchestrator/models.py | Прежние вызовы автогейта, чтение без прерывания транзакции | Да | tests/test_pair_suspension_units.py:186, tests/test_pair_suspension_units.py:213, tests/test_pair_suspension_units.py:237 | Сохранить |
| orchestrator/models.py | Два возврата в задаче, предыдущая задача и снятие приостановки | Да | tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:598, tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:630, tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py:841 | Сохранить |
| orchestrator/models.py | Учёт при удержании и сбое фиксации | Да | Не покрыто | Ок при условии: AC-4 и AC-12, исторический сценарий ANSWER-23 и независимый аварийный опыт пункта 3 перед ревью |

Независимая проверка: подтверждён узкий вариант А на ed6b5d70 и 05cf4bf7. Достаточно расширения на models.py совместно с разрешённым store.py. Глобальную семантику commit и остальные пути не менять.

## Проверенная выписка для разработки и ревью

Источник — БД пульта, подтверждённый в origin лок f39dd45c665a10613d7dfdeee2d74b5cb0423962 и каталог tasks/01MA8X3SPD9DBHJQE048BVFF5G/acceptance_tests/ в нём. Каталог совпадает с актуальной ссылкой документов. Сумма SHA-256 test_review_checkpoint_routes.py d5d5254ffc1faf5d85b07290037976a94c3dac3da78d5cd4da43f591a83ca83e. markers.py неизменён. Сбор дал 62 постоянных и 78 разовых случаев. После возврата подтверждены те же версии кода и лока.

Проверены код 05cf4bf7bfe6b17897fca2f1e5257a62433997d7, база diff_base и merge-base 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf. По сравнению с базой origin/main 89adfdbecdccf74f720674857c9c6c6289b8474d изменён только по docs/backlog.md и docs/roadmap.md. Для обеих версий main проверены одинаковые исходные байты тестов и отсутствие нового общего файла в базе. Сведения применимы к указанному HEAD и базе. При движении версий повторно сверить применимость по доставленным данным. Если пульт перед шагом перенёс только эти две документные правки, сверить отсутствие изменений проверяемых файлов и зафиксировать фактические версии. При расхождении или недостатке сведений остановиться до спорной правки. Доступа к БД и ссылкам роли не требуется.

long_lived.sha256.txt прочитан успешно. Размер 0 байт, закреплённых целых файлов нет.

long_lived_functions.sha256.txt прочитан успешно. Полные 14 записей ниже, все хеши совпадают с кодом.

~~~text
153cbcd39562cf69de1afd01a66715975d42f143143cf87256213388e3352da1  tests/test_review_checkpoint.py::test_ac10_new_return
29602a53545d94dfe16e3b41a8814a02d262cda72470216cafe532a81671aa71  tests/test_review_checkpoint.py::test_ac11_independent_limits
61ffd92ee30aab83491f792906b7af60d6f10957f3d411c5645032accfc95fdd  tests/test_review_checkpoint.py::test_ac12_restore_gap
67cbfe6dba6bd44821e87b2b2dcb69591181a9d2cc4757d1e0306607f062d954  tests/test_review_checkpoint.py::test_ac13_notification_identity
1ade198acde7fa037969dc868956b33ce0b0e25457f23a73e73228ff7b76a57a  tests/test_review_checkpoint.py::test_ac13_unknown_cost_differs_from_zero
cd0b93541f6a588dee8c0b5b0729a97f8f13141da93ed592a90f2d6bc5ca298d  tests/test_review_checkpoint.py::test_ac1_before_threshold
99cf9151970b279b2a38525284057683d95254f4c27b176b174efa729ccabb8c  tests/test_review_checkpoint.py::test_ac2_successful_completion
9578fb0a165397d39e5f54872ed12414b3e4d81b9d32c1589858e0f2bca81b7e  tests/test_review_checkpoint.py::test_ac3_approved_returns
eda32037eac0abf38708071883db5536371418a38b85b2665bbad946a42e3696  tests/test_review_checkpoint.py::test_ac4_third_nonapproved
b6dff260aad3c8f2f3d1135882beaed04b841868f3eec54b63f8f955198c7cfd  tests/test_review_checkpoint.py::test_ac5_return_routes
b7ea093778c988b5a6aec40b48c824dc40e8077332fa277bf64fbd8085069cc1  tests/test_review_checkpoint.py::test_ac6_accepted_history
0ddc36826e6eccaf800656e5cf7aef44d7cd872f96a8cc49ec828820fbb4230b  tests/test_review_checkpoint.py::test_ac7_held_launch
28b01f1a35cc08b8ed25f9161178a698b6b178e22caa58d229d834b56398bc0f  tests/test_review_checkpoint.py::test_ac8_answer_authority
daeee51e8e07ddc9cd315670474e96c83b0bdfac781265dde4c4610f33833ae4  tests/test_review_checkpoint.py::test_ac9_attempt_stages
~~~

long_lived_module_code.sha256.txt прочитан успешно. Принятый хеш совпадает с кодом. Знак минус во втором поле соответствует отсутствующему в базе файлу.

~~~text
eb4289b4e5494f6882ff335092b76ed307148909a8973e94c4242ef367395f6d -  tests/test_review_checkpoint.py
~~~

В локе также остаются markers.py и test_review_checkpoint_routes.py в acceptance_tests. Содержание закреплённых проверок не менять.

Файл tests/test_invariants.py и метод tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter отсутствуют в обоих перечнях лока задачи. Файл остаётся защищённым, его blob на коде и базе совпадает. Изменение только этого сценария допускается исключительно приложением к PLAN в рамках ANSWER-2. Проверить совмещённое дерево. Прямая правка файла в ветке задачи запрещена.

Документы ed6b5d7010c95fb394bffd7a32e1c775eefabc87. Тест tests/test_01m3ychvvek14sk8gt4r0h7m2c_set_trial_suspension.py и его функции не входят в перечни лока данной задачи, в том числе нет записи кода вне функций. Его исходный blob fc342461cb0735c3a778015dd85181b7406a0ccc одинаков на базе и голове. Соблюдать отдельное разрешение выше только для его указанного сценария и стенда, все прочие ограничения в силе.
