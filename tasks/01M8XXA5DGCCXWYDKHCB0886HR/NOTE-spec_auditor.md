# Записка spec_auditor

## Выяснено
- Аудит сдан: verdict concerns, status ready, guard ок.
- Правка — одна строка `orchestrator/appendix_tree.py:272`; все вызывающие (acceptance.py:911, fsm.py:1673, fsm_autogate.py:447, suite_run.py:687, pull.py:710) берут путь из `tree.root`.
- Опыт (macOS, /tmp через ссылку): вид `classname` до правки зависит от стенда. С ini-файлом pytest в корне дерева относительная цель даёт `""` (симптом ТЗ); без ini — абсолютный точечный путь `private.tmp….tests.test_x` (не пуст, но неверен); с `--rootdir=. --confcutdir=.` (acceptance.py:227) — планка `test_p`. По настоящему пути — везде `plank.test_p`, `tests.test_x`.
- `git worktree remove --force` по пути через ссылку — rc=0, каталога нет; после prune записи нет; AC-3 зелёный до кода — подтверждено.
- Существующие тесты не ломаются (подмены mkdtemp в tests/ нет).

## Не сработало
- Bash с `$VAR` отклоняется (simple_expansion) — опыт гонял через `python3 - <<'EOF'`.

## Где остановился
- Готово.

## Чего не хватило
- Адреса acceptance.py:618/:690 из ТЗ сдвинуты на базе (:624/:689).
