# Записка spec_auditor (аудит 4, spec_sha 8ce5c8b4)

## Выяснено
- Все адреса фактов ТЗ/SPEC на пине 182b6161 верны; пин ANSWER-1 cba6a881 — потомок базы (21 коммит).
- ГЛАВНОЕ: правка test_ac2_closing_… автором тестов на tests_writing невыполнима — _tests_writing_long_lived_gate (advance_gates/tests_writing.py:698-701 → :652-653) отказывает в M по не-модульному файлу; guard.module_test_files исключает файлы с префиксом id задачи; мандата у гейта нет. Решения №1.4/№2.2 опирались на ложную предпосылку; AC-17 в «Зелёном с рождения» не держится. Вариант по умолчанию: правку делает developer на in_dev.
- Требование 7 потеряло из решения №2.1 запрет подмене накрывать tests/test_manual_check.py и AC-12/13: tmp_root = TmpRootTest (tests/fixtures.py:65-67).
- AC-15/AC-18: SPEC.md подмены без schema_version → версия 1 → requires_ac_markup ложно → ([], None).
- AC-22 не ловит правку вызовов approve; узел pytest test_ac2 — ArtelMergeTest::test_ac2_….
- Гейт неослабления по смене тела помощника только отмечает вызывающих (test_integrity.py:946-995) — мандат для требования 7 не нужен.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready, guard ок.

## Чего не хватило
- Правило «test_author только добавляет файлы/функции» — в tests_writing.py:_diff_entry_error, не в SPEC/решениях; искал дольше всего.
