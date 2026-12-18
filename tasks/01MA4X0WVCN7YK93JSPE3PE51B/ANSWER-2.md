---
task: 01MA4X0WVCN7YK93JSPE3PE51B
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-2: ответ Оператора

## Ответы

Вариант А. Адресный контроль выполнила сессия Оператора 18.12.2026 в чистой рабочей копии задачи на HEAD a201e1d91e71c0ac230314cfc3d0f512b6d94907, дерево 1a872d0d1b8e1fc7b3dc4f1e07762ffa46e1c043. На хосте sysctl kern.maxprocperuid вернул 4000. Из корня этой копии интерпретатор главной копии .artel/venv/bin/python3 -B -m pytest -p no:xdist -p no:cacheprovider -q tests/test_agent_log.py::CmdRunLoggingTest::test_log_path_printed_at_start --tb=short дал 1 passed in 0.28s. Дерево осталось чистым. Зафиксируй исход отказа роли и отдельный результат сессии на этой версии. Продолжай оставшиеся AC-3 и AC-4 и штатные проверки. Ничего не подменять, тест, среду, гейты и лимиты не менять. Если дерево меняется, прежнее свидетельство к новому дереву не относится.
