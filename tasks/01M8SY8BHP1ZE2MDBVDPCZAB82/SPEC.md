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
   итога, как у статуса ветки. Строки идут по прогонам, вошедшим в
   вердикт проверок, при любом исходе линии (зелёный, красный, идущий),
   после первой строки итога — по одной на check-run.
3. Подписи идущих и упавших проверок в тексте статуса main выбирают
   прогоны тем же правилом `ci.check_finished`.
4. Проверка без `conclusion` или без `completed_at` при `status` не
   `completed` — по-прежнему «идёт»; при нескольких прогонах проверки на
   коммите хотя бы один незавершённый (по общему правилу) — «идёт».
   Потолок ожидания, порядок обхода линии, правило «красный main» — без
   изменений. Изменение поведения гейта мержа, `pin-update`, `doctor`
   (строка main-ci) и записи «CI main после мержа»
   (`orchestrator/fsm_merge_gate.py:773`) — следствие общего правила
   «завершён» в `ci.check_finished`: check-run с `conclusion` и
   `completed_at` считается завершённым по `conclusion` при любом
   `status` (в частности, `in_progress` с исходом `failure` и временем
   завершения даёт отказ «красный main» сразу, а не по истечении
   ожидания); код гейта мержа и `pin-update` не правится. Существующие
   тесты не меняются.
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
следующих строк `note`. Красный случай: на голове две проверки — одна
`in_progress` с `conclusion=success` и `completed_at`, другая завершена
с `conclusion=failure` — `kind == ci.MAIN_RED`, и строка «считаю
завершённой» с именем первой проверки всё равно есть на одной из строк
`note` после первой. Ловит мутацию: `main_line_status` идёт мимо
общего правила; строка журнала потеряна; строки «считаю завершённой»
печатаются только при зелёном итоге.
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

AC-4. Критерий подключения решения `ci.main_line_status` к гейту мержа
и к `pin-update` (оба — только чтение: `orchestrator/fsm_merge_gate.py`,
`orchestrator/pin.py`). Сквозной случай гейта мержа на основе
`RealGitSandbox` (`tests/sandbox.py`): `ci.main_line_status` настоящий,
подделаны только ответ `gh` на check-run коммитов линии и статус ветки
(зелёный). Безопасная форма красной фазы: пауза цикла ожидания гейта
мержа подменяется так, что первый же её вызов бросает исключение с
текстом «ожидание CI main» (как в прецеденте
`tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py`,
`patch_pult_sleep`); до кода тест краснеет за доли секунды, настоящих
пауз и опроса до 18 минут нет. На тех же подделанных check-runs исход
гейта соответствует выводу `ci.main_line_status` на том же входе в трёх
состояниях головы main:
(а) проверка `in_progress` с `conclusion=success` и `completed_at`
(зелёный по правилу «завершён») — пауза не вызвана; в журнале задачи
есть запись «сверка CI main» с зелёным итогом по этой голове main; задача
ушла дальше гейта (мерж состоялся или следующий отказ — не по CI main);
ранний выход гейта до сверки критерий не проходит;
(б) проверка `in_progress` с `conclusion=failure` и `completed_at` —
отказ мержа «main красный …» сразу, пауза не вызвана, текст отказа
несёт `note` вывода `ci.main_line_status`;
(в) проверка `in_progress` без `completed_at` — пауза вызвана
(исключение «ожидание CI main»).
`pin-update` без `--wait-ci` на голове с check-run `in_progress` +
`conclusion=success` + `completed_at` — пин проходит, без отказа «CI не
подтверждён». Отдельного решения в гейте и `pin-update` нет — исход
каждого определяется `ci.main_line_status` (поверхность AC-2/AC-3).
Ловит мутацию: гейт ждёт проверку с итогом и временем завершения —
пауза вызвана; гейт выходит раньше сверки CI main — записи «сверка CI
main» нет; гейт или `pin-update` судят по своему разбору статуса, а не
по `main_line_status`; правило не дошло до пути гейта (вердикт исправлен
в отдельной функции, которую `main_line_status` не зовёт).
Поверхность решения: orchestrator.ci.main_line_status(sha: str, repo) -> MainLineStatus (кортеж kind, sha, failed, running, red_since, note)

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

## Решения Оператора на гейте SPEC (возврат 1)

Сверено с кодом: цикл ожидания `orchestrator/fsm_merge_gate.py:740`
(пауза `:752`), запись «сверка CI main» `:705`, «CI main после мержа»
`:773`, `pin-update` читает статус `orchestrator/pin.py:91`, отказ «CI не
подтверждён» `:97`.

- Решение 1 (безопасная красная фаза) — AC-4, временный дублёр
  `RealGitSandbox`.
- Решение 2 (положительное свидетельство сверки) — AC-4 (а).
- Решение 3 (равенство с `main_line_status` в трёх состояниях,
  `pin-update`) — AC-4 (а)–(в) и случай `pin-update`.
- Решение 4 (требование 4 без «единственного изменения») — требование 4;
  файлов не меняет.
- Решение 5 (строки «считаю завершённой» при любом исходе) —
  требование 2, AC-2 (красный случай).

## Материалы

- ТЗ: `tasks/01M8SY8BHP1ZE2MDBVDPCZAB82/TZ.md`.
- Рамка ТЗ — $15 (заведена `new` потолком Оператора); `budget_usd: 25` —
  пол калибровки (`config.BUDGET_CALIBRATION_FLOOR_USD`), рамку
  Оператора значение SPEC не перебивает (`budget.apply_spec_budget`).
- Журнал мержа 01M8SJH39M90EK7MS6QW86ER4A (01.12) — строка «считаю
  завершённой» веткового ожидания.
