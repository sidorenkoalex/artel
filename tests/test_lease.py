"""Юнит-тесты orchestrator/lease.py (SPEC T044).

Приёмочные тесты (tasks/T044/acceptance_tests) кроют AC-1..AC-7 сквозным
путём через семь мутирующих команд; здесь — сам модуль `lease.py` в
изоляции: `resolve_session_id` и границы `acquire`/`release`, которые
критериям не нужны напрямую (форма отказа, что именно меняется в строке
БД на каждой ветке).
"""
import os
import socket
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import catalog, config, lease, store  # noqa: E402
from tests.sandbox import (TaskSeededTmpRootTest, TmpRootTest,  # noqa: E402
                           _alive_foreign_pid, _dead_pid, _ts_ago, capture)


class ResolveSessionIdTest(TmpRootTest):
    """Требование 9: identity вызова — явный параметр, иначе окружение/ppid.

    Наследует `TmpRootTest`, не голый `unittest.TestCase` (регресс SPEC
    01M290PP4KBTG1KYS1PWKQJH6T): с той задачи `resolve_session_id`
    (`lease.resolve_session_id` — тот же объект функции) при отсутствии
    аргумента/переменной читает и заводит файл `.artel/session-id` —
    непропатченный `config.ROOT` подхватил бы `ppid-fallback` из файла,
    оставшегося на диске от предыдущего вызова CLI на этой машине, а не
    посчитал бы живой `os.getppid()`, как ожидают проверки ниже."""

    def test_explicit_argument_wins(self):
        with mock.patch.dict(os.environ, {"ARTEL_SESSION_ID": "env-sess"}):
            self.assertEqual(lease.resolve_session_id("explicit"), "explicit")

    def test_env_var_wins_over_ppid_fallback(self):
        with mock.patch.dict(os.environ, {"ARTEL_SESSION_ID": "env-sess"}):
            self.assertEqual(lease.resolve_session_id(None), "env-sess")

    def test_falls_back_to_parent_pid(self):
        env = dict(os.environ)
        env.pop("ARTEL_SESSION_ID", None)
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(lease.resolve_session_id(None),
                             f"ppid-{os.getppid()}")

    def test_same_process_resolves_the_same_id_twice(self):
        """Требование 9: последовательные вызовы без явного параметра —
        одна и та же identity (без него замок блокировал бы сессию саму
        на себя)."""
        env = dict(os.environ)
        env.pop("ARTEL_SESSION_ID", None)
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(lease.resolve_session_id(None),
                             lease.resolve_session_id(None))

    def test_ac1_touch_heartbeat_updates_only_own_row_of_the_task(self):
        """Обновление отметки живости трогает только свою строку задачи и только отметку.

        Группа: долгоживущий

        Соединение sqlite в памяти со схемой `schema.create_schema`, строки
        заводятся `store.insert_lease` с отметкой-заготовкой; каждый случай —
        своё свежее соединение. (а) Строка задачи с pid и машиной вызывающего
        процесса и pgid 4242 → `True`, отметка свежая (моложе 60 с), сессия,
        pid, машина и pgid прежние. (б) pid вызывающего процесса + 1 →
        `False`, строка прежняя. (в) своя pid, машина «другая-машина» →
        `False`, строка прежняя. (г) строки нет → `False`, строк ноль.
        (д) своя строка другой задачи → `False`, её отметка прежняя.

        Ловит мутацию: запись без условия на pid — (б) вернёт `True` и
        перепишет отметку; без условия на машину — (в); заведение строки при
        её отсутствии — (г) найдёт строку; без условия на задачу — (д)
        перепишет отметку чужой задачи; перезапись прочих полей (в том числе
        `SET pgid=NULL`) — (а) увидит иной pgid/сессию; возврат истины без
        изменённой строки — (б)–(г) вернут `True`.
        """
        import sqlite3
        from datetime import datetime, timezone

        from orchestrator import schema

        self.assertTrue(hasattr(lease, "touch_heartbeat"),
                        "функции lease.touch_heartbeat ещё нет")
        stub_ts = "2026-01-01 00:00:00Z"  # заготовка SPEC: старше любой store.now()
        task, other_task = "T001", "T002"
        pid, host = os.getpid(), socket.gethostname()

        def fresh_conn():
            conn = sqlite3.connect(":memory:")
            conn.row_factory = sqlite3.Row
            schema.create_schema(conn)
            return conn

        def snapshot(conn, task_id):
            row = store.lease_row(conn, task_id)
            return None if row is None else dict(row)

        # (а) своя строка задачи.
        conn = fresh_conn()
        store.insert_lease(conn, task, "sess-own", pid, host, stub_ts)
        store.update_lease_pgid(conn, task, 4242)
        self.assertIs(lease.touch_heartbeat(conn, task), True,
                      "(а) своя строка не обновлена")
        row = snapshot(conn, task)
        self.assertNotEqual(row["heartbeat_ts"], stub_ts,
                            "(а) отметка осталась заготовкой")
        touched_at = datetime.strptime(
            row["heartbeat_ts"], "%Y-%m-%d %H:%M:%SZ").replace(
                tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - touched_at).total_seconds()
        self.assertLess(abs(age), 60, f"(а) отметка не свежая: {row}")
        self.assertEqual(
            (row["session_id"], row["pid"], row["hostname"], row["pgid"]),
            ("sess-own", pid, host, 4242), "(а) тронуты прочие поля строки")

        # (б) чужой pid на своей машине.
        conn = fresh_conn()
        store.insert_lease(conn, task, "sess-other-pid", pid + 1, host, stub_ts)
        before = snapshot(conn, task)
        self.assertIs(lease.touch_heartbeat(conn, task), False,
                      "(б) обновлена строка с чужим pid")
        self.assertEqual(snapshot(conn, task), before, "(б) строка изменилась")

        # (в) свой pid на другой машине.
        conn = fresh_conn()
        store.insert_lease(conn, task, "sess-other-host", pid, "другая-машина",
                           stub_ts)
        before = snapshot(conn, task)
        self.assertIs(lease.touch_heartbeat(conn, task), False,
                      "(в) обновлена строка другой машины")
        self.assertEqual(snapshot(conn, task), before, "(в) строка изменилась")

        # (г) строки задачи нет.
        conn = fresh_conn()
        self.assertIs(lease.touch_heartbeat(conn, task), False,
                      "(г) без строки вернулась истина")
        self.assertEqual(
            conn.execute("SELECT COUNT(*) FROM leases").fetchone()[0], 0,
            "(г) обновление завело строку")

        # (д) своя строка другой задачи.
        conn = fresh_conn()
        store.insert_lease(conn, other_task, "sess-own", pid, host, stub_ts)
        self.assertIs(lease.touch_heartbeat(conn, task), False,
                      "(д) обновление чужой задачи вернуло истину")
        self.assertEqual(snapshot(conn, other_task)["heartbeat_ts"], stub_ts,
                         "(д) переписана отметка другой задачи")

    def test_ac2_step_heartbeat_touches_from_own_thread_and_stops_on_exit(self):
        """Фоновое обновление отметки: свой поток, своё соединение, остановка на выходе.

        Группа: долгоживущий

        `lease.touch_heartbeat` подменён заглушкой, которая записывает id
        задачи, соединение, поток и метку `time.monotonic()` каждого вызова
        и подаёт событие N-го вызова; `store.db` подменён фабрикой
        заместителя соединения (настоящая база не открывается);
        `config.LEASE_HEARTBEAT_PERIOD_SEC` подменён. Поток — значение входа
        в контекст. (а) период 0.05: три вызова из потока-значения с id
        задачи, первый не раньше полупериода после входа, промежутки не
        меньше полупериода, после выхода поток не жив и вызовов не
        прибавляется. (б) период 3600, вход и немедленный выход: вызовов
        ноль, фабрика не вызывалась, поток не жив. (в) первый вызов бросает
        `RuntimeError` — второй вызов всё равно случается, тело без
        исключения. (г) тело бросает `ValueError` — оно выходит наружу,
        поток не жив. (д) поток — демон с именем `lease-heartbeat-<id>`.
        (е) соединение: фабрика вызвана один раз из потока, оба вызова
        получили её заместитель, `close()` — ровно один раз из того же потока.

        Ловит мутацию: обновление только на входе или однократное — в (а)
        нет третьего вызова; цикл без паузы — промежуток меньше полупериода;
        первое обновление на входе — (а) по метке и (б) по числу вызовов;
        `time.sleep(period)` вместо прерываемого ожидания — (б) выход висит
        до таймаута теста; обновление из вызывающего потока — (а) чужой
        поток; падение потока на первой ошибке — (в) нет второго вызова;
        поток не останавливается/не дожидается при выходе (в том числе по
        исключению) — (а), (в), (г) поток жив; не демон или другое имя — (д);
        соединение открыто в вызывающем потоке, заново на каждое обновление,
        не закрыто или закрыто не в потоке — (е); открыто при входе до
        первого обновления — (б) фабрика вызвана.
        """
        import time
        import types

        for name in ("step_heartbeat", "touch_heartbeat"):
            self.assertTrue(hasattr(lease, name), f"lease.{name} ещё нет")
        self.assertTrue(hasattr(config, "LEASE_HEARTBEAT_PERIOD_SEC"),
                        "константы config.LEASE_HEARTBEAT_PERIOD_SEC ещё нет")
        task = "T001"

        def harness(period, fail_first=False):
            """Заглушка обновления, фабрика соединений и подмены сценария."""
            calls, made, db_threads = [], [], []
            events = {n: threading.Event() for n in (1, 2, 3)}

            def stub(conn, task_id):
                calls.append((task_id, conn, threading.current_thread(),
                              time.monotonic()))
                if len(calls) in events:
                    events[len(calls)].set()
                if fail_first and len(calls) == 1:
                    raise RuntimeError("сбой обновления отметки")
                return True

            def fake_db(*args, **kwargs):
                closes = []
                proxy = types.SimpleNamespace(closes=closes)
                proxy.close = lambda: closes.append(threading.current_thread())
                made.append(proxy)
                db_threads.append(threading.current_thread())
                return proxy

            patchers = (mock.patch.object(lease, "touch_heartbeat", stub),
                        mock.patch.object(store, "db", fake_db),
                        mock.patch.object(config, "LEASE_HEARTBEAT_PERIOD_SEC",
                                          period))
            return calls, made, db_threads, events, patchers

        def run(patchers, body):
            for patcher in patchers:
                patcher.start()
            try:
                return body()
            finally:
                for patcher in reversed(patchers):
                    patcher.stop()

        # (а) три обновления из фонового потока с паузой не меньше полупериода.
        period = 0.05
        calls, _, _, events, patchers = harness(period)
        seen = {}

        def body_a():
            seen["entered"] = time.monotonic()
            with lease.step_heartbeat(task) as thread:
                seen["thread"] = thread
                seen["third"] = events[3].wait(30)  # аварийный предел
            seen["alive"] = seen["thread"].is_alive()
            seen["count"] = len(calls)

        run(patchers, body_a)
        thread = seen["thread"]
        self.assertTrue(seen["third"], "(а) третьего обновления не было")
        for task_id, _conn, caller, _ts in calls:
            self.assertEqual(task_id, task, "(а) обновление не своей задачи")
            self.assertIs(caller, thread, "(а) обновление не из потока входа")
            self.assertIsNot(caller, threading.current_thread(),
                             "(а) обновление из потока теста")
        stamps = [ts for *_, ts in calls]
        self.assertGreaterEqual(stamps[0] - seen["entered"], period / 2,
                                "(а) первое обновление — на входе")
        for earlier, later in zip(stamps, stamps[1:]):
            self.assertGreaterEqual(later - earlier, period / 2,
                                    "(а) обновления без паузы")
        self.assertFalse(seen["alive"], "(а) поток жив после выхода")
        self.assertEqual(len(calls), seen["count"],
                         "(а) обновления после выхода")

        # (б) долгий период: вход и немедленный выход.
        calls, made, db_threads, _, patchers = harness(3600)
        seen = {}

        def body_b():
            with lease.step_heartbeat(task) as thread:
                seen["thread"] = thread
            seen["alive"] = seen["thread"].is_alive()

        run(patchers, body_b)
        self.assertEqual(calls, [], "(б) обновление до конца первого периода")
        self.assertEqual(db_threads, [], "(б) соединение открыто до обновления")
        self.assertFalse(seen["alive"], "(б) поток жив после выхода")

        # (в) исключение первого обновления поток гасит.
        calls, _, _, events, patchers = harness(0.05, fail_first=True)
        seen = {}

        def body_c():
            with lease.step_heartbeat(task) as thread:
                seen["thread"] = thread
                seen["second"] = events[2].wait(30)  # аварийный предел
            seen["alive"] = seen["thread"].is_alive()

        run(patchers, body_c)
        self.assertTrue(seen["second"], "(в) после ошибки обновлений нет")
        self.assertFalse(seen["alive"], "(в) поток жив после выхода")

        # (г) исключение тела контекста выходит наружу, поток остановлен.
        _, _, _, _, patchers = harness(0.05)
        seen = {}

        def body_d():
            with self.assertRaises(ValueError):
                with lease.step_heartbeat(task) as thread:
                    seen["thread"] = thread
                    raise ValueError("сбой тела шага")
            seen["alive"] = seen["thread"].is_alive()

        run(patchers, body_d)
        self.assertFalse(seen["alive"], "(г) поток жив после исключения тела")

        # (д) поток — демон с именем задачи.
        _, _, _, _, patchers = harness(3600)
        seen = {}

        def body_e():
            with lease.step_heartbeat(task) as thread:
                seen["daemon"], seen["name"] = thread.daemon, thread.name

        run(patchers, body_e)
        self.assertIs(seen["daemon"], True, "(д) поток не демон")
        self.assertEqual(seen["name"], f"lease-heartbeat-{task}",
                         "(д) имя потока")

        # (е) соединение открывает, отдаёт обновлениям и закрывает сам поток.
        calls, made, db_threads, events, patchers = harness(0.05)
        seen = {}

        def body_f():
            with lease.step_heartbeat(task) as thread:
                seen["thread"] = thread
                seen["second"] = events[2].wait(30)  # аварийный предел
            seen["closes"] = [list(proxy.closes) for proxy in made]

        run(patchers, body_f)
        thread = seen["thread"]
        self.assertTrue(seen["second"], "(е) второго обновления не было")
        self.assertEqual(len(db_threads), 1,
                         "(е) соединение открыто не ровно один раз")
        self.assertIs(db_threads[0], thread, "(е) соединение открыто не в потоке")
        self.assertIs(calls[0][1], made[0], "(е) первое обновление без соединения потока")
        self.assertIs(calls[1][1], made[0], "(е) второе обновление без соединения потока")
        self.assertEqual(seen["closes"][0], [thread],
                         "(е) close() не ровно один раз из потока")


