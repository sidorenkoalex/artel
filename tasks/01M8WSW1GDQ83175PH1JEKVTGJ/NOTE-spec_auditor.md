# Записка spec_auditor (аудит 3, spec_sha 9d2eedaf)

## Выяснено
- База 97c8d1f3 не сдвинулась с аудита 2: адреса write_commit :264, materialize_task_dir :1069/:1097/:1102/:1110/:1114, materialize_from_branch :3635/:3680/:3711, record_fixation :1445/:1467/:1475, fixation.fix→_read_ref→ref_head :57/:65, external_artifact_sha :75, SpyRun :1326, _PLUMBING :1373–1374, passthrough :1422, test_review_package :1140/:1212–1218/:1288–1289, test_artifact_materialization :104 — подтверждены.
- Решение гейта №2 (режимы AC-7 (а)–(д)) перенесено в SPEC дословно по смыслу.
- Находка К-2: SpyRun (оба режима, sandbox.py:1396–1398 — до ветки passthrough) и fake_git (:1495–1497) отвечают кодом 1 на `rev-parse --verify … refs/artifacts/…` → materialize_task_dir возвращает "" до чтения (:1098–1100), materialize_from_branch получает revision "" (`refs/artifacts/<id>^{commit}` тоже под префикс) и читает по имени прежним путём. Режим (г) без подмены gitcmd.git — голова из настоящего git, ссылки нет → "". Сравнения чтения в (б)–(д) пусты, если тест не подменит голову (branch_head_sha/ref_head); SPEC этого не задаёт.

## Не сработало
- `cd X; grep …` в Bash просит подтверждения — только относительные пути от рабочего каталога.

## Где остановился
SPEC-AUDIT.md сдан: verdict concerns (К-2), status ready, guard ок. Опыт git (ls-tree поддельного sha → 128; cat-file → missing) подтвердил режимы (в)/(г)/(д).

## Чего не хватило
Быстрого способа видеть, какие префиксы ссылок песочницы считают отсутствующими (_ABSENT_REF_PREFIXES, sandbox.py:1310).
