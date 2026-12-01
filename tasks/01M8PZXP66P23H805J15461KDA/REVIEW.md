---
task: 01M8PZXP66P23H805J15461KDA
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: Связь строки бэклога с задачей: --backlog при заведении, закрытие при слиянии и ликвидации

## Фаза A: план
- Таблица покрытия PLAN полна: требования 1–13 сопоставлены шагам 1–5.
- Шаги — по одному на модуль (`notes.py`, `artel.py`, `catalog.py`, `cleanup.py`) плюс карта и приложение; размер MR.
- Подход опирается на существующие `_hold_pending`/`_flush_batch`/`known_origin_backlog`; публичная `cleanup.commit_closing` — по ANSWER-1 п.1, `_commit_closing` осталась обёрткой (её зовут `fsm_merge_gate.py:1602`, `mr_sync.py:505`).
- Приложение (требование 12): заголовки `diff --git` у обоих файлов, `git apply --check` на ветке проходит (проверено мной, см. ниже).

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `artel.py` `_new_backlog_args`: повторяемый флаг, без значения — `sys.exit` с `_NEW_USAGE`; `backlog` в `options` только при непустом списке; `_NEW_USAGE` и общая справка называют флаг. |
| 2 | OK | `catalog._backlog_words`: `target != DEFAULT_TARGET` — отказ «задача не заведена». |
| 3 | OK | `_backlog_words` вызывается сразу за проверкой проекта, до `_commit_author_gate`, клона, id и ссылки документов; `notes.backlog_link_refusal` читает `known_origin_backlog` (без fetch, без клона); правила — `backlog_link_check` (целое слово через `_starts_with_word`, ключ хотя бы раз целиком до черты перед последней ячейкой); дубль строки по номеру строки; удержанная запись с `expected`, ключ которой в строке, — причина с id задачи и `note --flush`; у «не найден» — sha вершины и совет `note`/`note --flush`. |
| 4 | OK | `_link_backlog_rows`: `store.journal(... BACKLOG_LINKED_ACTION, key)` на каждый ключ; новых полей БД нет. |
| 5 | OK | `hold_backlog_state` пишет `set-state` с `expected`/`task_id` только файлом (`_hold_pending`); вывод называет ключ, удержание, `note`/`note --flush`. |
| 6 | OK | `cleanup.commit_closing` → `_hold_backlog_closing` после коммита закрытия; ветвь `kill` с несовпавшими документами зовёт `_hold_backlog_closing` сама (`cleanup.py:690-693`); повторный `kill` перехода не выигрывает — записи нет. Состояние по `_closing_outcome` (TERMINAL_STATES = done/killed, `fsm.py:38`), так что `ValueError` в `closing_backlog_state` недостижим. |
| 7 | OK | `apply_expected_state`: правка по позициям `_last_cell_span`, хвост ячейки и прочие байты сохранены. |
| 8 | OK | `_build_for` для `set-state` с `expected` решает выводом `apply_expected_state`, несовпадение — `ExpectedStateMismatch(found)`; `_flush_batch` снимает такие записи только при пустом пакете либо после успешного push (`_drop_mismatched`: журнал задачи, журнал пульта, вывод); при сбое fetch/push остаются. Записи без `expected` — прежняя `_apply_set_state`. Своей сверки начала у узла отправки нет. |
| 9 | OK | Формат записи прежний — `--pending`/`--drop-pending` без правок, AC-7 зелёный. |
| 10 | OK | `hold_task_backlog_states` перехватывает `(Exception, SystemExit)`, журнал «запись не удержана» с ключом, состоянием, причиной; вывод. Удержание стоит после коммита закрытия и до `cleanup_killed_task`. |
| 11 | OK | Без ключей `_backlog_words` возвращает `[]` до чтения; `_hold_backlog_closing` выходит при пустом `linked_backlog_keys` (чтение журнала БД, не файла). |
| 12 | OK | Приложение в PLAN; `git apply --check` прошёл. Дословность хунков ТЗ не сверял (ТЗ в пакет не входит). |
| 13 | OK | `_flush_pending(explicit=True)` при пустом удержании → `_refresh_known_tip`: клона нет — тихий выход; `_fresh_main`; сбой — «не освежена» без отказа. Проверка канарейки в `cmd_note` стоит раньше и не изменена. |

## Замечания
Замечаний blocker/major/minor нет.

Наблюдение (не замечание): общий узел `cleanup.commit_closing` вызывается и из `mr_sync.py:505`, поэтому задача со связью, закрытая `mr-sync --confirm`, тоже удержит запись закрытия. По SPEC этот путь «не входит» (не требуется), но и не запрещён; на практике ключи бывают только у задач артели (требование 2). В PLAN «Влияние на систему» это не названо.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: в итерации 1 замечаний не заведено.

## Вердикт
approved

## Проверено исполнением
- `artel.py plank-run 01M8PZXP66P23H805J15461KDA` — отказ «планки нет: в зафиксированной планке нет test_*.py». Планка задачи — долгоживущие файлы `tests/test_01m8pzxp66p23h805j15461kda_*.py`.
- `python3 -m pytest tests/test_01m8pzxp66p23h805j15461kda_*.py -p no:cacheprovider -q` — 105 passed (3:18).
- Соседние файлы: `tests/test_new_argv_parsing.py tests/test_notes_module.py tests/test_01m5n8a5jbeq15dchdp95ebdzr_batch_flush.py tests/test_kill_cleanup.py tests/test_merge_gate_ci_wait.py tests/test_invariants.py tests/test_01m4rrw7ft1ee77ey9y462azkc_project_target.py` — 273 passed, 1250 subtests passed.
- Временная мутация: в `_flush_batch` вызвал `_drop_mismatched(mismatched)` до push. `test_ac8_push_refusal_keeps_mismatched_record_held` покраснел (1 failed). После этого код возвращён `git checkout -- orchestrator/notes.py`, дерево чистое.
- `python3 scripts/codebase_map.py` + `git diff` — расхождение только в строке `built_at_sha`, карта свежая. Файл восстановлен.
- Блок diff приложения из PLAN.md → `git apply --check -v`: «Checking patch CLAUDE.md... Checking patch skills/conventions-core.md...», ошибок нет.

## Предложения системе
- `orchestrator/role_prompt.py` / review-checklist: миссия велит гонять планку командой `plank-run`. Для задачи, у которой вся планка — долгоживущие `tests/test_<id>_*.py` (зафиксированной `acceptance_tests/` нет), команда отказывает «планки нет», и ревьювер вынужден гонять pytest по этим файлам сам. Стоит, чтобы `plank-run` в таком случае прогонял файлы из перечня лока.
