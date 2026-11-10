# Записка developer

## Выяснено
- Реализовано: `orphans.SYSTEM_LSOF`, `_suite_run_cwds` (inside, [(pid, run.json)]),
  `live_suite_run_in(path, cleanup)`, `_temp_owner_alive(path, cleanup=True)`;
  сторож зовёт `doctor._temp_owner_alive(temporary, cleanup=False)`.
- Предупреждение `[WARN] … каталог процесса не узнан — база … не удалена` печатает
  `_warn_unrecognized_suite_bases()` в конце `_fix_orphan_temp_dirs`.
- `hung_test_watchdog.process_cwd` читает `/proc/<pid>/cwd` на linux; `_process_cwd = process_cwd`.
- Зелёные: оба долгоживущих файла задачи, test_canary_doctor_owner, test_01m4axpy…canary_doctor,
  test_prune_abolished_rules, test_doctor*, test_gate_owner_marker, test_liveness.
- Планки acceptance_tests нет (plank-run: «планки нет»).

## Не сработало
- `pytest -n 4` в шаге: воркеры xdist падают «node down» — гонять последовательно.

## Где остановился
- Готово, PLAN status: ready, карта регенерирована.

## Чего не хватило
- —
