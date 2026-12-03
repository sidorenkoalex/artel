# Записка аналитика

## Выяснено
- ТЗ достаточно; SPEC.md написан, status: ready, guard ок.
- Адреса ТЗ сверены на HEAD ветки: `RealPultGitTest.setUp` — tests/test_git_fixation.py:541; `_TransitionSandbox` — tests/test_long_lived_transitions.py:143; помощники части «а» в tests/sandbox.py: `_stand_env_key` :1376, `_template_dir` :1390, `no_stand_templates` :1447, `count_git_launches` :1461, `_SANDBOX_CONFIG_DIR` :434.
- Имена, заданные SPEC: помощник шаблона `_pult_stand_template` (уровень модуля tests/test_git_fixation.py); атрибуты `_TransitionSandbox`: `BASE_FILES`, `BASE_MESSAGE`, `INITIAL_STATE`; хук `before_base`; литерал зерна 20261203.
- Сигналы деления: 6 файлов зоны и budget 70 (рамка ТЗ) — в SPEC обоснование монолита (критерии ТЗ связывают обе половины).
- Раздела «Зелёный с рождения» нет: каждый случай первой строкой утверждает hasattr нового помощника — на базе красный.

## Не сработало
- guard сначала отказал: docs/invariants.md и scripts/guard.py упомянуты без классификации — добавлены в «Не входит».

## Где остановился
- Шаг завершён.

## Чего не хватило
- Ничего существенного; ТЗ содержало адреса и замеры.
