"""Юнит-тесты отбора циклов на коде старше пина
(`orchestrator/doctor/stale_cycles.py`, общий с `orchestrator/pin.py`;
SPEC 01M3Y75GCRESC2KDS9VPRJK4PS).

Свойства, не покрытые долгоживущим файлом задачи
(`tests/test_01m3y75gcresc2kds9vprjk4ps_stale_cycles.py`): чужая машина,
разбор местного времени `ps -o lstart=` и `doctor` без записи пина.
"""
import os
import subprocess
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from orchestrator import config, doctor, store
from tests.sandbox import TmpRootTest


class StaleCyclesSelectionTest(TmpRootTest):
    def setUp(self):
        super().setUp()
        self.conn = store.db()
        store.create_schema(self.conn)

    def test_lease_of_another_host_is_not_named(self):
        """Lease с живым pid (этого процесса), но с именем другой машины.

        Ловит мутацию: отбор не сверяет `hostname` lease с этой машиной —
        pid чужой машины проверяется на живость локально и цикл другой
        машины попадает в перечень с командами `stop`/`auto`.
        """
        store.insert_task(self.conn, "01AAAAAAAAAAAAAAAAAAAAAAAA", "t", "in_dev",
                          "task/x", config.DEFAULT_TARGET, 5.0)
        store.insert_lease(self.conn, "01AAAAAAAAAAAAAAAAAAAAAAAA", "s",
                           os.getpid(), "другая-машина.invalid", store.now())

        cycles = doctor.stale_cycles(
            self.conn, datetime.now(timezone.utc) + timedelta(days=1))

        self.assertEqual(cycles, [])

    def test_doctor_without_pin_record_does_not_warn(self):
        """В журнале нет ни одной записи «pin обновлён».

        Ловит мутацию: отсутствие момента пина читается как «пин сколь
        угодно новый» — `doctor` предупреждает о любом живом цикле.
        """
        with mock.patch.object(doctor, "stale_cycles",
                               return_value=[{"task_id": "X"}]) as selection:
            check = doctor.check_stale_cycles(self.conn)

        self.assertEqual(check.status, "ok")
        selection.assert_not_called()


class ProcessStartTimeTest(unittest.TestCase):
    def setUp(self):
        saved = os.environ.get("TZ")

        def restore():
            if saved is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = saved
            time.tzset()

        self.addCleanup(restore)
        os.environ["TZ"] = "Europe/Moscow"
        time.tzset()

    def test_lstart_is_local_time_converted_to_utc(self):
        """`ps -o lstart=` отвечает местным временем машины (UTC+3).

        Ловит мутацию: ответ `ps` читается как UTC (`replace(tzinfo=utc)`)
        — время старта сдвигается на часы, и цикл, загрузивший старый код,
        сравнивается с моментом пина неверно.
        """
        res = subprocess.CompletedProcess([], 0, " Fri Oct  2 15:07:45 2026\n", "")
        with mock.patch.object(doctor.subprocess, "run", return_value=res) as run:
            started = doctor.process_start_time(4242)

        self.assertEqual(started, datetime(2026, 10, 2, 12, 7, 45, tzinfo=timezone.utc))
        argv = run.call_args.args[0]
        self.assertEqual(argv[1:], ["-o", "lstart=", "-p", "4242"])
        self.assertEqual(run.call_args.kwargs["env"]["LC_ALL"], "C")


