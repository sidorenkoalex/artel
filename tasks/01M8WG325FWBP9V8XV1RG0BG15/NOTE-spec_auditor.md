# NOTE spec_auditor (аудит 3, spec_sha 5974f328)

## Выяснено
- Опыт (python 3.13, darwin): os.utime(..., follow_symlinks=False) у ссылки даёт lstat 1000 при цели 2000 — AC-1 с f.txt ловит мутацию «ссылка по lstat»; Path.glob("*") берёт скрытые файлы.
- Факты SPEC сверены: prune.py (_newest_mtime :101, _print_report :297, _remove_dirs :338), acceptance.suite_results_dir = LOGS/fullsuite-results (:4698), projects._backup_copy :1050 / имя :1060, _backup_stamp :392 (%Y%m%dT%H%M%SZ), fsm_merge_gate :268 worktree add --detach, sandbox :626/:655/:1633/:1928, artel.py:713 справка.
- Существующие вызовы cmd_prune в tests — только на TmpRootTest/InitializedTmpRootTest/RealGitSandbox; target-set в тестах prune не зовётся → чужие тесты не ломаются.
- Остались мелкие: «оставлен — есть .git» и «нечего убирать» не заданы; ссылка в .artel/runners не проверяется AC-5; промежуточное состояние in_dev (temp в cmd_prune без изоляции песочницы) — тесты с --execute ходят в системный temp.

## Где остановился
Готово: SPEC-AUDIT.md сдан (concerns, 3 мелких отклонения, status ready), guard ок.

## Не сработало
- `cd /tmp` и `$?` в Bash отклоняются; опыт — `python3 -c` с tempfile.mkdtemp без cd.

## Чего не хватило
—
