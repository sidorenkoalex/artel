---
task: 01M938J20P198YJKQBR5NMM36D
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: перенос тестами по итогам волны 1 — подпись `zone-release`

## Подход
Единственная правка кода — требование 1: у `cmd_zone_release`
(`orchestrator/zone_lock.py:729`) снято значение по умолчанию у `reason`,
подпись `cmd_zone_release(task_id: str, reason: str | None) -> None`. Тело
функции (отказ первым действием при `None`/пустом/пробельном/`--…`) не
меняется. Требования 2–4 закрыты долгоживущими тестами автора тестов
(`tests/test_mandate.py` AC-1…AC-4, `tests/test_config.py` AC-5,
`tests/test_zone_lock.py::ZoneLockTest::test_ac6_…`) — их не трогаю,
своих тестов не добавляю: все свойства задачи ими уже покрыты.
Карта кодовой базы регенерирована (`python3 scripts/codebase_map.py`).

## Шаги
1. Снять `= None` у `reason` в `cmd_zone_release`; регенерировать
   `docs/codebase-map.md`; прогнать `tests/test_zone_lock.py`,
   `tests/test_mandate.py`, `tests/test_config.py` — 106 passed,
   10 subtests passed (AC-6 зелёный после правки, на базе был красным).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 (тесты автора тестов AC-1…AC-5, прогон) |
| 3 | 1 (существующие тесты не менялись) |
| 4 | 1 (размещение выполнено автором тестов, не правлю) |

## Влияние на систему
Вызывающие `cmd_zone_release` (`git grep`): диспетчер
`orchestrator/artel.py:2974` и `tests/test_zone_lock.py:312`, `:325`,
`:785` передают основание вторым аргументом — поведение не меняется.
Единственный вызов без основания — новый тест AC-6, ожидающий
`TypeError`. Гейты, лимиты, инварианты не затронуты. Откат — revert
одной строки.

## Риски
Нет: сторонний код, вызывающий команду без основания, теперь падает
`TypeError` вместо `SystemExit` — это и есть требование 1.

## Предложения системе
