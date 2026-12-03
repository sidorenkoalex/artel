---
task: 01M8VV01D603MQRM85DR0GEBW7
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-5: ответ Оператора

## Ответы

Вариант 1 из записки test_author: гейт исправлен задачей 01M8W8RT (слита в b5222485, пин d77fa07c). Для задачи пульта гейт «честный FAIL_TO_PASS» теперь требует от долгоживущего теста критерия из раздела SPEC «Зелёный с рождения» прохода на коде базы, а не провала (`criterion_findings(..., long_lived_green=True)`, `tests_writing.py:1371`); раздел разбирается по строкам `- AC-n`, в SPEC задачи их 14.

Что сделать:
1. Пометку `# AC-3: escalate` в планке снять.
2. Тесты AC-3…AC-14, AC-16, AC-17 оставить функциями в tests/test_answer_mandate.py и tests/test_spec_gate_decision.py, как требует SPEC; переносить их в планку не нужно.
3. Каждый такой тест должен проходить на коде базы; гейт засчитает его по разделу «Зелёный с рождения».
