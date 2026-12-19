---
task: 01MA77JZ0GBENMPP6R9GHVJHM2
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Публикация проверенной головы перед CI ручной приёмки

## Подход
Ручная приёмка собственной неканареечной задачи artel ci/both получает отдельные чистые решения допуска и подтверждения. Сбор фактов до отправки проверяет всю исходящую цепочку, источник, фактические назначения кода и документов. Перед proof/job и после ответа сверяется одна версия. Обязательная планка текущей головы восполняется на повторе; Fresh не доказывает её прохождение. ANSWER-2 снимает прежний Q1: происхождение нового merge подтверждает отдельная запись pull.evaluate, независимая от commit_author.

## Шаги
1. Записать происхождение реально созданной версии после обычной подтяжки и штатного авторазрешения до планки; связать задачу, ветку, родителей и результат.
2. В github_adapter.py реализовать AC-1/AC-2, сбор подтверждений всей цепочки, проверку адресов и ограниченную отправку с наблюдением origin.
3. В acceptance.py подключить публикацию перед обоими запросами CI после локальных проверок, восстановление планки и AC-3; в fsm.py сохранить конкретное условие повтора.
4. Исполнить закреплённые тесты AC-1–AC-5, plank-run AC-6 и тесты затронутых модулей. Регенерировать карту, проверить PLAN guard.

## Покрытие требований
| Требование | Шаг |
|---|---|
| 1 | 1, 2, 3, 4 |
| 2 | 1, 2, 4 |
| 3 | 2, 3, 4 |
| 4 | 3, 4 |
| 5 | 1, 3, 4 |
| 6 | 4 |

## Влияние на систему
Меняются четыре разрешённых модуля и генерируемая карта. Прежний ensure_head_in_origin и общая политика git сохраняются. Отказы публикации остаются недоказанным результатом, недоступным для --accept-red; доказанная краснота сохраняет прежнюю обработку. Сохраняются manual, фиксация, зоны, планка, применимость и доказательство PLAN, локальная часть both. Откат — revert реализации.
HEAD начала: 6e5dde499f025848b9df6fc00299144ec6d19247; show подтвердил in_dev. REVIEW отсутствует в брифе. Закреплённое покрытие test_author используется без дополнительных тестов и правок; ANSWER-2 сохраняет лок e8a27cd5898524aa8c97909d20819211f05c34ea целиком и запрещает новые тестовые файлы. Отрицательный контроль постороннего дерева при тех же родителях выполняет Оператор на приёмке по ANSWER-2.

## Расширение зон
Пути: orchestrator/pull.py

Основание: ANSWER-2, узкий мандат записи происхождения для acceptance artel ci/both. Без записи прямой pull.evaluate и повтор после прерывания не имеют положительного доказательства создания H1.

| Изменение | Сохраняемое свойство | Покрытие |
|---|---|---|
| Отдельная запись после успешного merge и авторазрешения | journal_pult_commit и его условность неизменны; Fresh/конфликт/прежняя голова не регистрируются | AC-4; test_ac11_pult_commit_journal_record |
| Проверка родителей и цепочки на повторе | H1 не подтверждает U/WIP, планку или назначение | AC-5, AC-6 |

## Риски
Смена головы, неизвестный origin, перенаправление адресов и добавочные refs требуют отказа до отправки/CI. Успех push не подтверждает удалённый SHA или документы.

## Предложения системе
Прежнее наблюдение: положительный стаб test_author не сверял происхождение дерева merge. ANSWER-2 определил устойчивое свидетельство создания; отрицательный контроль закреплён за Оператором.

## Результат проверки
Реализованы все шаги, исходный Q1 закрыт кодом по ANSWER-2. Запись происхождения расположена после общей точки успешного обычного merge/авторазрешения, перед планкой. Она проверяет новый переход reflog своей ветки, родителей и фактическую голову. Fresh, прежняя голова и отказ записи не дают свидетельства. Проверка каждого исходящего коммита не разрешает U под фиксированной вершиной; WIP перед подтяжкой не получает доверия от его автоматической фиксации.

