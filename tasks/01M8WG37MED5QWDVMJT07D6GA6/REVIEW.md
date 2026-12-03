---
task: 01M8WG37MED5QWDVMJT07D6GA6
type: review
author_role: reviewer
status: changes_requested
iteration: 1
schema_version: 5
---

# REVIEW: деление задания CI полного набора на части — сценарий деления и склейки отчётов junit, длительность набора — наибольшая из частей

## Фаза A — план
- Таблица покрытия полна: требования 1–7 привязаны к шагам 1–5; шаги — единицы размера MR.
- Подход не конфликтует с архитектурой: сценарий без импорта пакета `orchestrator`, `_unexecuted_full_suite` только расширяется, `_gh_attempt` поделён на чтение и выбор без смены поведения `job_result`/`job_test_report`.
- «Влияние на систему» совпадает с diff: 9 файлов, всё в зонах SPEC; `ci.yml`, `tests/test_invariants.py`, защищённые пути не тронуты. Откат — revert.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `part_of`/`select`/`merge_reports`/`latest_part_dirs`/`publication_errors` по форме SPEC; отказы `merge_reports` повторяют отказы разбора пульта плюс повтор ключа; номер попытки сравнивается числом |
| 2 | OK | `main(argv) -> int`, код 2 возвратом (подмена `error` у `_Parser`, подпарсеры наследуют класс); пустая часть и отказ `merge` — код 1 без файла |
| 3 | OK | `emit_publication` во всех четырёх исходах `run`; вне ветки задачи файла нет; сторож `workflow_errors` на живом `ci.yml` — `[]` и на базе, и на голове (проверено исполнением) |
| 4 | OK | `full_suite_part` — `fullmatch` и граница `1 ≤ часть ≤ число`; `full_suite_pending` — начальное значение `pending` в `_unexecuted_full_suite` после отсечения не-артели; дублирования имени с циклом `FULL_SUITE_CHECKS` нет (у отсутствующего задания `siblings` пуст) |
| 5 | реализовано не так | правило 5а–5г реализовано, но при наличии частей пропала проверка завершённости самой попытки итогового задания — см. R1-F1 |
| 6 | OK | условия обоих утверждений дословно прежние, сменён только выбор задания и текст сообщения первого — в границах мандата ANSWER-1; `job_timeout_minutes` не тронут |
| 7 | OK | без частей — прежние ветви: `suite_job_seconds` отдаёт `_run_seconds(attempt)` с тем же текстом отказа, что был в `ci_suite_report` |

## Замечания

