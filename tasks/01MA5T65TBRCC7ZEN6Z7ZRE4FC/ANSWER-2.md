---
task: 01MA5T65TBRCC7ZEN6Z7ZRE4FC
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

1. Вариант А. Проверил из сессии Оператора исходные журналы GitHub Actions через чтение API 19.12.2026, а также удалённые ссылки git и сохранённые документы. Свидетельство относится к текущему комплекту. Повторной авторизации роли или запуска полного набора от роли не требуется. Сверь это свидетельство с пакетом, сохрани самостоятельность вердикта.

Источник https://github.com/sidorenkoalex/artel/actions/runs/50420776149/job/155573746918, pull_request №552, success. Фактический checkout всех пяти jobs — refs/pull/552/merge d7d84d4faf749f346976c84aabf7ab81825d5e41. API git/commits подтверждает родителей d190b619643d62fb2edd7502007b439a8651b052 и b28164d1c475dd1e471436e801da8b492ba08ebd. Дерево e0f3941210bc647de188a998cde095a1b17f6bde в этом checkout и у HEAD ветки одинаковое, хотя SHA коммитов различны. Рабочая копия чиста. Издатель scripts/plan_appendix_ci.py у ветки и origin/main одинаковый blob 035f66b7eec238159cf8c8e8bcf52055c2fdffc6.

Строка журнала задания 155573746918 от 00:57:33.3071711Z и та же публикация во всех четырёх журналах частей:
`##[notice]ref=1d459ce03f276570b9612d9897e7d1210f738809; outcome=applied; diffs=84da5d049acfb61a30872231f2f9c4a9c6d11456b07ae1fb2f7b362952ec332a`
В порядке частей 1–4 задания 155570467354 (2665 passed), 155570467336 (3406 passed), 155570467360 (3214 passed, 3 skipped), 155570467382 (3155 passed, 1 skipped), все success. В итоговом задании выполнены merge и check-publication --parts 4 из scripts/ci_suite_parts.py, итог success. Всего 12440 passed и 4 skipped. Гейт исходов 00:57:59Z сравнил 12444 с 12444, успешно.

Локальная и удалённая refs/artifacts/01MA5T65TBRCC7ZEN6Z7ZRE4FC до этого ответа совпали на 2628ec5e439ad832626bd6794c2ce8b3c1cb091c. Опубликованный 1d459ce03f276570b9612d9897e7d1210f738809 является её предком. С него изменились только PASSPORT.md, REVIEW.md и NOTE-reviewer.md. PLAN blob 9e879ff827e6b757a7a67fd53c4b867f79769ee6, дерево acceptance_tests 0c659cb9d1449c530881cd9d93aa06dfd32daba6 неизменны. Сверил SHA256 PLAN, единственного приложения из guard.plan_appendices, markers.py и test_ac10_delivery.py — все четыре совпали с REVIEW.md:99–102. git apply --check и обратная проверка прошли, SHA256 четырёх итоговых файлов совпали с PLAN. Эта запись не меняет PLAN, код, полномочия или тесты. Сдвиг ссылки только на ANSWER и служебные документы не меняет доказательство при сохранении условий verification-ci-tree. Если состав изменился, нужна новая сверка.

В PLAN:69 общее описание полной проверки следует читать с учётом ADR-0033: приёмка может зачесть доказанный результат CI. Оно не является свидетельством второго локального запуска. Штатная приёмка, отметки manual, проверка после слияния и CI main остаются отдельными шагами.
