## Выяснено
- ТЗ достаточно; SPEC.md написан, status: ready, guard ок.
- Факты ТЗ сверены с кодом: check_artifacts_push — project_checks.py:123-136, вызов из project_entry_checks:56-57 (ROLE_SKIP раньше); push_whitelisted — targets.py:646-651 (merge_gate != "operator"); пункт 3 docs/target-onboarding.md — строки ~114-118.
- Поверхность AC-1 названа: orchestrator.doctor.project_checks.artifacts_push_skip_reason(entry) -> str | None (новое публичное имя). Проверка наличия клона должна стоять после решения о пропуске (AC-2 случай б).

## Не сработало
- Ничего.

## Где остановился
- Шаг завершён: SPEC готов к аудиту.

## Чего не хватило
- Ничего существенного.
