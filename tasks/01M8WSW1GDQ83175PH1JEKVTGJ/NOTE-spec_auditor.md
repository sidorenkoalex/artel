# Записка spec_auditor (аудит 4, spec_sha fda23cac)

## Выяснено
- База 97c8d1f3 та же; адреса SPEC подтверждены (write_commit :264, materialize_task_dir :1069/:1097–1100, materialize_from_branch :3635, _docs_revision :3711–3715, record_fixation :1445/:1467/:1475, SpyRun :1326/:1373–1374/:1397/:1422, fake_git :1460/:1495–1497).
- Решение гейта №3 перенесено в AC-7. Но: в режимах (б) SpyRun по умолчанию и (д) fake_git `ls-tree` получает пустой успех (sandbox.py:1424–1426; fake_git :1517–1519) → `gitcmd.ls_tree_files` (gitcmd.py:2245–2258) отдаёт [] → чтение не начинается, пакет с непустым входом не идёт даже при подменённой голове. Утверждение «путь пакета исполняется» в (б)/(д) ложно — отклонение К-3 (concerns).
- Опыт git 2.50.1: cat-file --batch формы missing/tree/blob как в SPEC; --index-info: «Ignoring path» rc 0, файл поверх каталога rc 0 молча; ls-tree поддельного sha — 128.

## Не сработало
- Bash с `$(...)`/`{...}` в python -c просит подтверждения — скрипт опыта писать файлом в каталог документов и убирать task-rm.

## Где остановился
SPEC-AUDIT.md: verdict concerns (К-3), status ready.

## Чего не хватило
Сведения, что SpyRun/fake_git отвечают пустым успехом на ls-tree — искал по коду sandbox.py.
