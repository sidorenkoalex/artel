---
task: 01MA77JZ0GBENMPP6R9GHVJHM2
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Допуск окружения транспорта публикации

## Подход
Закрыть R1-F1 целиком для команд транспорта из окружения процесса Git. Общий допуск `_publication_destination` проверяет окружение, которое формирует `gitcmd.pult_env`, до удалённых чтений и отправок. Переопределённые SSH/proxy-команды и путь исполняемых помощников не доказывают назначение по URL и вызывают безопасный отказ. Значения переменных не исполняются и не выводятся. Прежние проверки config/URL сохраняются.

## Шаги
1. Дополнить общий допуск окружением транспорта в github_adapter.py, сохранив общий git-слой и старые маршруты.
2. Проверить разовыми изолированными опытами GIT_SSH_COMMAND, GIT_SSH, GIT_PROXY_COMMAND, GIT_EXEC_PATH, документы, повтор подтверждения и запись published_before; положительный контроль обычной отправки.
3. Выполнить тесты затронутых модулей и штатный plank-run, регенерировать карту, разметить R1-F1 и проверить артефакты guard.

## Покрытие требований
| Требование | Шаг |
|---|---|
| 1 — публикация H1 перед CI | 1, 2, 3 |
| 2 — допустимое фактическое назначение | 1, 2 |
| 3 — подтверждение той же версии и документов | 1, 2, 3 |
| 4 — причина и повтор | 2, 3; существующая подсказка |
| 5 — сохранение области и предшествующих проверок | 1, 3 |
| 6 — изолированные опыты | 2, 3 |

## Влияние на систему
Начальная версия кода 53dba9b7d529139e332c5e875070bf1d3fe1e874, база 3716b67587e8b728126df41d800467803440d8f8. Команда show подтвердила in_dev и свою ветку перед записью. Изменяются github_adapter.py и генерируемая карта. Общая политика gitcmd, права accept-red и прежние маршруты не меняются; все потребители общего допуска получают отказ при недоказанном транспорте. Откат — revert коммита шага.

Тесты, помощники и лок не меняются, новых постоянных проверок нет: по SPEC и REVIEW повторное покрытие не заказывается. Лок e8a27cd5898524aa8c97909d20819211f05c34ea сохраняется целиком по ANSWER-2. Отдельная выписка состава для дополнительных правок не требуется. Разовые опыты используют существующую фикстуру без её изменения.

## Расширение зон
Пути: orchestrator/pull.py

Сохраняется мандат ANSWER-2 на запись происхождения H1; в текущем шаге pull.py не меняется. Его общий допуск перед чтением published_before получает проверку окружения.

| Изменение | Сохраняемое свойство | Проверка |
|---|---|---|
| Свидетельство происхождения H1 предыдущих шагов | Не заменяет прохождение планки и подтверждение всей цепочки | Закреплённые AC-4/AC-5/AC-6 |
| Общий допуск назначения | Перенаправленный транспорт не подтверждает published_before | Разовый опыт до prepare |

## Риски
Добросовестное переопределение команды также вызывает отказ: его фактическое назначение не устанавливается URL. Проверка наличия охватывает и пустые переменные, не выдавая их за отсутствие. Обычный транспорт без переопределений должен сохранить успешную публикацию.

## Предложения системе
- Повтор R1-F1: config/get-url не описывают окружение запуска транспорта. Проверять весь источник команд чтения и отправки вместе; значения окружения не включать в диагностику.

## Результат проверки
Исполнитель — разработчик. Сдаётся дерево поверх 53dba9b7d529139e332c5e875070bf1d3fe1e874: пять добавленных строк github_adapter.py и метка карты. Реализация после начала проверок не менялась. Тесты и помощники не правились; собственных новых постоянных тестов и их мутаций нет. Полный набор не запускался, merge и настоящая публикация не выполнялись.

`python3 -m pytest tests/test_acceptance_branch_publication.py tests/test_acceptance.py tests/test_github_adapter.py tests/test_approve_acceptance_full_suite.py tests/test_pull.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short` — **149 passed, 6 subtests passed in 41.36s**, exit 0.

`python3 scripts/codebase_map.py` — exit 0; `git diff --check` — без находок. `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA77JZ0GBENMPP6R9GHVJHM2` — **38 passed**, exit 0; итог Пульта 74.91 s, pytest 75.34 s. Выкладка и уборка штатные. После прогона git status показывает только github_adapter.py и карту.

### Разовые опыты R1-F1
Две inline-команды `python3 -`, пределы 240 и 120 s через signal.alarm; каждый Git-процесс ограничен 10 s существующей фикстурой. Использованы contextmanager(real_git.__wrapped__), MonkeyPatch.context и publication_stand.__wrapped__. Настоящие Git, сбор фактов, решения, публикация и подтверждение; внешние CI и исполнение вложенной планки — штатные дублёры фикстуры. Все контексты убраны, обе команды exit 0. Сеть и сокеты не использовались.

