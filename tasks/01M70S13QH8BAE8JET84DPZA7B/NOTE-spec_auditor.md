# Записка spec_auditor (визит по SPEC 19bc0017, восьмой круг)

## Выяснено
- origin/main = 30496b05; код сверять `git show origin/main:<путь>`. Факты SPEC по коду сходятся (_compose_prepare :1821, is_file :1836, _compose_report_run :1878, _report_run :2024, образец ветки :3118-3123, workspace.path :250, clone_path :78, is_protected_path :884, doctor compose_record_checks :768).
- Решения №7.1–7.3 внесены: строка мутации снята (остаток только в «Материалах», SPEC:849), треб. 14 + случай FIFO AC-6 (большой, дочерний процесс 30 с), (м) дополнен.
- Опыт (временный каталог): core.worktree=../.. в клоне на рабочую копию не влияет (ls-files -v H, ls-tree HEAD — настоящая запись, symbolic-ref норм) → случай (л) доходит до треб. 13 и ловит мутацию «без --full-tree».
- Опыт: `hash-object --no-filters` на FIFO висит (таймаут 3 с); gitcmd.git без timeout (gitcmd.py:1490). Треб. 14 для env_file (SPEC:266-268) без случая в AC-8 и без исхода в AC-4 → отклонение (concerns).
- Треб. 14 для шаблона недостижимо после is_file (is_file ложен для FIFO/каталога/OSError) — тестом не ловится, но безвредно.
- Прочие файлы с compose_env_template (compose_record.py, target_set_block.py) раннер/doctor не зовут.

## Не сработало
- `$` в Bash отклоняется (simple_expansion); работает python3 heredoc.

## Где остановился
- SPEC-AUDIT.md сдан: verdict concerns (1 отклонение — треб. 14 для env_file без критерия), status ready, guard ок.

## Чего не хватило
- Нет таймаута у gitcmd.in_repo — узнал только из кода git().
