---
task: 01MA8X3SPD9DBHJQE048BVFF5G
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-6: ответ Оператора

## Ответы

1. Вариант А по PLAN от 20.12.2026. Вопрос о составе лока закрыт проверкой сессии при Операторе. Продолжить реализацию по согласованным SPEC и ANSWER-1–5. Для требования 8 действует прежнее решение Оператора в ANSWER-2. Новых прав на изменение тестов этот ответ не даёт.

## Проверенная выписка для разработки и ревью

Источник — строка задачи 01MA8X3SPD9DBHJQE048BVFF5G в БД пульта, чтение после amend-tests. Действующий tests_locked_sha = f6ea4b3a682fe85299f63d4e6b9a32bf0fe82043. Содержимое tasks/01MA8X3SPD9DBHJQE048BVFF5G/acceptance_tests/ прочитано из этого коммита целиком и совпадает с версией документов 9e0fb54426e71285db69bb9c93c499663d096346. Источником сверки служит лок, а не текущая рабочая копия.

Проверены код 07b2f3a642ebae64d2548733d92a75bb17a16442, база diff_base и merge-base 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf. После подготовки вопроса origin/main продвинулся до 2bf8fe83a6bda26bd784ba515987138418b66e7a только по docs/backlog.md и docs/roadmap.md. Для обеих версий main проверены одинаковые исходные байты тестов и отсутствие нового общего файла в базе. Сведения применимы к указанному HEAD и базе. При движении версий повторно сверить применимость по доставленным данным. Если пульт перед шагом перенёс только эти две документные правки, сверить отсутствие изменений проверяемых файлов и зафиксировать фактические версии. При расхождении или недостатке сведений остановиться до спорной правки. Доступа к БД и ссылкам роли не требуется.

long_lived.sha256.txt прочитан успешно. Размер 0 байт, закреплённых целых файлов нет.

long_lived_functions.sha256.txt прочитан успешно. Полные 14 записей ниже, все хеши совпадают с кодом.

~~~text
153cbcd39562cf69de1afd01a66715975d42f143143cf87256213388e3352da1  tests/test_review_checkpoint.py::test_ac10_new_return
29602a53545d94dfe16e3b41a8814a02d262cda72470216cafe532a81671aa71  tests/test_review_checkpoint.py::test_ac11_independent_limits
f4e45988589c1b0570fe0bbf3adab0d0f46e575971284f427a81c2341fe9ed6b  tests/test_review_checkpoint.py::test_ac12_restore_gap
67cbfe6dba6bd44821e87b2b2dcb69591181a9d2cc4757d1e0306607f062d954  tests/test_review_checkpoint.py::test_ac13_notification_identity
1ade198acde7fa037969dc868956b33ce0b0e25457f23a73e73228ff7b76a57a  tests/test_review_checkpoint.py::test_ac13_unknown_cost_differs_from_zero
cd0b93541f6a588dee8c0b5b0729a97f8f13141da93ed592a90f2d6bc5ca298d  tests/test_review_checkpoint.py::test_ac1_before_threshold
99cf9151970b279b2a38525284057683d95254f4c27b176b174efa729ccabb8c  tests/test_review_checkpoint.py::test_ac2_successful_completion
9578fb0a165397d39e5f54872ed12414b3e4d81b9d32c1589858e0f2bca81b7e  tests/test_review_checkpoint.py::test_ac3_approved_returns
eda32037eac0abf38708071883db5536371418a38b85b2665bbad946a42e3696  tests/test_review_checkpoint.py::test_ac4_third_nonapproved
b6dff260aad3c8f2f3d1135882beaed04b841868f3eec54b63f8f955198c7cfd  tests/test_review_checkpoint.py::test_ac5_return_routes
83b6d0ed14e3d623184188e3533ac76e24bd8684d952ebea01e96a5cd8245b3a  tests/test_review_checkpoint.py::test_ac6_accepted_history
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