class AcquireReleaseTest(TaskSeededTmpRootTest):

    def row(self):
        return store.lease_row(store.db(), self.TASK)

    def test_fresh_acquire_inserts_the_row_and_reports_fresh(self):
        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-a")

        self.assertIsNone(refusal)
        self.assertTrue(fresh)
        row = self.row()
        self.assertEqual(row["session_id"], "sess-a")
        self.assertEqual(row["pid"], os.getpid())
        self.assertEqual(row["hostname"], socket.gethostname())

    def test_own_session_renews_and_is_not_fresh(self):
        lease.acquire(store.db(), self.TASK, "sess-a")

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-a")

        self.assertIsNone(refusal)
        self.assertFalse(fresh, "продление предсуществующего lease — не "
                                "«с нуля» (см. release)")

    def test_foreign_fresh_lease_refuses_without_mutating_the_row(self):
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", 999, "holder-host", store.now()))
        conn.commit()
        before = dict(self.row())

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-caller")

        self.assertIsNotNone(refusal)
        self.assertIn("sess-holder", refusal)
        self.assertIn("holder-host", refusal)
        self.assertFalse(fresh)
        self.assertEqual(dict(self.row()), before)

    def test_foreign_stale_lease_is_taken_over_and_journalled(self):
        conn = store.db()
        stale_ts = _ts_ago(config.LEASE_STALE_AFTER_SEC + 1)
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", 999, "holder-host", stale_ts))
        conn.commit()
        journalled_before = len(store.task_steps(store.db(), self.TASK))

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-caller")

        self.assertIsNone(refusal)
        self.assertFalse(fresh, "перехват существующей строки — не «с нуля»")
        row = self.row()
        self.assertEqual(row["session_id"], "sess-caller")
        self.assertEqual(row["pid"], os.getpid())
        new_steps = store.task_steps(store.db(), self.TASK)[journalled_before:]
        self.assertTrue(any("lease" in s["action"] for s in new_steps))

    def test_dead_pid_on_own_host_is_intercepted_immediately_even_when_fresh(self):
        """SPEC 01M290PS4ZXK1RCZ3PXQSXK0Y9, AC-1/AC-8: держатель на ЭТОМ
        host с мёртвым pid перехватывается немедленно, даже если heartbeat
        моложе `config.LEASE_STALE_AFTER_SEC` — ловит мутацию «проверка
        живости pid выполняется только после порога», которая вернула бы
        сюда прежний отказ «подожди её» вместо перехвата."""
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-dead-holder", _dead_pid(), socket.gethostname(),
             _ts_ago(5)))
        conn.commit()

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-taker")

        self.assertIsNone(refusal)
        self.assertFalse(fresh, "перехват существующей строки — не «с нуля»")
        row = self.row()
        self.assertEqual(row["session_id"], "sess-taker")
        self.assertEqual(row["pid"], os.getpid())
        self.assertEqual(row["hostname"], socket.gethostname())

    def test_live_pid_on_own_host_with_fresh_heartbeat_still_refuses(self):
        """AC-3: держатель на своём host с ЖИВЫМ pid и свежим heartbeat —
        отказ не меняется (перехват срабатывает только на мёртвый pid).
        Ловит мутацию: если `dead_on_own_host` перестанет проверять
        `liveness._pid_alive` и будет полагаться только на
        `hostname == hostname`, живой держатель на своём host будет
        ошибочно перехвачен вместо отказа."""
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", os.getpid(), socket.gethostname(),
             _ts_ago(5)))
        conn.commit()
        before = dict(self.row())

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-caller")

        self.assertIsNotNone(refusal)
        self.assertIn("sess-holder", refusal)
        self.assertIn(socket.gethostname(), refusal)
        self.assertFalse(fresh)
        self.assertEqual(dict(self.row()), before)

    def test_release_removes_only_the_matching_session(self):
        lease.acquire(store.db(), self.TASK, "sess-a")

        lease.release(store.db(), self.TASK, "sess-b")
        self.assertIsNotNone(self.row(), "release чужой сессией снял lease")

        lease.release(store.db(), self.TASK, "sess-a")
        self.assertIsNone(self.row())


