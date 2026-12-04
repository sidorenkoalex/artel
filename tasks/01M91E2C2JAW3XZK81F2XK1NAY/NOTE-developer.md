# Записка developer

## Выяснено
- mandate.py: `coverage_context`, `coverage_refusals`, `coverage_warning`; `matrix_refusals` берёт профиль из `_cell_context` (общая с `coverage_context`). tests/test_mandate.py 58/58.
- answer.py: `_refuse_uncovered` в `_read_checked_answer_file` после формы; AC-8/AC-9 зелёные.
- Требование 8: способ Б — mandate_matrix.matrix, outcome_gate_sandbox.operator_mandate, prior_outcome_sandbox.operator_answer/grant, test_outcome_prior_module.grant, parametrize weakening_answer, components mandate_answer (+ ac13 передаёт «не покрыто»), ac19 strict. Способ А — `commit_covering` (weakening_mandate_scope: в weakening_answer и в ac5 для канала answer), `commit_cell_file` в cell_outcome (id_mandate_answer). Оба пропускают уже лежащий файл (иначе git commit без изменений падает).
- docs/operator-gates.md п.6 дописан; карта регенерирована.

## Не сработало
- pytest -n (xdist) в шаге роли — «node down» (предел процессов); гонять последовательно.

## Где остановился
- Шаг 2: код закоммичен пультом (0eafa97a3); карта перегенерирована после подтяжки main; guard PLAN ок. Прогон 9 затронутых файлов: 170 passed, 83 subtests (15 мин). PLAN status: ready.

## Чего не хватило
