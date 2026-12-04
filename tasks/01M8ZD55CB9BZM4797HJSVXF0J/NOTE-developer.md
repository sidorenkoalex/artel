# Записка developer

## Выяснено
- Все требования 1–6 SPEC реализованы, PLAN.md status: ready.
- test_lint.py: раздел размера заменён на оставляемые имена (SUBPROCESS_CALLS,
  CHILD_*, SANDBOX_SOURCE_PATH, is_sandbox_source_path, _dotted, _mark_name,
  _function_params, _is_child_literal, _carries_child, _subprocess_calls).
  USEFIXTURES_MARK у guard свой (scripts/guard.py ~1968) — из test_lint снят.
- project_profile.py: кроме test_lint снят и импорт gitcmd (других
  пользователей не осталось после sandbox_sources_at).
- Четыре файла тестов удалены `git rm`; shared_state_rules правлен по а–г
  (id `01AAAAAAAAAAAAAAAAAAAAAAAA`, зерно `random.Random(20261204)`).
- Тесты затронутых модулей зелёные (134 + 156), plank-run 3 passed.

## Не сработало
- `pytest.main` в процессе для мутации — сторож conftest отказывает; мутацию
  проверял временной правкой guard с откатом.

## Где остановился
- Шаг завершён; код не закоммичен (коммит делает пульт).

## Чего не хватило
- Ничего существенного.
