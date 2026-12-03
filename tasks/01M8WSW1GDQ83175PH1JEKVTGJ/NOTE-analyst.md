# Записка analyst

## Выяснено
- Адреса Фактов ТЗ совпадают с кодом ветки: artifact_branch.py write_commit:264, _write:434, read_tree:937, _cat_blobs:999, _blob_text:1034, materialize_task_dir:1069; acceptance.py materialize_from_branch:3635, _docs_revision:3711; store.py record_fixation:1445 (fix:1467, external_artifact_sha:1475).
- CR-16 уже в коде (hook_refusal_text:510 в artifact_branch.py); строки «Порядок: после» в ТЗ нет — merge_after не ставлю.
- orchestrator/docs_batch.py и tests/test_docs_batch.py на базе нет.
- ТЗ достаточно — пишу SPEC (9 AC, 6 файлов зоны, рамка Оператора $60). Сигналы деления: зоны ≥5, budget ≥30 — дано обоснование монолита (AC-5 общий порог 25 % на требования 2–5; artifact_branch.py несёт и чтение, и запись).
- Имя помощника чтения (на усмотрение аналитика): artifact_branch.read_files(task_id, rev, paths) -> dict.

## Не сработало
- Bash с `cd`/переменными/ls требует подтверждения — работает только одиночная команда с абсолютным путём (grep, git -C).

## Где остановился
- SPEC.md написан, status: ready, `scripts/guard.py` — ок. Шаг завершён.
- Правка теста Факта 9 записана требованием 8 как условная — мандат подаёт Оператор в ANSWER на гейте SPEC (в «Меняемое поведение» не внесена: это добавление подмены, а не смена литерала).

## Чего не хватило
- Ничего существенного.