- major — orchestrator/forge.py:576–577 (`suite_job_seconds`) и orchestrator/forge.py:427 (`_GitHub.ci_suite_report`) — при наличии частей завершённость попытки итогового задания `attempt` больше не проверяется: раньше незавершённая попытка давала `(None, None, None, «попытка не завершена…»)`, теперь проверка живёт только в ветке «частей нет». Проверено исполнением: попытка `status=in_progress` без `completed_at` + четыре завершённые части того же check suite → `suite_job_seconds` = `(480.0, '')`; без частей — отказ «попытка не завершена». Сценарий: Оператор зовёт `artel.py suite-cost --record <sha>` (или `--record-latest`, когда идёт перезапуск итогового задания с бо́льшим номером check run) пока итоговое задание склеивает отчёты — `ci_suite_report` идёт за архивом незавершённой попытки, архива нет → `(None, None, 480, причина)`, и `suite_cost._record` (orchestrator/suite_cost.py:174–185) пишет сводку без времени тестов; запись необратима (`INSERT OR IGNORE`, «сводка уже записана — не меняется»). Если же артефакт итогового задания уже загружен, а последние шаги (сверка публикаций) ещё идут — записывается отчёт попытки, которая ещё может упасть. Докстринг `forge.ci_suite_report` (orchestrator/forge.py:1066) по-прежнему обещает `(None, None, None, причина)` для незавершённой попытки — контракт расходится с кодом. Предложение: в `suite_job_seconds` при наличии частей сперва требовать завершённость `attempt` (тот же `_run_seconds(attempt)` с прежним текстом отказа), и добавить вариант в `tests/test_forge.py::test_ac7_suite_job_seconds_refusals` (итоговая попытка `in_progress`, части 1–4 завершены → `None`) с заявкой «Ловит мутацию».
- minor — scripts/ci_suite_parts.py:338 — `main` ловит любой `ValueError` из команды как «неверные аргументы» с кодом 2; `UnicodeDecodeError` (подкласс `ValueError`) при чтении битого `publication.txt` в `_read_line` (:267) превратится в код 2 «неверные аргументы» вместо отказа 1 с причиной. Последствие — вводящая в заблуждение диагностика в логе CI, решение (провал) то же. Предложение: валидировать `--part` до вызова команды (как уже сделано с `--parts`) и не ловить `ValueError` вокруг команд, либо ловить только из `select`.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | fixed | orchestrator/forge.py:576 | при наличии частей `suite_job_seconds` не проверяет завершённость попытки итогового задания; `ci_suite_report` отдаёт длительность для незавершённой попытки вопреки своему докстрингу (:1066) | `suite-cost --record` во время работы итогового задания необратимо пишет сводку без отчёта или с отчётом незавершённой попытки | требовать завершённость `attempt` и при частях; вариант теста в `tests/test_forge.py::test_ac7_suite_job_seconds_refusals` — разработчик: `suite_job_seconds` первым делом зовёт `_run_seconds(attempt)` и отказывает прежним текстом «попытка не завершена» в обеих ветках (с частями и без); докстринг дополнен. Функция test_author `test_ac7_suite_job_seconds_refusals` залочена перечнем — вместо варианта в ней добавлена новая функция в отдельном файле `tests/test_forge_suite_job_seconds.py::test_suite_job_seconds_refuses_unfinished_final_attempt_with_parts` (общий файл задачи `tests/test_forge.py` новых функций не принимает — гейт кода вне тестовых функций) (попытка `in_progress` + части 1–4 → `None`, «не завершена»); проверена мутацией — красная |
| R1-F2 | fixed | scripts/ci_suite_parts.py:338 | `except ValueError` вокруг команд ловит `UnicodeDecodeError` чтения публикации как «неверные аргументы» | код 2 и неверная причина в логе CI вместо отказа 1 | проверять `--part` до команды, не ловить `ValueError` вокруг всех команд — разработчик: `main` проверяет `--part` в 1..N до команды (код 2), `except ValueError` вокруг команд убран; `_check_publication` ловит `OSError`/`UnicodeDecodeError` чтения публикаций — отказ 1 с причиной. Тест `tests/test_ci_suite_parts_main.py::test_unreadable_publication_is_refusal_not_bad_arguments` (отдельный файл по той же причине), проверен мутацией |

## Вердикт
changes_requested — исправить R1-F1 (major): завершённость попытки итогового задания обязательна и при наличии частей, с вариантом теста. R1-F2 — minor, по желанию в той же итерации.

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -q tests/test_ci.py tests/test_ci_suite_parts.py tests/test_forge.py tests/test_plan_appendix_ci.py tests/test_01m6y44zpxpqcnydxqg6fmzpk5_suite_cost.py::test_ac11_ci_limit_matches_workflow_timeout` — 58 passed.
- `artel.py plank-run 01M8WG37MED5QWDVMJT07D6GA6` — 6 passed, код выхода pytest 0.
- `workflow_errors` на живом `.github/workflows/ci.yml`: голова — `[]`, база 97c8d1f3 (модуль из `git show`, исполнен в памяти) — `[]`; `_job_names` перечисляет 8 заданий, pytest только у `python`/`python-min` — вывод сторожа не изменился (требование 3б).
- Зонд `forge.suite_job_seconds`: попытка итогового задания `in_progress` без `completed_at` + части 1–4 завершены в том же check suite → `(480.0, '')`; та же попытка без частей → `(None, 'попытка не завершена — …')` — основание R1-F1.
- Сверка функции под мандат по diff: условия `minutes is not None` и `config.SUITE_COST_CI_LIMIT_SEC == minutes * 60` не изменены, сменены выбор задания и текст сообщения — в границах ANSWER-1.

## Предложения системе
- Наблюдение для Оператора (не замечание разработчику — решение SPEC): подключение `full_suite_pending` к `_unexecuted_full_suite` (AC-12) и `suite_job_seconds` к `ci_suite_report` (AC-11) держит только разовая планка; после мержа отключение подключения ничто в `tests/` не поймает (ADR-0018 п.3). AC-12 по SPEC выполним на публичных подменах (`ci.head_sha`, `ci.check_runs`, словари без `check_suite`) — его можно было сделать долгоживущим.
- `skills/review-checklist.md`: класс «рефактор вычисления выносит проверку-предусловие в одну ветку новой функции» (здесь — завершённость попытки) не ловится тестами, написанными по критериям SPEC; стоит добавить в чек-лист пункт «предусловия старого кода сохранены во всех ветках нового».