class OwnSessionLiveOtherPidTest(TaskSeededTmpRootTest):
    """SPEC 01M2B6JWGS9HMR9XZJBASXVNSY, требование 1: ветка «своя сессия»
    держит lease под ДРУГИМ, но ещё живым pid'ом — раньше эта ветка
    переписывала строку безусловно, не глядя на живость держателя.
    """

    def row(self):
        return store.lease_row(store.db(), self.TASK)

    def insert_holder(self, holder_pid: int) -> None:
        self.insert_holder_on_host(holder_pid, socket.gethostname())

    def insert_holder_on_host(self, holder_pid: int, hostname: str) -> None:
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-a", holder_pid, hostname, store.now()))
        conn.commit()

    def test_refuses_by_default_naming_the_task_pid_and_own_session(self):
        """Ловит мутацию: если новая ветка перестанет проверять
        `liveness._pid_alive(row['pid'])` (например, всегда посчитает
        держателя мёртвым), вызов ошибочно перезапишет строку вместо
        именованного отказа — `refusal` останется `None`."""
        holder_pid = _alive_foreign_pid(self)
        self.insert_holder(holder_pid)
        before = dict(self.row())

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-a")

        self.assertIsNotNone(refusal)
        self.assertIn(self.TASK, refusal)
        self.assertIn(str(holder_pid), refusal)
        self.assertIn("этой же сессии", refusal)
        self.assertFalse(fresh)
        self.assertEqual(dict(self.row()), before)

    def test_same_host_ok_returns_none_false_without_mutation(self):
        """Ловит мутацию: если реализация `same_host_ok` для этой ветки
        не будет прокинута отдельно от ветки «чужая сессия» (например,
        `same_host_ok` продолжит читаться только там), этот вызов вместо
        `(None, False)` получит либо именованный отказ, либо (как до
        фикса требования 1) молча перепишет строку lease."""
        holder_pid = _alive_foreign_pid(self)
        self.insert_holder(holder_pid)
        before = dict(self.row())

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-a",
                                       same_host_ok=True)

        self.assertIsNone(refusal)
        self.assertFalse(fresh)
        self.assertEqual(dict(self.row()), before)

    def test_force_overrides_the_refusal_and_overwrites_the_row(self):
        """Ловит мутацию: если `force` перестанет читаться в этой ветке
        (например, реализация скопирует только текст отказа без условия
        `if not force`), `force=True` продолжит отказывать вместо
        перезаписи строки текущим процессом."""
        holder_pid = _alive_foreign_pid(self)
        self.insert_holder(holder_pid)

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-a",
                                       force=True)

        self.assertIsNone(refusal)
        self.assertFalse(fresh)
        row = self.row()
        self.assertEqual(row["pid"], os.getpid())
        self.assertEqual(row["session_id"], "sess-a")

    def test_dead_holder_pid_is_still_overwritten_without_a_refusal(self):
        """Регресс AC-3: держатель своей сессии физически мёртв — строка
        перезаписывается, как и до этой задачи. Ловит мутацию: если
        новая проверка живости будет инвертирована, мёртвый держатель
        ошибочно попадёт в ветку отказа вместо перезаписи."""
        self.insert_holder(_dead_pid())

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-a")

        self.assertIsNone(refusal)
        self.assertFalse(fresh)
        row = self.row()
        self.assertEqual(row["pid"], os.getpid())

    def test_holder_on_different_host_with_locally_dead_pid_refuses_without_overwriting(self):
        """REVIEW.md 01M2B6JWGS9HMR9XZJBASXVNSY итерация 1, R1-F1: держатель
        своей сессии на ДРУГОМ host'е под числом pid, которое на ЭТОМ
        host'е мёртво (`_dead_pid()`), — pid host-локален, число не
        доказывает, что держатель на СВОЁМ host'е тоже мёртв. Ловит
        мутацию: если ветка «своя сессия» вернётся к голому
        `liveness._pid_alive(row['pid'])` без сверки `row['hostname']`,
        строка живого держателя другого host'а будет тихо переписана
        (`refusal` станет `None`, `row['pid']` — pid текущего процесса)
        вместо именованного отказа."""
        self.insert_holder_on_host(_dead_pid(), "other-host")
        before = dict(self.row())

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-a")

        self.assertIsNotNone(refusal)
        self.assertIn("этой же сессии", refusal)
        self.assertFalse(fresh)
        self.assertEqual(dict(self.row()), before)

    def test_holder_on_different_host_with_same_host_ok_returns_none_false_without_mutation(self):
        """R1-F1: то же самое, что и тест выше, но с `same_host_ok=True`
        (единственный такой вызыватель — `budget`) — держатель другого
        host'а не отказывает именованно, но и не перезаписывается молча:
        `(None, False)` без мутации строки, как и для держателя своего
        host'а (`test_same_host_ok_returns_none_false_without_mutation`)."""
        self.insert_holder_on_host(_dead_pid(), "other-host")
        before = dict(self.row())

        refusal, fresh = lease.acquire(store.db(), self.TASK, "sess-a",
                                       same_host_ok=True)

        self.assertIsNone(refusal)
        self.assertFalse(fresh)
        self.assertEqual(dict(self.row()), before)


