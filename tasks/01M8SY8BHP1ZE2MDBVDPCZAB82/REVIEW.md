---
task: 01M8SY8BHP1ZE2MDBVDPCZAB82
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: ожидание CI main считает завершённой проверку с исходом и временем завершения, как ветковое

## Фаза A: план
- Таблица покрытия полна (требования 1–5 → шаги 1–3); шаги размера MR.
- Подход — одна точка правды `ci.check_finished` (`orchestrator/ci.py:519`), гейт мержа / `pin-update` / `doctor` не правятся — совпадает с SPEC (требование 4, «Не входит»).
- «Влияние на систему» = diff: изменён только `orchestrator/ci.py` (+ регенерированная карта `docs/codebase-map.md`, в ней есть `main_check_verdict`, стр. 682). Откат — revert.
- Своих тестов разработчик не добавил: все свойства держат долгоживущие файлы задачи — повтора нет, это корректно (ADR-0020 п. 4).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `main_check_verdict` (`ci.py:1707`): исполненные — все, кроме завершённых по `check_finished` со `skipped`; любой незавершённый — `MAIN_RUNNING`; исход — по `conclusion`. |
| 2 | OK | `ci.py:1877` — `reread += _unfinished_checks(named)[1]` только для проверок с не-`None` вердиктом; `ci.py:1902` — `_with_reread` при любом `kind`; итог остаётся первой строкой (разборы первой строки не задеты). |
| 3 | OK | `_main_line_runs` (`ci.py:1754`, `:1758`) — оба селектора на `check_finished`. |
| 4 | OK | Без одного из двух полей — по-прежнему «идёт» (правило `check_finished`). Код гейта, `pin.py`, `doctor` и существующие тесты не тронуты (diff — один файл). Потолок/обход/«красный main» не менялись. |
| 5 | OK | `main_check_verdict` публичный, `_verdict_of_runs = main_check_verdict` (`ci.py:1728`). |

Тесты: AC-1…AC-3 — `tests/test_01m8sy8bhp1ze2mdbvdpczab82_main_verdict.py`, AC-4 — `…_merge_gate.py` (настоящий `main_line_status`, `RealGitSandbox`, безопасная красная фаза через `patch_pult_sleep`). Заявки «Ловит мутацию» наблюдаемы; две из них проверены временной мутацией (см. ниже). Планка задачи пуста — всё в долгоживущих `tests/`, сторож после мержа есть.

## Замечания
Замечаний уровня blocker/major/minor нет. Наблюдения (не дефекты, в реестр не заносятся):
- `orchestrator/ci.py:1877` — строки «считаю завершённой» собираются по всем прогонам проверки (`named`), включая прогон `in_progress`+`skipped`+`completed_at`, который `main_check_verdict` исключил из исполненных. Строка в этом случае правдива (прогон действительно прочтён завершённым вопреки `status`), на исход не влияет; буквально требование 2 говорит о «прогонах, вошедших в вердикт» — расхождение косметическое.
- `orchestrator/ci.py:519` — докстринг `check_finished` по-прежнему называет единственными читателями `verifying_status`/`branch_status`; теперь читатель и `main_check_verdict`. Вкусовая неточность документации.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8sy8bhp1ze2mdbvdpczab82_main_verdict.py tests/test_01m8sy8bhp1ze2mdbvdpczab82_merge_gate.py tests/test_main_ci_line.py tests/test_01m46d5zzqy7gbew5tbvq0p3zv_ci_event.py tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py tests/test_pin.py tests/test_01m5k9m5dgpdrxg2m5b4kkgq54_pin_update_wait_ci.py` — 58 passed, 39 subtests passed (81.7 с).
- `artel.py plank-run 01M8SY8BHP1ZE2MDBVDPCZAB82` — отказ «планки нет: … нет файлов test_*.py; pytest не запускался»: зафиксированная планка пуста, все тесты задачи — долгоживущие в `tests/`.
- Временная мутация (код возвращён, `git status` чист, файл снова 10 passed): (1) селектор идущих в `_main_line_runs` возвращён на `status != "completed"`; (2) удалена строка `reread += _unfinished_checks(named)[1]`. `tests/test_01m8sy8bhp1ze2mdbvdpczab82_main_verdict.py` — 3 failed: `test_ac3_running_label_names_only_unfinished_run` (в подписи оба прогона), `test_ac2_finished_in_progress_check_greens_line_with_reread_line` и `test_ac2_reread_line_kept_on_red_line` (нет строки «считаю завершённой»). Заявки подтверждены.
- `grep -n main_check_verdict docs/codebase-map.md` — карта несёт новое имя (стр. 682), регенерирована коммитом 78e68486b.

## Предложения системе
- `plank-run` на задаче, где test_author положил все тесты в долгоживущие `tests/`, отвечает «отказ — планки нет»; для ревьювера это штатный исход, но слово «отказ» читается как сбой — стоит различать «планка пуста по замыслу» и «планка не найдена».
