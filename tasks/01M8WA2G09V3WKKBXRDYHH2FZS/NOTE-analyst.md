# Записка аналитика

## Выяснено
- ТЗ подробное и годно для SPEC, кроме одного места: п.9 требует провести метод
  `tests/test_artifact_branch_server_retry.py::AttemptPushRetryTest::test_server_then_other_reason_stops_retry`
  через «Меняемое поведение». Это невыполнимо: в утверждении `:120` стоит имя
  `artifact_branch.PUSH_REASON_NON_FAST_FORWARD`, а не литерал, и `approve` отказывает
  (`scripts/guard.py:6543` `behavior_change_refusals`, `:2617` `_literal_positions`). Задан батч из одного
  вопроса, `QUESTIONS.md`; дефолт — оба теста идут мандатом `answer`, раздела «Меняемое поведение» нет.
- Поверхности AC-1 и AC-3 в ТЗ закрытые (`_classify_push_failure` `artifact_branch.py:456`,
  `_journal_push_outcome` `:512`). В SPEC — публичные `classify_push_failure` и `journal_push_outcome`.
- Зон 6 → сработает сигнал «≥5 файлов зоны» (`guard.split_signal_names`, `scripts/guard.py:6034`). Нужен
  раздел «Оценка объёма» с монолитом и прогнозом диффа (иначе ещё сигнал «прогноз диффа не дан»). Бюджет
  по калибровке: 5 AC и 6 файлов → $45 (`config.BUDGET_CALIBRATION_TABLE`). «Рамка: $15» в ТЗ ниже пола $25.

## Где остановился
- `QUESTIONS.md` записан, guard ок. `SPEC.md` не писался. После ANSWER: написать SPEC (AC-1..AC-5 из ТЗ,
  «Матрица неослабления» на обе функции) и удалить QUESTIONS.md.

## Чего не хватило
- Правила «Меняемое поведение» про имя константы вместо литерала в утверждении нет в тексте ТЗ и ADR-0033
  А7а; нашёл только в `scripts/guard.py`.
