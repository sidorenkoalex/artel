# NOTE-analyst

## Выяснено
- Шаг 4 (третий возврат с гейта SPEC, решения 1–3): SPEC поправлен, guard: ок, status: ready, budget_usd 30.
- Куда легли решения: 1 → требование 6 (строки «оставлен — есть .git» не отменяют «нечего убирать», образец prune.py:306) + AC-4 отдельная песочница с единственным carpentry-каталогом с .git; 2 → требование 5 + AC-5 случай ссылки в .artel/runners на каталог вне пульта; 3 → преамбула «Критерии приёмки»: AC-3/4/5 второй строкой `prune.temp_root() != tempfile.gettempdir()` до `--execute`.
- Сверено: prune.py:306 — `if not (...): print("  нечего убирать"); return`; sandbox.py:1633 — TmpRootTest.setUp, :1644 isolate_orphan_sweep, :1947 RealGitSandbox.setUp.
- Мандат на tests/sandbox.py — ANSWER-1.md, упомянут в «Материалах».

## Не сработало
- `ls`/`cat` в Bash недоступны (command not found) — только Read и python/sed/grep.

## Где остановился
- Готово.

## Чего не хватило
- Ничего существенного.
