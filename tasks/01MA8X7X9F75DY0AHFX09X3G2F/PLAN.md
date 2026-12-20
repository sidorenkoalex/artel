---
task: 01MA8X7X9F75DY0AHFX09X3G2F
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Раздельный учёт тарифных начислений и факта CLI до планки

## Подход

Сохранить `rounds.count` и прежнюю CLI-статистику. Добавить чистое чтение записанной тарифной цены KNOWN/PARTIAL в `spend.py`, отдельный подсчёт известных частей и покрытия в `rounds.py`, представление в `report.py`. Денежные тарифные значения складывать как Decimal; отсутствующее измерение хранить отдельно от нуля. Источник доказывается маркером журнала, цена читается только из основного поля начисления, без пересчёта по токенам или каталогу.

В таблице сохранить CLI-столбец и добавить тарифную пару с пояснениями каждой половины. Статистика тарифов считается по суммам задач с измерением; у каждой половины свои n, число неполных и исключённых задач. Публичная `rounds_html` и прежний `_rounds_html` ведут в одно представление, используемое готовым отчётом.

## Шаги

1. Добавить чтение тарифной цены и независимый подсчёт покрытия по ролям, сохранив пишущие ветви и `rounds.count`.
2. Подключить отдельные пары и статистику известных частей к таблице отчёта; пояснить точность, окно, неполноту и отсутствие измерения.
3. Прогнать закреплённые проверки и тесты затронутых модулей, обновить карту кода и проверить PLAN через guard.

Шаги 1–3 выполнены. Недоступный в среде роли опыт подтверждён Оператором в ANSWER-2 на том же содержимом дерева. Эскалация закрыта; реализация и закреплённые тесты при возврате не менялись.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1: прежняя CLI-пара и источник | 1, 2, 3 |
| 2: записанные KNOWN/PARTIAL, без finished и дедупликации сумм | 1, 3 |
| 3: точность и различение неполных измерений | 1, 2, 3 |
| 4: статистика известных частей по задачам | 2, 3 |
| 5: прежние окно, проекты и прочие показатели | 1, 2, 3 |
| 6: изолированные малые проверки и неизменность прежних тестов | 3 |

## Влияние на систему

БД сверена командой `artel.py show 01MA8X7X9F75DY0AHFX09X3G2F`: задача in_dev, ветка и проект соответствуют миссии. Исходный HEAD `02d4202606a76e014c8db6289fa1237d1154ec74`, база SPEC `4e0f3b6c2a8e04369a7adcab640df477e942623a`; рабочее дерево чистое. REVIEW отсутствует.

Меняется только чтение переданных строк и HTML блока. Роль Оператора получает явно подписанную прежнюю CLI-пару и отдельную тарифную пару вместо единственного денежного столбца. Контракт задан требованиями 1–6 SPEC и ANSWER-1; команды и инструкции ролей не меняются. Входы `tasks`/`steps`, окно по `created_at`, группировка проектов и маршрут команды report сохраняются. Начисление spent_usd, писатели KNOWN/PARTIAL, калибровка, пороги и гейты не меняются. Откат — revert изменения кода и карты.

Дополнительных правок тестов нет: свойства AC-1–3 уже покрыты закреплёнными методами `MetricsHtmlTest.test_ac1_rounds_tariff_sources_and_repeated_completion`, `test_ac2_rounds_tariff_zero_missing_and_partial_history`, `test_ac3_rounds_tariff_statistics_use_measured_task_populations` в `tests/test_report.py`. Дубликаты не добавляются. Сохранённые свойства проверяются существующими файлами из AC-5. Разовые свидетельства подключения AC-4 и совместимости AC-5 переданы Оператором в ANSWER-2; приёмка отдельно сверяет итоговый SHA. Зелёные малые тесты не заменяют эти свидетельства.

## Риски

Деньги в хвосте повреждённой записи не должны становиться ценой; PARTIAL с причиной обрыва должна читаться полностью. Ноль, отсутствующая цена и частичная цена различаются до суммирования. Общая пометка частичности не должна переносить сбой developer на половину «до планки».

