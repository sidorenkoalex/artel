# Записка developer

## Выяснено
- Реализовано: scenario_limit.py (DECLARED_ACTION, COUNTED_ACTION,
  branch_verdict, gate_setup, approve_declaration, scenario_gate; isascii в
  _parse_items), refusal_classes.py (3 литерала), preflight.NOT_CHECKED,
  fsm_advance.py (tests_writing — внутри `if code_diff is not None` за
  long_lived; in_dev — отдельный _run_gates за form_gate), fsm.py
  (_scenarios_declaration + запись рядом с прочими объявлениями).
- Сбой чтения модуля в `load` прерывает scenario_findings внутренним
  исключением _GitSilence, ловится в branch_verdict.
- Долгоживущие 23 passed, планка plank-run 21 passed, тесты модулей
  (refusal_classes, preflight, gitcmd_explicit_repo, spec_gate_path_check,
  advance_gate_smoke, module_exit, declared_change) 117 passed.

## Не сработало
- `pytest tests/test_refusal_classes.py` одиночно падает на цикле импорта
  fixation→workspace→lease→artifact_branch→fixation — не от этой задачи;
  в паре с файлом, импортирующим fsm первым, зелёный.
- `-n 4` (xdist) в шаге роли падает «node down».

## Где остановился
- Всё сделано, PLAN ready.

## Чего не хватило
- —