class AcquireJournalCauseTest(TaskSeededTmpRootTest):
    """SPEC 01M1GCHKG8DDK4DCZWCE3DYKWC: identity в журнале lease-событий
    (требования 1-3, AC-1, AC-4..AC-6)."""

    def steps(self):
        return store.task_steps(store.db(), self.TASK)

    def test_fresh_acquire_records_the_taking_session_id_in_the_column(self):
        """AC-4: захват свободного lease несёт identity взявшей сессии не
        только в `detail`, но и в новой колонке `steps.session_id`."""
        lease.acquire(store.db(), self.TASK, "sess-fresh")

        new = self.steps()
        self.assertTrue(new)
        self.assertEqual(new[-1]["session_id"], "sess-fresh")

    def test_intercept_of_dead_pid_on_this_host_names_the_cause(self):
        """AC-5, сценарий A: прежний держатель на этом host, pid мёртв —
        причина перехвата называет именно это, не общий «heartbeat
        протух»."""
        conn = store.db()
        stale_ts = _ts_ago(config.LEASE_STALE_AFTER_SEC + 1)
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-dead-holder", _dead_pid(), socket.gethostname(),
             stale_ts))
        conn.commit()

        lease.acquire(store.db(), self.TASK, "sess-taker")

        detail = self.steps()[-1]["detail"]
        self.assertIn("pid", detail)
        self.assertTrue("мёртв" in detail or "мертв" in detail)

    def test_intercept_of_dead_pid_on_this_host_with_fresh_heartbeat_names_the_cause(self):
        """SPEC 01M290PS4ZXK1RCZ3PXQSXK0Y9, AC-2: перехват мёртвого
        держателя на своём host ДО протухания heartbeat пишет ту же запись
        журнала, что и перехват по протуханию — с прежним session_id и
        pid держателя в тексте.
        Ловит мутацию: если причина перехвата для немедленного пути
        (fresh heartbeat) по ошибке возьмётся из ветки «heartbeat протух»
        вместо `dead_on_own_host`, текст записи журнала не будет содержать
        «мёртв» и/или прежний session_id/pid держателя."""
        conn = store.db()
        dead_pid = _dead_pid()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-dead-holder", dead_pid, socket.gethostname(),
             _ts_ago(5)))
        conn.commit()
        journalled_before = len(self.steps())

        lease.acquire(store.db(), self.TASK, "sess-taker")

        new_steps = self.steps()[journalled_before:]
        self.assertEqual(len(new_steps), 1)
        step = new_steps[0]
        self.assertEqual(step["action"], "lease перехвачен")
        self.assertIn("sess-dead-holder", step["detail"])
        self.assertIn(str(dead_pid), step["detail"])
        self.assertTrue("мёртв" in step["detail"] or "мертв" in step["detail"])
        self.assertEqual(step["session_id"], "sess-taker")

    def test_intercept_of_foreign_host_keeps_the_heartbeat_cause(self):
        """AC-5, сценарий Б: прежний держатель на чужом host — pid
        непроверяем, причина остаётся прежней «heartbeat протух»
        (регресс существующего поведения)."""
        conn = store.db()
        stale_ts = _ts_ago(config.LEASE_STALE_AFTER_SEC + 1)
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-foreign-holder", 999999, "other-host.invalid",
             stale_ts))
        conn.commit()

        lease.acquire(store.db(), self.TASK, "sess-taker")

        detail = self.steps()[-1]["detail"]
        self.assertIn("heartbeat", detail)
        self.assertIn("протух", detail)


