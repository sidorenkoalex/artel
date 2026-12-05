---
task: 01M92NG6FTM7C8RTYMY12TZZMH
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-1: ответ Оператора

## Ответы

---
task: 01M92NG6FTM7C8RTYMY12TZZMH
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER: мандат Оператора на гейте SPEC

## Ответы

Основание: SPEC задачи 01M92NG6FTM7C8RTYMY12TZZMH, требование 9 и раздел «Решения Оператору на гейте SPEC». Ключи `--accept-audit-fail`, `--no-answer` и команда `zone-release` получают обязательное основание (ответ Оператора 3.2 сведения свода ADR, 04.12.2026); существующие тесты, которые зовут их без основания либо утверждают прежний текст подсказки, правятся разработчиком (ADR-0033, А7а). Перечень краснеющих функций получен прогоном полного набора с пробной правкой (04.12.2026, копия `origin/main` d9933fe6): 15 функций в 7 файлах, все из перечня требования 9.

1. Решения по пунктам SPEC «Решения Оператору на гейте SPEC»:
   - п.1 (Р1 аудита): согласие — правка `tests/test_spec_audit_gate.py::AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag` идёт этим мандатом, а не разделом «Меняемое поведение»: ожидание там — имя константы, а не литерал, и раздел такую строку не принимает;
   - п.2 (Ф1/О3 аудита): мандат уже перечня SPEC — шесть функций, у которых правка меняет вид или ожидание существующего утверждения. Прочие 13 позиций требования 9 (основание в вызове, ключ в варианте, новое отдельное утверждение, литерал подсказки в помощниках `ZoneWaitSandbox.interrupted_wait` и `Pult.release_zone`) гейт неослабления находкой не считает (опыт аудита и независимой проверки: `guard.assertion_changes` и `guard.weakened_helpers` дают пустой результат). **Это отступ от слов требования 9 SPEC «только по мандату»: правка этих 13 позиций по описанию требования 9 разрешена этим ответом без элемента мандата.** Если рубеж неослабления всё же отметит такую функцию, задача уйдёт в эскалацию, и мандат на неё даётся отдельно;
   - п.3 (О1 аудита): принято — ширину правки внутри функции держит ревью: ревьюер сверяет дифф каждой функции перечня требования 9 с описанием её правки.
2. Что разрешено: в шести функциях строки мандата — только правка, описанная для неё в требовании 9 SPEC. В двух функциях `AdviceAfterMarkedEscalationTest::test_ac8_…` требование основания в подсказке дописывается в существующее утверждение либо идёт отдельным `assertIn` ключа с основанием.
3. Что не разрешено: менять прочие утверждения, сценарии, песочницы, имена функций и строки «Ловит мутацию» этих функций; снимать утверждения; менять функции вне перечня требования 9.

## Мандат

Ослабление тестов разрешено: tests/test_approve_no_answer_units.py::ApproveArgsTest::test_sha_is_kept_next_to_no_answer_flag, tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::AdviceAfterMarkedEscalationTest::test_ac8_auto_stop_advice_offers_flag_or_answer_only_for_marked, tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::AdviceAfterMarkedEscalationTest::test_ac8_pull_conflict_streak_stop_hint_has_no_bare_approve, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_needs_flag_in_both_forms, tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_short_form_needs_flag, tests/test_spec_audit_gate.py::AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag

## Матрица неослабления

