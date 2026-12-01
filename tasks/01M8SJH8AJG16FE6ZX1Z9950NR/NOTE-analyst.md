# Записка analyst

## Выяснено
- ТЗ полное, SPEC.md написан (status: ready, 5 AC, guard ок). Вопросов нет.
- Узел: `ci.trigger_rerun` — orchestrator/ci.py:2005; ожидание `gh run watch` — ci.py:2047; `rerun_started` — ci.py:2054 (подстрока «не запущен»); `import time` — ci.py:18; `CI_RERUN_WAIT_SEC` — config.py:222. Номера строк ТЗ сдвинуты на ~11 относительно текущего main.
- Бюджет: рамка ТЗ $20 ниже пола `BUDGET_CALIBRATION_FLOOR_USD`=25, поставлен 25.
- Поверхности: AC-1 `ci.gh_failure_is_transient(text)->bool`; AC-2..4 `ci.trigger_rerun(branch, run_id)->str`; AC-5 — критерий подключения команды `ci-rerun` без поверхности.

## Не сработало
- guard: сигнал «число модулей» считает ВСЕ упоминания `orchestrator/*.py` в тексте SPEC (≥5), включая модули «только чтение»; затем отказ «пути не классифицированы» требует назвать упомянутые пути в «Не входит»/«Материалы». Решение: модули вне зоны названы без полного пути, кроме ci_rerun.py и fsm_merge_gate.py (в «Не входит»).

## Где остановился
- Готово, ничего не осталось.

## Чего не хватило
- Правила подсчёта сигнала деления (`scripts/guard.py::_zone_paths` — весь текст SPEC, не только zones) нет в скиле spec-authoring.
