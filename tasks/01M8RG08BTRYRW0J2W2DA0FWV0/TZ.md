---
task: 01M8RG08BTRYRW0J2W2DA0FWV0
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: Признак «GitHub не нашёл коммит» — по коду HTTP 422, а не по подстроке

# Признак «GitHub не нашёл коммит» — по коду ответа HTTP 422, а не по подстроке «422» в тексте

## Факты

1. `orchestrator/ci.py:876-884` — `_commit_not_found_in_origin(why)` возвращает `"422" in why`: любая подстрока «422» в сыром тексте отказа `gh` считается ответом HTTP 422 («голова ветки не в origin»). Вызовы — `orchestrator/ci.py:1159` (чтение check-runs) и `orchestrator/ci.py:1820`.
2. 01.12.2026 CI main на 86a1d95d (прогон 46608404810, задание «Синтаксис и тесты оркестратора») покраснел: `tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py::ArtelUnchangedTest::test_ac10_…`, подслучаи `отказ='403 rate limit'`. Тест строит отказ 403 с текстом `API rate limit exceeded for user ID <N>`, где `N` — случайное число `randrange(10**5, 10**7)` (`tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py:303-305`); когда в `N` встречается «422», пульт классифицирует отказ лимита запросов как «голова ветки не в origin». Это ложная классификация кода, а не ошибка теста: настоящий текст `gh` о лимите тоже содержит произвольные числа (идентификатор пользователя, время сброса).
3. Строка копилки 30.11 о признаке «422» во всём сыром тексте `gh` — `docs/backlog.md` (раздел копилки, 30.11).
4. Форма настоящего отказа `gh` на 422 и форма в существующих тестах: `HTTP 422: No commit found for SHA: …` (`tests/test_ci_status.py:472-473`), `… (HTTP 422)` (`tests/test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py:164`, `tests/test_01m55v7wb94c9bzxtxtth83ywv_project_gh.py:56`).

## Требуется

1. `_commit_not_found_in_origin(why)` — истина, только если в `why` есть код ответа `HTTP 422` отдельным словом (граница слова до `HTTP` и после `422`; формы `HTTP 422:` и `(HTTP 422)`). Число 422 вне такой записи (в идентификаторе, sha, времени, размере) признаком не является.
2. Поведение вызывающих (`orchestrator/ci.py:1159`, `:1820`) и тексты их исходов — без изменений.

## Критерии приёмки

- AC-1: `_commit_not_found_in_origin` — истина для `gh не ответил: HTTP 422: No commit found for SHA: abc` и для `… (HTTP 422)`; ложь для `API rate limit exceeded for user ID 1422567.` (код 403), для sha с подстрокой `422`, для `HTTP 4220` и `HTTP 1422`, для текста таймаута.
- AC-2: `ci.verifying_status` и `ci.branch_status` на отказе 403 лимита, текст которого содержит «422» в идентификаторе, дают тот же исход, что на отказе 403 лимита без «422» («статус неизвестен», с запуском или без по `gh run list`); на настоящем 422 — «голова ветки не в origin», как сейчас.
- AC-3: существующие `tests/test_ci_status.py`, `tests/test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py`, `tests/test_01m55v7wb94c9bzxtxtth83ywv_project_gh.py`, `tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py` зелёные без правок.

Каждый тест — со строкой «Ловит мутацию: …». Сеть не используется, `gh` подменяется.

Зоны: `orchestrator/ci.py`, `docs/codebase-map.md`, `tests/` (новый долгоживущий файл задачи).

Только чтение: `tests/test_ci_status.py`, `tests/test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py`, `tests/test_01m55v7wb94c9bzxtxtth83ywv_project_gh.py`, `tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py`, `docs/backlog.md`.

Не входит:
- правка существующих тестов, в том числе генератора случайного идентификатора в `tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py`;
- прочие разборы сырого текста `gh` подстроками (`status_kind`, `verifying_is_red`) — отдельно, если найдутся такие же ложные срабатывания;
- команда перезапуска CI main.

Приоритет 1: нестабильность краснит main и останавливает мержи и пин.

Рамка: $20. Набор моделей — по умолчанию.
