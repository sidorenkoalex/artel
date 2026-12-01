# Записка developer

## Выяснено
- guard: LONG_LIVED_FUNCTIONS_MANIFEST_NAME, long_lived_function_digests, render/parse_long_lived_functions_manifest (рядом с перечнем файлов).
- advance_gates/acceptance.py: blob_bytes, long_lived_functions_manifest(_rel), head_function_digests, _functions_detail/_function_problems; сверка функций вне `if digests:`, причины через «; ».
- tests_writing._tests_writing_manifest_gate: оба перечня одним commit_files, деталь «, N функций».
- amend.py: _lock_functions, _refuse_foreign_functions_file, _unparsable_worktree_files, _functions_note; обе формы.
- Возврат из verifying: байтовый re на уровне модуля guard ронял test_guard_test_groups — заменён счётом байтов.
- Итерация 2 ревью (R1-F1): разбор перечня функций принимал только ASCII-имена. Теперь `_FUNCTIONS_MANIFEST_LINE` = `<sha>  <путь>::(.+)`, остаток делится по `::` на 1–2 сегмента, каждый `isidentifier()`. Сторож — tests/test_guard_functions_manifest.py (4 теста, проверен двумя мутациями). Все три файла задачи зелёные (20 + 19 + 16), карта регенерирована.

## Не сработало
- `pytest -n` в шаге: воркеры «node down».
- Bash с переменными/heredoc/cp в /tmp требует подтверждения — мутации делать через Edit.

## Где остановился
- R1-F1 закрыт, REVIEW реестр — разметка fixed описана в PLAN; PLAN status: ready.

## Чего не хватило
- Ничего существенного.
