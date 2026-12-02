---
task: 01M8WA2AHNDZSV665BRB9JG2W3
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: бюджет задачи в центах и два теста без поиска числа подстрокой

## Фаза A — план
Таблица покрытия PLAN полна (требования 1–7 → шаги 1–2); шаги размера MR;
подход — перенос готового приёма `epic_spent`/`epic_envelope_warning`, с
архитектурой не конфликтует. «Влияние на систему» совпадает с diff: правлены
только `orchestrator/budget.py` и два утверждения в двух тестовых функциях
(плюс `tests/test_budget.py` автора тестов и карта); откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `task_spent` (orchestrator/budget.py:369-376) — единственная точка `round(spent_with_estimate(t), 2)`; её зовут `budget_block` (:405) и `enforce_budget` (:420); сравнение и тексты берут одно `spent`. |
| 2 | OK | `budget_exhausted` = `_cents(spent) >= _cents(budget)`, `_cents` — `round(usd * 100)`, не `int`. |
| 3 | OK | `budget_warning`: `_cents(spent)*100 >= _cents(budget)*percent`, `percent = round(config.BUDGET_ALERT_RATIO*100)` при каждом вызове — тот же приём, что у `epic_envelope_warning`. |
| 4 | OK | `spent_with_estimate`, `epic_spent`, `epic_envelope_warning`, правило «потолок ≤ 0», тексты (`int(BUDGET_ALERT_RATIO*100)` в тексте предупреждения не тронут), ключ подавления, `escalated_from`/sha — без изменений по diff. Прочие места модуля со `budget_usd` (:164, :219, :602) — только текст, сравнений трат с потолком нет. |
| 5 | OK | Вне `orchestrator/budget.py` код не менялся (diff --stat). `canary.py:1665/1693` печатает неокруглённые траты — только текст, вне зоны (PLAN «Риски»). |
| 6 | OK | test_author_report:232-233 — `assertTrue/assertFalse(standalone(...))`; watch_report:237-241 — `assertRegex/assertNotRegex` с `(?<![\d.,])` + `re.escape(...)` + « с» (`re` импортирован, строка 23). Ровно в рамке ANSWER-1; докстринги, помощники, сценарии не тронуты. |
| 7 | OK | Иных изменений в `tests/` нет, кроме нового `tests/test_budget.py` (автор тестов). |

Тесты: `tests/test_budget.py` — группа «долгоживущий», докстринги несут сценарий и
«Ловит мутацию» с наблюдаемым расхождением; заявки проверены временной мутацией
(ниже) — все ловятся. Свойство после мержа сторожит `tests/`, не планка.
Изменённые утверждения сверены с базой: обе пары — смена вида на более строгий
поиск отдельно стоящего числа, покрыты мандатом ANSWER-1; сужения данных нет.

## Замечания

Нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_budget.py tests/test_spec_budget.py tests/test_budget_live_lease_and_escalation.py tests/test_journal_warning_once.py tests/test_01m4nz5w9ztkgtw7dgzqgmp2gp_test_author_report.py tests/test_01m5enwtdd8np9smpfx3jn08j9_watch_report.py` — 81 passed, 52 subtests passed.
- `artel.py plank-run 01M8WA2AHNDZSV665BRB9JG2W3` — отказ «планки нет» (в refs/artifacts нет test_*.py): тесты критериев по ADR-0033 лежат в `tests/test_budget.py`, прогнаны выше.
- Временные мутации `orchestrator/budget.py` (скрипт подменял строку, гонял `tests/test_budget.py`, возвращал файл; `git status` после — чисто): `_cents` через `int` — 1 failed (AC-2 случай 5); сравнение в дробных долларах без округления — 2 failed; округление вверх (ceil) — 1 failed; «>» у порога — 1 failed; порог, округлённый до цента — 1 failed; траты без оценки — 1 failed; «>» у исчерпания — 2 failed.
- `python3 scripts/codebase_map.py` — карта отличается от закоммиченной только строкой `built_at_sha` (свежа); изменение откатил `git checkout`.

## Предложения системе
- `plank-run` на задаче, у которой все критерии по ADR-0033 ушли в `tests/test_<модуль>.py`, отвечает «отказ — планки нет»; ревьюверу стоит знать заранее, что это штатно, — строка в review-checklist («Проверено исполнением») сэкономила бы прогон и сомнение.