## Предложения системе

В PATH шага отсутствует `cat` (два чтения завершились command not found); для чтения достаточно доступного `sed`. Стоит согласовать перечень базовых утилит с окружением роли.

Выборочный прогон пяти модулей: `test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold` падает из-за предупреждений runner о недоступных kern.maxprocperuid и `/bin/ps` (Operation not permitted), а не предупреждения бюджета. Остальные 179 тестов и 508 subtests прошли. Требуется изоляция проверки предупреждения бюджета от диагностики процессов либо подтверждение этого теста Оператором в разрешённой среде; тест и ограничения роли не изменяются.

`plank-run <id>` без имени файла сообщает «планки нет» для задачи с закреплёнными методами и manual-маркерами; штатный `plank-run <id> tests/test_report.py` успешно проверяет их. Предложение: подсказка отказа должна называть доступные долгоживущие файлы задачи.

## Проверки

Ниже сохранены результаты первого шага. Актуальное подтверждение того же содержимого и закрытие ограничения среды приведены в разделе «Закрытие эскалации по ANSWER-2».

Проверено незакоммиченное дерево на HEAD `02d4202606a76e014c8db6289fa1237d1154ec74` в worktree задачи. Python 3.13.12 из `.artel/venv`, macOS, pytest 9.1.1, pytest-timeout 2.4.0; песочница workspace-write, подтверждения запрещены. Приложений PLAN нет. Полный набор не запускался.

1. `python3 -m pytest tests/test_report.py tests/test_rounds.py tests/test_01m59dp2gv3san54m562cqy42r_rounds.py tests/test_step_cost.py tests/test_token_rate_divergence.py -q -p no:cacheprovider -p timeout -o timeout=120` — **1 failed, 179 passed, 508 subtests passed in 9.08s**, exit 1. Единственное падение — `tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold`, строка 857. Предел каждого теста — 120 секунд; процесс завершился штатно. Новые AC-1–3 и исторические проверки CLI, окна, порогов, итогов, проектов прошли.
2. `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8X7X9F75DY0AHFX09X3G2F` — отказ до pytest: в зафиксированном источнике нет `test_*.py`; только manual-маркеры и перечни долгоживущих методов. Затем штатный адресный маршрут: `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8X7X9F75DY0AHFX09X3G2F tests/test_report.py` — **77 passed**, exit 0, timeout 120 секунд. Прогон долгоживущего файла без ручной выкладки планки; команда завершилась штатно.
3. `python3 scripts/codebase_map.py` — exit 0; карта обновлена. `git diff --check` — exit 0. В diff только `orchestrator/spend.py`, `orchestrator/rounds.py`, `orchestrator/report.py`, `docs/codebase-map.md`; тесты не менялись.
4. `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA8X7X9F75DY0AHFX09X3G2F/PLAN.md` — `GUARD: ок (1 файлов)`, exit 0.

Диагностика единственного падения (копия stdout; отдельного файла stdout выборочного запуска нет):

```text
tests/test_step_cost.py:857: AssertionError
self.assertNotIn("ВНИМАНИЕ", out)
ВНИМАНИЕ: kern.maxprocperuid не прочитан — предел процессов шага 3000 посчитан от значения по умолчанию 4000
ВНИМАНИЕ: счёт процессов пользователя недоступен: [Errno 1] Operation not permitted: '/bin/ps' — шаг идёт с пределом 3000 без сверки запаса
developer завершил (rc=0, стоимость $0.6900)
```

SHA256 сдаваемых файлов и незакоммиченного diff:

