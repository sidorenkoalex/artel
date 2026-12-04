---
task: 01M91H9WMPXB3WZBS5F82010E1
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: отметка живости блокировки задачи во время шага роли

## Фаза A: план
- Таблица покрытия полна (требования 1–6 → шаг 1). Шаг один, но это
  объём одного MR (~12 КиБ по прогнозу SPEC, монолит обоснован в SPEC).
- Подход (UPDATE одной командой, поток-демон со своим соединением,
  прерываемое `Event.wait`) совпадает с образцами SPEC
  (`merge_lock.py:116-130`, `RoleRequestExecutor`), конвенциям не перечит.
- «Влияние на систему» совпадает с diff: тронуты только config/lease/
  runner/store и два файла тестов; инвариант 32 не меняется.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `runner.py:2049-2050` — `with lease.step_heartbeat(task_id)` вокруг `proc.wait(timeout=config.AGENT_TIMEOUT_SEC)`; `LEASE_HEARTBEAT_PERIOD_SEC = 300` (`config.py`); период читается один раз при входе (`period = config.LEASE_HEARTBEAT_PERIOD_SEC` до старта потока — проверено по коду, тестом не держится, как и оговорено в SPEC); первое обновление — после `stop.wait(period)`; `proc.wait()` без предела в ветке `except` — вне контекста. |
| 2 | OK | `store.touch_lease_heartbeat`: одна команда `UPDATE ... WHERE task_id=? AND pid=? AND hostname=?`, без предварительного чтения (гонка перехвата не воспроизводится); меняется только `heartbeat_ts`; строка не заводится. `rowcount > 0` эквивалентно «строка изменена» (одна строка на задачу). |
| 3 | OK | `lease.touch_heartbeat` (pid/`socket.gethostname()`/`store.now()`); `step_heartbeat` — contextmanager, поток `daemon=True`, имя `lease-heartbeat-<id>`, вызов через глобал модуля (подмена атрибута видна), `store.db()` лениво в потоке, `close()` в `finally` потока, исключение обновления гасится `traceback.print_exc()`, журнал не пишется, выход — `stop.set()` + `join()` в `finally` (в т.ч. по исключению). |
| 4 | OK | Обёрнута ровно строка ожидания с пределом; насос, `close_pump`, ветки `except`/`else`, подготовка и автокоммит вне контекста (проверено по `runner.py:2025-2075` — то, что AC-3 оговорённо не ловит). |
| 5 | OK | Комментарий над `LEASE_STALE_AFTER_SEC` переписан по трём пунктам требования; значение 7200 прежнее. |
| 6 | OK | `acquire`, `foreign_live_lease`, `is_live`, `run_locked`, `cleanup`, `parallel_limit` и пороги в diff не тронуты. |

Указание Оператора на гейте SPEC (AC-3): вывод заглушки агента
`tests/test_runner.py:32-33` (`STEP_OUTPUT`) — одно событие `result` провайдера,
строк итога pytest и Vitest нет. Сверено — расхождения нет.

Тесты: заявки «Ловит мутацию» есть у всех трёх методов, называют
наблюдаемое расхождение по случаям; свойства долгоживущие и лежат в
`tests/` (планки задачи нет — `plank-run` сообщает об отсутствии
`test_*.py`, что согласуется с SPEC: все критерии в `tests/`).
Существующие тесты не изменены (diff `tests/test_lease.py` — только
дописанные методы, `tests/test_runner.py` — новый файл). Дописанные
функции меняют состояние только через `mock.patch.object`/`monkeypatch`
со снятием в `finally`.

## Замечания

Нет замечаний уровня blocker/major/minor.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

## Вердикт
approved

## Проверено исполнением
- `python3 -m pytest tests/test_lease.py tests/test_runner.py -p no:cacheprovider -q` — 46 passed за 8.4 с.
- `artel.py plank-run 01M91H9WMPXB3WZBS5F82010E1` — отказ «планки нет: нет файлов test_*.py» (критерии задачи целиком в `tests/`).
- Временные мутации (скрипт правил файл, гонял тест, восстанавливал исходник в `finally`; `git status --short` после — чисто):
  - `store.touch_lease_heartbeat` без условия `pid=?` → `tests/test_lease.py -k ac1` — 1 failed;
  - runner: обёртка снята с `proc.wait(timeout=…)` и надета на `proc.wait()` после таймаута → `tests/test_runner.py` — 1 failed;
  - `step_heartbeat`: исключение обновления пробрасывается (поток падает) → `-k ac2` — 1 failed (по аварийному пределу 30 с);
  - `step_heartbeat`: `time.sleep(period)` вместо `stop.wait(period)` → `-k ac2` — 1 failed (таймаут теста 120 с).

## Предложения системе
- `plank-run` при задаче без планки (все критерии в `tests/` по ADR-0033 п.7) выдаёт «отказ»; для ревьюера это штатный исход — стоило бы формулировать как «планки нет — критерии в tests/», чтобы не выглядело сбоем.
