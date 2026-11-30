# Записка analyst — 01M8Q1735WY8TKFDH80NARSAMM

## Выяснено
- Шаг 2 (возврат с spec_gate, решения 1–6): SPEC поправлен, status: ready, guard ок, требования и зоны прежние.
- Внесено: AC-1 — коммит только с чужим заданием («не исполнялось»), строка мутации «первый родитель без сверки дерева» перенесена в AC-2;
  AC-4 — случай `canceled` (причина называет статус) и перезапуск у документного предка над A, тест `success`+поздняя `skipped` не проверяет `job_id`;
  AC-6 — исход «поиск остановился» на цепочке AC-2: verifying → escalated, merge_gate → PREPARE_REFUSAL_ACTION, причина == `reason` поверхности;
  AC-7 — измеримое сравнение строки задачи, числа записей журнала, HEAD/веток, головы refs/artifacts/<id>; AC-8 — перезапуск у точки;
  `job_id` поверхности = номер из `_ci_attempt` (последняя попытка, outcome_integrity.py:1112/1146).
- Сверено с кодом: outcome_integrity.py:1129-1132 (перезапуск), 1684-1707 (_gate_ci), 1835-1839 (escalated на verifying);
  forge.py:513-515 (cancelled→canceled), 556 (исполненные — не skipped), 568-573 (unfit).
- Поверхность: `outcome_integrity.base_report_search(repo, target, point, job, ancestors) -> dict` (sha, job_id, outcomes, line, reason).

## Не сработало
- —

## Где остановился
- Шаг завершён.

## Чего не хватило
- Ничего существенного: решения гейта адресны, строки кода в них верны.
