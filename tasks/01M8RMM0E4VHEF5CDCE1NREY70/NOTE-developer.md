# Записка developer — 01M8RMM0E4VHEF5CDCE1NREY70

## Выяснено
- Реализовано: guard `_is_test_function`/`_qualified_test_nodes` (условие отбора, сборщик через них), `code_outside_tests_digest`, `test_function_occurrences`, `parse_long_lived_module_code_manifest`; новый `orchestrator/advance_gates/module_code.py`; константы в refusal_classes; вызов в `fsm_advance.in_dev` за `_long_lived_manifest_refuses`.
- Оба долгоживущих файла задачи зелёные (37 + 41), test_refusal_classes зелёный.

## Не сработало
- —

- Соседние тесты зелёные: long_lived_manifest/transitions, in_dev_gates, gate_framework/smoke, test_guard_* (затронутые), test_integrity_gate, test_invariants. Карта перегенерирована, PLAN.md ready, guard ок.

## Не сработало (окружение)
- `pytest -n` сторож роли отклоняет; `tests/test_01m45fk56dwmnbrka1vwm12h19_in_dev_gates.py` первым в списке падает циклом импорта checkpoint→fixation→…→artifact_branch (не от задачи) — ставь другой файл первым.

## Где остановился
- Шаг сдан: PLAN.md status: ready.

## Чего не хватило
- Ничего существенного.
