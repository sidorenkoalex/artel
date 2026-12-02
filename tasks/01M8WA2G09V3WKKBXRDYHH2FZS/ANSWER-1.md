---
task: 01M8WA2G09V3WKKBXRDYHH2FZS
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Ответ на вопрос аналитика (QUESTIONS.md). Права этапа (решение Оператора 02.12).

1. A. Метод `tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry` правится мандатом на гейте SPEC, как и функция из `tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py`; раздела «Меняемое поведение» в SPEC нет. Обе функции — строками «Матрицы неослабления» SPEC. Правка: `:120` — ожидаемое значение `artifact_branch.PUSH_REASON_NON_FAST_FORWARD` → `artifact_branch.PUSH_REASON_HOOK` при том же `assertEqual`; число попыток и пауз (`:121-123`) не меняется. Вариант B не допускается: литерал вместо константы модуля ослабляет связь теста с кодом.

Решённое без вопроса принимаю: публичные имена `artifact_branch.classify_push_failure` и `artifact_branch.journal_push_outcome`; `budget_usd` в SPEC по калибровке с обоснованием монолита в разделе «Оценка объёма и деление».
