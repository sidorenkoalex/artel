# Записка spec_auditor — 01M8WA2G09V3WKKBXRDYHH2FZS

## Выяснено
- Четвёртый аудит (spec_sha 37de4a7c…). Решения гейта №1.1–3.2 исполнены; А-1 и Ф-2 прошлого аудита сняты.
- Вердикт concerns, одно отклонение Ф-1: AC-3 называет `gitcmd.subprocess.run` единой точкой запуска процессов, но `gitcmd.read_env` (`:1797`) и `read_stream` (`:1834`) идут через `subprocess.Popen`. Предложено заглушить и `Popen` или сузить слова. В перечне также пропущен `subprocess.run` на `:892`.
- Замечание без отклонения: AC-1 не ловит «hook declined где угодно в строке [remote rejected]».
- AC-5 выполним: в `AutoCycleTest` нет настоящего origin (успех досылки не сбросит счёт); `_advance_verifying_poll` (`auto.py:511`) при «идут» спит и возвращает False.

## Не сработало
- `cd … && cmd` и `$W` в Bash отклоняются — нужны абсолютные пути.

## Где остановился
- SPEC-AUDIT.md записан, status ready, guard ок.

## Чего не хватило
- Ничего существенного.
