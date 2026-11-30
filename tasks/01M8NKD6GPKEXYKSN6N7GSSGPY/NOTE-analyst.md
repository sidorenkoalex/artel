# Записка analyst

## Выяснено
- Шаг 7 (шестой возврат с spec_gate, одно решение, вариант (а) аудита).
- AC-2 (и) переписан: код 128 — всем запускам git проверки `task-branch-sync`, кроме `ls-remote` и проверки настройки `origin` (`git remote`, `git remote -v`, `git remote get-url origin`, `git config` с ключами `remote.origin.*`); прочие подкоманды `git remote` подменяются; исключения требования 2 в (и) — без запуска git.
- Требование 8: тип подменного ответа — строки при `text=True` или у `gitcmd.git`, байты у `gitcmd.read` без `text=True`.
- Сверено по 30496b05: artifact_branch.py:564–570 `_origin_configured`, gitcmd.py:2052–2058 `has_no_remote`, :1750–1753 `read(text=...)`.
- Дописан шестой блок «Решений Оператора на гейте SPEC». Budget 40, guard ок, status: ready.

## Не сработало
- `ls` в Bash недоступен (command not found) — пользовался grep/Read.

## Где остановился
- Готово, guard ок.

## Чего не хватило
- Ничего: решение несло адреса строк.
