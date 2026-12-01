# Записка spec_auditor

## Выяснено
- Четвёртый аудит (spec_sha b3d7491d…): решения гейта №3 (форма пометки
  с колонки 0 в def..end_lineno, ошибка пометки с отступом; повторы по
  одному узлу на вызов run_repeat; причина с путём и «не прочитан»)
  перенесены в SPEC.
- Опытом (python3, без git): `_junit_node` (orchestrator/acceptance.py:3538)
  на ОДНОМ узле в files удваивает имя: ['tests/test_s.py::test_a'] →
  'tests/test_s.py::test_a::test_a'; метод класса →
  'S::TestC::test_m::TestC::test_m'. Модуль только чтение; исправимо в
  `_seed_repeats_escalate` (узел вызова = узел красного), SPEC форму
  детали не задаёт.
- Текст функции по Т5 — от первого декоратора (guard.py:5065), правило
  строк пометки — от def: строки между декоратором и def — в тексте, но
  вне правила; пометка с отступом там (метод класса) молча теряется.
- tests/test_fsm_autogate_long_lived.py: ls_tree_files подменён на [] —
  long_lived_functions_manifest даёт (None, ""), тест не ломается.

## Где остановился
- SPEC-AUDIT.md: verdict concerns (О-1 удвоенный узел в детали повтора;
  О-2 строки между декоратором и def). status ready.

## Чего не хватило
- Нет.