| Объект | SHA256 |
|---|---|
| orchestrator/spend.py | a4c0e6c34281bc568414f69489215da9a0aae724fcc1f96122e7a54cc00ab255 |
| orchestrator/rounds.py | 46b7738682ac47021896d75a5bec45ca88b4c349e758a5a45ac6208a6fb6aa71 |
| orchestrator/report.py | 4eed4b646ac49960660d26d411244a8486cde1193072d0c6714d70d2735d6182 |
| docs/codebase-map.md | 9edb58835779518c7ed0d104cc19f43bbf9fe137080b71ff0b864d58b44cdc5f |
| git diff --binary от HEAD | 90b62a434adde8d5294d620d1010535b4fcff555b470e6f42db80e3ce1de31a9 |
| tests/test_report.py (не изменён) | a7638e999e106f4a5cc04f0d1ff39637a73b0b0ca14d10150b897188221aef0c |
| acceptance_tests/markers.py | fcfcdf2a3ae7e000330904cce17501cfd3f8594bba7f10525e4b35d5e631c59a |
| acceptance_tests/long_lived.sha256.txt (пуст) | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| acceptance_tests/long_lived_functions.sha256.txt | 11d274a74803e5f5082da52ac85b9e5279828637e40c80e0bc0fe0918b81b985 |

Перечень функций содержит ровно три метода MetricsHtmlTest, названных в разделе «Влияние на систему». Дополнительных проверок разработчик не добавлял, закреплённые проверки не редактировал; отдельная выписка SHA лока для правки тестов не запрашивалась, поскольку таких правок нет.

## Закрытие эскалации по ANSWER-2

20.12.2026 повторно сверена карточка через `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py show 01MA8X7X9F75DY0AHFX09X3G2F`: состояние in_dev, проект artel, ветка соответствует миссии; REVIEW отсутствует. Текущий HEAD `aa5551db2cded505a6ee2da284685f4db19f262f`, дерево `845b99e7d0f9c78408a9be6827f647630434f6b9`; `git status --short` пуст. Реализация прошлого шага сохранена штатным коммитом пульта.

Все восемь SHA256 файлов из таблицы выше совпали. SHA256 `git diff --binary 02d4202606a76e014c8db6289fa1237d1154ec74` равен прежнему `90b62a434adde8d5294d620d1010535b4fcff555b470e6f42db80e3ce1de31a9`. Это точное содержимое, проверенное Оператором в ANSWER-2; лок по его свидетельству `c2c1fb8e78d2c016f9c8b00f6dd735735f332233`. Приложений нет. В этом шаге меняются только PLAN.md и собственная NOTE-developer.md в каталоге документов задачи.

ANSWER-2 подтверждает следующие результаты вне ограниченной среды роли, без изменения привилегий роли, тестов и ограничений runner:

- `python3 -m pytest tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold -q -p no:cacheprovider -p timeout -o timeout=120` — **1 passed in 0.78s**, предупреждения нет. `/bin/ps` доступен, `sysctl kern.maxprocperuid = 4000`. Причина эскалации снята.
- `python3 -m pytest tests/test_report.py tests/test_rounds.py tests/test_01m59dp2gv3san54m562cqy42r_rounds.py tests/test_step_cost.py tests/test_token_rate_divergence.py -q -p no:cacheprovider -p timeout -o timeout=120` — **180 passed, 508 subtests passed in 5.64s**. Сверены CLI, алерты, окно, метрики, калибровка, начисление и границы диффа (AC-5).
- AC-4: реальная `cmd_report` с изолированной БД и синтетическими T801–T803, подменами `store.db` и `token_rate_divergence` — **1 passed**. Готовый HTML содержит тот же блок, что публичная `rounds_html`: CLI $0.75 / $2.00, тариф $1.3456 / $3.3456, частичность, различение нуля и отсутствия измерения, n=2 / 2 и пояснения точности/охвата. Входы и команда опыта приведены в ANSWER-2.

Повтор подтверждённого отказа среды и повторные прогоны неизменной реализации не выполнялись. Код, карта и тесты не редактировались; регенерация карты в этом шаге не требуется. PLAN переведён в ready по фактам ANSWER-2 и сверке текущего дерева. Мерж не выполнялся.

Проверки текущего шага: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA8X7X9F75DY0AHFX09X3G2F/PLAN.md` — `GUARD: ок (1 файлов)`, exit 0; `git diff --check` — exit 0; рабочая копия кода остаётся чистой.
