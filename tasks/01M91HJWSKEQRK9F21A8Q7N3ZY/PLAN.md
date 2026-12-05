---
task: 01M91HJWSKEQRK9F21A8Q7N3ZY
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: окончательный цвет CI main после слияния — `merge_ci_watch`, `settle` в `auto` и надзоре эпика

## Подход
Таблица `merge_ci_watch` (литерал `MERGE_CI_WATCH_DDL` в `SCHEMA` и в
`migrate`) держит sha каждого слияния пульта и частоту чтений на весь пульт.
Её пишут и читают четыре функции `store`, каждая работает одной транзакцией
`BEGIN IMMEDIATE`. Перед транзакцией — `commit`, если соединение уже в
транзакции. Запись журнала идёт своей вставкой в `steps` (`target` — из
строки задачи, `session_id` — `session.resolve_session_id(None)`, `ts` —
`store.now()`). Исключение откатывает транзакцию целиком. Общая обёртка —
`store._merge_ci_transaction`; ответ `False` тоже откатывает (повтор sha,
исход уже записан).

Новый модуль `orchestrator/merge_ci.py`: константы требования 3, чистые
`verdict`/`final_detail`, `read_colour` (`except Exception` превращается в
`MAIN_UNKNOWN`), `record_merge` и `settle`. `settle` не печатает. Сбой
класса `Exception` перехватывается и даёт `warning`, сбой самого
`raise_alert` глушится. `KeyboardInterrupt` и `SystemExit` уходят наружу.

Подключение: `_await_main_ci` после прежней записи и `print` зовёт
`merge_ci.record_merge(conn, task_id, head)` при любом исходе первого
чтения, только у проекта пульта: ранний `return` для внешнего проекта стоит
выше. `auto._auto_cycle` зовёт `settle` в начале каждого прохода, до ветви
`verifying`, и перед `auto_stop_advice` после цикла. `_supervise` зовёт его
сразу после `memory.poll += 1`, до проверки `_epic_stop_requested`.
Возвращённый перечень подключение не печатает и в журнал не пишет.

Бюджет SPEC не пересматривается.

## Шаги
1. `schema.py`: `MERGE_CI_WATCH_DDL` в `SCHEMA` и `migrate`.
2. `store.py`: `merge_ci_watch_add`, `merge_ci_due`, `merge_ci_late`,
   `merge_ci_finish` и помощники `_merge_ci_journal`, `_merge_ci_transaction`.
3. `merge_ci.py`: константы, `verdict`, `final_detail`, `read_colour`,
   `record_merge`, `settle`.
4. Подключение: `fsm_merge_gate._await_main_ci`, `auto._auto_cycle` (две
   точки), `auto._supervise`; перегенерирована карта `docs/codebase-map.md`.
5. Проверка: `tests/test_merge_ci.py` (долгоживущий, AC-1–AC-3) — 3 passed;
   `plank-run` (AC-4, AC-5, AC-7) — 3 passed; соседние файлы
   (`main_ci_wait`, `main_ci_line`, `auto_cycle`, `verify_flow`, `mr_sync`,
   `epic_restart`) — 233 passed.
6. Возврат с приёмки (дефект пульта, копилка 03.12): код задачи не менялся.
   Подтяжка main с пином `fdb6a3ff` уже в голове ветки (`4ced1c29`, пин —
   предок головы); в origin ветка была на `3e3b58c0`. Карта
   перегенерирована после подтяжки (расходилась только `built_at_sha`) —
   коммит `4c529bf6`. Перепроверка: `tests/test_merge_ci.py` — 3 passed,
   `plank-run` — 3 passed. Переход `in_dev -> verifying` отправит голову
   под CI.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 2 |
| 3 | 3 |
| 4 | 3 |
| 5 | 3 |
| 6 | 3 |
| 7 | 3 |
| 8 | 4 |
| 9 | 4 |
| 10 | 4 (существующие гейты не тронуты) |

## Влияние на систему
- `_refuse_if_main_red`, `pin-update`, строка `doctor` `main-ci` и стоп-кран
  волны не меняются. Алерт `merge.main_ci` слияний не останавливает. В
  `approve` нет ни нового чтения цвета, ни паузы, ни `settle` (ADR-0031 п.6;
  AC-4 проверяет это полным `approve`).
- `settle` в `auto` и надзоре делает один запрос к базе, если годных строк
  нет. Цвет читается только у строк старше 300 с и не чаще раза в 90 с на sha
  для всего пульта. В тестах с настоящими часами строки моложе 300 с, и
  `settle` цвета не читает (это проверяет AC-6, manual).
- Существующие тесты `tests/` не правились, новая таблица — только
  `CREATE TABLE IF NOT EXISTS`.
- Откат — revert merge-коммита. Таблица в базе остаётся и никому не мешает.

## Риски
- Транзакция `BEGIN IMMEDIATE` при чужом писателе ждёт `busy_timeout`
  соединения. При `database is locked` `settle` поднимает `warning`: граница
  названа в SPEC.
- Будущий тест «слияние на подменённых часах + `auto`» может начать читать
  цвет. Это ловит только AC-6 на момент приёмки (риск ТЗ).

## Предложения системе
- `store.begin_immediate` уже делает `commit` перед `BEGIN IMMEDIATE`, но не
  откатывает транзакцию на исключении. Общей обёртки «транзакция с откатом»
  в `store` нет — её стоит вынести, если класс повторится (здесь это
  `_merge_ci_transaction`).
