---
task: 01M8RG08BTRYRW0J2W2DA0FWV0
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/ci.py, docs/codebase-map.md, tests/test_01m8rg08btryrw0j2w2da0fwv0_*.py
budget_usd: 25
---

# SPEC: Признак «GitHub не нашёл коммит» — по коду HTTP 422, а не по подстроке «422»

## Контекст
`orchestrator/ci.py:876` — `_commit_not_found_in_origin(why)` возвращает
`"422" in why`: любая подстрока «422» в сыром тексте отказа `gh` читается
как ответ HTTP 422 («голова ветки не в origin»). 01.12.2026 CI main на
86a1d95d покраснел на
`tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py::ArtelUnchangedTest::test_ac10_…`
(подслучай `отказ='403 rate limit'`): текст отказа 403 лимита запросов
несёт случайный идентификатор пользователя (`randrange(10**5, 10**7)`,
строки 303-305 теста), и когда в нём встречается «422», `verifying_status`
классифицирует лимит как «голова ветки не в origin». Это ложная
классификация кода: настоящий текст `gh` о лимите тоже содержит
произвольные числа. Нестабильность краснит main и останавливает мержи и пин.

## Требования
1. Признак «GitHub не нашёл коммит» истинен, только если в `why` есть код
   ответа `HTTP 422` отдельным словом: граница слова до `HTTP` и после
   `422` (формы `HTTP 422:` и `(HTTP 422)`). Число 422 вне такой записи
   (в идентификаторе, sha, времени, размере) признаком не является.
2. Поведение вызывающих признак мест (`orchestrator/ci.py:1159` в
   `verifying_status`, `orchestrator/ci.py:1820` в `main_line_status`) и
   тексты их исходов — без изменений; меняется только то, какие тексты
   отказа признаются HTTP 422.
3. Прежнее закрытое имя `ci._commit_not_found_in_origin` продолжает
   работать с тем же поведением, что и публичное (на нём стоит
   существующий `tests/test_ci_status.py::CommitNotFoundInOriginTest`,
   который правке не подлежит — AC-3).

## Критерии приёмки

AC-1. Признак истинен для `gh не ответил: HTTP 422: No commit found for SHA: abc`
и для текста, оканчивающегося на `(HTTP 422)` (например
`gh не ответил: No commit found for SHA: abc (HTTP 422)`); ложен для
`API rate limit exceeded for user ID 1422567.` (отказ с кодом 403), для
текста с sha, содержащим подстроку `422` (например
`No commit found for SHA: 4224a6f0`), для `HTTP 4220`, для `HTTP 1422` и для
текста таймаута (`gh не ответил: gh молчал дольше 10 с`).
Закрытое имя `ci._commit_not_found_in_origin` на тех же входах даёт тот же
результат, что публичное.
Поверхность решения: orchestrator.ci.commit_not_found_in_origin(why: str) -> bool

AC-2. Критерий подключения (последовательность чтения статуса, отдельного
решения нет — строки поверхности нет): при `gh`, подменённом так, что
чтение check-runs головы ветки артели отказывает,
- `ci.verifying_status` на отказе 403 лимита запросов, текст которого
  содержит «422» в идентификаторе пользователя
  (`API rate limit exceeded for user ID 1422567.`), даёт тот же исход и
  текст, что на отказе 403 лимита без «422» в тексте (с той же заменой
  текста причины): «статус check-runs коммита <sha> неизвестен (…)» с
  `VERIFYING_RUNNING`, когда `gh run list` по ветке показывает запуск, и
  с `VERIFYING_NONE`, когда не показывает;
- `ci.branch_status` на том же отказе даёт `(False, "статус CI коммита <sha> неизвестен: <причина>")`
  — так же, как без «422» в тексте;
- на настоящем отказе `HTTP 422: No commit found for SHA: …`
  `ci.verifying_status` даёт `VERIFYING_NONE` с текстом, начинающимся с
  `HEAD_NOT_IN_ORIGIN_NOTE` («голова ветки не в origin»), как сейчас;
  `ci.branch_status` — свой нынешний исход (признак он не вызывает), без
  изменений.

AC-3. Факт задачи (строки поверхности нет): существующие
`tests/test_ci_status.py`, `tests/test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py`,
`tests/test_01m55v7wb94c9bzxtxtth83ywv_project_gh.py`,
`tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py` в ветке задачи
не изменены относительно main и проходят зелёными.

Форма тестов (из ТЗ): каждый тест несёт строку «Ловит мутацию: …»; сеть не
используется, `gh` подменяется.

## Не входит
- Правка существующих тестов, в том числе генератора случайного
  идентификатора в `tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py`
  (эти файлы, а также `docs/backlog.md` — только чтение).
- Прочие разборы сырого текста `gh` подстроками (`status_kind`,
  `verifying_is_red`) — отдельно, если найдутся такие же ложные срабатывания.
- Изменение исходов `branch_status` на настоящем 422 (он признак не
  вызывает; ТЗ требует «как сейчас»).
- Команда перезапуска CI main.
- Полный зелёный набор `tests/` и зелёный CI ветки — их держит пульт.

## Материалы
- ТЗ, факт 4: формы настоящего отказа `gh` на 422 —
  `tests/test_ci_status.py:472-473`,
  `tests/test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py:164`,
  `tests/test_01m55v7wb94c9bzxtxtth83ywv_project_gh.py:56`.
- Строка копилки 30.11 о признаке «422» — `docs/backlog.md`.
- Сверка с кодом (main 86a1d95d): признак вызывают `verifying_status`
  (`orchestrator/ci.py:1159`) и `main_line_status` (`orchestrator/ci.py:1820`);
  `branch_status` (`orchestrator/ci.py:1330`) его не вызывает и на любом
  отказе check-runs (без перехода на Actions) отвечает «статус CI коммита
  <sha> неизвестен: <причина>» — поэтому AC-2 для него фиксирует нынешний
  исход, а не «голова ветки не в origin».
- Бюджет: в ТЗ «Рамка: $20»; `budget_usd: 25` — нижний уровень калибровки
  (`config.BUDGET_CALIBRATION_FLOOR_USD`, до 5 критериев и до 3 файлов зоны),
  ниже которого рекомендация не опускается.
