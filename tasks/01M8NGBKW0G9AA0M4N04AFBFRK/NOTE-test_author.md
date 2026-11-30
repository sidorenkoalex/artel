# Записка test_author — 01M8NGBKW0G9AA0M4N04AFBFRK

## Выяснено
- Все AC — разовые, большие: дочерний pytest с модулем подмен `acceptance_tests/_probe.py` (`-p _probe`, каталог планки в PYTHONPATH), режимы — `ARTEL_PROBE_MODES`, итоги — JSON в `ARTEL_PROBE_OUT`; общий код — `_child.py`.
- База задачи — `git archive DIFF_BASE` (без `tasks/`) во временный каталог; код задачи — рабочая копия CODE_ROOT.
- `merge_after._part_deps` зовёт `check` глобальным именем (merge_after.py:448) — подмена `merge_after.check` работает.
- `catalog.cmd_new` → `idgen.new_task_id()` (catalog.py:962), `store.insert_task(conn, id, title, …)` (:1059): зависимость узнаётся по заголовку «Живая зависимость».
- `stand.rng.choice` в методе берётся до вычисления `unique_prefix` — подмену выбора ставить до вызова метода (item.funcargs["stand"].rng).
- Стаб (`str(10 ** 11)` + `assert int(content) > time.time()` при числовом content; родитель `make_parent` до префикса + `divide_parent`) — 9/9 зелёные; `str(10**9+7)` красит AC-2, утверждение против константы красит AC-5. Стаб убран, рабочая копия чистая.
- На базе: AC-1, AC-3, AC-5 красные по своей причине; AC-2, AC-6 зелёные; AC-4 — то зелёный, то красный (коллизия префикса базы).

## Не сработало
- `ls` недоступен, `( … )` и `for …; do` в Bash — отказ.

## Где остановился
- Планка готова, preflight пройдена.

## Чего не хватило
- Порядок вычисления `obj.method(args)` (метод берётся до аргументов) — первая подмена выбора формы ссылки не сработала.
