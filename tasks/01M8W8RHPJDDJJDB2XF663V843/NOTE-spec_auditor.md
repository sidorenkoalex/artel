# Записка spec_auditor — 01M8W8RHPJDDJJDB2XF663V843 (аудит 3, SPEC 5cc3a021)

## Выяснено
- ГЛАВНОЕ: у КОМПОНЕНТА поле `install` — вид "command" (targets.py:138 → `_profile_value_error("list")`), пустой список отвергается: опыт `targets.check` на записи пульта + `install: []` → TargetsError «поле 'install' — пустой список»; то же сказано в targets.yaml:51-52. Тогда `repo_context.profile_of` → PROFILE_UNREAD (repo_context.py:169-172) → отказ «не прочитан». AC-1 (SPEC.md:66-72) и AC-4 («запись вида AC-1») невыполнимы. `list0` (targets.py:67) — вид поля у test_profile, не у компонента. Ошибка пришла из решения Оператора №2.1.
- Опыт: на компоненте годны `select: []`, `report_args: []`, `tools: {}`, `runner: pult-pytest`, `report: pult-vitest`, команда не pytest, `runner: pytest-own`, непустые select/report_args/install. Значит AC-3 случаи представимы; замена `install: []` на `select: []`/`report_args: []` в AC-1 сохраняет цель решения.
- Зоны: docs/codebase-map.md и tests/ — в COMMON_ZONES (config.py:988).
- Существующие тесты (01m5npk, 01m5pwfg texts) не ломаются.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, status ready.

## Чего не хватило
- Вид поля компонента отличается от вида поля профиля: COMPONENT_FIELDS (targets.py:136-153) переопределяет `install` на "command".
