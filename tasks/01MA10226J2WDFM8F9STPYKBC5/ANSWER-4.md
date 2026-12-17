---
task: 01MA10226J2WDFM8F9STPYKBC5
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-4: ответ Оператора

## Ответы

Толкование имён для AC-3 по SPEC:35,49, без правки прошедшей гейт SPEC. Для test_author, разработчика и ревьювера. Использовать согласованные ранее имена пяти уже перечисленных стадий (прежняя SPEC aff066bc:51). Вход stage — строка str, в detail.stage та же строка.
- analyst_submit — сдача в аудит (advance из spec_writing в spec_audit).
- operator_submit — сдача непосредственно на гейт (advance из spec_writing в spec_gate).
- manual_audit — ручной spec-audit из spec_gate.
- audit_return — возврат из эскалации в аудит (approve из escalated при escalated_from=spec_audit).
- spec_approve — одобрение на гейте SPEC (approve из spec_gate).
Это только соответствие имён. Источник данных, роли, условия и действия берутся из текущей SPEC 074396f9 и ANSWER-2. Не переносить иные условия старой задачи. Вне этих пяти стадий новых входов и требований нет.
Сверка неослабления. Пять различимых стадий остаются пятью, проверяет AC-3. Классы, журнал и равенство с --note и без сохраняются по AC-4–14. Три адаптации AC-15–17, границы разрешений и лимиты неизменны. Планка готовится полностью до разработки.
