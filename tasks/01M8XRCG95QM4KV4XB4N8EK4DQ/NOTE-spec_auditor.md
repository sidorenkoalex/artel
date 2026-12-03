# Записка spec_auditor — 01M8XRCG95QM4KV4XB4N8EK4DQ (аудит 2, SPEC 6690339e)

## Выяснено
- Решения 1–6 гейта отражены в SPEC; цитаты guard.py:5299-5300, module_code.py:152-157, long_lived_transitions.py:160-165 верны.
- `base_sha` = голова main после базы: верно — cmd_new ветку не создаёт (catalog.py:816), workspace.ensure (workspace.py:316-325) создаёт её от origin main, куда база отправлена.
- Перечень «Состояние стенда» совпадает с stand_state (tests/sandbox.py:1493-1562).
- НОВОЕ: после cmd_new ссылка документов несёт путь `tasks/<id>/SPEC.md` (catalog.py:1232-1236) и тему с id → дерево (sha) в цепочке stand_state различается у двух песочниц с разными ULID; «id заменён меткой» этого не снимает. Нужен закреплённый id (подмена idgen.new_task_id литералом, catalog.py:970) либо сравнение деревьев по содержимому. Также `git worktree list --porcelain` несёт строки `HEAD <sha>`.
- Шпион before_base в AC-4 обязан звать исходный хук — иначе нет зерна/rng.

## Где остановился
- SPEC-AUDIT.md: verdict concerns, О-1…О-3.
