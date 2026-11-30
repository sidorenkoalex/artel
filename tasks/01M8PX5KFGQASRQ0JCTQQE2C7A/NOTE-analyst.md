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

- Шаг 3 (возврат с spec_gate, 2-е решение, решения 1–4): решение 2 требует, чтобы тест звал `_field_protection`/`_ComposeGit.file_refusal` с меткой `extends.file`, — в долгоживущем файле это признак guard «закрытое имя» (scripts/guard.py SIGN_PRIVATE_NAME). Решение по правилу скила («функция закрыта — назови публичное имя»): в AC-5 заказаны публичные `compose_field_protection`, `compose_regular_file_problem`, `compose_git_file_refusal`. Решение 1 — запоминание с остатком глубины (требование 3, AC-6 ромб 4/6 и 4/5 файлов при обоих порядках). Решение 3 — счёт вызовов git по `base.yml` (AC-6). Решение 4 — AC-8 «тестом не проверяется — держит гейт пульта».

- Шаг 3 завершён: требования 3–4, AC-5, AC-6, AC-8 и «Материалы» обновлены, guard ок, status: ready, бюджет 40.

- Шаг 4 (3-е решение гейта, решения 1–3): требование 3 — запоминание с НАИМЕНЬШИМ остатком, пропуск при текущем ≥ запомненного; требование 6 — для compose_file `compose_key_refusal` с одним аргументом («в compose_file …»); требование 4 и AC-5 — отказ «extends.file <путь> — не прочитан как UTF-8 (…)», случай `\xff`; AC-6 — мутация «сравнение перевёрнуто». Заметка: у compose_file текст UTF-8 без тире («compose_file {rel} не прочитан…», acceptance.py:2173), у extends.file по решению — с тире. guard ок, status: ready, бюджет 40.

- Шаг 5 (4-е решение гейта, решение 1, отклонение П-1): требование 3 — раннер перечисляет ссылки только выводом `compose_extends_refs`; AC-5 — раннерный случай `compose_file` с `service:` → `file:` на файл вне no_paths (метка extends.file, путь, строка, без docker); AC-6 — подключённый файл с `service:` → `file:` на третий файл вне no_paths — отказ; мутация «раннер разбирает сам» в AC-5/AC-6; «Материалы» дополнены. guard ок, status: ready, бюджет 40.

## Где остановился
- SPEC.md написан (status: ready, 8 AC, budget 40, обоснование монолита по сигналу budget ≥ $30), guard ок.
- Поверхности: `compose_key_refusal(text)` (есть), новые публичные `compose_extends_refs(text)`, `compose_extends_path(ref_rel, value)`.

## Чего не хватило
- Факт, что ветка задачи отстаёт от origin/main и не несёт кода, на который ссылается ТЗ, — нашёл только после пустого grep.
