# Записка аналитика

## Выяснено
- Возврат №2 с гейта SPEC: три решения (AC-8 (2)/(3), AC-8 (7), строка мутации AC-12).
- `repo_context.is_artel` по имени проекта не читает targets.yaml (repo_context.py:193) — прямой вызов `scenario_gate` при испорченном файле доходит до `targets.target`.
- `limit_findings` (scenario_limit.py:606) не ограничивает число сценариев на критерий — вход AC-8 (7): объявление AC-1, AC-2 + «Предел сценариев: 3», сценарии `test_ac1_a/_b`, `test_ac2_a(/_b)`; SPEC стенда `ModuleSandbox.CRITERIA` = AC-1, AC-2, трассируемость проходит.
- `_tests_writing_code_copy_gate` → `workspace.ensure` заводит ветку от базы (`worktree add -b`, workspace.py:313-325) до списка гейтов (fsm_advance.py:664): гейт вне `if code_diff` пишет COUNTED «сценариев 0 из 0».

## Решения в SPEC (редакция 3)
- AC-8 (2): только негодное поле на переходе; (3) — прямой вызов `scenario_gate`: (3а) без объявления — `None`, записей нет; (3б) с объявлением — `GateRefusal` RECORD_REFUSAL_ACTION.
- AC-8 (7): вход на критериях AC-1/AC-2 стенда; четыре сценария — отдельный стенд.
- AC-12: «Ловит мутацию» — запись счёта есть, а не отказ git.

## Где остановился
- SPEC правлен, `status: ready`, `GUARD: ок`.

## Чего не хватило
- —
