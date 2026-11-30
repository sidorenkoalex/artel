---
task: 01M8NKD6GPKEXYKSN6N7GSSGPY
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: doctor: неотправленные кодовые ветки видны, --fix досылает ссылки документов незакрытых задач

## Фаза A: план
- Таблица покрытия PLAN полна: требования 1–8 → шаг 1; шаг один, но размером
  MR (новый модуль + две строки подключения + карта), не «сделать всё» —
  для объёма в ~270 строк приемлемо.
- Подход по идиоме пакета `doctor` (коллаборанты через фасад, новый
  `parallel_limit` добавлен в импорт фасада и в его докстринг-перечень);
  `artifact_branches.py` не тронут (требование 7). «Влияние на систему»
  совпадает с diff: `__init__.py`, `cli.py`, новый `unsent.py`, карта.
  Откат — revert merge-коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `unsent.py::check_task_branch_sync` + `branch_problem`: тексты «не отправлена»/«расходится с origin» ровно по формуле; `_local_branch_head` через `for-each-ref refs/heads/<ветка>` с точным сравнением имени (префиксное совпадение `refs/heads/a/b` отсечено): код ≠ 0/`None` → `_UNREAD` → «голова ветки не прочитана», пусто → молча |
| 2 | OK | Исключения без git (терминальное, `awaiting_human`, канарейка по `tasks.is_canary`, пустой `branch`, живой lease) — до чтения головы; `ahead == 0` исключает, `None` — нет. Живой lease — `parallel_limit.busy_other_tasks(conn, "")` (возраст + pid только своего host), не `lease.is_live` |
| 3 | OK | `_origin_configured` → `skip` на клон; один `ls-remote --heads origin` на клон → при сбое одна `skip` с причиной; своего `fetch` нет; `ok` — только без проблем и `skip` |
| 4 | OK | `_fix_unsent_open_refs`: терминальные/канарейка → живой lease заново на каждую задачу → локальная ссылка → один `_origin_artifact_refs` на репозиторий (сбой — одна `[FIX]`, `break`) → `fixation.ref_drift` (`journal_drift` + `[!!]`) → совпадает — молча → `is_ancestor(origin, local)` → `ref_resend_decision` → `artifact_branch._send` (без force, журнал по его правилам), `[FIX]` при любом исходе; расхождение — `[FIX]` с обоими sha |
| 5 | OK | `cli.py`: вызов сразу после `_fix_unsent_closed_refs`, до `all_checks`; `conn is None` → выход; `DoctorFixOrderTest` зелёный без правки |
| 6 | OK | Досылка трогает только `refs/artifacts/<id>` через `_send`; кодовые ветки не отправляются (AC-5 второй прогон, AC-6 (б)) |
| 7 | OK | Новый модуль; `artifact_branches.py` не тронут; git только через `gitcmd.in_repo` (и `is_ancestor`/`branch_head_sha`/`_send` → `in_repo`, путь `subprocess.run`) |
| 8 | OK | Долгоживущие файлы test_author `tests/test_01m8nkd6gpkexyksn6n7gssgpy_unsent_{rules,doctor}.py`; у каждого теста «Ловит мутацию: …» с наблюдаемым расхождением; подмена только `subprocess.run`/`Popen` внутри процесса; тесты требования 8 не изменены (в diff `tests/` нет) |

## Замечания
Замечаний blocker/major/minor нет.

Наблюдения (не замечания):
- `check_task_branch_sync` группирует по `(ctx.path, ctx.base)`: если два
  target'а когда-либо укажут на один клон с разными базами, `ls-remote`
  уйдёт дважды на клон. Сейчас клон = проект, сценария не вижу.
- `_ahead` зовётся и для задачи, у которой `origin == local` (лишний
  локальный `rev-list`) — на исход не влияет.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8NKD6GPKEXYKSN6N7GSSGPY` — отказ «планки нет»:
  у задачи нет зафиксированной планки, критерии держат долгоживущие файлы
  в `tests/`.
- `python3 -m pytest -p no:cacheprovider -q tests/test_01m8nkd6gpkexyksn6n7gssgpy_unsent_doctor.py tests/test_01m8nkd6gpkexyksn6n7gssgpy_unsent_rules.py tests/test_doctor_artifact_branch_sync.py tests/test_artifact_ref_sync.py tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py tests/test_doctor_closed_ref_fix.py`
  — 103 passed (155 с).
- Временная мутация 1: `live_lease_tasks` вынесен из цикла задач
  (один раз на прогон) — `test_ac6_g_lease_checked_before_each_send`
  FAILED; код возвращён.
- Временная мутация 2: `is_ancestor(local, origin)` вместо
  `is_ancestor(origin, local)` — `test_ac5_fix_resends_open_task_refs`
  FAILED; код возвращён. `git status --short` после — чисто.
- `python3 scripts/codebase_map.py` — расхождение с закоммиченной картой
  только в строке `built_at_sha` (карта свежа); перегенерированный файл
  возвращён `git checkout -- docs/codebase-map.md`.

## Предложения системе
- `plank-run` на задаче, где test_author положил всё только в долгоживущие
  `tests/`, отвечает отказом «планки нет»; брифу ревьювера стоило бы
  заранее говорить, что планка пуста и прогон — по файлам `tests/` задачи
  (`orchestrator/role_prompt.py`).
