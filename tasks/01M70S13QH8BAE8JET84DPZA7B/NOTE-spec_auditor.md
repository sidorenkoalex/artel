# Записка spec_auditor (визит по SPEC 42d58e7e, пятый круг)

## Выяснено
- origin/main = 30496b05; от 25f393cb отличается только targets.py (sandbox_error) — строки acceptance.py сходятся.
- Решения №4.1–4.3 внесены. Опыт git подтверждает метки ls-files -v (H/h/S), маску без --literal-pathspecs, ссылку без коммита (исходный путь diff 1), путь через незакоммиченную ссылку на каталог — ls-files 1.
- НОВОЕ (отклонение 1): `git replace <blob HEAD> <blob правки>` без коммита — ls-files -v `H`, `--literal-pathspecs diff --quiet HEAD` = 0 (с `--no-replace-objects` = 1). Чистящий фильтр (.gitattributes filter=x + `git config filter.x.clean "/bin/cat копия"`) — diff 0. role_git.py не отказывает ни `replace`, ни `config filter.*` (:65, :312-323).
- Вне зоны: refs/replace в общем клоне подхватывает `worktree add` — дерево мержа получает правленое содержимое (опыт).
- Гейт зон (:852) раньше прогона приёмки (:909) в in_dev — закоммиченная правка отсекается.

## Не сработало
- `ls`, `cat`, `cd`, `$?` в Bash — песочница/PATH отказывают; работают git show/grep и python3 heredoc (PATH для subprocess задавать с /bin).

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready, guard ок.

## Чего не хватило
- Нет перечня механизмов git, скрывающих правку от diff (replace, filter, флаги индекса) — собирал опытом.
