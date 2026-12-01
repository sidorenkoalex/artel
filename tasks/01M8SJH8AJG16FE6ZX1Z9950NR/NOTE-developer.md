# Записка developer

## Выяснено
- Реализация: `ci.gh_failure_is_transient`, `ci._watch_rerun`,
  `ci._rerun_ceiling_note` (orchestrator/ci.py), настройка
  `config.CI_RERUN_WATCH_RETRY_PAUSE_SEC = 15`; карта регенерирована.
- Итерация 2 (R1-F1, ANSWER-1 п.3): предел повторного `watch` —
  `int(остаток)`, при `< 1` — итог «потолок истёк». Новый
  `tests/test_ci_rerun_watch_limit.py` (дробные часы + ANSWER-1 п.2).
  Файлы задачи + test_ci_status + test_ci_rerun_command + новый: 120 passed;
  мутация к прежнему коду красит 2 теста нового файла. R1-F1 в REVIEW
  размечен `fixed`.
- Линт формата id (`scripts/id_format_patterns.txt`) на новых строках — чисто
  (сверено глазами по 5 образцам: `grep -Ef` песочница отклонила).

## Не сработало
Первая сдача: `\d{3}` в регулярке кода HTTP — линт формата id красил CI.

## Где остановился
PLAN.md status: ready, итерация 2 сдана.

## Чего не хватило
PLAN первой сдачи не ссылался на ANSWER-1 — п.3 выпал; теперь в таблице
покрытия есть строки ANSWER-1.
