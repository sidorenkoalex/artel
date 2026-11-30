# Записка spec_auditor (визит по SPEC 7679d2ff, шестой круг)

## Выяснено
- origin/main = 30496b05; строки SPEC (по 4a90f245 +6) сходятся: _inside_tree :1690, _compose_prepare :1821, _report_run :2024, report_run :5119; workspace.path :250, clone_path :78, in_repo :1698, role_git BUILTINS :56-69 (replace, tag, symbolic-ref, config).
- Решения №5.1–5.3 внесены (треб. 10–12, случаи (д)–(и)).
- Опыт git 2.50.1: ls-tree -z HEAD -- deploy/env.template отдаёт запись из подкаталога; ls-tree с маской [e] не совпадает ни с литералом, ни без.
- НОВОЕ (отклонение 1): HEAD рабочей копии → `symbolic-ref HEAD refs/tags/<ветка задачи>` + `git config core.warnAmbiguousRefs false` → `rev-parse --abbrev-ref HEAD` = имя ветки (on_task_branch True), HEAD несёт закоммиченную правку шаблона, refs/heads/<ветка> не тронута (гейт зон пуст), refs/replace пусты, общий каталог — клон. Треб. 9–12 проходят. Без warnAmbiguousRefs=false abbrev даёт `tags/<ветка>`.
- Меньшее: случай (е) не задаёт безопасную форму команды фильтра clean.

## Не сработало
- ls/cat/cd в Bash отказывают; работают git show/grep и python3 heredoc (PATH с /bin).

## Где остановился
- SPEC-AUDIT.md сдан: verdict concerns, status ready, guard ок. Отклонения: 1) HEAD на тег с именем ветки; 2) форма фильтра clean в (е).

## Чего не хватило
- Перечня способов сменить HEAD рабочей копии мимо ветки задачи (symbolic-ref на теги/refs/*) — собирал опытом.
