## Выяснено
Статус: ready. Эскалация закрыта ANSWER-1; удалена только пометка AC-4 из acceptance_tests/markers.py. Исполняемые тесты, SPEC и производственный код не менялись. Карточка через artel.py show: tests_writing. HEAD 5973f73a7e9e850b4ea8cacf0ce7a9745dbaadea, база 81404c02a247e427d0c1f9d53c587993d31879d3.
Все семь SHA-256 пакета ниже повторно сверены: совпадают с ANSWER-1. Все файлы acceptance_tests/ перечитаны полностью. AC-1/2 — два метода tests/test_agent_log.py, по два входа; AC-3 — отдельный зелёный разовый файл, AC-4 — отдельный красный.
Принято свидетельство Оператора: plank-run без стаба — AC-3 5 passed, AC-4 5 failed на утверждениях; со стабом — оба файла по 5 passed. Прежний прямой pytest AC-1/2 со стабом — 2 passed, 4 subtests passed. Это валидация тестов, не готовность реализации. Стаб в рабочем коде отсутствует; его текст остаётся неисполняемым приложением.

## Не сработало
Прежний недоступный опыт через PYTEST_PLUGINS закрыт ANSWER-1 без повторения. Отказ старого test_log_path_printed_at_start объяснён Оператором предупреждением kern.maxprocperuid в ограниченной среде; на изолированных базе и HEAD тест прошёл. Старые проверки и ограничения среды не менялись.

## Где остановился
Шаг завершён. Шесть ранее не выполненных существующих проверок tests/test_step_cost.py из AC-3: 6 passed in 0.73s, rc=0; pytest с -p no:cacheprovider -p timeout -o timeout=120. Остальные названные сохранённые проверки модуля лога прошли в прошлом шаге. Полный набор не запускался.
Финальный artel.py preflight: все шесть проверок пройдены, rc=0. git diff --check чист, рабочее дерево кода чисто. Повторная сверка семи сумм успешна; пометок escalate/manual/skip в планке нет. Коммитов роли нет.

## Чего не хватило
Блокирующих сведений больше нет: ANSWER-1 содержит недостающий опыт стаба и диагностику среды.

## Предложения системе
Для обязательной валидации зелёным стабом отдельной команды пульта в доступном интерфейсе нет; внешний pytest-плагин не проходит чистое окружение plank-run. Предложение: штатный режим проверки черновика временным стабом с сохранением хешей и результата. Стаб был временным pytest-плагином вне репозитория; его текст сохранён как неисполняемое приложение acceptance_tests/validation_stub.txt.
Отказ tests/test_agent_log.py::CmdRunLoggingTest::test_log_path_printed_at_start в ограниченной среде: предупреждение kern.maxprocperuid меняет первую строку. Предложение: отдельно проверить воспроизводимость в среде полного набора и определить владельца стабилизации окружения, без ослабления старой проверки в этой задаче.


## Архив опыта до ANSWER-1 (закрыт)

**Контекст и пакет опыта**

Код/база: 81404c02a247e427d0c1f9d53c587993d31879d3. Среда: darwin, Python 3.13.12, pytest 9.1.1, timeout 2.4.0. Рабочее дерево — каталог из миссии; документы — соседний каталог tasks этой задачи. Новые методы — OutputPumpTest.test_ac1_write_failure_drains_events_and_keeps_first_error и CmdRunLoggingTest.test_ac2_write_failure_accounts_late_result_or_usage_once. Прежние методы и код вне добавленных методов не менялись.

SHA-256:
- tests/test_agent_log.py: e53e5bc1ac0a73150d1f405f47e8a970a14e2c8a814bd9e56d113531548efafc
- orchestrator/agent_log.py: bb4ce72e089f2ec6685196253bd1d3d74b08664c47b9ac134b6fba77c0862c81
- SPEC.md: de1c1a18b7d2edd53b32775330c965194001a4a6c8c465d56cc95fbb1a92c360
- acceptance_tests/_io_probe.py: e7eedefc857914c5a2cdd6f0c0562c85594b787270de004cc355220c558cf028
- acceptance_tests/test_ac3_preserved_errors.py: d656d3bb5d96cd2b3f4de9bf2d63e0ef68df8b784da26df0a846dd06041170aa
- acceptance_tests/test_ac4_errors_after_write_failure.py: 65d80ba2a5e16e9ffd7900b5de6d8f00a7c3348974e7275980681dff6c9693d3
- acceptance_tests/validation_stub.txt: 6aa13bab97da288e57afc655d0e64f1f1223bb950d31d4a4c8fd07a5c5b827fc

Исполненные команды из рабочего дерева (предел pytest 120 с, процессы агентов имитированы):
```
python3 -m pytest tests/test_agent_log.py -k 'test_ac1 or test_ac2' -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA950GFZYVZZPY7YTP9N2B7Z test_ac3_preserved_errors.py
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA950GFZYVZZPY7YTP9N2B7Z test_ac4_errors_after_write_failure.py
python3 -m pytest tests/test_agent_log.py::StreamToLogTest tests/test_agent_log.py::OutputPumpTest tests/test_agent_log.py::CmdRunLoggingTest -k 'not test_ac1 and not test_ac2' -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short
```
Для прямого pytest стаба использовались PYTHONPATH=/private/tmp/r22-test-author-validation и PYTEST_PLUGINS=r22_green_stub; исходный текст приложения — ровно тот временный модуль. Подключение этих переменных к plank-run не активирует стаб. Ожидаемый недостающий результат: AC-3 — 5 passed и AC-4 — 5 passed с подтверждённо активным стабом, хеши планки прежние. Для AC-1/2 уже получено 2 passed, 4 subtests passed. Это валидация тестов, не готовность реализации.
