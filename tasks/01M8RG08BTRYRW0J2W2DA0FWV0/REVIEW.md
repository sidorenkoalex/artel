---
task: 01M8RG08BTRYRW0J2W2DA0FWV0
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Признак «GitHub не нашёл коммит» — по коду HTTP 422, а не по подстроке

## Фаза A: план
- Покрытие: требования 1–3 → шаг 1; таблица полна. Шаг один, но размер
  MR — правка одной функции и двух мест вызова, единица проверяемая.
- Подход (регулярка `\bHTTP 422\b`, публичное имя + алиас закрытого)
  не конфликтует с архитектурой; «Влияние на систему» совпадает с diff
  (меняется только `orchestrator/ci.py` + карта; `tests/` вне файла
  задачи не тронуты — `git diff --stat 86a1d95df...HEAD -- tests/`).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `orchestrator/ci.py:876` — `\bHTTP 422\b`: левая граница отсекает `XHTTP`/`_HTTP`/`1HTTP`, правая — `HTTP 4220`; `HTTP 1422` не содержит `HTTP 422`. Формы `HTTP 422:` и `(HTTP 422)` совпадают. |
| 2 | OK | `ci.py:1170`, `ci.py:1831` — заменено только имя вызова, ветви и тексты исходов не тронуты. |
| 3 | OK | `ci.py:895` — `_commit_not_found_in_origin` — та же функция; `tests/test_ci_status.py:467-477` зелёный без правки. |

## Замечания

Замечаний нет.

Наблюдение (не замечание): `test_ac2_main_line_status_rate_limit_with_422_is_unknown`
сравнивает с контролем без «422» и с буквальным текстом — достаточная
чувствительность к мутации «подстрока в `main_line_status`». Тесты
долгоживущего файла несут осмысленные заявки «Ловит мутацию», их
мутации наблюдаемы (параметр `XHTTP 422`/`HTTP 4220`/лимит с `1422567`
даёт иной bool/исход).

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8RG08BTRYRW0J2W2DA0FWV0` — 14 passed, код выхода 0.
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m8rg08btryrw0j2w2da0fwv0_http422.py tests/test_ci_status.py tests/test_01m44enqcrk02t2mwzb9hc3xhh_origin_push.py tests/test_01m55v7wb94c9bzxtxtth83ywv_project_gh.py tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py` — 131 passed, 140 subtests passed.
- `git diff --stat 86a1d95df...HEAD -- tests/` — только новый долгоживущий файл задачи; существующие тесты (AC-3) не изменены.
- `grep -rn commit_not_found_in_origin orchestrator tests` — оба места вызова на публичном имени, закрытое имя используется только `tests/test_ci_status.py`.
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md` — расхождение только в `built_at_sha`, карта свежая (изменение откатил `git checkout`).

## Предложения системе
- `orchestrator/ci.py::status_kind`/`verifying_is_red` разбирают сырой текст подстроками — тот же класс ложной классификации (уже отмечено в PLAN); стоит завести задачу.