Первый опыт: временные A/B содержат одинаковую H0, prepare создаёт подтверждённую H1. Запись проекта и URL origin указывают ssh://fixture.invalid/<A>. Исполняемый локальный SSH-дублёр перенаправил бы upload-pack/receive-pack в B; маркер его исполнения отсутствует после всех вызовов. Проверены GIT_SSH_COMMAND, GIT_SSH, GIT_PROXY_COMMAND, GIT_EXEC_PATH и пустой GIT_SSH_COMMAND. В каждом случае suite возвращает NOT_STARTED с задачей, H1, причиной назначения и повтором approve в выводе/журнале; прямой confirm также отказывает. Отправок, remote-read, proof/job ноль; полные карты refs локального репозитория/A/B и строка задачи неизменны. Полные карты, трассы и журнал сохранены в dev3-examples.log.

Отдельный вариант того же опыта: ссылка документов хранится в отдельном bare-репозитории, в A она удалена перед снимком, документы ожидают отправки. При GIT_SSH_COMMAND общий допуск отказывает до любых отправок, включая документы; карта отдельного репозитория документов также неизменна. Это консервативный общий отказ окружения, а не утверждение об отдельном окружении для каждой ссылки.

Положительный контроль снимает переопределения, восстанавливает обычный file origin A и использует штатный репозиторий документов. Результат GREEN, две отправки — документы, затем код; job(H1,H1) после отправок. Точная карта A меняется только добавлением своей ссылки документов и H0→H1 своей ветки; B неизменен. Локально меняется только ссылка отслеживания origin своей ветки; собственная H1, main и документы неизменны. Строка задачи остаётся acceptance: опыты вызывают suite, переход FSM держат закреплённые сценарии.

Второй опыт задаёт GIT_SSH_COMMAND до prepare. Штатная подтяжка создаёт новую H1 и отдельную запись происхождения с правильными родителями, но published_before остаётся пустым. На origin остаётся H0, его полная карта неизменна; remote-read/push/proof/job ноль. Наличие команды не выдаётся за подтверждённую удалённую границу. Трасса, головы, запись, результат prepare и журнал сохранены в dev3-pull-env.log.

### Версия и свидетельства


| Файл | SHA256 |
|---|---|
| [github_adapter.py](/Users/al.sidorenko/projects/artel/.artel/projects/artel/worktrees/01MA77JZ0GBENMPP6R9GHVJHM2/orchestrator/github_adapter.py) | `2fdcb880a3767279b0f713d1a8f75ffbd153d5a6f14a4a5b483f70b3b21efc8b` |
| [test_acceptance_branch_publication.py](/Users/al.sidorenko/projects/artel/.artel/projects/artel/worktrees/01MA77JZ0GBENMPP6R9GHVJHM2/tests/test_acceptance_branch_publication.py) | `138ee42c5ea3f6bf512874070cdaac9fa84f60eded14f9f9eaab57c96c53ed4a` |
| [test_ac6_publication_examples.py](/Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA77JZ0GBENMPP6R9GHVJHM2/acceptance_tests/test_ac6_publication_examples.py) | `138292044966553e73f5fa3357693c25fa7f29101b3fa6a686b9bffa9cbcc2d8` |
| [01MA77JZ0GBENMPP6R9GHVJHM2-dev3-unit.log](/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA77JZ0GBENMPP6R9GHVJHM2-dev3-unit.log) | `b09622ef07b3365a7759a8d3e38929a7f751e6c9a3eb871bb3faf79d6fe7496c` |
| [01MA77JZ0GBENMPP6R9GHVJHM2-dev3-examples.log](/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA77JZ0GBENMPP6R9GHVJHM2-dev3-examples.log) | `89e0d9c877581598a96cc11983dbde2658ee40fa8658b02d5b6833199ff023bc` |
| [01MA77JZ0GBENMPP6R9GHVJHM2-dev3-pull-env.log](/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA77JZ0GBENMPP6R9GHVJHM2-dev3-pull-env.log) | `193cb8342acf6b429c3fb8c8e71615b4ce5de0ac09b5a334b49667721cf1fd43` |
| [01MA77JZ0GBENMPP6R9GHVJHM2-dev3-plank.log](/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA77JZ0GBENMPP6R9GHVJHM2-dev3-plank.log) | `f3f4d88046400a01307287682cc6b058a91a75039a1ee5791ecd3585bd4c758c` |

R1-F1 размечен fixed в реестре REVIEW; accepted может поставить только ревьювер. Код оставлен незакоммиченным для штатного автокоммита Пульта.

Итоговая проверка PLAN ready и REVIEW fixed: `python3 scripts/guard.py <каталог документов>/PLAN.md <каталог документов>/REVIEW.md` — `GUARD: ок (2 файлов)`, exit 0. `git diff --check` — без находок.