class ReleaseAnyTest(TaskSeededTmpRootTest):
    """SPEC 01M1GCHKG8DDK4DCZWCE3DYKWC, требование 3, AC-6: снятие lease
    «любым путём» — общий узел `lease.release_any` для `kill`/`done`."""

    def test_releases_a_lease_held_by_a_different_session_and_names_the_caller(self):
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-other-holder", 424242, "holder-host", store.now()))
        conn.commit()

        with mock.patch.dict(os.environ, {"ARTEL_SESSION_ID": "sess-releaser"}):
            detail = lease.release_any(conn, self.TASK, "orchestrator",
                                       "тестовое снятие")

        self.assertIsNotNone(detail)
        self.assertIsNone(store.lease_row(store.db(), self.TASK))
        last = store.task_steps(store.db(), self.TASK)[-1]
        self.assertEqual(last["action"], "тестовое снятие")
        self.assertEqual(last["session_id"], "sess-releaser")
        self.assertIn("sess-other-holder", last["detail"])

    def test_no_lease_is_a_silent_no_op(self):
        conn = store.db()

        result = lease.release_any(conn, self.TASK, "orchestrator", "снятие")

        self.assertIsNone(result)
        self.assertEqual(store.task_steps(conn, self.TASK), [])


class RunLockedTest(TaskSeededTmpRootTest):
    """SPEC T057, требование 2: общая точка обвязки — `resolve_session_id`
    -> `acquire` -> отказ -> `body(sid)` -> `release`-если-`fresh`."""

    def row(self):
        return store.lease_row(store.db(), self.TASK)

    def test_fresh_acquire_runs_body_and_releases_afterwards(self):
        conn = store.db()
        seen = []

        result = lease.run_locked(conn, self.TASK, "sess-a",
                                  lambda sid: seen.append(sid) or "ok")

        self.assertEqual(result, "ok")
        self.assertEqual(seen, ["sess-a"])
        self.assertIsNone(self.row(), "lease, взятый с нуля, обязан быть "
                                      "отпущен после тела")

    def test_renewed_own_lease_runs_body_and_is_not_released(self):
        conn = store.db()
        lease.acquire(conn, self.TASK, "sess-a")

        lease.run_locked(conn, self.TASK, "sess-a", lambda sid: None)

        self.assertIsNotNone(self.row(), "lease, продлённый (не с нуля), "
                                        "не имеет права быть отпущенным")

    def test_refusal_defaults_to_sys_exit_and_does_not_run_body(self):
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", 999, "holder-host", store.now()))
        conn.commit()
        called = []

        with self.assertRaises(SystemExit) as ctx:
            lease.run_locked(conn, self.TASK, "sess-caller",
                             lambda sid: called.append(sid))

        self.assertIn("sess-holder", str(ctx.exception))
        self.assertEqual(called, [])

    def test_refusal_with_print_channel_prints_and_returns_none_without_body(self):
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", 999, "holder-host", store.now()))
        conn.commit()
        called = []
        result = {}

        def call():
            result["value"] = lease.run_locked(
                conn, self.TASK, "sess-caller", lambda sid: called.append(sid),
                on_refusal="print")

        out = capture(call)

        self.assertIsNone(result["value"])
        self.assertEqual(called, [])
        self.assertIn("sess-holder", out)

    def test_body_result_is_released_even_when_body_raises(self):
        conn = store.db()

        with self.assertRaises(ValueError):
            lease.run_locked(conn, self.TASK, "sess-a",
                             lambda sid: (_ for _ in ()).throw(ValueError))

        self.assertIsNone(self.row(), "тело упало — lease, взятый с нуля, "
                                      "всё равно обязан быть отпущен")

    def test_remote_parallel_lease_survives_body_exception(self):
        """Разрешённое тело может упасть, не меняя remote lease своей сессии.

        Ловит мутацию: продление только по PID переписывает remote строку
        даже при исключении тела; снятие предсуществующего lease в finally
        удаляет её вместо сохранения.
        """
        conn = store.db()
        store.insert_lease(conn, self.TASK, "sess-a", os.getpid(),
                           socket.gethostname() + "-remote", _ts_ago(5))
        store.update_lease_pgid(conn, self.TASK, 12345)
        before = dict(self.row())
        steps_before = [dict(s) for s in store.task_steps(conn, self.TASK)]
        body = mock.Mock(side_effect=ValueError("operation failed"))

        with self.assertRaisesRegex(ValueError, "operation failed"):
            lease.run_locked(conn, self.TASK, "sess-a", body, same_host_ok=True)

        body.assert_called_once_with("sess-a")
        self.assertEqual(dict(self.row()), before)
        self.assertEqual([dict(s) for s in store.task_steps(conn, self.TASK)],
                         steps_before)
        self.assertFalse(conn.in_transaction)


