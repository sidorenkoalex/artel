# Записка developer — 01M8W8S2RTQNM3BG6YGGKM585K

## Выяснено
- Правило: `orchestrator/test_lint.py::random_input_findings` (+ `_random_bindings`, `_random_ref`, `_random_hits`, `_seeded_call`); заражённые имена модуля — существующий `_bound_names`.
- Узел: `test_form.form_findings` прибавляет строки правила; условие «задача пульта» вынесено в `test_form.applies`, его зовут `form_gate` и `_acceptance_run_body` (импорт внутри функции — цикл через test_integrity → two_sided → advance_gates.acceptance).
- Требование 8 сделано во всех четырёх файлах; карта регенерирована.
- Узел формы на диффе ветки — без находок.
- Зелёные: random_rule, form_node, form_gate (52); no_repeats, seed_repeats, advance_runs (13); long_lived_transitions (10); test_lint/form_rules/form_gate_merge/plank_rule/size_rules (119).

## Не сработало
- `pytest -n 4` в шаге — воркеры падают «node down»; гонять последовательно.

## Где остановился
- Шаг завершён, PLAN.md ready; profile_callers — 27 passed (7.8 мин).

## Чего не хватило
- Ничего существенного.
