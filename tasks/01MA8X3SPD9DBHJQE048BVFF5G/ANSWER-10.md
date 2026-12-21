---
task: 01MA8X3SPD9DBHJQE048BVFF5G
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-10: ответ Оператора

## Ответы

1. Вопрос AC-6 из PLAN закрыт. Вариант А выполнен сессией по решению Оператора через ANSWER-9 и amend-tests. Это актуальная выписка после дополнения. Ранее согласованные ограничения ANSWER-1–9 сохраняются. Доработку проверок разработчику не дублировать. Завершить реализацию оставшихся требований, включая все места возврата, выдачу и погашение разрешения, защиту запуска, восстановление, наблюдаемость, инструкции и приложение к PLAN. В первую очередь проверить атомарность отказа и изменения состояния до объявления готовности.

## Проверенная выписка для разработки и ревью

Источник — строка задачи 01MA8X3SPD9DBHJQE048BVFF5G в БД пульта, чтение после amend-tests. Действующий tests_locked_sha = 1c972a8bf7cfe5acf93d82cf9b663acc5e287e1f. Каталог tasks/01MA8X3SPD9DBHJQE048BVFF5G/acceptance_tests/ прочитан из этого коммита полностью и совпадает с актуальной ссылкой документов. Новый лок подтверждён в origin. Вершина кода локальная, на два коммита впереди origin (04e829d6ef8090af3d737b7631fd4dc333e9943f), файлы обеих проверок сверены побайтово. Сверены 126 прежних ID с кратностью. Добавлено только два варианта test_ac6_refusal_before_record, всего 128. Менялся только разовый файл, +67 строк, удалений нет. SHA-256 8714167ae6b28c325ac3e55b8c4664a253f66b8f4365d08a4e2fb3269ec25d1a.

Проверены код 979dd59e0e3737439ca46bd932b582b8ccd9cfcf, база diff_base и merge-base 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf. По сравнению с базой origin/main 89adfdbecdccf74f720674857c9c6c6289b8474d изменён только по docs/backlog.md и docs/roadmap.md. Для обеих версий main проверены одинаковые исходные байты тестов и отсутствие нового общего файла в базе. Сведения применимы к указанному HEAD и базе. При движении версий повторно сверить применимость по доставленным данным. Если пульт перед шагом перенёс только эти две документные правки, сверить отсутствие изменений проверяемых файлов и зафиксировать фактические версии. При расхождении или недостатке сведений остановиться до спорной правки. Доступа к БД и ссылкам роли не требуется.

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

## Матрица неослабления

| Что меняется | Прежнее свойство | Сохранение | Чем покрыто после | Решение |
|---|---|---|---|---|
| Подтверждение состава | Неизменность принятой планки | Да | Сверены обе версии каталога, 14 хешей функций и сумма кода вне функций | Сохранить без правок |
| Подтверждение границ ANSWER-2 | Монотонность счётчиков во всём цикле | Да | tests/test_invariants.py:1703–1711,1760–1763, проверка каждого прежнего утверждения на совмещённом дереве | Сохранить все проверки |
| Подтверждение границ ANSWER-2 | Техническая неудача и число вызовов роли | Да | tests/test_invariants.py:1755–1769 и сторож вызовов AGENT_ATTEMPTS | Сохранить все проверки |

На проверенной частичной реализации 62 малых случая и 14 разовых проходят, 52 разовых ещё падают. Оба дополнения проходят, а на предыдущей версии показывают рост истории при предварительном отказе. Сохранить защищённое приложение ANSWER-2 с прежним итогом (1, 1, 4) и всеми вызовами. Проверить все 128 случаев после реализации и сохранить прежние проверки. Отдельно убедиться в штатной публикации кода перед переходом по правилам пульта.