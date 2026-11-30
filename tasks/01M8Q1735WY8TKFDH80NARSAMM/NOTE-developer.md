# Записка developer — 01M8Q1735WY8TKFDH80NARSAMM

## Выяснено
- Обе базы (`_diff_base` на verifying, `_merge_base_of` на мерже) идут через одно ядро `_judge_ci` —
  подключение одно: `ancestors = repo_context.is_artel(target) and not ci_base` там.
- Реализация в `orchestrator/advance_gates/outcome_integrity.py`: `_not_executed`, `_first_code_path`
  (`git -c core.quotePath=false diff --no-renames --name-only -z предок точка`, правило —
  `ci_push_class.is_doc_path` модулем), `_ancestor_report` (линия `ci.first_parent_line(точка,
  ci.MAIN_LINE_MAX_COMMITS)`), `_find_base_report` (прежний поиск точки/родителей + предки),
  `_ci_base_report` (журнал), публичная `base_report_search` (без журнала).
- «Не исполнялось» = нет попыток либо статус `job_result` = `skipped` (у GitHub — нет исполненных);
  неизвестное = `unread` либо попытка есть, а статус `None` (не прочитан/перезапуск).
- Долгоживущий файл: 40/40 зелёные.

## Не сработало
- `pytest -n 4` в рабочем каталоге: воркеры падают «node down» — гонял без `-n`.

## Где остановился
- Шаг завершён: соседние тесты (artel_predicate, ci_base_push_guard, ci_outcome_gate,
  verifying_outcome_gate, ci_base_gate) — 138 passed; карта регенерирована; PLAN.md ready, guard ок.

## Чего не хватило
- —
