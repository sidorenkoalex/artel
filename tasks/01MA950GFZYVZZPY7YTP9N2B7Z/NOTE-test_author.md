## Выяснено
Статус: escalate. Тесты написаны, но обязательная валидация стаба разовых AC-3/4 не завершена. Маркер эскалации — acceptance_tests/markers.py. Производственный код и старые проверки не изменены.
Карточка пульта подтверждена: tests_writing. HEAD и база SPEC: 81404c02a247e427d0c1f9d53c587993d31879d3. Первое написание планки; существующие методы не изменяются. AC-1/2 — по одному методу существующих OutputPumpTest/CmdRunLoggingTest, по два входа; AC-3 — отдельный зелёный разовый файл, AC-4 — отдельный красный.
Уточнение Оператора для AC-2 учтено: PLAN создаётся в имитаторе spawn_agent для каждого входа, сравниваются приращения журнала и spent_usd.

## Не сработало
Валидация через PYTEST_PLUGINS успешна для прямого pytest AC-1/2 (2 passed, 4 subtests passed), но plank-run не наследует эти переменные: acceptance._report_env → _own_env строит чистое окружение. Повтор AC-4 остался на базе (5 AssertionError); это НЕ результат стаба. Зелень повторного AC-3 также относится к базе. Временная подстановка стаба в производственный исходник рассматривалась, но НЕ выполнялась: миссия запрещает правку остального кода. Чистое окружение пульта не обходилось.
Расширенный прогон трёх классов модуля: 1 failed, 24 passed, 2 deselected. Существующий CmdRunLoggingTest.test_log_path_printed_at_start (теперь tests/test_agent_log.py:730) ожидает путь лога в первой строке, а первая строка — «ВНИМАНИЕ: kern.maxprocperuid не прочитан — предел процессов шага 3000 посчитан от значения по умолчанию 4000». Этот метод не изменён и не назван среди обязательных свидетельств AC-3. Это наблюдение среды, не доказательство поломки main. По правилу остановки при проблеме вне полномочий роль прекратила дальнейшие опыты; старый тест и диагностика не менялись.

## Где остановился
База: AC-1/2 дают четыре провала подвариантов AssertionError на недостигнутом EOF; AC-3 через plank-run — 5 passed; AC-4 через plank-run — 5 AssertionError (write-first вместо late-*). Preflight до эскалации — все шесть проверок пройдены. Все новые Python-файлы разобраны ast.parse(feature_version=(3, 11)); карта перегенерирована штатным scripts/codebase_map.py. Не выполнены: зелёный стаб AC-3/4 и отдельные проверки tests/test_step_cost.py из SPEC. Коммитов роли нет.
Финальная предпроверка после маркера — все шесть проверок пройдены (эскалацию читает переход отдельно). git diff --check чист. После исключения двух новых методов tests/test_agent_log.py побайтно совпадает с HEAD; производственный исходник не менялся. Исполняемый временный стаб и его pyc удалены, сохранён только текст приложения.

## Предложения системе
Для обязательной валидации зелёным стабом отдельной команды пульта в доступном интерфейсе нет; внешний pytest-плагин не проходит чистое окружение plank-run. Предложение: штатный режим проверки черновика временным стабом с сохранением хешей и результата. Стаб был временным pytest-плагином вне репозитория; его текст сохранён как неисполняемое приложение acceptance_tests/validation_stub.txt.
Отказ tests/test_agent_log.py::CmdRunLoggingTest::test_log_path_printed_at_start в ограниченной среде: предупреждение kern.maxprocperuid меняет первую строку. Предложение: отдельно проверить воспроизводимость в среде полного набора и определить владельца стабилизации окружения, без ослабления старой проверки в этой задаче.

## Чего не хватило
Не хватило штатного маршрута зелёного стаба при одновременно обязательном plank-run, чистом окружении раннера и запрете роли менять производственный код.

## Эскалация

**Вопросы**
1. Как провести недостающий опыт AC-3/4? Вариант А: Оператор исполняет точную текущую планку с приложенным стабом в изолированном дереве и возвращает свидетельство через ANSWER. Вариант Б: Оператор задаёт разрешённый маршрут временного стаба для роли. По умолчанию — остановка, без изменения исходника и без обхода чистого окружения. Успех стаба AC-1/2 не подтверждает AC-3/4.
2. Как трактовать отказ старого test_log_path_printed_at_start от предупреждения среды? Вариант А: отдельная операторская диагностика в штатной среде полного набора с передачей результата. Вариант Б: отдельная задача владельцу проверки/окружения. По умолчанию — сохранить свидетельство, не менять исторический метод.

**Блокирует**: завершение обязательной валидации планки перед фиксацией. Существующие тесты и готовый черновик не откатывались.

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
