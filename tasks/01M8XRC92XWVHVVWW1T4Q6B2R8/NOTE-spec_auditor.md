# Записка spec_auditor (аудит 5, SPEC 55bbc224)

## Выяснено
- Решение гейта №4 перенесено: правило связывания (вводная треб. 2), образцы PACKAGE/TESTS в AC-1, `tmp = Path(tempfile.mkdtemp())` в AC-3, треб. 8 расширено. Адреса решения №4 верны: test_01m4s0jvb85w9ty1esgnbh97fp_importers.py:15,:46; test_fsm_advance_tests_writing_test_groups.py:210.
- Факты кода (test_lint.py:104-238,355-393,606-654; test_form.py:22-123) без изменений. guard по SPEC — ок; sha SPEC 55bbc224 совпадает.
- Новое: треб. 8 (решение №4.2) поручает разработчику «вносить образец в тест критерия» — но tests/test_test_lint.py после tests_writing залочен сверкой перечня долгоживущих файлов (`_long_lived_manifest_refuses`, orchestrator/advance_gates/acceptance.py:311-340, вызов на in_dev — orchestrator/fsm_advance.py:842; подсказка «правка теста — amend-tests по решению Оператора», acceptance.py:30). Канал не задан → concerns.
- docs/codebase-map.md — в COMMON_ZONES (config.py:993), зона не нужна.

## Не сработало
- `$?`/`$VAR` в bash отклоняются; `cat`/`ls` нет в оболочке.

## Где остановился
- SPEC-AUDIT.md: status ready, verdict concerns, 1 пункт.

## Чего не хватило
- Связи «требование SPEC о правке теста разработчиком ↔ лок долгоживущих файлов» — искал в acceptance.py.