Общее: ключи не снимаются и не смягчаются — к ним добавляется обязательное основание; каждое свойство функций перечня остаётся. Мандат на функцию снимает рубеж со всех её утверждений, поэтому строка — на каждое свойство; утверждения, которые не меняются, держит пункт 3 и ревью. По правилу матрицы функция под мандатом покрытием себя не называет — отсюда «не покрыто» и «ок при условии».

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| правка tests/test_approve_no_answer_units.py::ApproveArgsTest::test_sha_is_kept_next_to_no_answer_flag (:22), разбор ключа | ключ `--no-answer` разобран | да, строже: значение ключа равно основанию (`assertTrue` → `assertEqual`) | не покрыто | ок при условии: та же функция с утверждением «значение равно основанию»; разбор основания — AC-1, отказ без основания — AC-2 |
| правка tests/test_approve_no_answer_units.py::ApproveArgsTest::test_sha_is_kept_next_to_no_answer_flag (:22), sha рядом с ключом | sha `approve` не теряется рядом с ключом | да, без изменений | не покрыто | ок при условии: утверждение о sha не меняется (п.3); AC-1 |
| правка tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::AdviceAfterMarkedEscalationTest::test_ac8_auto_stop_advice_offers_flag_or_answer_only_for_marked (:595), подсказка при метке | подсказка остановки `auto` при метке предлагает ключ либо `answer` | да, строже: при ключе — с основанием | не покрыто | ок при условии: та же функция с проверкой основания в подсказке; AC-8, AC-9 |
| правка tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::AdviceAfterMarkedEscalationTest::test_ac8_auto_stop_advice_offers_flag_or_answer_only_for_marked (:595), без метки | без метки ключ не предлагается | да, без изменений | не покрыто | ок при условии: утверждение не меняется (п.3); AC-8 |
| правка tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::AdviceAfterMarkedEscalationTest::test_ac8_pull_conflict_streak_stop_hint_has_no_bare_approve (:631), подсказка | подсказка после серии конфликтов подтяжки предлагает ключ либо `answer` | да, строже: при ключе — с основанием | не покрыто | ок при условии: та же функция с проверкой основания в подсказке; AC-8, AC-9 |
| правка tests/test_01m44enw1b73z80pr73hp1c9cg_answer_args_no_answer.py::AdviceAfterMarkedEscalationTest::test_ac8_pull_conflict_streak_stop_hint_has_no_bare_approve (:631), голый approve | подсказка не предлагает голый `approve` | да, без изменений | не покрыто | ок при условии: утверждение не меняется (п.3) |
| правка tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_needs_flag_in_both_forms (:1564), запись принятия | принятие вердикта `fail` пишется записью «аудит SPEC: вердикт fail принят Оператором» | да, строже: основание в той же записи | не покрыто | ок при условии: та же функция с утверждением основания в записи; AC-7 |
| правка tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_needs_flag_in_both_forms (:1564), отказ без ключа | без ключа отказ называет ключ, задача остаётся на `spec_gate` | да, без изменений | не покрыто | ок при условии: утверждение не меняется (п.3); AC-7 |
| правка tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_needs_flag_in_both_forms (:1564), чужой sha | чужой sha даёт отказ «не совпадает» | да, без изменений | не покрыто | ок при условии: утверждение не меняется (п.3); AC-7 |
| правка tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_short_form_needs_flag (:1611), запись принятия | короткая форма при ключе пишет запись принятия | да, строже: основание в той же записи | не покрыто | ок при условии: та же функция с утверждением основания в записи; AC-7 |
| правка tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py::AcceptAuditFailTest::test_ac20_fail_verdict_short_form_needs_flag (:1611), отказ без ключа | короткая форма без ключа отказывает | да, без изменений | не покрыто | ок при условии: утверждение не меняется (п.3); AC-7 |
| правка tests/test_spec_audit_gate.py::AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag (:38), подсказка при fail | подсказка остановки при `fail` называет вердикт и ключ | да, строже: ключ с основанием; вид утверждения прежний (`assertIn`) | не покрыто | ок при условии: та же функция, ожидание первого `assertIn` — ключ с основанием; AC-8, AC-9 |
| правка tests/test_spec_audit_gate.py::AutoStopVerdictTest::test_gate_stop_names_fail_verdict_and_the_flag (:38), при pass | при `pass` ключа в подсказке нет | да, без изменений | не покрыто | ок при условии: `assertNotIn` при `pass` не меняется (п.3) |

Независимая проверка: годно при условии — функций с находкой рубежа без элемента мандата нет (опыт `guard.assertion_changes` и `weakened_helpers`: находки не больше чем у шести функций, все шесть в мандате); убрать из мандата `test_ac4_…` и `test_cmd_zone_release_journals_conscious_risk`, которые находки не дают, вынести отдельными строками прочие свойства функций под мандатом (в том числе отказ «не совпадает» в ac20) и назвать AC-8/AC-9 в строках ac8 и gate_stop; мандат выдаёт только Оператор — условия внесены в эту редакцию.
