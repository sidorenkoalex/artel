---
task: 01M8WG37MED5QWDVMJT07D6GA6
type: plan
author_role: developer
status: escalate
schema_version: 5
---

# PLAN: деление задания CI полного набора на части — сценарий деления и склейки, длительность набора — наибольшая из частей

## Подход
Пульт и сценарии готовятся к делению, не включая его: всё новое работает
на действующем `.github/workflows/ci.yml` с одним заданием (требование 7).

- Новый сценарий `scripts/ci_suite_parts.py` — только стандартная
  библиотека, без пакета `orchestrator` (контракт `scripts/plan_appendix_ci.py`).
  Пять публичных функций и `main(argv) -> int`; argparse с
  `exit_on_error=False` и подменой `error` — неверные аргументы дают код 2
  возвратом, а не `SystemExit`. Склейка `merge_reports` повторяет отказы
  разбора пульта (`forge._parse_junit_times`: DTD, не ровно один
  `testsuite`, нечисловое/неконечное время, повтор ключа) — своей копией,
  пакет пульта сценарий не импортирует.
- `scripts/plan_appendix_ci.py`: `emit_publication(line, path)` вместо
  четырёх `print(publication_line(...))`; `run(..., publication_file=None)`;
  `main` разбирает `--publication-file PATH` у прогона без
  `--check-workflow`. Сторож `workflow_errors`: помощник `_job_names`
  перечисляет задания под `jobs:`; задания вне `WORKFLOW_JOBS` с вызовом
  pytest (не комментарий) проверяются той же функцией правил шага, что и
  `WORKFLOW_JOBS` (вынесена в `_job_step_errors`, тексты прежние).
- `orchestrator/ci.py`: `FULL_SUITE_PART_PREFIX`, `full_suite_part`,
  `full_suite_pending`; результат последней добавляется к перечню
  `_unexecuted_full_suite` (после отсечения не-артели) — так его видят все
  три потребителя (`verifying_status`, `branch_status`, `accepted_full_suite`).
- `orchestrator/forge.py`: чистая `suite_job_seconds(attempt, runs)`;
  `_gh_attempt` разделён на чтение проверок (`_gh_commit_runs`) и выбор
  попытки (`_gh_pick_attempt`) — `ci_suite_report` читает проверки один
  раз и отдаёт их и выбору попытки, и `suite_job_seconds`. Прочие
  потребители `_gh_attempt` (`job_result`, `job_test_report`) не меняются.
- Функция под мандат (требование 6): в теле
  `test_ac11_ci_limit_matches_workflow_timeout` выбор задания — имя с
  префиксом `ci.FULL_SUITE_PART_PREFIX`, иначе `ci.FULL_SUITE_JOB`.

## Шаги
1. `scripts/ci_suite_parts.py` (AC-1 – AC-4, AC-9, AC-10).
2. `scripts/plan_appendix_ci.py`: `emit_publication`, `--publication-file`,
   сторож заданий с pytest (AC-5, AC-6).
3. `orchestrator/ci.py`: распознавание частей и окно «части готовы, итога
   нет» (AC-7, AC-8, AC-12).
4. `orchestrator/forge.py`: `suite_job_seconds` и подключение к
   `ci_suite_report`, докстринг (AC-7, AC-11).
5. Правка функции под мандат в
   `tests/test_01m6y44zpxpqcnydxqg6fmzpk5_suite_cost.py`; карта
   `python3 scripts/codebase_map.py`; прогон тестов затронутых модулей и
   планки.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 4 |
| 6 | 5 |
| 7 | 1–5 (на действующем ci.yml частей нет — прежние ветви кода) |

## Влияние на систему
- Инварианты 33 и 36 (задание CI по классу пуша, снимок ссылок вокруг
  прогона) не трогаются: `ci.yml` и `tests/test_invariants.py` задача не
  меняет. Вывод сторожа шага на действующем `ci.yml` прежний (pytest есть
  только в `python` и `python-min`).
- `_unexecuted_full_suite` только расширяется (добавляется ожидание) —
  зелёных исходов становится не больше: ослабления статуса нет.
- `ci_suite_report` при наличии частей отдаёт длительность наибольшей
  части либо отказ — неясность даёт отказ, а не заниженную цену (ADR-0002).
  Без частей — прежняя длительность попытки итогового задания.
- Единственная правка существующего теста — функция под мандат
  `ANSWER-1.md`; условия утверждений дословно прежние.
- Откат — revert merge-коммита задачи.

