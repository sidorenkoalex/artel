---
task: 01M8SY8BHP1ZE2MDBVDPCZAB82
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: ожидание CI main считает завершённой проверку с исходом и временем завершения, как ветковое

## Подход
Одна точка правды «проверка завершена» — `ci.check_finished`
(`orchestrator/ci.py:519`). Вердикт проверки на коммите линии main и
подписи упавших/идущих прогонов переводятся с `status == "completed"` на
неё же; строки «считаю завершённой» собираются по проверкам, вошедшим в
вердикт, и дописываются в `note` тем же `_with_reread`, что у статуса
ветки (итог — первая строка). Гейт мержа, `pin-update`, `doctor` не
правятся: они читают `ci.main_line_status`.

## Шаги
1. `orchestrator/ci.py`: `_verdict_of_runs` → публичный
   `main_check_verdict(runs)` на `check_finished` (исполненные — все,
   кроме завершённых по правилу с `conclusion=skipped`; любой
   незавершённый — `MAIN_RUNNING`); `_verdict_of_runs = main_check_verdict`.
2. `_main_line_runs`: селекторы подписей упавших
   (`check_finished and conclusion not in GREEN`) и идущих
   (`not check_finished`).
3. `main_line_status`: список `reread` пополняется
   `_unfinished_checks(named)[1]` для каждой проверки с не-`None`
   вердиктом; `note = _with_reread(<итог>, reread)` при любом исходе.
4. Тесты: долгоживущие файлы задачи
   `tests/test_01m8sy8bhp1ze2mdbvdpczab82_main_verdict.py`,
   `…_merge_gate.py` (test_author) — зелёные; своих тестов не добавлено:
   все свойства SPEC покрыты долгоживущими файлами.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 3 |
| 2 | 3 |
| 3 | 2 |
| 4 | 1–3 (правило «идёт» без обоих полей сохранено; гейт/pin не правятся) |
| 5 | 1 |

## Влияние на систему
- Затронуты читатели `main_line_status`: гейт мержа
  (`fsm_merge_gate.py:693/755/773`), `pin-update` (`pin.py:91/112`),
  `doctor` main-ci. Изменение — только для check-run'ов с `conclusion` и
  `completed_at` при `status != completed`: они теперь завершены по
  `conclusion` (зелёный пропускает, красный даёт «main красный» сразу).
  Потолок ожидания, порядок обхода, правило «красный main» не тронуты.
- `note` становится многострочным только при наличии перечитанных
  проверок; первая строка — прежний итог, поэтому разборы первой строки
  не задеты.
- Прогнаны: оба файла задачи, `tests/test_main_ci_line.py`,
  `tests/test_01m46d5zzqy7gbew5tbvq0p3zv_ci_event.py`,
  `tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py` — 42 passed;
  `tests/test_pin.py`, `…pin_update_wait_ci.py`, `…project_gh.py`,
  `…http422.py` — см. записку.
- Существующие тесты не менялись. Откат — revert коммита задачи.

## Риски
- Проверка, которую GitHub отдал `in_progress` с исходом `failure` и
  временем завершения, теперь сразу красит main — это и есть требование 4;
  ложный красный возможен, только если GitHub позже сменит исход, что
  ветковое ожидание принимает так же.

## Предложения системе
