---
task: 01M91E2HJ8ZD6YMBJQRVQWZZN1
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: doctor — давность зелёного прогона канарейки с ожидаемой эскалацией

## Подход
Новая строка `doctor` `canary-escalation-template` рядом с `canary-trigger`.
Функция `check_canary_escalation_template(conn, now=None)` в
`orchestrator/doctor/canary_pool.py` читает `doctor.store.green_canary_runs(conn)`
(набор по умолчанию явным аргументом `config.CANARY_DEFAULT_SET`), берёт первую
строку с `expected_escalation == "yes"` и читаемым `created_at`
(`"%Y-%m-%d %H:%M:%SZ"`, пояс UTC), сравнивает полные моменты:
`now - created_at > timedelta(days=CANARY_ESCALATION_MAX_AGE_DAYS)` — `warn`,
иначе `ok`; нет строк — `warn` «ни разу». Предел читается через
`doctor.config` при каждом вызове. `now=None` — `datetime.now(timezone.utc)`.
Алертов и записей в базу нет — образец `check_model_tariff_freshness`
(строгое `>`, `warn`), не `check_canary_trigger`. Возраст в тексте —
`timedelta.days` (целые сутки, для записи из будущего — 0).

## Шаги
1. `orchestrator/config.py`: `CANARY_ESCALATION_MAX_AGE_DAYS = 14` с
   комментарием (ADR-0019 п.2, ответ 19 от 04.12.2026, «меняет только
   Оператор (ADR-0002, класс «лимит»)») после `CANARY_MAX_MERGES_SINCE_GREEN`.
2. `orchestrator/doctor/canary_pool.py`: константа `CANARY_ESCALATION_CHECK`
   и функция `check_canary_escalation_template`.
3. `orchestrator/doctor/__init__.py`: экспорт обоих имён фасадом.
4. `orchestrator/doctor/cli.py`: вызов в `all_checks` сразу после
   `check_canary_trigger(conn)`.
5. Регенерация `docs/codebase-map.md`; прогон долгоживущих тестов
   `tests/test_doctor_canary_pool.py`, `tests/test_doctor.py`.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 2, 3, 4 |
| 2 | 2, 3, 4 |
| 3 | 2 |
| 4 | 1, 2 |
| 5 | 2 |
| 6 | 2 |
| 7 | 1–4 (`pin.py`, `store.py`, `canary.py`, `check_canary_trigger`, тесты не трогаются) |

## Влияние на систему
Добавлена одна строка `doctor` со статусами `ok`/`warn`: `cmd_doctor` выходит
ненулевым кодом только на `fail`, значит прогон `doctor` красным не станет.
Гейты, лимиты, `pin-update`, триггер канарейки не меняются; новая константа —
новый лимит, не ослабление существующего. Чтение через `green_canary_runs`
допускает ленивое заведение таблиц канарейки (как у соседних проверок).
Свои тесты не добавляются: AC-1…AC-5 — долгоживущие тесты test_author
покрывают все свойства. Откат — revert merge-коммита.

## Риски
- В `all_checks` под тестами `DoctorCommandTest` проверка читает базу
  песочницы; на пустой таблице — `warn`, исключений нет.

## Предложения системе
