# Записка spec_auditor (визит по SPEC 8c4c68c6, девятый круг)

## Выяснено
- origin/main = 30496b05 (не сдвинулся); sha SPEC на диске = 8c4c68c6, совпадает с миссией.
- Решение №8.1 внесено полностью: FIFO env_file в AC-8 (SPEC:585-592), исход «каталог на месте env_file» в AC-4 (SPEC:390), строка мутации (SPEC:616).
- Новое отклонение (concerns, решаемо на гейте): AC-8 SPEC:588 «в журнале docker только два вызова config» — но `_docker_sockets` (acceptance.py:1576) зовёт `docker context inspect` до config при снятом DOCKER_HOST, а песочница stand его снимает (compose_run.py:386). Безопасная форма — DOCKER_HOST=unix://сокет (compose_run.py:767) или «config два, up/run нет».
- Прочие разделы без отклонений; факты по коду сверены на прошлых визитах и не менялись.

## Не сработало
- `$` и составные команды (`;`, `|xargs`, `cd && ls`) в Bash отклоняются; работают одиночные `git -C`, `grep -n` по абсолютному пути, Read.

## Где остановился
- SPEC-AUDIT.md сдан: verdict concerns (1 отклонение), status ready, guard ок.

## Чего не хватило
- Состав вызовов docker до первого config (context inspect в _docker_sockets) — нашёл только чтением кода.
