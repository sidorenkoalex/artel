# Записка spec_auditor — 01M8NKD6GPKEXYKSN6N7GSSGPY (шестой аудит, SPEC 59bf50dc)

## Выяснено
- Решение №5 перенесено (требование 4 порядок, требования 7–8, AC-2 (и) с задачей живого lease, AC-6 (з) новой редакции).
- Факты по origin/main 30496b05 сходятся: gitcmd.py:1490/1680/1774 (subprocess.run), :1797/1834 (Popen); _send идёт через in_repo (artifact_branch.py:166–169, 564–589); fixation.ref_drift через read→ref_head→in_repo.
- Опыт git 2.50.1: `ls-remote origin` без origin — код 128 (как у недоступного); `remote get-url origin` без origin — код 2. Отличить «не настроен» от «не ответил» можно только иной командой git (`git remote`/`remote get-url`) — её AC-2 (и) тоже ломает кодом 128.
- Образец has_no_remote (gitcmd.py:2052–2058: код 0 и пусто) под подменой 128 даёт «настроен»; образец _origin_configured (artifact_branch.py:564–570: код≠0 → не настроен) даёт skip — AC-2 (и) красный на реализации, верной по SPEC.

## Где остановился
SPEC-AUDIT.md сдан: verdict concerns, status ready, guard ок. Одно отклонение — подмена AC-2 (и) «всё, кроме ls-remote» ломает проверку настройки origin (варианты а/б/в, дефолт а). Справочно: read(text=True) — строка; порядок исключений при сбое git.

## Не сработало
- Bash с `$?`, `;`, подоболочкой, `sed -i` требует подтверждения — запускал команды git по одной, правил через Edit.

## Чего не хватило
Рабочая копия на 35 коммитов позади origin/main — номера строк сверять через git show origin/main.
