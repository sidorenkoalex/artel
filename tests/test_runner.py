"""Тесты orchestrator/runner.py: шаг роли через `runner.run_agent_once`.

Группа: долгоживущий
Красен до реализации: в lease нет `touch_heartbeat`/`step_heartbeat`, в config — `LEASE_HEARTBEAT_PERIOD_SEC`, и ожидание агента ничем не обёрнуто — первая проверка теста «имена есть» падает утверждением.

Шаг гоняется целиком в песочнице с настоящим git (`real_git` + синхронный
origin, по образцу песочницы сценариев журнала pytest): подменён только
процесс агента (`runner.spawn_agent`), база — временная база песочницы.
Процесс агента наблюдает шаг изнутри своего `wait` — то есть во время
ожидания агента, а не после шага. Вывод процесса — одна строка итога шага
провайдера без итоговых строк pytest и Vitest: насос вывода пишет записи
журнала только по ним, и тогда во время ожидания журнал задачи может
пополнить лишь обновление отметки.
"""
import os
import socket
import subprocess
import threading
from contextlib import redirect_stdout
from io import StringIO

import pytest

from orchestrator import config, keychain, lease, runner, stack, store
from tests.sandbox import FakeProc, event

ROLE = "developer"
SESSION = "sess-heartbeat"
STUB_TS = "2026-01-01 00:00:00Z"  # заготовка SPEC: старше любой store.now()
TASK_TIMED = "01K2HVRTB7S6N0QWE4XZ8MCDPA"
TASK_TIMEOUT = "01K2HVRTB7S6N0QWE4XZ8MCDPB"
STEP_OUTPUT = [event(type="result", subtype="success", is_error=False,
                     result="готово", total_cost_usd=0.001)]


def heartbeat_alive(task_id: str) -> bool:
    """Жив ли поток обновления отметки задачи (ищется по имени)."""
    return any(thread.name == f"lease-heartbeat-{task_id}" and thread.is_alive()
               for thread in threading.enumerate())


class WatchingProc(FakeProc):
    """Процесс агента без `pid`: `wait` зовёт наблюдение сценария."""

    def __init__(self, on_timed_wait, on_untimed_wait):
        super().__init__(list(STEP_OUTPUT), 0)
        self.on_timed_wait = on_timed_wait
        self.on_untimed_wait = on_untimed_wait
        self.kills = []

    def kill(self) -> None:
        self.kills.append(True)

    def wait(self, timeout=None) -> int:
        if timeout is None:
            return self.on_untimed_wait()
        return self.on_timed_wait(timeout)


@pytest.fixture
def step_sandbox(real_git, monkeypatch):
    """Песочница шага: origin, каталог моделей, карта ролей, две задачи с
    блокировкой этого процесса и отметкой-заготовкой."""
    real_git.add_synced_origin()
    real_git.use_catalog_fixture()
    real_git.use_role_map()
    stack_ok = [stack.StackCheck(name, "ok", "песочница")
                for name in ("python", "git", "gh", "claude", "codex", "venv")]
    monkeypatch.setattr(stack, "check_stack", lambda: list(stack_ok))
    monkeypatch.setattr(keychain, "token", lambda slot: "tok-test")
    monkeypatch.setattr("orchestrator.doctor.preflight_checks",
                        lambda *args, **kwargs: [])
    conn = store.db()
    for task_id in (TASK_TIMED, TASK_TIMEOUT):
        store.insert_task(conn, task_id, "Задача", "in_dev",
                          f"task/{task_id.lower()}-zadacha",
                          config.DEFAULT_TARGET, config.DEFAULT_BUDGET_USD)
        store.insert_lease(conn, task_id, SESSION, os.getpid(),
                           socket.gethostname(), STUB_TS)
    return conn


def run_step(conn, monkeypatch, task_id: str, proc) -> None:
    """Шаг роли задачи с процессом агента `proc`."""
    monkeypatch.setattr(runner, "spawn_agent", lambda cmd, **kwargs: proc)
    with redirect_stdout(StringIO()):
        runner.run_agent_once(conn, task_id, ROLE, "промпт шага", 1)


