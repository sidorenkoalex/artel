---
task: 01MA10226J2WDFM8F9STPYKBC5
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-6: ответ Оператора

## Ответы

Расширение зон разрешено: orchestrator/advance_gates/spec_audit.py

мандат Оператора: orchestrator/advance_gates/spec_audit.py

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| orchestrator/advance_gates/spec_audit.py — только согласование record_entry с источником проверенного SPEC | SHA содержимого при входе, не HEAD ссылки, orchestrator/advance_gates/spec_audit.py:158 | Остаётся, не смешивать разные источники | tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py:1393 | ок |
| Тот же вход | Сигналы и глубина настоящего аудита, orchestrator/advance_gates/spec_audit.py:157 | Остаются без фильтрации | tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py:723 | ок |
| Тот же вход | Прежний вердикт не действует при новом визите, orchestrator/advance_gates/spec_audit.py:162 | Остаётся | tests/test_spec_audit_gate.py:61 | ок |
| Тот же вход | Ровно один новый визит, orchestrator/advance_gates/spec_audit.py:162 | Остаётся при возврате и на остальных входах AC-4, AC-6, AC-8 | tests/test_spec_audit_gate.py:128 | ок |
| Дисковый вариант входа | AC-4/6/8/12, тот же текст для решения, записи SHA и сигналов на выбранном источнике | Остаётся, устранить повторное чтение иной редакции | не покрыто | ок при условии: AC-12, отдельно повторить опыт с валидным диском и запрещённым текстом в ссылке на всех трёх входах, сверить SHA и сигналы |
