---
task: 01M8WA2G09V3WKKBXRDYHH2FZS
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-3: ответ Оператора

## Ответы

Ответ на эскалацию автора тестов (пометки escalate в acceptance_tests/test_escalation.py). Права этапа (решение Оператора 02.12). Снятие признака «git-модуль» для файла тестов модуля (scripts/guard.py, ADR-0020 п.2) — правка гейта, только Оператор через ADR; в этой задаче не делается.

Вариант 2. Тесты AC-1, AC-2, AC-3, AC-4 и AC-6 переносятся в разовые файлы планки `tasks/01M8WA2G09V3WKKBXRDYHH2FZS/acceptance_tests/` в обычной форме планки: красные на коде базы провалом проверки, строки «Ловит мутацию» прежние, утверждения и случаи — ровно как в SPEC. Новый файл `tests/test_artifact_branch.py` не создаётся.

AC-5 остаётся в долгоживущем `tests/test_auto.py`, если файл проходит предпроверку без импорта `orchestrator.artifact_branch` и `orchestrator.gitcmd` (записи журнала — через `store`, отказ хука — через заглушку `runner.cmd_run`). Если без этих импортов AC-5 не собрать — тоже в планку.

Файл `acceptance_tests/test_escalation.py` снимается (`task-rm`). Перед сдачей — `preflight` задачи.
