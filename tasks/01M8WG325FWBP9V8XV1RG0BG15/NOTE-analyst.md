# NOTE-analyst

## Выяснено
- ТЗ хватило для SPEC: в SPEC.md 9 требований и 6 критериев (AC-1..AC-6), status: ready, guard: ок.
- Адреса ТЗ сверены с кодом: `prune.py` (`_log_candidates`:67, `_newest_mtime`:101, `_canary_diag_candidates`:266, `_print_report`:297, `cmd_prune`:353), `projects._backup_copy`:1050 (режим "xb"), `tests/sandbox.py` (`TempfileInTestRoot`:626, `isolate_orphan_sweep`:655, вызов в `TmpRootTest`:1644, `RealGitSandbox`:1928). В `prune` пока нет `import tempfile`.
- Бюджет: «Рамка: $15» в ТЗ — только подсказка при `new` (`catalog._tz_calibration_inputs`), потолок задаёт `budget_usd` из SPEC. Поставлен пол $25 (`config.BUDGET_CALIBRATION_FLOOR_USD`); по калибровке задача тянет на ~$40, гейт SPEC может напечатать «рамка ниже калибровки».
- Guard: сигнал «файлов зоны ≥ 5» сработал, поэтому в SPEC есть раздел «Оценка объёма» с обоснованием монолита и прогнозом диффа 30 КиБ. Решение о монолите — за Оператором.

## Не сработало
- Нет.

## Где остановился
- SPEC готов. Мандата `ANSWER-CR19-mandate-b.md` в каталоге документов задачи нет: ТЗ ссылается на него «рядом с ТЗ».

## Чего не хватило
- Порог прогноза диффа: половина `REVIEW_SNAPSHOT_DIFF_MAX_BYTES` (256 КиБ), то есть 128 КиБ (`config.py`:675, `SPLIT_SIGNAL_DIFF_FORECAST_RATIO`). Искал его по имени «CAPACITY» и не нашёл.