class CycleCommandTest(unittest.TestCase):
    def test_restart_line_is_built_by_cycle_hint(self):
        """Строка `auto` перечня собирается `cycle_hint.cycle_command`.

        Ловит мутацию: `stale_cycle_lines` снова собирает `artel.py auto`
        сам, мимо `cycle_hint` (подменённый `cycle_command` в строку не
        попадает), либо `cycle_command` теряет `--observation <ID>`
        наблюдения или подставляет его без наблюдения.
        """
        from orchestrator import cycle_hint
        obs = "obs-5f3a"
        self.assertEqual(cycle_hint.cycle_command("auto", "T1"), "artel.py auto T1")
        self.assertEqual(cycle_hint.cycle_command("auto", "T1", obs),
                         f"artel.py auto T1 --observation {obs}")
        cycle = {"task_id": "T1", "pid": 7, "started": None, "state": "in_dev",
                 "observation_args": (obs,)}
        with mock.patch.object(cycle_hint, "cycle_command",
                               return_value="<из cycle_hint>") as built:
            line, = doctor.stale_cycle_lines([cycle])
        built.assert_called_once_with("auto", "T1", obs)
        self.assertTrue(line.endswith("затем <из cycle_hint>"), line)

    def test_ac4_check_stale_cycles_takes_moment_from_last_pin_record(self):
        """Момент пина `doctor` — последняя по `id` запись «pin обновлён» либо «pin откатан».

        Группа: долгоживущий

        Каждый случай — своя база `sqlite3` в памяти с литеральной таблицей
        `steps`, `doctor.stale_cycles` подменён и возвращает пустой список.
        Случай 1: «pin обновлён» 1 декабря (id 1), «pin откатан» 2 декабря
        (id 2), «pin откатан» другой задачи 5 декабря (id 3) — отбор с
        моментом 2 декабря. Случай 2: только «pin откатан» 2 декабря —
        отбор с этим моментом, статус «ok». Случай 3: «pin откатан» 3
        декабря (id 1), затем «pin обновлён» 1 декабря (id 2) — момент 1
        декабря из записи id 2. Случай 4: записей нет — «ok», текст
        называет «pin обновлён» и «pin откатан», отбор не вызван.

        Ловит мутацию: проверка читает только «pin обновлён» — случай 1
        даёт 1 декабря, случай 2 не вызывает отбор; берётся первая запись
        вместо последней — случай 1 даёт 1 декабря, случай 3 — 3 декабря;
        порядок по метке вместо `id` — случай 3 даёт 3 декабря; снято
        условие на задачу журнала пина — случай 1 даёт 5 декабря; текст
        «ok» без записей не называет «pin откатан» — случай 4.
        """
        import sqlite3

        pin_task = config.PIN_UPDATE_JOURNAL_TASK_ID

        def check(records):
            conn = sqlite3.connect(":memory:")
            conn.row_factory = sqlite3.Row
            self.addCleanup(conn.close)
            conn.execute("CREATE TABLE steps (id INTEGER PRIMARY KEY, "
                         "task_id TEXT, actor TEXT, action TEXT, "
                         "detail TEXT, ts TEXT)")
            for row_id, task_id, action, ts in records:
                conn.execute(
                    "INSERT INTO steps (id, task_id, actor, action, detail, "
                    "ts) VALUES (?,?,?,?,?,?)",
                    (row_id, task_id, "operator", action, action, ts))
            conn.commit()
            moments = []

            def fake_stale_cycles(conn, pin_moment):
                moments.append(pin_moment)
                return []

            with mock.patch.object(doctor, "stale_cycles",
                                   side_effect=fake_stale_cycles):
                result = doctor.check_stale_cycles(conn)
            return result, moments

        # Случай 1: последняя запись пина — откат; чужая задача не в счёт.
        result, moments = check([
            (1, pin_task, "pin обновлён", "2026-12-01 10:00:00Z"),
            (2, pin_task, "pin откатан", "2026-12-02 10:00:00Z"),
            (3, "01BBBBBBBBBBBBBBBBBBBBBBBB", "pin откатан",
             "2026-12-05 10:00:00Z")])
        self.assertEqual(
            moments, [datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)],
            "случай 1")

        # Случай 2: только запись отката.
        result, moments = check([
            (1, pin_task, "pin откатан", "2026-12-02 10:00:00Z")])
        self.assertEqual(
            moments, [datetime(2026, 12, 2, 10, 0, 0, tzinfo=timezone.utc)],
            "случай 2")
        self.assertEqual(result.status, "ok", "случай 2")

        # Случай 3: порядок по id и порядок по метке расходятся.
        result, moments = check([
            (1, pin_task, "pin откатан", "2026-12-03 10:00:00Z"),
            (2, pin_task, "pin обновлён", "2026-12-01 10:00:00Z")])
        self.assertEqual(
            moments, [datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)],
            "случай 3")

        # Случай 4: записей пина нет.
        result, moments = check([])
        self.assertEqual(result.status, "ok", "случай 4")
        self.assertIn("pin обновлён", result.detail, "случай 4")
        self.assertIn("pin откатан", result.detail, "случай 4")
        self.assertEqual(moments, [], "случай 4")


if __name__ == "__main__":
    unittest.main()