class ForeignLiveLeaseTest(TaskSeededTmpRootTest):
    """SPEC 01M1NEEYSP0QWPMXHG0BK591M7, требование 1: `foreign_live_lease`/
    `warn_foreign_live` в изоляции — сквозной путь через `pause`/`release`
    покрыт приёмочными тестами AC-1..AC-7."""

    def insert_lease(self, session_id: str, pid: int, hostname: str,
                     heartbeat_ts: str) -> None:
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, session_id, pid, hostname, heartbeat_ts))
        conn.commit()

    def steps(self):
        return store.task_steps(store.db(), self.TASK)

    def test_no_lease_returns_none(self):
        """Ловит мутацию: если `foreign_live_lease` перестанет возвращать
        `None` для задачи без строки lease вовсе (например, начнёт падать
        на `row["session_id"]` без проверки `row is None`), тест
        провалится на `AssertionError`, а не на исключении."""
        self.assertIsNone(
            lease.foreign_live_lease(store.db(), self.TASK, "sess-current"))

    def test_own_live_lease_returns_none(self):
        """Ловит мутацию: если проверка `row["session_id"] == session_id`
        будет убрана или инвертирована, функция начнёт возвращать строку
        СВОЕГО lease как «чужую» — тест провалится."""
        self.insert_lease("sess-current", os.getpid(), socket.gethostname(),
                          store.now())

        self.assertIsNone(
            lease.foreign_live_lease(store.db(), self.TASK, "sess-current"))

    def test_foreign_live_lease_returns_the_row(self):
        """Ловит мутацию: чужой lease на СВОЕМ host, свежий heartbeat,
        живой pid — если ветка `age > LEASE_STALE_AFTER_SEC` или проверка
        `_pid_alive` начнёт отказывать здесь ошибочно, `row` станет
        `None` вместо строки держателя."""
        self.insert_lease("sess-holder", os.getpid(), socket.gethostname(),
                          _ts_ago(5))

        row = lease.foreign_live_lease(store.db(), self.TASK, "sess-current")

        self.assertIsNotNone(row)
        self.assertEqual(row["session_id"], "sess-holder")

    def test_foreign_host_live_heartbeat_unaddressable_pid_returns_the_row(self):
        """Ловит мутацию R1-F1: чужой lease на ДРУГОМ host (типичный
        межхостовый случай, инцидент 02.09.2026 из SPEC «Контекст») с
        pid, заведомо мёртвым НА ЭТОЙ машине (`_dead_pid()`) — если код
        вернётся к безусловной проверке `_pid_alive` без сверки hostname,
        функция ошибочно вернёт `None` вместо строки держателя, хотя
        heartbeat свежий и lease реально жив на своём host."""
        self.insert_lease("sess-holder", _dead_pid(), "other-host",
                          _ts_ago(5))

        row = lease.foreign_live_lease(store.db(), self.TASK, "sess-current")

        self.assertIsNotNone(row)
        self.assertEqual(row["session_id"], "sess-holder")

    def test_foreign_stale_heartbeat_returns_none(self):
        """Ловит мутацию: если порог `config.LEASE_STALE_AFTER_SEC` в
        сравнении `age > ...` будет сдвинут или убран, протухший чужой
        lease начнёт ошибочно считаться живым."""
        stale_ts = _ts_ago(config.LEASE_STALE_AFTER_SEC + 1)
        self.insert_lease("sess-holder", os.getpid(), socket.gethostname(),
                          stale_ts)

        self.assertIsNone(
            lease.foreign_live_lease(store.db(), self.TASK, "sess-current"))

    def test_foreign_dead_pid_returns_none(self):
        """Ловит мутацию: чужой lease на СВОЕМ host с мёртвым pid — если
        сверка `row["hostname"] == socket.gethostname()` перед
        `_pid_alive` будет убрана или инвертирована, мёртвый держатель на
        своём же host начнёт ошибочно считаться живым."""
        self.insert_lease("sess-holder", _dead_pid(), socket.gethostname(),
                          _ts_ago(5))

        self.assertIsNone(
            lease.foreign_live_lease(store.db(), self.TASK, "sess-current"))

    def test_warn_foreign_live_prints_holder_and_heartbeat_age(self):
        """Ловит мутацию: если `warn_foreign_live` перестанет печатать
        `session_id` держателя или числовой возраст heartbeat, регекс
        `\\d+\\s*сек`/`assertIn` перестанут находить их в выводе."""
        self.insert_lease("sess-holder", os.getpid(), socket.gethostname(),
                          _ts_ago(5))

        output = capture(lease.warn_foreign_live, store.db(), self.TASK,
                         "sess-current")

        self.assertIn("sess-holder", output)
        self.assertRegex(output, r"\d+\s*сек")

    def test_warn_foreign_live_includes_role_and_step_when_known(self):
        """Ловит мутацию R1-F2: `T001` заведена в состоянии `in_dev`
        (`config.STATE_ROLE["in_dev"] == "developer"`) — если
        `warn_foreign_live` перестанет подмешивать `role=`/`step=` в
        вывод и журнал, когда `runner.step_role` резолвится не в `None`,
        `assertIn` ниже не найдут ни то, ни другое."""
        self.insert_lease("sess-holder", os.getpid(), socket.gethostname(),
                          _ts_ago(5))

        output = capture(lease.warn_foreign_live, store.db(), self.TASK,
                         "sess-current")

        self.assertIn("role=developer", output)
        self.assertIn("step=in_dev", output)
        self.assertIn("role=developer", self.steps()[0]["detail"])
        self.assertIn("step=in_dev", self.steps()[0]["detail"])

    def test_warn_foreign_live_journals_with_holder_session_id(self):
        """Ловит мутацию: если `store.journal` внутри `warn_foreign_live`
        перестанет вызываться, или вызовется с `session_id` ТЕКУЩЕЙ
        сессии вместо держателя, `new[0]["session_id"]` разойдётся с
        `"sess-holder"` (требование 3 — identity держателя, не
        текущей)."""
        self.insert_lease("sess-holder", os.getpid(), socket.gethostname(),
                          _ts_ago(5))

        capture(lease.warn_foreign_live, store.db(), self.TASK,
               "sess-current")

        new = self.steps()
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0]["session_id"], "sess-holder")
        self.assertIn("sess-holder", new[0]["detail"])

    def test_warn_own_live_lease_prints_nothing_and_does_not_journal(self):
        """Ловит мутацию: если `warn_foreign_live` перестанет полагаться
        на `foreign_live_lease` (например, начнёт печатать для ЛЮБОГО
        lease вне зависимости от identity), собственный живой lease
        текущей сессии начнёт ошибочно печататься и журналироваться —
        требование 2."""
        self.insert_lease("sess-current", os.getpid(), socket.gethostname(),
                          store.now())

        output = capture(lease.warn_foreign_live, store.db(), self.TASK,
                         "sess-current")

        self.assertEqual(output, "")
        self.assertEqual(self.steps(), [])

    def test_warn_no_lease_prints_nothing_and_does_not_journal(self):
        """Ловит мутацию: если `warn_foreign_live` перестанет проверять
        `foreign_live_lease is None` перед печатью/журналом, задача без
        lease вовсе начнёт ошибочно порождать вывод или запись."""
        output = capture(lease.warn_foreign_live, store.db(), self.TASK,
                         "sess-current")

        self.assertEqual(output, "")
        self.assertEqual(self.steps(), [])


