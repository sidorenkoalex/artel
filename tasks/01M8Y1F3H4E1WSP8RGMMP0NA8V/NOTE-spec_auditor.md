# Записка spec_auditor (аудит 2, spec_sha d0d9bfdf)

## Выяснено
- Решение 1 (чтение планки закрыто на отказ: пустой каталог / ls_tree None → отказ approve) ломает существующие тесты approve, у стендов которых нет планки. Временный плагин обернул fsm._approve_acceptance/_approve_merge_gate (обработчики выбираются из глобалов fsm, fsm.py:1964). Прогнано ~45 из ~115 файлов. Красные с плагином и зелёные на базе: test_approve_acceptance_full_suite (6), test_branch_freshness_gate (3), test_ci_status_kind_gate (2), test_merge_outcome_module (6), 01m8sy8b…_merge_gate::test_ac4 (3), 01m8rja4…_merge_route::test_ac6, 01m443hv…_merge_gate_applied (2), 01m45fk56…_merge_gate (3), 01m44ep0…_merge_after (4), 01m4jd3s…_merge_gate_in_base (2), test_invariants (5+ подтесты). В зонах/мандатах SPEC их нет.
- AC-17(б) гоняет test_ac2 с незакреплённым зерном (merge_closing.py:169, :521): при manual=0 зелёный до кода, поэтому гейт FAIL_TO_PASS недетерминирован.
- has_files автогейта = разовые ИЛИ долгоживущие (fsm_autogate.py:176); «каталог пуст» в SPEC читается двояко.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready, guard ок. Плагин _auditsim_plugin.py убран task-rm.

## Чего не хватило
- xdist под ролью запрещён (сторож): партии файлов шли последовательно, по 3–10 мин. Опыт git в /tmp песочница не дала (mkdir/cd/sh -c отклонены).
