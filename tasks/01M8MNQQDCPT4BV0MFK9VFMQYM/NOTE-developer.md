# Записка developer

## Выяснено
- Реализация: `orchestrator/doctor/project_checks.py` — `PUSH_WHITELIST_SKIP`, `artifacts_push_skip_reason(entry)` (через `doctor.targets.push_whitelisted`), пропуск первым в `check_artifacts_push(check_name, clone, entry)`.
- Док: `docs/target-onboarding.md` пункт 3 переписан; карта регенерирована.
- Тесты: долгоживущие задачи + соседние doctor-тесты проектов — зелёные (64 + 253 passed).

## Не сработало
- `ls` в Bash нет; grep по относительному пути после `cd` требует подтверждения — использовать абсолютные пути или `git grep`.

## Где остановился
- Готово, PLAN.md status: ready.

## Чего не хватило
- —
