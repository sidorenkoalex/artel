# Записка spec_auditor — 01M8WA2G09V3WKKBXRDYHH2FZS

## Выяснено
- Аудит spec_sha 37de4a7c… — вердикт concerns, одно отклонение Ф-1: AC-3 называет `gitcmd.subprocess.run` единой точкой запуска процессов, но `gitcmd.read_env` (`:1797`) и `read_stream` (`:1834`) идут через `subprocess.Popen`. Предложено заглушить и `Popen` либо сузить слова «любым путём». В перечне «Материалов» пропущен `subprocess.run` на `:892`.
- Визит 03.12 (после возврата по бюджету): SPEC тот же, точки запуска процессов gitcmd перепроверены grep — Ф-1 в силе. В SPEC-AUDIT.md добавлен абзац о повторной сверке.
- Замечание без отклонения: AC-1 не ловит «hook declined где угодно в строке [remote rejected]».
- AC-5 выполним: в `AutoCycleTest` нет настоящего origin; `_advance_verifying_poll` (`auto.py:511`) при «идут» спит и возвращает False.

## Не сработало
- Составные Bash-команды (`;`, `&&`) и `$VAR` требуют подтверждения — одна команда, абсолютные пути.

## Где остановился
- SPEC-AUDIT.md: status ready, verdict concerns, guard ок.

## Чего не хватило
- Ничего существенного.