Публикация проверяет все fetch/push-адреса кода и документов, свою ветку и явный SHA. Отправка ограничена полным refspec без force, mirror, followTags и подмодулей. До proof/job восполняется планка текущего дерева с приложениями; после ответов и локальной части приёмки повторяется подтверждение головы, документов и назначения. Неизвестный результат остаётся NOT_STARTED, доказанная краснота сохраняет --accept-red. Предыдущий ensure_head_in_origin и gitcmd.journal_pult_commit не изменены.

Проверки:
- `python3 -m pytest tests/test_acceptance_branch_publication.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short`: 76 passed in 38.57s (первая реализация).
- `python3 -m pytest tests/test_acceptance_branch_publication.py tests/test_acceptance.py tests/test_approve_acceptance_full_suite.py tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short`: 149 passed, 6 subtests passed in 57.38s; после добавления финального подтверждения, до последних уточнений текста подсказок. [Полный вывод](/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA77JZ0GBENMPP6R9GHVJHM2-developer-targeted.log).
- Финальное дерево: `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA77JZ0GBENMPP6R9GHVJHM2`: 38 passed in 78.07s, exit 0. [Полный вывод и 47 свидетельств](/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA77JZ0GBENMPP6R9GHVJHM2-developer-plank.log). SHA256 лога: `998759b39dfd7340c03c399ba0982f8a0dd30ad77cb609505d12b31df46cae48`. Все три хеша модулей в каждом свидетельстве совпадают с сдаваемыми файлами; pull.py идентифицирован отдельно ниже.
- `python3 -m pytest tests/test_github_adapter.py tests/test_acceptance.py tests/test_pull.py tests/test_approve_acceptance_full_suite.py tests/test_01m5xzskk8gzteca2kwafhe029_ci_full_suite.py tests/test_01m6trky1a41qszmcxy9tkyxg7_ci_result.py tests/test_01m8y3amyesvf3jk1ak4kx18kq_ci_appendix_tree.py tests/test_01m5wdb7jy0vjghvkcaba2qc5t_rewrite_flow.py -p no:cacheprovider -p timeout -o timeout=120 -q --tb=short`: 217 passed, 6 subtests passed in 597.00s. Прогон начат до финального подтверждения за локальной частью; последующий адресный прогон и финальная планка описаны выше. [Полный вывод](/Users/al.sidorenko/projects/artel/.artel/logs/suite-run/01MA77JZ0GBENMPP6R9GHVJHM2-developer-compat.log).
- `python3 scripts/codebase_map.py` выполнен; `git diff --check` без находок. `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA77JZ0GBENMPP6R9GHVJHM2/PLAN.md` после ready: exit 0, `GUARD: ок (1 файлов)`.

Полный набор не запускался. Новых тестов и правок тестов нет по ANSWER-2: 73 малых варианта AC-1–AC-3 и три исполнения двух сценариев AC-4/AC-5 уже принадлежат test_author. Мутационная проверка собственного теста неприменима — собственных добавленных тестов нет. Контроль постороннего дерева merge из ANSWER-2 остаётся проверкой Оператора при приёмке; он не выдаётся за выполненный здесь опыт.

HEAD: `6e5dde499f025848b9df6fc00299144ec6d19247`; merge-base с main на проверке: `0692a011958d9cd30e5ecb3bac05c6e8f9cbebd4`. База test_author из брифа: `e16e6b93890232445dfe10632b5c9958356c7b18`. Лок `e8a27cd5898524aa8c97909d20819211f05c34ea` сохранён по ANSWER-2. Состав закрепления не менялся, дополнительных проверок вне него не добавлено. Суммы тестов совпадают с доставленными суммами предыдущего шага.

| Файл | SHA256 сдаваемых байтов |
|---|---|
| orchestrator/acceptance.py | `5e3dea9574613bebb14d08164f598a999952701bf0b4b3f9ecae2346468f4fd8` |
| orchestrator/github_adapter.py | `957f8420b960cf2e33af210d1240f5b6ba7d595c8797693a936cf906ef8e5691` |
| orchestrator/fsm.py | `60247b21004b7c420d551f677bd8030dd38c83030f3fee18688385e0cb453518` |
| orchestrator/pull.py | `d1dbf44269bf1e230abb87d7dbe28f5c02a30b92f8bb81cc65ab3696601b0ebd` |
| tests/test_acceptance_branch_publication.py | `138ee42c5ea3f6bf512874070cdaac9fa84f60eded14f9f9eaab57c96c53ed4a` |
| acceptance_tests/test_ac6_publication_examples.py | `138292044966553e73f5fa3357693c25fa7f29101b3fa6a686b9bffa9cbcc2d8` |

