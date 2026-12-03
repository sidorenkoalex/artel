---
task: 01M8WG37MED5QWDVMJT07D6GA6
type: plan
author_role: developer
status: ready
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
- Итерация ревью 1: R1-F1 — `suite_job_seconds` требует завершённости
  попытки итогового задания в обеих ветках (с частями и без), прежний
  текст отказа; R1-F2 — `main` сценария проверяет `--part` до команды и
  не ловит `ValueError` вокруг команд, нечитаемая публикация — отказ 1.
  Новые тесты — отдельными функциями в отдельных файлах
  `tests/test_forge_suite_job_seconds.py`, `tests/test_ci_suite_parts_main.py`:
  `tests/test_forge.py` и `tests/test_ci_suite_parts.py` — общие файлы
  задачи (перечень функций test_author), гейт кода вне тестовых функций
  отказывает в добавлении в них функций вне перечня.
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
- `skills/coding-standards.md` («Свои тесты в `tests/` дописывай только на
  свойства, не покрытые долгоживущими тестами задачи») не говорит, что
  дописывать их в общий файл задачи нельзя — только в отдельный файл;
  узнал отказом гейта `module_code` на `in_dev -> verifying` (лишний круг
  шага). Добавить в скил одну строку «новые свои тесты — в новом файле, не
  в файле с функциями перечня».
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
  в отчёте». Чинить сравнением имени записи без `[...]`. Закрыто задачей
  01M8WJQ9266BZ64G4H5N3N86R9 (`node_test_name`), подтянуто в ветку
  (ANSWER-2, вариант A); код этой задачи после ответа не менялся, в
  подтяжке main обновлена только отметка `built_at_sha` карты.
