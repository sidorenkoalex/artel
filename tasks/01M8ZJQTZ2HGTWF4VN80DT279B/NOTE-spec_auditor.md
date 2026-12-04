# Записка spec_auditor — 01M8ZJQTZ2HGTWF4VN80DT279B (аудит 3)

## Выяснено
- Решение №2.1 (внешний проект с профилем через FunctionsSandbox.as_external, manifest_boundaries.py:209) внесено в SPEC; ModuleSandbox наследует FunctionsSandbox (module_exit.py:190) — as_external доступен без правки стенда.
- Пропуск пункта без профиля подтверждён: fsm_advance.py:620-625, preflight.py:332-335.
- У внешнего проекта предпроверка файлы модуля не берёт (preflight.py:303-305) — контролю AC-4 не мешает.

## Не сработало
- Составные команды bash (`;`, `|`) требуют подтверждения — по одной команде.

## Где остановился
- SPEC-AUDIT.md: pass, отклонений нет.

## Чего не хватило
- Ничего существенного.
