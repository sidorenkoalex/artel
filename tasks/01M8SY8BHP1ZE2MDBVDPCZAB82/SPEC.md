---
task: 01M8SY8BHP1ZE2MDBVDPCZAB82
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/ci.py, tests/test_01m8sy8bhp1ze2mdbvdpczab82_*.py
budget_usd: 25
---

# SPEC: ожидание CI main считает завершённой проверку с исходом и временем завершения, как ветковое

## Контекст
Правило «проверка завершена» для статуса ветки — `ci.check_finished`
(`orchestrator/ci.py:519`): `status=completed`, либо при ином `status`
заданы оба поля `conclusion` и `completed_at`; во втором случае функция
отдаёт строку журнала «GitHub отдаёт status=… при conclusion=…,
completed_at=… — считаю завершённой». Вердикт проверки на коммите линии
main (`_verdict_of_runs`, `orchestrator/ci.py:1707`) и подписи идущих и
упавших проверок (`_main_line_runs`, `orchestrator/ci.py:1723`) решают
по одному `status`: проверка `in_progress` с заполненными `conclusion`
и `completed_at` — «идёт». Статус линии main (`ci.main_line_status`)
читают гейт мержа (ожидание до 18 минут, `orchestrator/fsm_merge_gate.py:693`,
`:755`) и `pin-update` (`orchestrator/pin.py:91`, `:112`). 30.11
(01M8PX5KFGQASRQ0JCTQQE2C7A) и 01.12 (01M8SJH8AJG16FE6ZX1Z9950NR) мерж
отклонён «CI main … не завершён за 18 мин» по проверкам, которые GitHub
отдавал со `status=in_progress` при заполненных `conclusion` и
`completed_at`; ветковое ожидание такие проверки засчитывает.

## Требования

1. Вердикт проверки на коммите линии main решает «завершена ли» тем же
   правилом `ci.check_finished`, что и статус ветки: проверка с
   `conclusion` и `completed_at` при `status` не `completed` —
   завершённая, её исход — по `conclusion` (зелёный, красный или
   `skipped` — как у завершённой).
2. Строка «… считаю завершённой» по такой проверке попадает в текст
   статуса линии main (`MainLineStatus.note`) отдельной строкой после
   итога, как у статуса ветки.
3. Подписи идущих и упавших проверок в тексте статуса main выбирают
   прогоны тем же правилом `ci.check_finished`.
4. Проверка без `conclusion` или без `completed_at` при `status` не
   `completed` — по-прежнему «идёт»; при нескольких прогонах проверки на
   коммите хотя бы один незавершённый (по общему правилу) — «идёт».
   Потолок ожидания, порядок обхода линии, правило «красный main» — без
   изменений; единственное изменение поведения гейта мержа и
   `pin-update` — проверка `in_progress` с исходом `failure` и временем
   завершения даёт отказ «красный main» сразу, а не по истечении
   ожидания. Существующие тесты не меняются.
5. Публичный вход для тестов — `ci.main_check_verdict(runs: list) ->
   tuple[str, str] | None` (нынешний `_verdict_of_runs` под публичным
   именем; прежнее имя `_verdict_of_runs` остаётся ссылкой на него).

Тесты — в новом долгоживущем файле задачи `tests/test_01m8sy8bhp1ze2mdbvdpczab82_*.py`,
стиль pytest; check-run задаются словарями, `gh` подделан, без сети.

## Критерии приёмки

AC-1. `ci.main_check_verdict` по списку прогонов одной проверки: прогон
`status=in_progress`, `conclusion=success`, `completed_at` задан —
`(ci.MAIN_GREEN, "")`; то же с `conclusion=failure` —
`(ci.MAIN_RED, "failure")`; с `conclusion=skipped` — `None` (проверка не
исполнялась); `status=in_progress` без `completed_at` или без
`conclusion` — `(ci.MAIN_RUNNING, "")`; два прогона, оба `in_progress`,
у одного заданы `conclusion=success` и `completed_at`, у другого нет —
`(ci.MAIN_RUNNING, "")`. Ловит мутацию: правило вердикта осталось по
одному `status`; правило ослаблено до одного из двух полей.
Поверхность решения: orchestrator.ci.main_check_verdict(runs: list) -> tuple[str, str] | None

AC-2. `ci.main_line_status` на линии, где единственная проверка головы
отдана `in_progress` с `conclusion=success` и `completed_at`, а остальные
завершены зелёными, — `kind == ci.MAIN_GREEN`; первая строка `note` —
итог, строка «считаю завершённой» с именем этой проверки — на одной из
следующих строк `note`. Ловит мутацию: `main_line_status` идёт мимо
общего правила; строка журнала потеряна.
Поверхность решения: orchestrator.ci.main_line_status(sha: str, repo) -> MainLineStatus (кортеж kind, sha, failed, running, red_since, note)

AC-3. Та же линия с `conclusion=failure` у такой проверки (подделан и
ответ списка прогонов коммита `actions/runs?head_sha=…`) —
`kind == ci.MAIN_RED`, подпись упавшей проверки в `note` — «<событие>,
прогон <id>» этого прогона. Второй случай: у проверки на голове два
прогона, оба `in_progress`, у одного заданы исход и время завершения, у
другого нет — `kind == ci.MAIN_RUNNING`, в подписи идущей проверки в
`note` только второй (незавершённый) прогон. Ловит мутацию: подписи
упавших или идущих выбирают прогоны по одному `status`.
Поверхность решения: orchestrator.ci.main_line_status(sha: str, repo) -> MainLineStatus (кортеж kind, sha, failed, running, red_since, note)

AC-4. Сквозной случай гейта мержа на основе `RealGitSandbox`
(`tests/sandbox.py`): `ci.main_line_status` настоящий, подделаны только
ответ `gh` на check-run коммитов линии (проверка головы `in_progress` с
исходом `success` и временем завершения) и статус ветки; гейт не ждёт и
не отказывает по пределу ожидания CI main — функция паузы
(`time.sleep` гейта) ни разу не вызвана. Критерий подключения без
строки поверхности: проверяет, что решение AC-1/AC-2 дошло до пути
гейта мержа (`orchestrator/fsm_merge_gate.py`, только чтение), отдельного
решения в гейте нет. Ловит мутацию: правило не дошло до пути гейта
(например, вердикт исправлен в отдельной функции, которую
`main_line_status` не зовёт).

## Не входит

- Потолок ожидания CI main и его текст.
- Статус ветки (`verifying_status`/`branch_status`) — правило уже общее.
- Проекты на GitLab (`forge.pipeline_status`).
- Правка `orchestrator/doctor/main_ci.py`, `orchestrator/fsm_merge_gate.py`,
  `orchestrator/pin.py`, `tests/test_main_ci_line.py`,
  `tests/test_01m46d5zzqy7gbew5tbvq0p3zv_ci_event.py`, `tests/sandbox.py` —
  только чтение.
- Изменение существующих тестов `tests/` (требование 4); зелёный полный
  набор `tests/` и CI ветки — их держит пульт.

## Материалы

- ТЗ: `tasks/01M8SY8BHP1ZE2MDBVDPCZAB82/TZ.md`.
- Рамка ТЗ — $15 (заведена `new` потолком Оператора); `budget_usd: 25` —
  пол калибровки (`config.BUDGET_CALIBRATION_FLOOR_USD`), рамку
  Оператора значение SPEC не перебивает (`budget.apply_spec_budget`).
- Журнал мержа 01M8SJH39M90EK7MS6QW86ER4A (01.12) — строка «считаю
  завершённой» веткового ожидания.
