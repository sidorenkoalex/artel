---
task: 01MA71W2DY0QB6AX8F1D654HT0
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-9: ответ Оператора

## Ответы

Вариант А для R4-F1 только в обозначенных границах PLAN. Запрос до правки по SPEC строка 100 разрешён в пределах двух дополнительных производственных модулей, исключительно передача уже успешно прочитанного слоя назначения на одну попытку и его использование существующим правилом выбора роли. Никакого изменения модели, приоритетов, предзапусковых проверок, состава набора, допуска, отказов, API для прежних вызовов, запуска/остановки, тарифа, истории, бюджетов или защитных механизмов. Не вводить глобальный кэш и второй алгоритм выбора, не переопределять provider ролей в конфигурации, не менять поставщиков. Без изменения тестов и закрепления. Соблюдать ANSWER-6, ANSWER-7 с поправкой ANSWER-8. Матрица отдельного опыта обязательна на новом комплекте до приёмки. Любая новая несовместимость требует остановки с точным контрпримером.
Расширение зон разрешено: orchestrator/models.py, orchestrator/roles.py

Сначала внести в PLAN.md раздел «## Расширение зон» с отдельной строкой «Пути: orchestrator/models.py, orchestrator/roles.py» и обоснованием, сохранить раздел при сдаче. Действовать штатно в пределах мандата.
Сохранить подменяемый вызов resolve_task_role(role, task) в runner без новых обязательных аргументов или его обхода, не читать слой раньше прежних проверок состава набора и model_tier. Не терять запасной путь for_role при RolesError и имя роли в UnknownProviderError. Изолированные различающие опыты в строках «не покрыто» обязательны отдельно, это условия приёмки исправления. В AC-3/4 подменены источники назначения и окружения, их прохождение само по себе не доказывает выполнение этих условий.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| orchestrator/roles.py — вход для прочитанного слоя | orchestrator/roles.py:98–109 — проверка существования роли до назначения | Да | tests/test_canary_sets.py:300 | ок |
| Источник назначения | orchestrator/roles.py:137–149 — приоритет role_providers и role_models, прежний fallback при отсутствии слоя | Да | tests/test_canary_sets.py:256, tests/test_canary_sets.py:264, tests/test_canary_sets.py:273, tests/test_canary_sets.py:281 | ок |
| Карта ролей | orchestrator/roles.py:98–109 — значение, умолчание, именованные отказы | Да | tests/test_providers.py:139, tests/test_providers.py:147 | ок |
| Прежнее поведение for_role | orchestrator/providers/__init__.py:74–102 — запасной провайдер при RolesError | Да | tests/test_providers.py:156, tests/test_providers.py:164 | ок |
| Ошибка поставщика | orchestrator/providers/__init__.py:74–102 — имя роли при UnknownProviderError | Да | не покрыто | ок при условии: отдельно проверить на пути попытки отказ на неизвестном назначении и сохранность имени роли |
| orchestrator/models.py — слой одной попытки | orchestrator/models.py:599,1498 — прежнее разрешение модели роли и яруса | Да | tests/test_01m3pymq6n4scaj9wwttkh6xng_role_models.py:136, tests/test_01m3pymq6n4scaj9wwttkh6xng_role_models.py:159, tests/test_01m3pymq6n4scaj9wwttkh6xng_role_models.py:185 | ок |
| Источник модели на сбое | orchestrator/models.py:1504–1512 — устраняемый риск потери source при втором чтении после успешного разрешения модели | Да | не покрыто | ок при условии: разово проверить отказ повторного чтения для source и неизменную классификацию role_models и яруса |
| Совместимость вызовов | orchestrator/runner.py:1675–1678 — исходный ModelsError, вызов resolve_task_role(role, task), поля TaskModel | Да | не покрыто | ок при условии: проверить прежний двухаргументный вызов, четыре позиционных поля TaskModel (models.py:1349) и первичную ошибку, сохранить прежние отказы |
| Успешный выбор на ярусе | orchestrator/runner.py:1793 — назначение роли независимо от провайдера модели каталога | Да | не покрыто | ок при условии: разовая проверка R3-F1 и ANSWER-6 в двух направлениях с разовым отказом и без него на реальном разрешении и дублёре запуска |
| Явный набор | orchestrator/models.py:1559–1594 — модель, источник и CLI из набора | Да | tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py:382, tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py:448, tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py:606 | ок |
| Отказ набора | orchestrator/models.py:1559–1594 — запрет недопустимого исполнения и нечитаемого состава | Да | tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py:479, tests/test_task_model_set_units.py:33 | ок |
| Отозванная пара | orchestrator/models.py:1559–1594 — переход к боевому назначению с записью | Да | tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py:553 | ок |
| Среда процесса | orchestrator/runner.py:1341,1879,1811 — согласованность провайдерного окружения и команды | Да | не покрыто | ок при условии: отдельно подтвердить источник provider.environment, вызов в runner.py:2008–2009 и переданное процессу окружение при входах ANSWER-4, ANSWER-6, ANSWER-7 на базе и после, реальные внешние CLI не вызывать |
| Телеметрия попытки | orchestrator/runner.py:1929,2269 и SPEC требование 1 — пара событий при успешной попытке заданного исполнителя | Да | tests/test_runner_cli_journal.py:212, tests/test_runner_cli_journal.py:248 | ок |
| Версия своего CLI | orchestrator/agent_log.py:50,69,114 и SPEC требование 2 — ограниченный запрос, раздельный кэш, отказ без утечки | Да | tests/test_runner_cli_journal.py:66, tests/test_runner_cli_journal.py:80, tests/test_runner_cli_journal.py:128 | ок |
| Чтение прежних строк | SPEC требование 3 — работа старых читателей | Да | не покрыто | ок при условии: повторить AC-5 неизменённым plank-run test_ac5_legacy_journal.py, все 12 целей из AC-5 строк 89,122,164 закрепления 89e35ae4 |
| Тариф | orchestrator/models.py:680 — каталог, локальная цена и тариф набора | Да | tests/test_model_tariffs.py:149, tests/test_model_tariffs.py:162, tests/test_01m3ychs4f08vtv6xx10vf92h3_task_model_set.py:413 | ок |
| Учёт попытки | SPEC требование 3 — стоимость и порог программы | Да | tests/test_runner_role_model.py:216, tests/test_runner_role_model.py:242, tests/test_runner_role_model.py:266 | ок |
| Неуспешная попытка | SPEC:16,25–27 — прежние условия событий на ошибке, таймауте и пропуске | Да | не покрыто | ок при условии: разовая проверка прежних событий без новых finished на этих входах, старт до запуска |
| Предполёт | orchestrator/runner.py:586–590,625–628 — требования к провайдеру на входе | Да | tests/test_providers.py:529, tests/test_01m3yxyax5pw9bm67mb4gk85d1_step_provider_preflight.py:339, tests/test_01m3yxyax5pw9bm67mb4gk85d1_step_provider_preflight.py:361, tests/test_01m3yxyax5pw9bm67mb4gk85d1_step_provider_preflight.py:417 | ок |
