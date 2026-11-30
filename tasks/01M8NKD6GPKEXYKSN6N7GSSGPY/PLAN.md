---
task: 01M8NKD6GPKEXYKSN6N7GSSGPY
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: doctor: неотправленные кодовые ветки видны, --fix досылает ссылки документов незакрытых задач

## Подход
Новый подмодуль `orchestrator/doctor/unsent.py` по идиоме пакета (коллаборанты
— через фасад `doctor.<имя>`), в нём:

- `branch_problem(...)` — чистое решение строки кодовой ветки (AC-1): исключения
  требования 2 (закрытое состояние `fsm.TERMINAL_STATES`, `awaiting_human`,
  канарейка, `local == ""`, `ahead == 0`, живой lease) → `None`; `ahead is None`
  не исключает («закрыто по умолчанию»); головы равны → `None`; иначе тексты
  требования 1.
- `ref_resend_decision(...)` — чистое решение о досылке ссылки (AC-4): канарейка,
  живой lease, нет локальной ссылки, головы равны, голова `origin` не предок —
  причины; иначе `"отправить"`.
- `live_lease_tasks(conn)` — множество id задач с живым lease по правилу
  `parallel_limit.busy_other_tasks` (вызов с пустым id: правило то же, своей
  задачи не исключается ни одна) — не `lease.is_live`.
- `check_task_branch_sync(conn)` — проверка `task-branch-sync`: задачи
  группируются по клону проекта (`repo_context.resolve`), сначала исключения без
  git (состояние, канарейка, пустой `tasks.branch`, живой lease); на клон с
  кандидатами — проверка `remote get-url origin` (не настроен → `skip`), один
  `ls-remote origin refs/heads/*` (не ответил → одна `skip` на клон); голова
  ветки — `for-each-ref refs/heads/<ветка>` (код 0 и пусто — ветки нет, задача
  молча исключается; иной исход — `warn` «голова ветки не прочитана»); `ahead` —
  `rev-list --count refs/remotes/origin/<base>..refs/heads/<ветка>` (сбой → `None`).
  Свой `fetch` не делает и в ссылки клона не пишет; ставится в `all_checks`
  сразу после `check_branch_freshness` (тот подтягивает базу).
- `_fix_unsent_open_refs(conn)` — досылка под `--fix`: без БД — ничего; незакрытые
  задачи по репозиторию ссылок (`artifact_branch.repo_for_target`), `origin` не
  настроен — молча; для каждой задачи по порядку: канарейка → живой lease (заново
  на каждую задачу, непосредственно перед её решением) → локальная ссылка; один
  `ls-remote` ссылок на репозиторий (`doctor._origin_artifact_refs`, не ответил —
  одна `[FIX]` строка); затем `fixation.ref_drift` (не `None` → `journal_drift` +
  `[!!]`); совпадающая — молча; предок — `gitcmd.is_ancestor` локально, без
  `fetch`; «отправить» → `artifact_branch._send` (журнал по правилам узла),
  `[FIX]` при любом исходе; расхождение → `[FIX]` с обоими sha.

Весь git — через `gitcmd.in_repo` (путь `subprocess.run`). Подключение:
`cli.cmd_doctor` зовёт `doctor._fix_unsent_open_refs(conn)` сразу после
`_fix_unsent_closed_refs`, `all_checks` — `check_task_branch_sync` после
`check_branch_freshness`; фасад `__init__.py` импортирует `parallel_limit` и
реэкспортирует имена модуля. Бюджет SPEC ($40) не пересматривается.

## Шаги
1. `orchestrator/doctor/unsent.py`: правила, проверка, досылка; подключение в
   `orchestrator/doctor/__init__.py` и `orchestrator/doctor/cli.py`; карта
   `docs/codebase-map.md` (`scripts/codebase_map.py`). Проверка — долгоживущие
   файлы задачи `tests/test_01m8nkd6gpkexyksn6n7gssgpy_unsent_rules.py`,
   `..._unsent_doctor.py` и неизменные тесты требования 8.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 (`branch_problem`, `check_task_branch_sync`) |
| 2 | 1 (`branch_problem`, `live_lease_tasks`) |
| 3 | 1 (`check_task_branch_sync`: один `ls-remote`, `skip` на клон, одна `ok`) |
| 4 | 1 (`ref_resend_decision`, `_fix_unsent_open_refs`) |
| 5 | 1 (вызов в `cmd_doctor` после `_fix_unsent_closed_refs`, до `all_checks`; `conn is None` — выход) |
| 6 | 1 (досылка трогает только `refs/artifacts/<id>`) |
| 7 | 1 (новый модуль; `artifact_branches.py` не тронут; git только `gitcmd.in_repo`) |
| 8 | 1 (долгоживущие файлы test_author; свои тесты не нужны — свойства покрыты) |

## Влияние на систему
Новая строка `doctor` (`warn`/`skip`/`ok`) — `doctor` не падает от неё
(`warn`/`skip` не `fail`), код выхода прежний. Под `--fix` — новая отправка
ссылок документов без force через существующий узел `_send`: расходящаяся,
сдвинутая мимо пульта (сверка с фиксацией), канареечная и ссылка задачи с
живым циклом не отправляются. Порядок прежних починок не меняется
(`DoctorFixOrderTest`); без БД досылка ничего не делает. Гейты, лимиты,
инварианты не трогаются. Откат — revert merge-коммита задачи.

## Риски
- `ls-remote` и `rev-list` на каждую задачу — один запрос к `origin` на клон,
  локальные чтения — на задачу; при сотнях незакрытых задач — сотни локальных
  git-вызовов (незакрытых задач единицы).

## Предложения системе
