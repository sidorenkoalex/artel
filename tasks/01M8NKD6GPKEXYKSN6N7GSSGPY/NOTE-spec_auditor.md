# Записка spec_auditor — 01M8NKD6GPKEXYKSN6N7GSSGPY (седьмой аудит, SPEC b75c547d)

## Выяснено
- Диф SPEC 59bf50dc→b75c547d (`git diff <blob> <blob>` в рабочей копии) — ровно решение №6.1: AC-2 (и) пропускает к настоящему git `ls-remote`, `git remote`, `remote -v`, `remote get-url origin`, `git config remote.origin.*`; тип ответа уточнён (`read` с `text=True` — строка); исключения AC-2 (и) — без git.
- Опыт git 2.50.1 (/tmp/aud7r): без origin `git remote` — 0 и пусто, `remote get-url origin` — 2, `config --get remote.origin.url` — 1. Подтверждает решение №6.1.
- origin/main: `_origin_configured` artifact_branch.py:564–570 (`remote get-url origin`), `has_no_remote` gitcmd.py:2052–2058, `read` gitcmd.py:1750–1778, `git` gitcmd.py:1490 (text=True).

## Где остановился
SPEC-AUDIT.md: verdict pass, status ready.

## Не сработало
- Bash с `;`/`$?`/`cd` требует подтверждения — git по одной команде через `&&`.

## Чего не хватило
Рабочая копия позади origin/main — номера строк через `git show origin/main:<файл>`.
