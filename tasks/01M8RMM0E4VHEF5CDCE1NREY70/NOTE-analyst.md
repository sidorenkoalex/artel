# Записка analyst — 01M8RMM0E4VHEF5CDCE1NREY70

## Выяснено
- ТЗ достаточно, пишу SPEC без вопросов.
- Код Т5 уже в ветке: функция чтения перечня функций — `orchestrator/advance_gates/acceptance.py:69` `long_lived_functions_manifest(task_id, t, target)` ((None, "") — перечня нет); путь — `long_lived_functions_manifest_rel`.
- Номера строк ТЗ по `fsm_advance.py` сдвинулись на 3: сверка перечня — `fsm_advance.py:841-842`, гейт ёмкости — `:851`.
- База сравнения — `gitcmd.diff_base(branch, repo)` (`orchestrator/gitcmd.py:2005`).
- `_collect_qualified_test_functions` — `scripts/guard.py:1041`.

## Не сработало
- grep/ls с `cd` в составной команде отклоняются — нужны абсолютные пути.

- guard сначала отказал: пути, названные в тексте SPEC вне зон, надо перечислить в «Не входит» или «Материалы» (добавил строку «Только чтение» в «Материалы»).

## Где остановился
- SPEC.md написан, status: ready, guard ок. 6 AC, budget_usd 30 (рамка ТЗ), merge_after — Т5 (01M8Q3Y2VWRMR3QRSP3RKVEBE4), в «Оценке объёма» — материал Оператору для решения о монолите (деление уже сделано решением Т6-4).

## Чего не хватило
- Правило классификации путей guard (`unclassified_paths`, scripts/guard.py:6449) — какие разделы SPEC считаются объявлением.
