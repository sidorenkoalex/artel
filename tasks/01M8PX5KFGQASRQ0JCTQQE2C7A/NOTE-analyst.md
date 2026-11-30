# Записка analyst

## Выяснено
- Ветка задачи (база 34aead62f) НЕ содержит кода SPEC 01M70S13: `compose_key_refusal`, `_ref_key_at`, `_ComposeGit`, `_compose_paths_refusal` есть только в `origin/main` (мерж fdf48429c; ветка отстаёт на 23 коммита). На базе `COMPOSE_OVERRIDE_RULE` — версия «3: …», в origin/main — «4: …». Разработчику нужна подтяжка main до правки.
- origin/main:orchestrator/acceptance.py — `compose_key_refusal` ~1945, `_ref_key_at` ~1927, `_ComposeGit.file_refusal` ~2139, `_compose_paths_refusal` ~2156, `COMPOSE_OVERRIDE_RULE` ~1378.
- Существующие тесты требуют от `COMPOSE_OVERRIDE_RULE` слов compose_file, compose_env_template, include, extends, env_file, «вне дерева», privileged, ssh и `+init` в части до первой `;` (tests/test_01m70s13…_protection_rules.py:240, test_01m6qrmy…_compose_tree_bounds.py:733, test_01m70s01…_override_rule.py).
- ТЗ достаточно — пишу SPEC, не QUESTIONS.

## Не сработало
- `ls` в шелле нет; запись в /tmp отклоняется — читать origin/main через `git show`/`git grep`.

- Шаг 2 (возврат с spec_gate, решения 1–6): правлю SPEC — требования 3–4, AC-1/2/5/6. `compose_key_refusal(text)` сейчас пишет «в compose_file ключ …» — для «<файл>» решения 5 ввожу необязательный второй аргумент имени (по умолчанию compose_file), существующие тесты зовут с одним аргументом.

- Шаг 2 завершён: решения 1–6 внесены в требования 1, 3, 4, 6 и AC-1/2/5/6, сводка «решение → критерий» — в «Материалах»; guard ок, status: ready, бюджет 40 без изменений (8 AC, 3 зоны).

## Где остановился
- SPEC.md написан (status: ready, 8 AC, budget 40, обоснование монолита по сигналу budget ≥ $30), guard ок.
- Поверхности: `compose_key_refusal(text)` (есть), новые публичные `compose_extends_refs(text)`, `compose_extends_path(ref_rel, value)`.

## Чего не хватило
- Факт, что ветка задачи отстаёт от origin/main и не несёт кода, на который ссылается ТЗ, — нашёл только после пустого grep.
