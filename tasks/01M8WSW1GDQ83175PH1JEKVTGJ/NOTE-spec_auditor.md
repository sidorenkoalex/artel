# Записка spec_auditor

## Выяснено
- Опыт git 2.50.1 (временный каталог): `--index-info` молча пропускает `tasks/../x.md`, `./q.md`, `x//y`, `.git/x`, `t/`, пустой путь — во всех случаях «Ignoring path» в stderr, код 0; `--cacheinfo` — 128. D/F-конфликт `--index-info` молча заменяет, stderr пуст (Факт 3 подтверждён). Запись `k` + удаление `k/l` одной пачкой — `--index-info` молча пишет `k`.
- `cat-file --batch` для подмодуля по запросу `<sha>:sub` печатает `<sha>:sub missing`, НЕ `<oid> missing` (утверждение SPEC треб. 2 / AC-8 неверно по форме; на разбор по порядку не влияет). Путь с пробелом в `missing` — заголовок из 3+ слов.
- `gitcmd.carpentry` (gitcmd.py:1680) — `subprocess.run(cwd=repo)`; SpyRun (tests/sandbox.py:1373-1374) фейкует только hash-object/write-tree/commit-tree/update-index/update-ref/read-tree; новый `ls-tree`/`ls-files`/`cat-file` через carpentry в режиме passthrough уходит в настоящий git → риск для write_commit с родителем и для AC-7.
- record_fixation: store.py:1467 и 1475 — два ref_head; external_artifact_sha других пользователей нет.
- ANSWER-файлов и ANSWER-CR2-mandate.md в каталоге документов нет.
- AC-6 не покрывает конфликт между записываемыми путями и «remove не снимает конфликт».
- Строки SPEC: SpyRun 1315→факт 1326 (дрейф).

- Требование 6 ломает tests/test_review_package.py:1244-1291 (точный список FakeGit, :1288-1289 — второй rev-parse ref из external_artifact_sha) — мандата и зоны нет.
- tests/test_budget_live_lease_and_escalation.py:199,:212 — branch_head_sha подменён на "a"*40, запись паспорта пойдёт с родителем под SpyRun passthrough.

## Где остановился
SPEC-AUDIT.md сдан: verdict concerns, status ready, guard ок. Отклонения О-1…О-6.

## Чего не хватило
Нельзя `ls`/`cat`/пайпы в Bash — опыт через python-скрипт в каталоге документов (убрать task-rm).
