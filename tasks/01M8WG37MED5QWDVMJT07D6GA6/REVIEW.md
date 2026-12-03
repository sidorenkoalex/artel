---
task: 01M8WG37MED5QWDVMJT07D6GA6
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: деление задания CI полного набора на части — сценарий деления и склейки отчётов junit, длительность набора — наибольшая из частей

## Фаза A — план
- Таблица покрытия полна (требования 1–7 → шаги 1–5); в «Подход» добавлен абзац итерации ревью 1 (R1-F1, R1-F2) — совпадает с инкрементальным diff.
- «Влияние на систему» совпадает с diff итерации: `orchestrator/forge.py`, `scripts/ci_suite_parts.py`, два новых файла тестов; защищённые пути, `ci.yml`, существующие тесты не тронуты. Причина отдельных файлов тестов (общие файлы задачи не принимают функции вне перечня) объяснена в PLAN и не противоречит ADR-0020 п.4: новые тесты не повторяют свойств долгоживущих тестов задачи — они держат предусловие и границу кодов, которых в перечне нет.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | без изменений с итерации 1 |
| 2 | OK | `--part` вне 1..N проверяется в `main` до команды (код 2); нечитаемая публикация — отказ 1 с причиной (`scripts/ci_suite_parts.py:309–316`, `:341–346`) |
| 3 | OK | без изменений с итерации 1 |
| 4 | OK | без изменений с итерации 1 |
| 5 | OK | `suite_job_seconds` первым делом требует завершённость попытки итогового задания (`orchestrator/forge.py:576–578`) — прежний текст отказа «попытка не завершена» и при частях, и без них; докстринг дополнен; правило 5а–5г прежнее (AC-7 зелёный) |
| 6 | OK | без изменений с итерации 1 |
| 7 | OK | без частей — `_run_seconds(attempt)`, как было в `ci_suite_report` |

## Замечания

Новых замечаний нет. Мелочь вкуса, не замечание: в `ci_suite_report` завершённость попытки теперь проверяется внутри `suite_job_seconds` — дублирования проверки в самом `ci_suite_report` в diff нет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | accepted | orchestrator/forge.py:576 | при наличии частей `suite_job_seconds` не проверял завершённость попытки итогового задания | `suite-cost --record` во время работы итогового задания необратимо писал бы сводку без отчёта | исправлено: `_run_seconds(attempt)` первой строкой в обеих ветках; тест `tests/test_forge_suite_job_seconds.py::test_suite_job_seconds_refuses_unfinished_final_attempt_with_parts` красный на forge базы (480.0), зелёный на голове — проверено исполнением |
| R1-F2 | accepted | scripts/ci_suite_parts.py:338 | `except ValueError` вокруг команд превращал `UnicodeDecodeError` в код 2 | ложная причина «неверные аргументы» в логе CI | исправлено: `--part` проверяется до команды, `except ValueError` снят, чтение публикаций ловит `OSError`/`UnicodeDecodeError` → код 1; тест `tests/test_ci_suite_parts_main.py` — на базе тот же вход давал 2, на голове 1 |

## Вердикт
approved — оба замечания итерации 1 закрыты по сути, тесты на них ловят заявленные мутации (проверено на коде базы).

## Проверено исполнением
- `python3 -m pytest -p no:cacheprovider -q tests/test_forge_suite_job_seconds.py tests/test_ci_suite_parts_main.py tests/test_ci.py tests/test_ci_suite_parts.py tests/test_forge.py tests/test_plan_appendix_ci.py tests/test_01m6y44zpxpqcnydxqg6fmzpk5_suite_cost.py::test_ac11_ci_limit_matches_workflow_timeout` — 60 passed.
- `artel.py plank-run 01M8WG37MED5QWDVMJT07D6GA6` — 6 passed, код выхода pytest 0.
- Мутация R1-F1: `orchestrator/forge.py` из `aa3bdace1` (git show, исполнен в памяти) подставлен в новый тест — тест красный (`AssertionError: 480.0`).
- Мутация R1-F2: `scripts/ci_suite_parts.py` из `aa3bdace1` в памяти, `check-publication` с `publication.txt` части 3 = `\xff\xfe` — код 2 «неверные аргументы: 'utf-8' codec can't decode…»; на голове тот же вход — код 1 (тест зелёный).

## Предложения системе
- Повтор наблюдения итерации 1 для Оператора: подключение `full_suite_pending` (AC-12) и `suite_job_seconds` к `ci_suite_report` (AC-11) держит только разовая планка — после мержа без сторожа в `tests/` (ADR-0018 п.3).
- Пакет ревью: инкрементальный diff итерации 2 корректен; проверка мутации на коде базы удобно делается `git show <база>:<файл>` + exec в памяти — без правки рабочей копии; стоит упомянуть этот приём в `skills/review-checklist.md` рядом с «временной мутацией», раз роли запрещено править код.
