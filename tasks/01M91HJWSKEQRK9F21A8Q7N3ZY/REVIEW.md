---
task: 01M91HJWSKEQRK9F21A8Q7N3ZY
type: review
author_role: reviewer
status: approved
iteration: 2
schema_version: 5
---

# REVIEW: окончательный цвет CI main после слияния — `merge_ci_watch`, `settle` в `auto` и надзоре эпика, алерт `merge.main_ci`

## Что изменилось с итерации 1
- Код зоны после итерации 1 не менялся: `git diff 3e3b58c0a HEAD` по шести
  файлам зоны пуст. Новые коммиты — подтяжка main `4ced1c29d` (пин
  `fdb6a3ff2` — предок `origin/main`) и регенерация карты `4c529bf6f`.
- `orchestrator/measure.py`, `orchestrator/measure_plug.py`,
  `tests/test_measure.py` и `tests/test_measure_plug.py` в diff пакета
  взялись из устаревшего локального `main` (`f68d1b868`). Это код задачи
  01M90M6KC2NZYE60J7VGYSK2H7, он пришёл с пином. Против пина
  `git diff fdb6a3ff2 HEAD --stat` показывает ровно файлы зоны и карту:
  чужих файлов в задаче нет.

## Фаза A — план
- Таблица покрытия полна: требования 1–10 привязаны к шагам 1–4. Шаг 6
  описывает возврат с приёмки, он сходится с историей ветки: подтяжка, затем
  карта.
- Шаги имеют размер MR. Подход согласован с архитектурой: SQL только в
  `store`, литерал DDL лежит в `SCHEMA` и `migrate`.
- «Влияние на систему» сходится с diff против пина.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `MERGE_CI_WATCH_DDL` дословный, стоит в `SCHEMA` и в `migrate`. |
| 2 | OK | `_merge_ci_transaction`: `commit` при `in_transaction`, затем `BEGIN IMMEDIATE`. На исключении — `rollback` и проброс, `False` тоже откатывает. Своя вставка в `steps` через `_merge_ci_journal`: заполнены `target`, `ts` и `session_id`. В `merge_ci_due` выбор и отметка идут одной транзакцией: атомарность проверена по коду. |
| 3 | OK | Константы дословные. |
| 4 | OK | `verdict` и `final_detail` написаны по букве, `FINAL_LIMIT_SEC // 60` берётся в момент вызова. |
| 5 | OK | Есть `except Exception` с переводом в `MAIN_UNKNOWN`, `BaseException` не перехватывается. |
| 6 | OK | Пустой sha: запись журнала и `incident`, строки в таблице нет. |
| 7 | OK | `settle` по букве: нет вывода, нет состояния модуля, `warning` по имени класса, сбой самого `raise_alert` заглушён. |
| 8 | OK | `fsm_merge_gate._await_main_ci` вызывает `record_merge` после прежней записи и `print` во всех ветках. Внешний проект отсечён ранним `return`. |
| 9 | OK | `_auto_cycle` вызывает `settle` в начале прохода и перед финальной остановкой, `_supervise` — сразу после `memory.poll += 1`. Перечень не печатается и в журнал не пишется. |
| 10 | OK | Существующие гейты не тронуты, существующие `tests/` не изменены. |

## Замечания
Нет замечаний уровня blocker, major или minor.

Наблюдение для Оператора (повтор итерации 1, не замечание разработчику):
подключение в `auto`/`_supervise`/`_await_main_ci` держат только разовые
AC-4 и AC-5. После мержа его не сторожит ни один тест `tests/`. Так выбрала
SPEC, Оператор одобрил это на гейте.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: ни в итерации 1, ни в итерации 2 замечаний не заведено.

## Вердикт
approved

## Проверено исполнением
- `git diff 3e3b58c0a HEAD -- <6 файлов зоны>` — пусто: код с итерации 1 не менялся.
- `git diff fdb6a3ff2 HEAD --stat`: изменены только файлы зоны и `docs/codebase-map.md`.
- `git merge-base --is-ancestor fdb6a3ff2 origin/main` — истина.
- `python3 -m pytest tests/test_merge_ci.py -p no:cacheprovider -q` — 3 passed.
- `artel.py plank-run 01M91HJWSKEQRK9F21A8Q7N3ZY` — 3 passed, код выхода 0.
- `python3 scripts/codebase_map.py`, затем `git diff -- docs/codebase-map.md`
  без строк `built_at_sha` — пусто, карта свежая. Изменение откатил.
- Временная мутация: удалил `merge_ci.settle(conn)` из `_supervise`
  (якорь с `count == 1`), прогнал `plank-run` — 1 failed, 2 passed (AC-5
  ловит). Код вернул, `git status` чистый.

## Предложения системе
- Пакет ревью строит diff от локального `main`, который отстал от пина
  подтяжки (`f68d1b868` против `fdb6a3ff2` в `origin/main`). Поэтому в
  diff попали 4 файла чужой задачи (`measure*`, около 2000 строк). Пакету
  стоит брать базой пин подтяжки или `origin/main`
  (`orchestrator/role_prompt.py`/сборка пакета ревьювера).