class ConcurrentAcquireTest(TmpRootTest):
    """Ревью T044 (итерация 1), Замечание 1: read-then-write в `acquire()`
    (`lease_row` -> `insert_lease`/`update_lease`) должен быть атомарным
    под конкурентным доступом двух и более сессий к одной задаче — не
    только в однопоточных прогонах остальных тестов этого файла. Каждый
    поток открывает своё собственное подключение (`store.db()`), как и
    делают отдельные процессы CLI, — общий только файл БД."""

    TASK = "T001"
    THREADS = 8

    def setUp(self):
        super().setUp()
        capture(catalog.cmd_init)
        store.insert_task(store.db(), self.TASK, "Задача", "in_dev",
                          "task/t001-zadacha", config.DEFAULT_TARGET, 25.0)
        # Догоняет migrate()/seed_task_counters ПОСЛЕ вставки T001, пока
        # тест ещё однопоточный: без этого первый же `store.db()` каждого
        # потока ниже гонится за посевом task_counters.artel — отдельный,
        # не связанный с T044 дефект (check-then-insert без транзакции в
        # `store.seed_task_counters`), который иначе маскирует проверяемую
        # здесь гонку `lease.acquire()`.
        store.db()

    def _run_concurrently(self, session_ids):
        """Каждая сессия — своё подключение, как у реального CLI-процесса.
        sqlite3 запрещает использовать Connection не из того потока, где
        она создана, поэтому каждый поток открывает её сам — но ДО
        барьера, который синхронизирует только сам вызов `acquire()`.
        Иначе тест ловит не гонку `acquire()`, а несвязанную с T044 гонку
        на посев `task_counters` внутри `store.migrate()`, который зовёт
        каждый `store.db()` (эта гонка уже закрыта разово в `setUp()`,
        до которого сюда никакой поток не доходит)."""
        barrier = threading.Barrier(len(session_ids))
        results = [None] * len(session_ids)
        errors = []

        def worker(i, sid):
            try:
                conn = store.db()
                barrier.wait(timeout=5)
                results[i] = lease.acquire(conn, self.TASK, sid)
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i, sid))
                  for i, sid in enumerate(session_ids)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)
        return results, errors

    def test_concurrent_acquire_on_free_lease_exactly_one_wins(self):
        """Случай 1 из Замечания 1: гонка на INSERT при свободном lease —
        раньше вторая сессия получала необработанный
        `sqlite3.IntegrityError` вместо именованного отказа."""
        session_ids = [f"sess-{i}" for i in range(self.THREADS)]

        results, errors = self._run_concurrently(session_ids)

        self.assertEqual(errors, [], "acquire() не должна падать под гонкой")
        fresh_wins = [r for r in results if r[1]]
        refusals = [r for r in results if r[0] is not None]
        self.assertEqual(len(fresh_wins), 1, results)
        self.assertEqual(len(refusals), self.THREADS - 1, results)

    def test_concurrent_acquire_on_stale_lease_exactly_one_intercepts(self):
        """Случай 2 из Замечания 1: гонка на UPDATE протухшего чужого
        lease — раньше обе сессии молча считали лизинг своим и обе шли
        выполнять тело мутирующей команды параллельно."""
        conn = store.db()
        stale_ts = _ts_ago(config.LEASE_STALE_AFTER_SEC + 1)
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", 999, "holder-host", stale_ts))
        conn.commit()
        journalled_before = len(store.task_steps(store.db(), self.TASK))
        session_ids = [f"sess-{i}" for i in range(self.THREADS)]

        results, errors = self._run_concurrently(session_ids)

        self.assertEqual(errors, [], "acquire() не должна падать под гонкой")
        wins = [r for r in results if r[0] is None]
        self.assertEqual(len(wins), 1, results)
        row = store.lease_row(store.db(), self.TASK)
        self.assertIn(row["session_id"], session_ids)
        new_steps = store.task_steps(store.db(), self.TASK)[journalled_before:]
        intercept_steps = [s for s in new_steps if "lease" in s["action"]]
        self.assertEqual(len(intercept_steps), 1, new_steps)

    def test_concurrent_acquire_of_dead_pid_own_host_exactly_one_intercepts(self):
        """SPEC 01M290PS4ZXK1RCZ3PXQSXK0Y9, AC-6: гонка двух перехватчиков
        ОДНОГО и того же держателя с мёртвым pid на своём host (heartbeat
        ЕЩЁ СВЕЖИЙ, не протухший — новый путь перехвата, не старый «протух
        по возрасту») — успешен только один перехват, второй вызывающий
        получает именованный отказ, не создавая вторую запись журнала.
        Ловит мутацию: если новый путь перехвата (`dead_on_own_host`)
        выполнит `update_lease`/`journal` вне блокировки `BEGIN IMMEDIATE`
        или без сверки `pre_row`, конкурентный прогон даст больше одной
        записи «lease перехвачен» либо у второго вызывающего перехват
        тоже отрапортует успехом вместо именованного отказа."""
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", _dead_pid(), socket.gethostname(),
             _ts_ago(5)))
        conn.commit()
        journalled_before = len(store.task_steps(store.db(), self.TASK))
        session_ids = [f"sess-{i}" for i in range(self.THREADS)]

        results, errors = self._run_concurrently(session_ids)

        self.assertEqual(errors, [], "acquire() не должна падать под гонкой")
        wins = [r for r in results if r[0] is None]
        self.assertEqual(len(wins), 1, results)
        refusals = [r for r in results if r[0] is not None]
        self.assertEqual(len(refusals), self.THREADS - 1, results)
        for refusal, _ in refusals:
            self.assertTrue(any(sid in refusal for sid in session_ids),
                            refusal)
        row = store.lease_row(store.db(), self.TASK)
        self.assertIn(row["session_id"], session_ids)
        new_steps = store.task_steps(store.db(), self.TASK)[journalled_before:]
        intercept_steps = [s for s in new_steps if "lease" in s["action"]]
        self.assertEqual(len(intercept_steps), 1, new_steps)


if __name__ == "__main__":
    unittest.main()
