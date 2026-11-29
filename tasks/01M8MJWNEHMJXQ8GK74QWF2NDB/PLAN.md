---
task: 01M8MJWNEHMJXQ8GK74QWF2NDB
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: kill срабатывает и при неотправленных документах задачи

## Подход
Отказ `kill` при ссылке документов, не совпадающей с `origin`, снимается
(поправка 30.11.2026 к ADR-0021, вариант A ANSWER-1). Три места:

- `orchestrator/store.py`: правило `unsynced_kill_refusal(state,
  docs_unsynced)` и ключевой аргумент `set_state(..., docs_unsynced=False)`.
  Проверка признака — первой строкой `set_state` (до `ref_drift` и
  `_escalate_on_moved_ref`): не `killed` с признаком — `ValueError` с текстом
  правила, ничего не меняется. С признаком при `drift is None` — без
  `_append_passport_line` и `record_fixation`; ветка `drift is not None`
  (`journal_drift`) прежняя.
- `orchestrator/cleanup.py`: `_refuse_unsynced_docs` заменён на
  `_unsynced_docs` — локальный sha (`artifact_branch.ref_head`, `rev-parse`)
  до досылки, досылка прежней `origin_sync_refusal` (не больше одной
  отправки), sha в `origin` — отдельным `gitcmd.remote_ref_state` после неё;
  текст отказа не разбирается. `_cmd_kill` передаёт признак в `set_state`;
  после выигранного CAS — запись `KILL_UNSYNCED_JOURNAL_ACTION` (новое
  значение «kill: документы задачи не отправлены») с деталью
  `unsynced_kill_detail(local, origin, reason)` и вывод (ссылка, обе головы,
  «локальная ссылка сохранена»); коммит закрытия не пишется, вместо него —
  запись «коммит закрытия не записан» и `snapshot._closing_failed`
  (incident `snapshot.closing`). `unsynced_kill_anchor(detail)` — разбор
  опорной точки рядом с форматом детали.
- `orchestrator/doctor/artifact_branches.py`: `unsynced_kill_problem`,
  `unsynced_kill_resend`, отбор `_unsynced_killed` — задачи `killed` с
  записью журнала и без коммита закрытия, опорная точка из детали.
  `check_artifact_ref_sync` сверяет их правилом `unsynced_kill_problem`;
  `_fix_unsent_closed_refs` досылает `artifact_branch.push` (без force)
  только при `unsynced_kill_resend`.

Бюджет SPEC ($45) не пересматривается.

## Шаги
1. `store.set_state`: признак `docs_unsynced` и правило
   `unsynced_kill_refusal`.
2. `cleanup._cmd_kill`: путь расхождения, деталь журнала, вывод, incident
   вместо коммита закрытия.
3. `doctor/artifact_branches.py`: предупреждение и досылка задач, убитых с
   расходящейся ссылкой.
4. Три метода мандата ANSWER-1 — ожидание закрытия вместо отказа, в объёме
   раздела SPEC «Правка существующих тестов»; карта кода регенерирована.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 2 |
| 2 | 1, 2 |
| 3 | 2 |
| 4 | 1 |
| 5 | 2 |
| 6 | 3 |
| 7 | 1, 2 (ветки без признака и `_warn_moved_ref` не тронуты) |
| 8 | 4 (долгоживущие файлы test_author — без правки) |

Проверено: `tests/test_01m8mjwnehmjxq8gk74qwf2ndb_*.py` — 59 passed;
`plank-run` — 5 passed; `tests/test_artifact_ref_sync.py`,
`tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py`,
`tests/test_cas_set_state.py`, `tests/test_kill_cleanup.py`,
`tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py`,
`tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py`,
`tests/test_01m41ab597b330p2rcxcmvrzpe_docs_ref_refixation.py` — 116 passed;
`test_doctor_artifact_branch_sync.py`, `test_doctor_closed_ref_fix.py`,
`test_01m5qr7…_origin_push_checks.py`, `test_01m5tbf…_ref_scans.py`,
`test_01m6ab4…_mr_sync.py`, `test_01m446wv…_clone_refs.py` — 80 passed,
1 тайм-аут (см. «Риски»).

## Влияние на систему
- Инвариант 14 («Kill switch срабатывает всегда») усиливается: случай
  «`origin` отклоняет / не отвечает / ссылки нет» больше не отказ.
- Единственная точка смены состояния остаётся `store.set_state` (CAS
  прежний). Признак не становится обходом паспорта: только keyword-only,
  по умолчанию выключен, принимает только `killed`, передаёт его только
  `cleanup._cmd_kill`.
- Гейт мержа и закрытие `done` (`origin_sync_refusal` в
  `fsm_merge_gate`) не тронуты; `artifact_branch.py`, `fixation.py`,
  `snapshot.py` — только чтение.
- Правило «каждая `killed` — с коммитом закрытия или с incident» сохранено
  (`snapshot._closing_failed`).
- `doctor --fix` досылает без force, только голову, равную опорной точке;
  задачи `killed` без новой записи журнала под сверку не попадают.
- В тестах изменены только три метода мандата; части `test_ac9_…` о
  `doctor` и гейте мержа не тронуты (меняется только блок после
  `cleanup.cmd_kill`).
- Откат — revert merge-коммита задачи.

## Риски
- `tests/test_01m446wv7s94ftzgjcgmpj667f_clone_refs.py::EnsureCloneSurvivesFetchFailureTest::test_ac3_fetch_failure_keeps_clone_and_prints_reason`
  в этом шаге дважды упал по тайм-ауту (120 и 300 с), зависание —
  в `selectors`. Тест проверяет `workspace.ensure_clone` с подставным `git`
  в PATH и не доходит до `cleanup`, `store.set_state` или
  `doctor/artifact_branches`. На базе я его не перепроверял; полный прогон
  в CI покажет, проявляется ли зависание вне этой среды (здесь в PATH роли
  нет даже `ls`/`sleep`).
- Отбор `_unsynced_killed` читает журнал каждой задачи в `killed` без
  коммита закрытия — столько же чтений, сколько уже делает
  `_closed_with_closing_sha`.

## Предложения системе
- Среда шага роли без `ls`/`sleep` в PATH — тесты с подставным `git`-скриптом
  (`tests/test_01m446wv…_clone_refs.py`) в шаге роли зависают; стоит либо
  объявить нужные утилиты в манифесте окружения роли, либо пометить такие
  тесты.
