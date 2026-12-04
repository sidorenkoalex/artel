# Записка test_author — 01M91M3VG02BM68M0GAKXF13RT

## Выяснено
- Планка: `acceptance_tests/test_program_thresholds_removed.py` (AC-1, AC-2; разовый, красен на базе провалом assert) и `acceptance_tests/test_total_spent_across_projects.py` (AC-3; разовый, зелёный с рождения). Долгоживущих файлов нет (SPEC «Не входит»).
- AC-1: песочница `_MultitargetTmpRootTest` + `cmd_init`/`cmd_new`; `spawn_agent` даёт новый `FakeProc` на вызов, попытки = `popen.call_count`; маркер PLAN.md в `artifact_branch.docs_dir`. На базе журнал несёт записи 70% и 90%.
- AC-3: обе задачи через `store.insert_task`, траты — `store.update_task` (указание Оператора), сумма 82.0.
- Стаб (снят вызов в `_account_step`, переименованы константы/функции) → 3 passed; код восстановлен `git checkout --`.
- preflight пройден.

## Не сработало
- —

## Где остановился
- Планка готова, шаг сдан.

## Чего не хватило
- Ничего существенного; `cat`/`ls` в Bash шага недоступны — читать через Read.
