---
task: 01MA10226J2WDFM8F9STPYKBC5
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-3: ответ Оператора

## Ответы

Независимая проверка: a2_new_spec 17.12.2026, SPEC 074396f9 и матрица 20a89bc6 подтверждены при выполнении AC-15–17 строго в трёх названных методах по отдельным решениям №5, №8 и №10. Четвёртый тест остаётся без правок.
Ослабление тестов разрешено: tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest::test_ac9_protected_path_switches_to_full_review, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest::test_ac9_path_category_share0_switches_to_full_review, tests/test_spec_audit_gate.py::EscalationReturnEntryTest::test_return_from_escalation_into_audit_records_a_new_entry
Основание: ADR-0002 / решения Оператора №5, №8 и №10 эпика С1, подтверждены полным сравнением D1 и контрольным опытом ANSWER-1 на 82eb81ef. Машинная строка относится строго к адаптациям пп. 6–8 ТЗ. Снижать силу проверок запрещено.
Разработчику после закрепления тестов. Оставить имена, все остальные подслучаи, реальные входы, отсутствие краткого промпта и прежние утверждения, без пропусков, ослабления, изменения общих помощников или подмены результата. Условия ниже обязательны в тех же методах. Новые тесты автора не изменять.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest::test_ac9_protected_path_switches_to_full_review | Полный промпт и отсутствие краткого, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py:698–699,954 | Остаётся на входе аудитора | не покрыто | ок при условии: AC-15, реальный assert_depth, отдельно ранний отказ FSM для того же SPEC без входа и запуска аудитора |
| Выбор защищённого пути | tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py:925–930,701, случайный защищённый путь и журнал с одной из переданных меток | Остаётся | не покрыто | ок при условии: AC-15, случайный выбор среди путей с единственным сигналом защиты, проверка в журнале именно выбранного пути и сигнала |
| tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::SignalDepthTest::test_ac9_path_category_share0_switches_to_full_review | Полный разбор, отсутствие краткого и одна из меток пути или категории, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py:1083–1091,698–701 | Остаётся на входе аудитора | не покрыто | ок при условии: AC-16, гарантированно gates.yaml с реальным assert_depth и явной записью категории гейтов, отдельно отказ FSM без запуска и входа |
| Остальные категории | tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py:1084–1091, непустота доли и путь через FSM | Остаётся | не покрыто | ок при условии: AC-16, случайный выбор среди всех пяти разрешённых путей гейтов, проход сквозь FSM с assert_depth, остальные категории без изменений |
| tests/test_spec_audit_gate.py::EscalationReturnEntryTest::test_return_from_escalation_into_audit_records_a_new_entry | tests/test_spec_audit_gate.py:111–112, переход в spec_audit | Остаётся с валидным SPEC | не покрыто | ок при условии: AC-17, локальная фикстура даёт SPEC через штатный источник, при отсутствии SPEC сохраняется escalated |
| Число входов | tests/test_spec_audit_gate.py:115, ровно один дополнительный вход | Остаётся | не покрыто | ок при условии: AC-17, ненулевое начальное число входов, увеличение ровно на один с доступным SPEC, ноль новых входов при отсутствии SPEC |