### Свидетельство AC-6
Полный лог выше содержит для каждого опыта входные и итоговые карты refs, все git-факты, целевой SHA и завершение планки, порядок отправок/наблюдений/proof/job, строку задачи, stdout и журнал с причиной и условием повтора. В таблице SHA сокращены до 8 знаков; полные значения — в логе. Столбец отправок разделяет код и документы; отправка паспорта после перехода FSM также видна как отправка документов. Опыты прямого acceptance_suite сохраняют состояние acceptance даже при зелёном результате, поскольку сами не двигают FSM.

| № / вход | Локальная голова до → после | Origin до → после | Push код / документы | CI (порядок) | Состояние |
|---|---|---|---|---|---|
| 1. already-published | b5e05650 → b5e05650 | b5e05650 → b5e05650 | 0 / 1 | job(b5e05650) | merge_gate |
| 2. absent | 5b9f5532 → 5b9f5532 | — → 5b9f5532 | 1 / 1 | job(5b9f5532) | merge_gate |
| 3. read-error | 12b31b38 → 12b31b38 | df89b3e9 → df89b3e9 | 0 / 0 | — | acceptance |
| 4. push-fails-then-pending | 50009e26 → 50009e26 | 1f30a068 → 1f30a068 | 1 / 0 | — | acceptance |
| 5. push-fails-then-pending-retry | 50009e26 → 50009e26 | 1f30a068 → 50009e26 | 1 / 0 | job(50009e26) | acceptance |
| 6. push-success-unobserved | ae8ee769 → ae8ee769 | 570bd562 → 570bd562 | 1 / 0 | — | acceptance |
| 7. documents-unconfirmed | 8637d1ac → 8637d1ac | 8637d1ac → 8637d1ac | 0 / 1 | — | acceptance |
| 8. ci-red | 54b47ff7 → 54b47ff7 | 39bf4c3f → 54b47ff7 | 1 / 0 | job(54b47ff7) | acceptance |
| 9. ci-unknown | 9475978a → 9475978a | f9440147 → 9475978a | 1 / 0 | job(9475978a) | acceptance |
| 10. ci-unavailable | 0e17365a → 0e17365a | ea0650aa → 0e17365a | 1 / 0 | job(0e17365a) | acceptance |
| 11. accept-red-after-push-failure | e124374c → e124374c | b64c76b3 → b64c76b3 | 1 / 0 | — | acceptance |
| 12. accept-red-after-push-failure-with-flag | e124374c → e124374c | b64c76b3 → b64c76b3 | 1 / 0 | — | acceptance |
| 13. accept-red-proven | f0529325 → f0529325 | aefdb1e7 → f0529325 | 1 / 1 | job(f0529325) | merge_gate |
| 14. proof-absent | 4bd897be → 4bd897be | b916eda3 → 4bd897be | 1 / 0 | proof(4bd897be) | acceptance |
| 15. proof-wrong | 9e23b58f → 9e23b58f | e7d3abfe → 9e23b58f | 1 / 0 | proof(9e23b58f) | acceptance |
| 16. pushurl-b | f338c972 → f338c972 | 6055ae07 → 6055ae07 | 0 / 0 | — | acceptance |
| 17. pushurls-a-b | 349b274e → 349b274e | 4ee1e3d0 → 4ee1e3d0 | 0 / 0 | — | acceptance |
| 18. read-and-push-b | 0010e038 → 0010e038 | 19005c56 → 19005c56 | 0 / 0 | — | acceptance |
| 19. config-error | 1bcdc278 → 1bcdc278 | 044d0d4a → 044d0d4a | 0 / 0 | — | acceptance |
| 20. tags-disabled | 7bf99b56 → 7bf99b56 | 144d2854 → 7bf99b56 | 1 / 0 | job(7bf99b56) | acceptance |
| 21. follow-tags | 13a06fba → 13a06fba | bc9316c5 → 13a06fba | 1 / 0 | job(13a06fba) | acceptance |
| 22. ambiguous-source | a6c0d56e → a6c0d56e | db75a3ef → a6c0d56e | 1 / 0 | job(a6c0d56e) | acceptance |
| 23. прерывание планки H1 | ba55337c → ba55337c | 8d5ee91b → 8d5ee91b | 0 / 0 | — | acceptance |
| 24. прерывание планки H1 | ba55337c → ba55337c | 8d5ee91b → 8d5ee91b | 0 / 0 | — | acceptance |
| 25. прерывание планки H1-completed | ba55337c → ba55337c | 8d5ee91b → ba55337c | 1 / 1 | proof(ba55337c) → job(ba55337c) | merge_gate |
| 26. отказ чтения перечня планки H1 | cce55d2e → cce55d2e | 5204a35b → 5204a35b | 0 / 0 | — | acceptance |
| 27. отказ чтения перечня планки H1 | cce55d2e → cce55d2e | 5204a35b → 5204a35b | 0 / 0 | — | acceptance |
| 28. отказ чтения перечня планки H1-completed | cce55d2e → cce55d2e | 5204a35b → cce55d2e | 1 / 1 | proof(cce55d2e) → job(cce55d2e) | merge_gate |
| 29. push | bfb7802c → 7078c3c0 | c5e769a1 → bfb7802c | 1 / 0 | — | acceptance |
| 30. push-retry-new-head | 7078c3c0 → 7078c3c0 | bfb7802c → bfb7802c | 0 / 0 | — | acceptance |
| 31. remote-read | 38212148 → cb699c28 | eab0f399 → 38212148 | 1 / 0 | — | acceptance |
| 32. remote-read-retry-new-head | cb699c28 → cb699c28 | 38212148 → 38212148 | 0 / 0 | — | acceptance |
| 33. job | 993e7f89 → cf78cceb | a7a58f7e → 993e7f89 | 1 / 0 | job(993e7f89) | acceptance |
| 34. job-retry-new-head | cf78cceb → cf78cceb | 993e7f89 → 993e7f89 | 0 / 0 | — | acceptance |
| 35. diverged-before-send | 362df111 → 362df111 | 09a16e14 → 24ba297d | 1 / 0 | — | acceptance |
| 36. manual | 19a4c1a9 → 19a4c1a9 | 09b1db0b → 09b1db0b | 0 / 0 | — | acceptance |
| 37. fixation | 7bb540bf → 7bb540bf | 7429351a → 7429351a | 0 / 0 | — | acceptance |
| 38. manifest | 5c65c81e → 5c65c81e | 5cf98cfe → 5cf98cfe | 0 / 0 | — | acceptance |
| 39. pull | b1349eab → b1349eab | ea5b4421 → ea5b4421 | 0 / 0 | — | acceptance |
| 40. dirty | c4539284 → c4539284 | 9fc5fbb2 → 9fc5fbb2 | 0 / 0 | — | acceptance |
| 41. plan | e931ba12 → e931ba12 | 9069ae9f → 9069ae9f | 0 / 0 | — | acceptance |
| 42. autogate | 11005f87 → 11005f87 | a2f40e3b → a2f40e3b | 0 / 0 | job(11005f87) | acceptance |
| 43. canary | 41de138b → 41de138b | b525836f → b525836f | 0 / 0 | job(41de138b) | acceptance |
| 44. verifying | 07b29301 → 07b29301 | 03b0ff0e → 03b0ff0e | 0 / 0 | job(07b29301) | verifying |
| 45. merge_gate | 141bf387 → 141bf387 | 304b3eb1 → 304b3eb1 | 0 / 0 | job(141bf387) | merge_gate |
| 46. local | b9445b80 → b9445b80 | 7fb18e2d → 7fb18e2d | 0 / 0 | — | acceptance |
| 47. external | 88a6292b → 88a6292b | 059670a5 → 059670a5 | 0 / 0 | job(88a6292b) | acceptance |

### Завершение
Код и карта оставлены незакоммиченными в worktree для штатного коммита Пульта. Артефакты находятся в каталоге документов задачи, в кодовую ветку не добавлены. Мерж и публикация настоящей ветки не выполнялись.
