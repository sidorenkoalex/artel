# Записка spec_auditor (аудит 6, SPEC f744bd1f)

## Выяснено
- Решение гейта №5.1 перенесено в треб. 8: ложная находка исправляется в правиле (test_lint.py), tests/test_test_lint.py не правится; адреса acceptance.py:327 и fsm_advance.py:842 верны.
- Факты кода (test_lint.py:104-238,355-393,606-654; test_form.py:22-123; fsm_merge_gate.py:211; tests_writing.py:722; preflight.py:199) без изменений.
- Подсказку `_hint` существующие тесты проверяют только вхождением (test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py:233-234) — дополнение безопасно.
- guard по SPEC-AUDIT.md — ок.

## Не сработало
- `$VAR` в bash отклоняется; `ls` нет в оболочке — `test -e`.

## Где остановился
- SPEC-AUDIT.md: status ready, verdict pass.

## Чего не хватило
- Ничего существенного.