def test_ac3_agent_wait_runs_under_lease_heartbeat(step_sandbox, monkeypatch):
    """Ожидание агента с пределом идёт под обновлением отметки, ожидание после таймаута — нет.

    (а) Период 0.01; `wait(timeout=...)` видит живой поток
    `lease-heartbeat-<id>`, ждёт второго вызова обёртки над настоящим
    `lease.touch_heartbeat` (аварийный предел 30 с), читает строку
    `leases` и число записей журнала задачи своим соединением. Вызовы
    обёртки — из потока задачи и с результатом `True`, отметка во время
    ожидания уже не заготовка, журнал задачи между началом `wait` и вторым
    вызовом не пополнился; после шага сессия, pid и машина строки прежние,
    поток не жив. (б) Период 3600; `wait(timeout=...)` бросает
    `TimeoutExpired`, `wait()` без предела видит, что потока задачи нет;
    отметка осталась заготовкой.

    Ловит мутацию: ожидание не обёрнуто в `step_heartbeat` либо обёрнут код
    после ожидания — (а) поток не жив во время `wait`; однократный вызов
    `lease.touch_heartbeat` из runner до или после ожидания — (а) поток не
    жив, вызов не из потока задачи; обёрнуто и ожидание без предела после
    снятия группы, весь `run_agent_once` или весь блок `try/except` — (б)
    поток жив во время `wait()`; обновление пишет запись в журнал задачи —
    (а) число записей после второго вызова больше, чем в начале `wait`.
    """
    assert hasattr(lease, "touch_heartbeat"), "lease.touch_heartbeat ещё нет"
    assert hasattr(lease, "step_heartbeat"), "lease.step_heartbeat ещё нет"
    assert hasattr(config, "LEASE_HEARTBEAT_PERIOD_SEC"), (
        "константы config.LEASE_HEARTBEAT_PERIOD_SEC ещё нет")
    conn = step_sandbox
    real_touch = lease.touch_heartbeat
    touches = []
    second_touch = threading.Event()

    def touch_wrapper(touch_conn, task_id):
        result = real_touch(touch_conn, task_id)
        touches.append((task_id, result, threading.current_thread().name))
        if len(touches) >= 2:
            second_touch.set()
        return result

    monkeypatch.setattr(lease, "touch_heartbeat", touch_wrapper)

    # (а) ожидание с пределом — под обновлением отметки.
    monkeypatch.setattr(config, "LEASE_HEARTBEAT_PERIOD_SEC", 0.01)
    seen = {}

    def timed_wait(timeout):
        seen["alive"] = heartbeat_alive(TASK_TIMED)
        own = store.db()
        seen["steps_start"] = len(store.task_steps(own, TASK_TIMED))
        if seen["alive"]:
            seen["second"] = second_touch.wait(30)  # аварийный предел
            seen["touches"] = list(touches)
            seen["heartbeat"] = store.lease_row(own, TASK_TIMED)["heartbeat_ts"]
            seen["steps_after"] = len(store.task_steps(own, TASK_TIMED))
        return 0

    run_step(conn, monkeypatch, TASK_TIMED,
             WatchingProc(timed_wait, lambda: 0))

    assert seen.get("alive") is True, (
        "(а) во время ожидания агента потока обновления отметки нет")
    assert seen["second"], "(а) второго обновления во время ожидания не было"
    assert len(seen["touches"]) >= 2, seen["touches"]
    for task_id, result, thread_name in seen["touches"]:
        assert task_id == TASK_TIMED, seen["touches"]
        assert thread_name == f"lease-heartbeat-{TASK_TIMED}", seen["touches"]
        assert result is True, seen["touches"]
    assert seen["heartbeat"] != STUB_TS, "(а) отметка во время ожидания — заготовка"
    assert seen["steps_after"] == seen["steps_start"], (
        "(а) обновление отметки пополнило журнал задачи")
    row = store.lease_row(store.db(), TASK_TIMED)
    assert (row["session_id"], row["pid"], row["hostname"]) == (
        SESSION, os.getpid(), socket.gethostname()), dict(row)
    assert not heartbeat_alive(TASK_TIMED), "(а) поток жив после шага"

    # (б) ожидание без предела после таймаута — без обновления отметки.
    monkeypatch.setattr(config, "LEASE_HEARTBEAT_PERIOD_SEC", 3600)
    seen_timeout = {}

    def timed_out_wait(timeout):
        raise subprocess.TimeoutExpired(cmd="agent", timeout=timeout)

    def untimed_wait():
        seen_timeout["alive"] = heartbeat_alive(TASK_TIMEOUT)
        return 0

    run_step(conn, monkeypatch, TASK_TIMEOUT,
             WatchingProc(timed_out_wait, untimed_wait))

    assert seen_timeout.get("alive") is False, (
        "(б) ожидание без предела после таймаута идёт под обновлением "
        f"отметки: {seen_timeout}")
    assert store.lease_row(store.db(), TASK_TIMEOUT)["heartbeat_ts"] == STUB_TS, (
        "(б) отметка изменилась")
