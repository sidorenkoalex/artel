---
task: 01M91H9WMPXB3WZBS5F82010E1
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: отметка живости блокировки задачи во время шага роли

## Подход
Отметка `heartbeat_ts` своей строки `leases` продлевается фоновым потоком,
пока runner ждёт процесс агента с пределом `AGENT_TIMEOUT_SEC`.

- `store.touch_lease_heartbeat` — одна команда
  `UPDATE leases SET heartbeat_ts=? WHERE task_id=? AND pid=? AND hostname=?`
  с commit, результат — `rowcount == 1`. Без предварительного чтения строки:
  перехваченную строку условие на pid/машину не находит (гонка
  `merge_lock.py:116-130` не повторяется).
- `lease.touch_heartbeat(conn, task_id)` — та же запись для вызывающего
  процесса (`os.getpid()`, `socket.gethostname()`, `store.now()`).
- `lease.step_heartbeat(task_id)` — `contextlib.contextmanager`: период
  читается один раз при входе; поток-демон `lease-heartbeat-<id>` ждёт
  `threading.Event.wait(period)` (прерываемо — выход не ждёт конца
  периода), соединение `store.db()` открывает лениво при первом
  обновлении и закрывает в `finally` внутри потока; исключение одного
  обновления гасится (`traceback.print_exc`, как `RoleRequestExecutor`),
  журнал не пишется. Выход (в т.ч. по исключению) — `stop.set()` + `join()`.
  Обновление зовётся через глобал модуля `touch_heartbeat` — подмена
  атрибута `lease.touch_heartbeat` видна потоку.
- `runner.run_agent_once`: в `with lease.step_heartbeat(task_id):`
  оборачивается только строка `rc = proc.wait(timeout=config.AGENT_TIMEOUT_SEC)`
  внутри `try` — ветка `except TimeoutExpired` (снятие группы и `proc.wait()`
  без предела) и `else` выполняются уже после выхода из контекста.
- `config.LEASE_HEARTBEAT_PERIOD_SEC = 300`, комментарий над
  `LEASE_STALE_AFTER_SEC` переписан; значение 7200 не меняется.

## Шаги
1. config: константа и комментарий; store: `touch_lease_heartbeat`;
   lease: `touch_heartbeat`, `step_heartbeat`; runner: обёртка ожидания;
   регенерация `docs/codebase-map.md`. Проверка — долгоживущие тесты
   `tests/test_lease.py` (AC-1, AC-2), `tests/test_runner.py` (AC-3) и
   тесты затронутых модулей.

   Проверено в шаге: `python3 -m pytest tests/test_lease.py
   tests/test_runner.py` — 46 passed; соседние модули
   (`test_01m446x1b7fb8jdmyfp5apwtve_pytest_journal.py`,
   `test_01m4xv9xpjzd29py0ntnz98m02_lease.py`,
   `test_01m5enwtdd8np9smpfx3jn08j9_vitest_summary.py`,
   `test_01m4g8kpp8dvnbcpgcapsvmakz_main_copy_watch.py`,
   `test_kill_live_cycle_refusal.py`, `test_parallel_limit.py`) — 48 passed.
   Собственных тестов не добавлено: все свойства требований 1–4 покрыты
   долгоживущими тестами задачи (AC-1…AC-3).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 (runner + step_heartbeat, константа 300) |
| 2 | 1 (store.touch_lease_heartbeat) |
| 3 | 1 (lease.touch_heartbeat, lease.step_heartbeat) |
| 4 | 1 (runner: обёрнута только `proc.wait(timeout=...)`) |
| 5 | 1 (комментарий config) |
| 6 | 1 (перечисленные функции и пороги не трогаются) |

## Влияние на систему
- Инвариант 32 (lease и порог) не меняется: `is_live`, `acquire`,
  `foreign_live_lease`, `parallel_limit`, `LEASE_STALE_AFTER_SEC` прежние —
  живой держатель просто чаще обновляет отметку. Перехват протухшей
  блокировки чужой сессией работает как прежде: после перехвата pid/машина
  строки чужие, обновление прежнего держателя возвращает `False` и строку
  не трогает.
- Поток-демон с собственным соединением sqlite; соединения между потоками
  не передаются. Нагрузка — один UPDATE раз в 300 с на шаг.
- Исход `proc.wait(timeout=...)` и ветки таймаута не меняются.
- Откат — revert коммита задачи.

## Риски
- Блокировка БД (`database is locked`) при обновлении — гасится потоком,
  следующая попытка через период.

## Предложения системе
