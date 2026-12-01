---
task: 01M8SY8HRHB8JXGP3A4N9MWSWT
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: порог конверта эпика сравнивается в центах

## Подход
Две правки в `orchestrator/budget.py`:
- `epic_spent` возвращает `round(sum(...), 2)` — одна точка округления для
  всех пользователей (runner, auto, catalog, epics, доска, watch, алерт).
  Python `round` на двойках даёт ближайший float к значению в центах, так
  что 7.999999999999999 → 8.0, 0.30000000000000004 → 0.3.
- `epic_envelope_warning` сравнивает целые: `round(spent * 100) * 100 >=
  round(envelope * 100) * round(EPIC_ALERT_RATIO * 100)`. Процент порога
  вычисляется из константы при каждом вызове (не литерал 80); `round`
  процента нужен, потому что `RATIO * 100` в дробных бывает не целым
  (0,57 × 100 = 56.99999999999999). `None` — ложь, как прежде.

Тексты предупреждений, правило одного алерта, `spent_with_estimate` и
бюджетный гейт задачи не тронуты.

## Шаги
1. Правка `epic_spent` и `epic_envelope_warning` в `orchestrator/budget.py`;
   регенерация `docs/codebase-map.md`; прогон долгоживущих файлов задачи и
   соседних тестов эпика.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 (`epic_spent` округляет до центов) |
| 2 | 1 (сравнение в целых центах, `round`, «≥») |
| 3 | 1 (порог из `EPIC_ALERT_RATIO` при каждом вызове) |
| 4 | 1 (существующие тесты не менялись) |
| 5 | 1 (код вне `budget.py` не менялся) |
| 6 | тесты написаны test_author: `tests/test_01m8sy8hrhb8jxgp3a4n9mwswt_warning_cents.py`, `tests/test_01m8sy8hrhb8jxgp3a4n9mwswt_epic_spent_cents.py` |

## Влияние на систему
Меняется значение, которое получают проверки исчерпания конверта
(`runner.py`, `auto.py`, `catalog.py`, `epics.py`) — теперь ровно до цента;
это и есть цель SPEC. Гейты, лимиты и тесты не ослаблены: долгоживущие
файлы задачи (17 тестов) и соседние тесты эпика (`*_epic_view`,
`*_envelope_run`, `*_epic_alert`, `*_epic_watch`, `*_board_model`) — 49
зелёных. Откат — revert одного коммита.

Прогон: `python3 -m pytest tests/test_01m8sy8hrhb8jxgp3a4n9mwswt_warning_cents.py
tests/test_01m8sy8hrhb8jxgp3a4n9mwswt_epic_spent_cents.py
tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_view.py
tests/test_01m5tbcy7wtn121s136xp2c6sr_envelope_run.py` — 32 passed;
`tests/test_01m5tbbdfs6dwqy6ms263t1kpy_board_model.py
tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_alert.py
tests/test_01m5tbcy7wtn121s136xp2c6sr_epic_watch.py` — 17 passed.

## Риски
Конверт с долями цента: предупреждение (округлённый конверт) и исчерпание
(конверт как есть) могут разойтись на долю цента — принято SPEC («Не входит»).
