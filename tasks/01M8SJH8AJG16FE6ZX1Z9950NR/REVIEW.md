---
task: 01M8SJH8AJG16FE6ZX1Z9950NR
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: ci-rerun — ожидание повтора CI переживает временный ответ GitHub

## Фаза A — план
- Таблица покрытия полна: требования 1–6 и теперь отдельные строки ANSWER-1 п.1–3 (замечание итерации 1 о молча выпавшем п.3 закрыто). Шаг 4 — исправление R1-F1, размер MR.
- Подход не изменился и не конфликтует с архитектурой; «Влияние на систему» соответствует инкрементальному diff (`orchestrator/ci.py` — две строки цикла, новый `tests/test_ci_rerun_watch_limit.py`).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | Цикл `_watch_rerun` (`orchestrator/ci.py:2050`) на обоих путях; первый предел — `CI_RERUN_WAIT_SEC`, повторные — остаток от `time.monotonic()` первого ожидания |
| 2 | OK | `\bHTTP (5\d\d|429)\b` + шесть фраз; классифицируется только stderr |
| 3 | OK | `ci.gh_failure_is_transient` публична |
| 4 | OK | Тексты итога без «не запущен»; сравнение `err == f"gh молчал дольше {limit} с"` (`ci.py:2072`) согласовано с форматом `ci.py:83` и теперь с целым `limit` |
| 5 | OK | `CI_RERUN_WATCH_RETRY_PAUSE_SEC = 15`; только `time.sleep`/`time.monotonic` модуля `ci` |
| 6 | OK | Ранние выходы не тронуты; `test_ci_status.py`, `test_ci_rerun_command.py` зелёные без правки |
| ANSWER-1 п.1 | OK | 403 — `False` |
| ANSWER-1 п.2 | OK | `test_retry_then_permanent_failure_names_retries_and_last_failure`: два `watch`, «повторов ожидания: 1», «HTTP 404: Not Found» |
| ANSWER-1 п.3 | OK | `ci.py:2080-2081`: `limit = int(остаток)`, `if limit < 1` → итог потолка; остаток положителен до проверки, `int` здесь = floor |

## Замечания

Нет замечаний уровня blocker/major/minor.

Наблюдение (не замечание): новый файл `tests/test_ci_rerun_watch_limit.py` лежит вне шаблона зоны SPEC `tests/test_01m8sjh8ajg16fe6zx1z9950nr_*.py` — это прямое следствие предложения итерации 1 (долгоживущие файлы задачи залочены, правка только `amend-tests`); тест в `tests/` — долгоживущий сторож п.2–3 ANSWER-1, как требует ADR-0018 п.3.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | accepted | orchestrator/ci.py:2080-2081 | Предел повторного `watch` был дробным, при остатке 0<x<1 повтор запускался | — | Исправлено: `int(...)` и `< 1`; закрыто тестами `tests/test_ci_rerun_watch_limit.py`, временная мутация к прежнему коду красит два из трёх тестов (проверено исполнением) |

## Вердикт
approved: R1-F1 исправлен и закрыт тестом в `tests/`; требования 1–6 и ANSWER-1 п.1–3 реализованы.

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_ci_rerun_watch_limit.py tests/test_01m8sjh8ajg16fe6zx1z9950nr_ci_rerun_cmd.py tests/test_01m8sjh8ajg16fe6zx1z9950nr_watch_retry.py tests/test_ci_status.py tests/test_ci_rerun_command.py` — 120 passed, 33 subtests passed.
- Временная мутация `orchestrator/ci.py:2080-2081` обратно к `limit = ceiling - (...)`, `if limit <= 0` → `tests/test_ci_rerun_watch_limit.py`: 2 failed (`test_retry_limit_is_whole_seconds_rounded_down`, `test_remainder_below_one_second_ends_with_ceiling_expiry`), 1 passed (тест ANSWER-1 п.2 от этой мутации не зависит — его заявка о другом); код возвращён `git checkout`, дерево чистое.
- `python3 scripts/codebase_map.py` — diff карты без строки `built_at_sha` пуст (карта свежая, включает новый файл); возвращено `git checkout`.
- Планки нет (итерация 1: `plank-run` — «нет файлов test_*.py»); критерии держат долгоживущие файлы задачи, прогнанные выше. CI коммита 424a6586 зелёный (16 проверок).

## Предложения системе
- Замечание ревью, требующее нового теста при залоченных долгоживущих файлах задачи, неизбежно выводит разработчика за шаблон зоны SPEC `tests/test_<id>_*.py` (здесь `tests/test_ci_rerun_watch_limit.py`). Стоит явно разрешить в `skills/review-checklist.md`/зонах SPEC новый файл `tests/` под замечание ревью, чтобы это не читалось как выход за зону.
