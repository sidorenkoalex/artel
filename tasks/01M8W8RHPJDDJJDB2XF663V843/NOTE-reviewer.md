## Выяснено
- Итерация 1: changes_requested, R1-F1 (major): `profile_refusal` проверяет runner только при PROFILE_PRESENT; запись-компонент без `weakening_scope` годна для `targets.target`, но `profile_of` = «не прочитан» → ветка `_reported_component` отдаёт '' даже при `runner: pytest-own`; фон падает в `full_suite_limit`.
- Карта свежа (разница только built_at_sha). Тесты файла задачи 12 passed.

## Не сработало
- `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py` висит в среде роли; с `-n 4` — node down. Сторож отверг `-x --timeout 120` как «полный прогон».
- plank-run: планки нет (всё в tests/).

## Где остановился
- REVIEW.md итерации 1 записан. На итерации 2 проверить: ветка компонента только при PROFILE_PRESENT (или runner по полям), и новый тест в tests/ на «pytest-own + нет weakening_scope».

## Чего не хватило
- Связи «какие поля targets.check не требует у компонента, а profile_of требует» (repo_context.py:184-189 vs targets.PROFILE_FIELDS).