## Риски
- Форма имени каталога `junit-part-<часть>-<попытка>` — предпосылка
  коммита Оператора; при её ошибке `merge` отказывает (код 1).
- argparse до 3.12 с `exit_on_error=False` всё равно зовёт `error` на
  части ошибок — поэтому `error` переопределён исключением, код 2 ловится
  в `main`.

## Предложения системе
- Круговой импорт на базе ef7a7e5: `python3 -c "from orchestrator import
  checkpoint"` падает `AttributeError: partially initialized module
  'orchestrator.fixation' ... FIXATION_AUTHOR_NAME` (fixation → workspace →
  lease → artifact_branch → fixation.FIXATION_AUTHOR_NAME в значении по
  умолчанию). Файлы `tests/test_01m466zerxqkxtr5rqcdyvdzjq_plan_appendix_ci_pr.py`
  и `tests/test_01m443hv9sjyvyqthjsq87qv68_plan_appendix_ci.py` не
  собираются отдельным прогоном; в полном наборе порядок импорта, видимо,
  маскирует. Задача `orchestrator/fixation.py` не трогает — нужна
  отдельная задача (последняя правка — 01M8WA2G09V3WKKBXRDYHH2FZS).
- `pytest -n` в шаге роли: рабочие xdist падают «node down: Not properly
  terminated» (вероятно, предел числа процессов роли) — тесты затронутых
  модулей пришлось гонять последовательно (~4.5 мин на 20 файлов).
- Ложный отказ гейта «тест критерия в отчёте прогона ветки»
  (`orchestrator/advance_gates/acceptance.py:637`, `file_records`): узел
  перечня функций `путь::функция` сравнивается с полным именем записи на
  равенство, суффикс параметризации pytest `[...]` не снимается. Критерий,
  все функции которого в общем файле параметризованы, получает «теста нет
  в отчёте». Чинить сравнением имени записи без `[...]`.

## Эскалация

**Причина:** ложный отказ гейта пульта — не дефект кода задачи и не
`тест-навязывает-устройство`; тесты AC-7 зелёные.

**Вопросы** (по блокирующести):
1. Как снять отказ «AC-7 — теста нет в отчёте прогона ветки»?
   - (а) Починить `file_records` (`orchestrator/advance_gates/acceptance.py:636–638`):
     узел функции принимает и записи `<функция>[<id параметризации>]`.
     Расширением зоны этой задачи (`zones-extend` на
     `orchestrator/advance_gates/acceptance.py` и её тестовый файл) —
     правку с юнит-тестом сделает разработчик следующим шагом; либо
     отдельной задачей до этой.
   - (б) `amend-tests`: добавить к AC-7 функцию без `parametrize` в
     `tests/test_ci.py` или `tests/test_forge.py`. Обход: дефект гейта
     останется для следующих задач.
   - Дефолт при молчании: (а), расширением зоны этой задачи.

**Контекст:**
- Рубеж `in_dev -> verifying` (журнал 2026-12-02 23:58:13Z) прогнал планку и
  долгоживущие тесты зелёными, затем `branch_criterion_problems`
  отказал только по AC-7.
- Все функции AC-7 параметризованы:
  `tests/test_ci.py::test_ac7_full_suite_part_parses_exact_form`,
  `tests/test_forge.py::test_ac7_suite_job_seconds_values`,
  `tests/test_forge.py::test_ac7_suite_job_seconds_refusals`. Эти файлы
  в перечне функций, а не в перечне файлов, поэтому идут узлами
  `путь::функция`. Имя записи junit — `test_ac7_…[parts-480]`; условие
  `node.name == f"{node.rel}::{where[2]}"` ложно, у узла ноль записей.
  У AC-1–AC-4 есть хотя бы одна функция без `parametrize` — поэтому они
  прошли.
- Проба (разовый сценарий в каталоге документов, убран `task-rm`):
  `file_records` с узлом `tests/test_forge.py::test_ac7_suite_job_seconds_values`
  и записью `default:tests/test_forge.py::test_ac7_suite_job_seconds_values[parts-480]`
  даёт `[]`; `branch_criterion_problems` —
  `['AC-7 — теста нет в отчёте прогона ветки']`; запись без параметризации
  (AC-8) сопоставляется.
- Код задачи в этом шаге не менялся: весь код прошлого шага на ветке (sha 0773e17).

**Блокирует:** переход `in_dev -> verifying` — без правки гейта или тестов
AC-7 рубеж будет отказывать при каждой сдаче.
