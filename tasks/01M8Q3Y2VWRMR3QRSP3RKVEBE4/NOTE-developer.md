# Записка developer

## Выяснено
- guard: LONG_LIVED_FUNCTIONS_MANIFEST_NAME, long_lived_function_digests, render/parse_long_lived_functions_manifest (рядом с перечнем файлов).
- advance_gates/acceptance.py: blob_bytes (blob_sha256 на нём), long_lived_functions_manifest(_rel), head_function_digests, _functions_detail/_function_problems; сверка функций в _long_lived_manifest_refuses вне `if digests:`, причины обеих сверок через «; ».
- tests_writing._tests_writing_manifest_gate: оба перечня одним commit_files, деталь «, N функций»; неразбор — GateRefusal(LONG_LIVED_ACTION).
- amend.py: _lock_functions, _refuse_foreign_functions_file, _unparsable_worktree_files, _functions_note; обе формы. _amend_plank_only/_amend_with_long_lived получили ключевой functions=None.
- Тесты задачи: 20 + 19 + 16 зелёные; прежние модули amend/long_lived — 140 passed.
- docs/deferred/long-lived-ownership-by-manifest*.md удалены; приложение docs/adr/README.md в PLAN проверено `git apply --check`; карта регенерирована.

## Не сработало
- `pytest -n` в шаге: все воркеры «node down» — гонять последовательно.
- Перенаправление `> $D/...` в Bash отклоняется — файлы писать через python.

## Где остановился
- Шаг завершён, PLAN status: ready.

## Чего не хватило
- Формата приложения PLAN искал в guard.plan_appendices: раздел «## Приложение…» с блоком ```diff.
