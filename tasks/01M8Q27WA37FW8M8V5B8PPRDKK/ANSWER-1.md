---
task: 01M8Q27WA37FW8M8V5B8PPRDKK
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

Ответ на эскалацию автора тестов (вопросы В1, В2 в `acceptance_tests/markers.py`). Права этапа — строка П-1 `decisions.md`, подтверждена Оператором 30.11.

1. В1 — вариант (а). Гейт формы — публичная функция модуля `orchestrator/advance_gates/test_form.py`: `form_gate(conn, task_id, t) -> GateRefusal | None`, где `t` — строка задачи с полями `branch`, `is_canary` и прочими, как у `_network_address_gate`. `fsm_advance` вызывает её в цепочке гейтов `in_dev` на месте, заданном требованием 6 SPEC.

2. В2 — смешанный вариант:
   - AC-5 и AC-6 — в долгоживущем файле задачи, вызовом `form_gate` на подменах `orchestrator.gitcmd.<функция>` строкой `mock.patch` и подмене `repo_context.is_artel`.
   - AC-4 в части состава отказа (каждая находка `form_findings` — в `detail`, число находок совпадает; `artel.py advance <id>` и эскалация — в `hint`) — в долгоживущем файле, по возврату `form_gate`.
   - AC-4 в части «отказ проходит через `_run_gates`» и AC-8 целиком (место гейта в цепочке, подмена `fsm_advance._outcome_integrity_gate_refuses`) — в файле планки `acceptance_tests/` группы «разовый», где закрытые имена разрешены. Мандат на снятие признаков guard не даётся.

3. Ограничение по ADR-0033: после слияния место гейта в цепочке держит планка этой задачи на её приёмке; постоянной проверки места в наборе не будет — это принятый остаток (тот же класс, что у прочих проверок порядка гейтов через закрытые имена).
