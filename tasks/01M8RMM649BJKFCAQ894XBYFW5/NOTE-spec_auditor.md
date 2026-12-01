# Записка spec_auditor

## Выяснено
- SPEC-AUDIT.md сдан: verdict concerns, status ready, guard ок.
- Главное (О-1): профиль артели (targets.yaml:45-56, test_profile без
  components) вне `in_outcome_bounds` (advance_gates/acceptance.py:339-344),
  поэтому `_branch_criteria_refuses` у артели не вызывается (:773-776,
  :802-805). Перечень функций есть только у артели (:83-84) — половина AC-3
  через cmd_advance невыполнима.
- О-2: красный прогон после подтяжки — эскалация Conflict (pull.py:735-740),
  а не «отказ подтяжки».
- О-3: carries_random_seed/summary/_junit_file_times (orchestrator/acceptance.py,
  только чтение) на узле `S::f` молча пусты; повторы/время/карточка без AC.
- О-4: tests/test_fsm_autogate_long_lived.py:15-35 закрепляет чтение через
  gitcmd.show(t["branch"], path).

## Не сработало
- Bash с `cd …;`, переменными и пайпами требует подтверждения — только
  одиночные команды с абсолютными путями.

## Где остановился
- Аудит завершён.

## Чего не хватило
- Знания, что артель вне границы проверки исходов (in_outcome_bounds), —
  ни ТЗ, ни SPEC его не упоминают; нашёл по коду.
