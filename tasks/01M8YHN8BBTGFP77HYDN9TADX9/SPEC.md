---
task: 01M8YHN8BBTGFP77HYDN9TADX9
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/ci.py, tests/test_ci_publication_parse.py
budget_usd: 25
---

# SPEC: публикация полного набора CI читается у исполненной проверки, пропущенная не мешает

## Контекст
CR-4 (01M8XRC92XWVHVVWW1T4Q6B2R8) на автогейте приёмки 03.12 18:08Z отказал:
«итог CI для дерева с приложениями PLAN не принят: проверок «Синтаксис и
тесты оркестратора» у коммита 2, ждётся одна». У головы ветки задачи две
проверки `FULL_SUITE_JOB`: прогон события `push` — `skipped` (класс push'а,
ADR-0016, сценарий CI после CR-2026-12-02-1), прогон события `pull_request`
— `success`. `orchestrator/ci.py:1513` (`full_suite_publication`) считает все
проверки с именем `FULL_SUITE_JOB`, включая пропущенную, которая публикации
не несёт, и при числе, отличном от одной, отказывает
(`orchestrator/ci.py:1514-1516`). Следствие: задача пульта с приложениями
PLAN не проходит доказательство приложений (`orchestrator/acceptance.py`
`_appendix_ci_refusal`), пока CI гоняет её ветку и на `push`, и на
`pull_request`.

## Требования
1. `full_suite_publication` отбирает проверки `FULL_SUITE_JOB`, исполненные
   на коммите: завершённые по `ci.check_finished` (первый элемент её
   результата истинен — единое правило «проверка завершена»,
   `orchestrator/ci.py:549`) с заключением не `skipped`.
   Ровно одна исполненная — читается её публикация (аннотации запрашиваются
   у неё). Ни одной или больше одной исполненной — прежний отказ, текст
   которого называет число исполненных: «исполненных проверок «…» у коммита
   N, ждётся одна». Docstring `full_suite_publication` описывает этот отбор.
2. Остальное не меняется: разбор аннотации (`parse_publication`),
   `PUBLICATION_TITLE`, проверки `_appendix_ci_refusal`, `accepted_full_suite`.

## Критерии приёмки
AC-1. У коммита две проверки `FULL_SUITE_JOB`: одна завершена с заключением
`skipped`, другая — с `success` и одной аннотацией `PUBLICATION_TITLE` в
форме публикации. `full_suite_publication` возвращает разобранную
публикацию исполненной (`success`) проверки, причина пуста. Ловит мутацию:
пропущенная проверка учитывается.
Поверхность решения: orchestrator.ci.full_suite_publication(sha) -> (CiPublication | None, str); вход решения — список проверок коммита, подаётся подменой `ci.gh` по прецеденту файла `tests/test_ci_publication_parse.py`.

AC-2. Два случая, в каждом `full_suite_publication` отказывает — публикация
`None`, текст причины содержит «исполненных» и «2», аннотации не
запрашиваются. (а) У коммита две проверки `FULL_SUITE_JOB`, обе завершены с
`success`. Ловит мутацию: берётся первая из нескольких исполненных.
(б) У коммита две проверки `FULL_SUITE_JOB`, обе завершены: одна с
`failure`, другая с `success`. Исполненная — завершённая с любым
заключением, кроме `skipped`, а не только `success`. Ловит мутацию:
исполненной считается только success (отбор по `conclusion == "success"`,
как в `orchestrator/ci.py:866`).
Поверхность решения: orchestrator.ci.full_suite_publication(sha) -> (CiPublication | None, str); вход решения — список проверок коммита, подаётся подменой `ci.gh` по прецеденту файла `tests/test_ci_publication_parse.py`.

AC-3. У коммита одна проверка `FULL_SUITE_JOB`, завершённая с `skipped`, и ни
одной исполненной: `full_suite_publication` отказывает — публикация `None`,
текст причины содержит «исполненных» и «0». Ловит мутацию: пропущенная
принимается за публикацию.
Поверхность решения: orchestrator.ci.full_suite_publication(sha) -> (CiPublication | None, str); вход решения — список проверок коммита, подаётся подменой `ci.gh` по прецеденту файла `tests/test_ci_publication_parse.py`.

AC-4. Долгоживущий тест в `tests/test_ci_publication_parse.py`, два случая.
(а) У коммита две проверки `FULL_SUITE_JOB`: одна завершена с `skipped`,
другая идёт (`status: in_progress`, без `conclusion` и `completed_at`), и
подмена `ci.gh` отдаёт для неё одну аннотацию `PUBLICATION_TITLE` в форме
публикации: `full_suite_publication` отказывает — публикация `None`, текст
причины содержит «исполненных» и «0». (б) Вторая проверка с
`status: in_progress`, но с `conclusion: success` и заданным `completed_at`
(завершена по `ci.check_finished`): она считается исполненной —
`full_suite_publication` возвращает её разобранную публикацию, причина
пуста. Ловит мутацию: отбор только по `conclusion != "skipped"` без
проверки завершённости (идущая проверка принята за исполненную);
завершённость по одному `status` (проверка, завершённая вопреки `status`,
отвергнута).
Поверхность решения: orchestrator.ci.full_suite_publication(sha) -> (CiPublication | None, str); вход решения — список проверок коммита, подаётся подменой `ci.gh` по прецеденту файла `tests/test_ci_publication_parse.py`.

## Не входит
- `.github/workflows/ci.yml` — сценарий CI и события, на которых он гоняет
  ветку, не меняются.
- `orchestrator/acceptance.py` и условия доказательства приложений
  (`_appendix_ci_refusal`) не меняются.
- `accepted_full_suite`, `parse_publication`, `PUBLICATION_TITLE` и разбор
  аннотаций не меняются.
- Полный зелёный набор `tests/` и зелёный CI ветки — её держит пульт.

## Материалы
- ТЗ: tasks/01M8YHN8BBTGFP77HYDN9TADX9/TZ.md.
- Код: `orchestrator/ci.py:1500-1542` (`full_suite_publication`);
  `orchestrator/ci.py:549` (`check_finished` — правило «проверка завершена»).
- Решения Оператора на гейте SPEC 03.12: завершённость — по
  `ci.check_finished` (решение 1 → требование 1, AC-4); AC-4 добавлен
  (решение 2); поверхность AC-1…AC-4 — `full_suite_publication(sha)` с
  подменой `ci.gh`, выделение функции от списка проверок — за пределами ТЗ
  (решение 3); сигнал «приложения PLAN» ложный — приложений нет (решение 4).
  AC-4 проверяется на временном дублёре (подмена `ci.gh`), не на настоящем
  репозитории; на базе оба случая AC-4 красны (база считает обе проверки и
  отказывает текстом без «исполненных»).
- Второе решение гейта SPEC 03.12 (аудит, отклонение 1): AC-2 дополнен
  случаем (б) — `failure` + `success` → отказ «исполненных»/«2»; проверяется
  временным дублёром (подмена `ci.gh`); на базе красен (текст без
  «исполненных»). Существующие тесты `tests/test_ci_publication_parse.py`
  подают только завершённые `success` и не ломаются.
- Существующий тест `tests/test_ci_publication_parse.py::test_two_full_suite_checks_refuse_publication`
  (две `success`-проверки → отказ одной строкой, аннотации не запрашиваются)
  остаётся верным при новом поведении.
