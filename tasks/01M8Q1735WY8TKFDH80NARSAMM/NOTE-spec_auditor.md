# Записка spec_auditor — 01M8Q1735WY8TKFDH80NARSAMM

## Выяснено
- Пятый аудит (spec_sha c1d0d72…): решение №4.1 перенесено в AC-7; адреса store.py:1338, :1339, :1478, artifact_branch.py:1057-1072, :314 верны.
- Прочие эффекты `set_state` verifying->escalated: `_cas_state` пишет «state -> escalated» (store.py:1364, покрыто); `_close_attention_alert`, `_record_review_verdict` журнал не пишут.
- Отправка ссылки после коммита паспорта (`_send`, artifact_branch.py:573-589) журналирует только отказ/повтор; в песочнице origin локальный — записи нет. Замечание, не отклонение.
- Все прежние адреса outcome_integrity.py/ci.py/тестов на месте.

## Не сработало
- Bash: `$VAR`, циклы, awk с условиями — отклоняются/требуют подтверждения; grep -n по символам работает.

## Где остановился
- SPEC-AUDIT.md: status ready, verdict pass; guard ок.

## Чего не хватило
- Ничего существенного; побочные эффекты set_state — store.py:1320-1442.
