---
task: 01M8MJWNEHMJXQ8GK74QWF2NDB
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: kill срабатывает и при неотправленных документах задачи

## Фаза A — план
- Таблица покрытия PLAN полна: требования 1–8 сопоставлены шагам 1–4.
- Шаги размера MR (store / cleanup / doctor / три мандатных метода), не микрооперации.
- Подход в рамках ANSWER-1 (вариант A): переход через единственную точку `store.set_state`, признак keyword-only, `artifact_branch.py`/`fixation.py`/`snapshot.py` только читаются — подтверждено diff (`--stat`: только `cleanup.py`, `doctor/artifact_branches.py`, `store.py` и два тестовых файла мандата).
- «Влияние на систему» совпадает с diff; откат — revert merge-коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `cleanup.py` `_cmd_kill`: вместо `sys.exit` `_unsynced_docs` возвращает кортеж, `set_state(..., docs_unsynced=...)`, дальше группа процессов и `lease.release_any` по прежнему пути. Отправка одна: внутри `origin_sync_refusal` (`send_pending`, иначе `_send` — не оба); `set_state` с признаком паспорт не пишет и не отправляет; `_commit_closing` не зовётся. AC-10 зелёный. |
| 2 | OK | `_skip_closing_unsynced` вместо `_commit_closing`; `cleanup_killed_task` не трогает `refs/artifacts` (проверено grep: в нём только `refs/heads/<base>`). |
| 3 | OK | Константа сохранила имя, значение новое. Локальный sha — `artifact_branch.ref_head` до `origin_sync_refusal`; sha в `origin` — отдельный `gitcmd.remote_ref_state` после; текст отказа не разбирается. «нет» для обеих сторон. Запись и вывод (`_report_unsynced_docs`) — только при `won`, после CAS. Вывод: ссылка, деталь с обеими головами, «локальная ссылка сохранена». |
| 4 | OK | `store.unsynced_kill_refusal` проверяется первой строкой `set_state`, до `ref_drift`/`_escalate_on_moved_ref`; `ValueError`. Признак keyword-only, `False` по умолчанию. При `drift is None` и признаке — без `_append_passport_line`/`record_fixation`; ветка `drift is not None` прежняя. |
| 5 | OK | `_skip_closing_unsynced` → журнал «коммит закрытия не записан» + `snapshot._closing_failed` — тот же шаблон, что ветки отказа в `snapshot.commit_closing` (`snapshot.py:121-146`). |
| 6 | OK | `_unsynced_killed` отбирает по записи журнала (не по отсутствию коммита закрытия), опорная точка — `cleanup.unsynced_kill_anchor` из детали. `check_artifact_ref_sync` — через `unsynced_kill_problem`; `_fix_unsent_closed_refs` — `artifact_branch.push` (без force по контракту `artifact_branch.py:489-498`) только при `unsynced_kill_resend`. Пустая опорная точка — ничего не отправляется, текст с `docs --fetch-all`. |
| 7 | OK | `_warn_moved_ref` не изменён (кроме имени в докстринге); `fsm_merge_gate` не тронут; совпадающая ссылка — `docs_unsynced=False`, прежний путь с паспортом и `_commit_closing` (AC-5 зелёный). |
| 8 | OK | Долгоживущие файлы задачи на месте, у каждого теста «Ловит мутацию: …»; из существующих изменены только три метода мандата. |

### Указание Оператора на гейте SPEC (К-1)
- Все три мандатных метода — под прежними именами (`KillDocsRefTest::test_unsynced_ref_refuses_kill_and_keeps_state`, `KillReadsProjectTest::test_ac7_project_ref_unsynced_refuses_kill`, `ArtelOutcomesKeptTest::test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor`).
- Докстринги и «Ловит мутацию» первых двух переписаны под закрытие задачи; у `test_ac9_…` переписан сценарий, строка «Ловит мутацию» (выбор репозитория задачи артели) осталась прежней и к новому поведению применима.
- В `test_ac9_…` hunk diff начинается после `assertEqual(self.state(self.ART), "merge_gate")` гейта мержа: утверждения `doctor` (`problems_about`) и `MERGE_UNSYNCED_JOURNAL_ACTION` не изменены. Сохранены по SPEC: `assertIn(self.ref…, out)`, равенство головы, наличие `KILL_UNSYNCED_JOURNAL_ACTION`.
- Сужения данных под неизменными утверждениями нет: `setUp`/фикстуры этих файлов в diff не тронуты.

## Замечания

Нет замечаний уровня blocker/major/minor.

Наблюдение (не дефект требования, без записи в реестре): при отсутствии локальной ссылки (AC-15) вывод `kill` (`cleanup.py` `_report_unsynced_docs`) советует `artel.py doctor --fix`, который в этом случае ничего не отправит; верный ход (`docs --fetch-all`) Оператор увидит в следующем `doctor`. SPEC формулировку подсказки в выводе `kill` не задаёт.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest -q -p no:cacheprovider tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill.py tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill_group.py tests/test_01m8mjwnehmjxq8gk74qwf2ndb_unsynced_kill_rules.py tests/test_artifact_ref_sync.py tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py tests/test_cas_set_state.py tests/test_kill_cleanup.py tests/test_01m4m67sgneymn9f1c7xvx24xe_merge_closing.py tests/test_01m5rwnjezt6ya2vp7jk6f3rxs_one_push_per_command.py` — 157 passed, 20 subtests passed (399.7 с).
- `artel.py plank-run 01M8MJWNEHMJXQ8GK74QWF2NDB` — 5 passed, код выхода pytest 0.
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md` — меняется только строка `built_at_sha`, карта свежа по содержимому; файл восстановлен `git checkout`, дерево чистое.
- grep/чтение `artifact_branch.py` (`ref_head`, `task_repo`, `push`, `origin_sync_refusal`), `gitcmd.remote_ref_state`, `snapshot._closing_failed`/`commit_closing`, `cleanup_killed_task` — для проверки требований 1, 2, 5, 6.

## Предложения системе
- Подсказка «что делать дальше» в выводе команды и в `doctor` для одного и того же состояния строится в двух местах (`cleanup._report_unsynced_docs` и `doctor.artifact_branches.unsynced_kill_problem`) и может разойтись — стоит брать её из одного правила.
