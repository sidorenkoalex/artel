---
task: 01M91HJWSKEQRK9F21A8Q7N3ZY
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: окончательный цвет CI main после слияния — `merge_ci_watch`, `settle` в `auto` и надзоре эпика, алерт `merge.main_ci`

## Фаза A — план
- Таблица покрытия PLAN.md полна: требования 1–10 привязаны к шагам 1–4.
- Шаги размера MR (схема, `store`, модуль, подключение). Проверка — шаг 5.
- Подход согласован с архитектурой: SQL только в `store`, литерал DDL в
  `SCHEMA` и `migrate` по образцу `SUITE_COSTS_DDL`. Общая обёртка
  `_merge_ci_transaction` — помощник внутри `store`, не новая абстракция
  вне его.
- «Влияние на систему» сходится с diff: тронуты ровно 5 файлов зоны и новый
  `tests/test_merge_ci.py`. Существующие `tests/`, `gates.yaml`,
  `.github/`, `_refuse_if_main_red` не тронуты. Откат — revert, таблица
  `IF NOT EXISTS` безвредна.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `schema.py`: `MERGE_CI_WATCH_DDL` дословно по требованию, стоит в `SCHEMA` (после `SUITE_COSTS_DDL`) и в `migrate`. |
| 2 | OK | `store.py` `_merge_ci_transaction`: `commit` при `in_transaction`, затем `BEGIN IMMEDIATE`. На любом исключении — `rollback` и проброс. `False` — тоже откат. Запись журнала — своя вставка `_merge_ci_journal` с колонками `target` (`task_target`), `ts` (`now()`) и `session_id` (`resolve_session_id(None)`), без `journal`. Повтор sha: `INSERT OR IGNORE` + `rowcount != 1` → `False` → откат, журнал не пишется. `merge_ci_due`: SELECT и UPDATE `last_read_at` внутри одной транзакции `BEGIN IMMEDIATE` — атомарность, которую SPEC поручил ревью по коду, есть. `merge_ci_finish`: непустой `outcome` → `False` → откат. |
| 3 | OK | Константы дословны (сверены с AC-1). Сравнения с `config.DEFAULT_TARGET` нет, кроме проекта алерта. |
| 4 | OK | `verdict` и `final_detail` по букве. `FINAL_LIMIT_SEC // 60` берётся в момент вызова (имя модуля, не захваченное значение). |
| 5 | OK | `read_colour` → `ci.main_line_status(sha)`, `except Exception` → `MAIN_UNKNOWN` с `str(exc)` в `note`. `KeyboardInterrupt` не перехватывается. |
| 6 | OK | `record_merge`: пустой sha — `journal` `NOT_GREEN_ACTION` + `EMPTY_HEAD_DETAIL` + алерт `incident`. Иначе — `merge_ci_watch_add` с деталью — полным sha. |
| 7 | OK | `settle`: границы через `store.now()` ± константы в формате `store.now`. Нет строк — пустой перечень без чтения. `late` → `merge_ci_late`. Исход — `merge_ci_finish`; алерт только при `True` и не зелёном. `except Exception` → `warning` `FAILURE_MESSAGE: <класс>`, сбой самого `raise_alert` глушится. Вывода нет, состояния модуля нет. |
| 8 | OK | `fsm_merge_gate._await_main_ci:793` — `record_merge(conn, task_id, head)` после прежних `journal`/`print`, во всех пяти ветках первого чтения. Внешний проект отсечён ранним `return` выше (`:772`). Нового чтения, паузы или `settle` в `approve` нет. |
| 9 | OK | `auto._auto_cycle`: `settle` первой строкой тела `while` (до `_stop_requested` и ветви `verifying`) и после цикла перед `auto_stop_advice`. `_supervise`: сразу после `memory.poll += 1`, до `_epic_stop_requested` и, значит, до `_epic_sleep`. Возврат не печатается и в журнал не пишется. Мутацию «запись о вызове постоянным текстом» SPEC поручил ревью: записи нет. |
| 10 | OK | `_refuse_if_main_red`, `pin-update`, `doctor`, стоп-кран не тронуты. Алерт ничего не блокирует. `record_merge` — только у проекта пульта. |

Тесты: `tests/test_merge_ci.py` — три функции pytest. Первое утверждение
каждой — `find_spec`, следом `hasattr`. Входы литеральные, у каждой
функции есть заявка «Ловит мутацию: …» с наблюдаемым расхождением. Группа
в докстринге — «долгоживущий». Заявки сверены временными мутациями (см.
«Проверено исполнением»): все пять названных мутаций краснят тест.
Существующие тесты `tests/` не изменены: diff `tests/` — только новый
файл. Раздел «Изменённые утверждения» пуст, находок под мандатом 0.

## Замечания
Нет замечаний уровня blocker, major или minor.

Наблюдение для Оператора (не замечание разработчику): подключение
`settle` в `auto`/`_supervise` и `record_merge` в `_await_main_ci` держат
только разовые AC-4/AC-5 планки. После мержа их не сторожит ни один тест
`tests/`: удаление строки `merge_ci.settle(conn)` из `auto.py` CI не
заметит. Это выбор SPEC (тесты закрытых функций — разовые), одобренный на
гейте. Если сторож нужен, его стоит завести отдельной задачей.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

Записей нет: замечаний в итерации 1 не заведено.

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_merge_ci.py -p no:cacheprovider -q` — 3 passed.
- `artel.py plank-run 01M91HJWSKEQRK9F21A8Q7N3ZY` — планка AC-4, AC-5,
  AC-7: 3 passed, код выхода pytest 0.
- `python3 scripts/codebase_map.py`, затем `git diff -- docs/codebase-map.md`:
  расхождение только в `built_at_sha`, карта свежа; изменение откатил.
- Временные мутации, после каждой — прогон `tests/test_merge_ci.py`, код
  тут же возвращался (`git status` чистый):
  - нет `rollback` в `_merge_ci_transaction` (точное место, `store.py:790`) — 1 failed (`assert not conn.in_transaction`);
  - нет `commit` перед `BEGIN IMMEDIATE` — 1 failed;
  - алерт и перечень без проверки «`merge_ci_finish` вернула `True`» — 1 failed;
  - `recorded_at<?` вместо `<=?` — 1 failed;
  - «timeout» после одного позднего чтения — 2 failed.
  Первая попытка мутации отката сработала ложно: замена «первого
  вхождения» попала в другой `except BaseException` файла `store.py`
  (строки 175/214/570/790). Её перезапуск по точному месту покраснел.
- Опыт на Python 3.13.12 / SQLite 3.51.0: после `RAISE(ABORT)` в триггере
  транзакция остаётся открытой, и `commit` без отката фиксирует первую
  запись. Подтверждает, что откат в `_merge_ci_transaction` нужен.

## Предложения системе
- Приём «временная мутация» (skills/review-checklist.md): правка через
  `str.replace(..., 1)` в файле с повторяющимися блоками (`store.py`, 4×
  `except BaseException: conn.rollback()`) молча мутирует не ту функцию и
  даёт ложное «мутация выжила». Стоит добавить в скил: якорь мутации
  проверять `count(...) == 1`.
- Свойства подключения в закрытых функциях (`_await_main_ci`, `_auto_cycle`,
  `_supervise`) по правилу «долгоживущий тест — только открытые имена»
  остаются без сторожа после мержа (здесь AC-4/AC-5 — разовые). Это класс
  для ADR-0018/0033: нужна легальная форма долгоживущего теста
  подключения.
