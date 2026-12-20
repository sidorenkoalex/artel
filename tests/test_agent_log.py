"""Тесты лога агента по ходу шага (см. tasks/T005/SPEC.md).

Процесс агента в основном фейковый: `subprocess.Popen` подменяется объектом
с итератором строк вместо stdout — так проверяется и построчность записи, и
то, что `cmd_run` не теряет вывод. Связка «настоящий пайп + поток» отдельно
проверена на реальном подпроцессе (RealSubprocessPumpTest).

НЕОСЛАБЛЯЕМЫЕ ТЕСТЫ (ADR-0002, принцип целостности): кодируют инвариант
«журнал шагов пишется всегда» — запуск, исход, лог и сбой перекачки
попадают в журнал, а не в тишину (README «Инварианты» 5,
docs/design.md §6, §7). Ослабить, заскипать или удалить их может только
Оператор отдельным ADR; перечень «инвариант → тест → откуда» —
docs/invariants.md.
"""
import io
import platform
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import (agent_log, artifact_branch, catalog, config,  # noqa: E402
                          gitcmd,
                          providers, runner, spend, store)
from tests.sandbox import (DeveloperBriefTmpRootTest as TmpRootTest,  # noqa: E402
                           FakeProc, FakeStream, capture_new_task_id, event,
                           fake_git, sync_spec_from_worktree)


def assistant_event(*blocks) -> str:
    return event(type="assistant", message={"role": "assistant", "content": list(blocks)})


class BlockingStream(FakeStream):
    """Пайп, из которого EOF не приходит: его write-конец держит чужой процесс."""

    def __init__(self):
        super().__init__([])
        self.released = threading.Event()

    def __next__(self) -> str:
        self.released.wait(timeout=30)
        raise StopIteration


class BrokenPipeStream(FakeStream):
    """Пайп, обрывающийся посреди чтения: после заготовленных строк — `OSError`
    вместо чистого `StopIteration` (tasks/T040, AC-2)."""

    def __next__(self) -> str:
        try:
            return next(self.lines)
        except StopIteration:
            raise OSError("обрыв stdout-пайпа шага") from None


class EnvironmentFingerprintTest(unittest.TestCase):
    """SPEC T101, требования 1-3 — сборщик fingerprint окружения шага:
    версия/путь интерпретатора Python, версии git и claude CLI, кэш на
    процесс, устойчивость к недоступному инструменту/таймауту.

    Кэш модуля сбрасывается вокруг каждого теста: без этого более ранний
    тест того же процесса (или сама реализация задачи, зовущая функцию
    из `runner.py`/`fsm_advance.py`) навсегда зафиксировал бы значение
    для всех последующих проверок в этом файле."""

    def setUp(self):
        agent_log._environment_fingerprint_cache = None
        self.addCleanup(setattr, agent_log, "_environment_fingerprint_cache", None)

    def test_available_tools_report_python_git_and_claude_versions(self):
        def fake_run(cmd, **kw):
            if cmd[0] == "git":
                return subprocess.CompletedProcess(cmd, 0, "git version 2.43.0\n", "")
            return subprocess.CompletedProcess(
                cmd, 0, f"{config.CLI_VERSION_PIN} (Claude Code)\n", "")

        with mock.patch.object(agent_log.subprocess, "run", side_effect=fake_run):
            fingerprint = agent_log.environment_fingerprint()

        self.assertIn(sys.executable, fingerprint)
        self.assertIn(platform.python_version(), fingerprint)
        self.assertIn("2.43.0", fingerprint)
        self.assertIn(config.CLI_VERSION_PIN, fingerprint)

    def test_missing_binary_is_recorded_as_a_field_level_failure(self):
        with mock.patch.object(agent_log.subprocess, "run",
                               side_effect=FileNotFoundError("git не найден")):
            fingerprint = agent_log.environment_fingerprint()

        self.assertIn("недоступно:", fingerprint)
        self.assertIn(platform.python_version(), fingerprint,
                      "сбой снятия одного поля не должен ронять остальные")

    def test_timeout_is_recorded_without_raising_and_the_call_uses_a_short_timeout(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(kw.get("timeout"))
            raise subprocess.TimeoutExpired(cmd=cmd, timeout=kw.get("timeout"))

        with mock.patch.object(agent_log.subprocess, "run", side_effect=fake_run):
            fingerprint = agent_log.environment_fingerprint()

        self.assertIn("недоступно:", fingerprint)
        self.assertEqual(len(calls), 2, "по одному вызову на git и claude")
        for timeout in calls:
            self.assertIsNotNone(timeout, "иначе сценарий таймаута завис бы навечно")
            self.assertGreater(timeout, 0)
            self.assertLessEqual(timeout, 10, "таймаут обязан быть «единиц секунд»")

    def test_the_record_names_whose_environment_it_describes(self):
        """SPEC 01M3H3K73XBMJMD0EPXZX6HYY9, требование 4: запись говорит
        словами, что описывает окружение ПУЛЬТА, — и говорит это последним
        полем, не тронув первое.

        Ловит мутацию: пометка снята (Оператор снова читает `python=3.13.12`
        как «вот что видит шаг» — ровно то заблуждение, из которого выросла
        задача о паритете шага Codex) либо дописана В НАЧАЛО записи или
        внутрь python-поля, и читатели первого поля — залоченная планка
        01M1SHK3MD4ZF9NYXSCT67J8AP и соседние тесты этого класса — краснеют.
        """
        with mock.patch.object(agent_log.subprocess, "run",
                               side_effect=lambda cmd, **kw:
                               subprocess.CompletedProcess(cmd, 0, "v1\n", "")):
            fingerprint = agent_log.environment_fingerprint()

        self.assertTrue(fingerprint.endswith(agent_log.ENV_FINGERPRINT_SUBJECT),
                        fingerprint)
        self.assertIn("пульт", agent_log.ENV_FINGERPRINT_SUBJECT.lower())
        self.assertRegex(fingerprint.split(", ")[0],
                         r"^python=[^\s(]+ \([^)]+\)$")

    def test_result_is_cached_and_external_calls_are_not_repeated(self):
        call_count = 0

        def fake_run(cmd, **kw):
            nonlocal call_count
            call_count += 1
            return subprocess.CompletedProcess(cmd, 0, "v1\n", "")

        with mock.patch.object(agent_log.subprocess, "run", side_effect=fake_run):
            first = agent_log.environment_fingerprint()
            second = agent_log.environment_fingerprint()

        self.assertEqual(first, second)
        self.assertEqual(call_count, 2,
                         "второе обращение не должно повторять subprocess-вызовы")


class NewAgentLogTest(TmpRootTest):
    def test_first_run_gets_number_one(self):
        path = agent_log.new_agent_log("T005", "developer")

        self.assertEqual(path.name, "T005-developer-1.log")
        self.assertTrue(path.exists(), "файл создаётся сразу — для tail -f")

    def test_second_run_increments_and_keeps_old(self):
        first = agent_log.new_agent_log("T005", "developer")
        first.write_text("прогон 1\n", encoding="utf-8")

        second = agent_log.new_agent_log("T005", "developer")

        self.assertEqual(second.name, "T005-developer-2.log")
        self.assertEqual(first.read_text(encoding="utf-8"), "прогон 1\n")

    def test_numbering_is_per_role_and_task(self):
        agent_log.new_agent_log("T005", "developer")

        self.assertEqual(agent_log.new_agent_log("T005", "reviewer").name,
                         "T005-reviewer-1.log")
        self.assertEqual(agent_log.new_agent_log("T006", "developer").name,
                         "T006-developer-1.log")

    def test_alien_files_do_not_break_numbering(self):
        config.LOGS.mkdir(parents=True)
        (config.LOGS / "T005-developer-хвост.log").touch()

        self.assertEqual(agent_log.new_agent_log("T005", "developer").name,
                         "T005-developer-1.log")


class RenderAgentLineTest(unittest.TestCase):
    """Событие stream-json → строка Оператору: видно, что агент делает."""

    def test_assistant_text_is_shown_as_is(self):
        line = agent_log.render_agent_line(
            assistant_event({"type": "text", "text": "Начинаю с SPEC."}))

        self.assertEqual(line, "Начинаю с SPEC.\n")

    def test_tool_use_shows_tool_and_command(self):
        line = agent_log.render_agent_line(assistant_event(
            {"type": "tool_use", "name": "Bash",
             "input": {"command": "python3 -m unittest discover -s tests"}}))

        self.assertEqual(line, "· Bash python3 -m unittest discover -s tests\n")

    def test_tool_use_shows_file_path_when_there_is_no_command(self):
        line = agent_log.render_agent_line(assistant_event(
            {"type": "tool_use", "name": "Edit",
             "input": {"file_path": "orchestrator/artel.py"}}))

        self.assertEqual(line, "· Edit orchestrator/artel.py\n")

    def test_multiline_command_stays_one_line(self):
        line = agent_log.render_agent_line(assistant_event(
            {"type": "tool_use", "name": "Bash",
             "input": {"command": "git add -A\ngit commit -m 'T005'"}}))

        self.assertEqual(line, "· Bash git add -A git commit -m 'T005'\n")
        self.assertEqual(line.count("\n"), 1)

    def test_service_events_are_dropped(self):
        for raw in (event(type="system", subtype="init", cwd="/tmp"),
                    event(type="system", subtype="hook_started"),
                    event(type="rate_limit_event", rate_limit_info={}),
                    event(type="user", message={"role": "user", "content": [
                        {"type": "tool_result", "content": "простыня вывода"}]}),
                    event(type="result", subtype="success", is_error=False,
                          result="готово", total_cost_usd=0.42)):
            with self.subTest(raw=raw[:40]):
                self.assertEqual(agent_log.render_agent_line(raw), "")

    def test_failed_result_is_shown(self):
        line = agent_log.render_agent_line(
            event(type="result", subtype="error_during_execution",
                  is_error=True, result="лимит контекста"))

        self.assertIn("лимит контекста", line)
        self.assertTrue(line.endswith("\n"))

    def test_non_json_passes_through_unchanged(self):
        for raw in ("Traceback (most recent call last):\n", "  простой stderr\n"):
            with self.subTest(raw=raw):
                self.assertEqual(agent_log.render_agent_line(raw), raw)

    def test_broken_json_passes_through_unchanged(self):
        raw = '{"type":"assistant","message":\n'

        self.assertEqual(agent_log.render_agent_line(raw), raw)


class StreamToLogTest(TmpRootTest):
    def setUp(self):
        super().setUp()
        self.log = agent_log.new_agent_log("T005", "developer")

    def test_line_is_written_before_stream_ends(self):
        seen = []

        def agent_output():
            yield "первая\n"
            # процесс ещё жив — строка уже обязана быть в файле
            seen.append(self.log.read_text(encoding="utf-8"))
            yield "вторая\n"

        self.capture(agent_log.stream_to_log, agent_output(), self.log)

        self.assertEqual(seen, ["первая\n"])
        self.assertEqual(self.log.read_text(encoding="utf-8"),
                         "первая\nвторая\n")

    def test_output_also_goes_to_console(self):
        out = self.capture(agent_log.stream_to_log, iter(["раз\n", "два\n"]), self.log)

        self.assertEqual(out, "раз\nдва\n")

    def test_appends_to_existing_file(self):
        self.log.write_text("хвост прошлого чтения\n", encoding="utf-8")

        self.capture(agent_log.stream_to_log, iter(["новая\n"]), self.log)

        self.assertEqual(self.log.read_text(encoding="utf-8"),
                         "хвост прошлого чтения\nновая\n")

    def test_stream_json_events_land_rendered(self):
        stream = iter([
            event(type="system", subtype="init"),
            assistant_event({"type": "text", "text": "Читаю SPEC."}),
            assistant_event({"type": "tool_use", "name": "Read",
                             "input": {"file_path": "tasks/T005/SPEC.md"}}),
        ])

        out = self.capture(agent_log.stream_to_log, stream, self.log)

        self.assertEqual(out, "Читаю SPEC.\n· Read tasks/T005/SPEC.md\n")
        self.assertEqual(self.log.read_text(encoding="utf-8"), out)


class OutputPumpTest(TmpRootTest):
    def test_ac1_write_failure_drains_events_and_keeps_first_error(self):
        """Отказ открытого файла не лишает насос хвоста событий.

        Группа: долгоживущий
        Связка: открытый файл — OutputPump — EOF, события, консоль.
        Два входа различают отказ первой записи с итогом и второй с usage.
        Ловит мутацию: выход на ошибке теряет EOF, консоль и поздний итог;
        повтор обработки удваивает доставку и токены, повтор записи меняет
        список обращений, а ошибка close подменяет первую ошибку в error.
        """
        from orchestrator.providers.base import RunResult, StreamEvent

        class ObservedStream(FakeStream):
            def __init__(self, lines):
                super().__init__(lines)
                self.eof = False

            def __next__(self):
                try:
                    return super().__next__()
                except StopIteration:
                    self.eof = True
                    raise

        class OpenedLog:
            def __init__(self, fail_at, close_error):
                self.fail_at = fail_at
                self.close_error = close_error
                self.calls = []
                self.written = []
                self.closed = 0
                self.error = OSError("write-first")

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.close()

            def write(self, text):
                self.calls.append(text)
                if len(self.calls) == self.fail_at:
                    raise self.error
                self.written.append(text)
                return len(text)

            def close(self):
                self.closed += 1
                if self.close_error:
                    raise OSError("close-second")

        # Первая и промежуточная запись; ненулевой usage второй строки
        # делает повтор обработки отказавшей строки наблюдаемым.
        for fail_at, with_result, close_error in [(1, True, False), (2, False, True)]:
            with self.subTest(fail_at=fail_at, with_result=with_result):
                events = [
                    StreamEvent("один\n", None, (), (), {"input": 2}, None),
                    StreamEvent("два\n", None, (), (), {"input": 3, "output": 5}, None),
                    StreamEvent("три\n", None, (), (), None, None),
                    StreamEvent("четыре\n", None, (), (), {"output": 13}, None),
                    StreamEvent("", None, (), (), {"input": 7}, None),
                    StreamEvent("", None, (), (), {"input": 11, "cache_read": 17}, None),
                ]
                if with_result:
                    events.append(StreamEvent(
                        "", None, (), (), None,
                        RunResult({"input": 23, "output": 19}, 0.37, False, "готово")))
                raw = ["first\n", "second\n", "third\n", "fourth\n", "usage-a\n", "usage-b\n"]
                if with_result:
                    raw.append("result\n")
                provider = mock.Mock()
                provider.parse_output_line.side_effect = dict(zip(raw, events)).__getitem__
                stream = ObservedStream(raw)
                log = OpenedLog(fail_at, close_error)
                pump = agent_log.OutputPump(stream, self.root / "write-failure.log", provider)
                console = io.StringIO()
                with mock.patch.object(agent_log, "open", return_value=log, create=True), \
                        mock.patch.object(pump, "catch_event", wraps=pump.catch_event) as sink, \
                        redirect_stdout(console):
                    pump.start()
                    pump.join(5)

                self.assertFalse(pump.is_alive())
                self.assertTrue(stream.eof, "после отказа записи требуется EOF")
                self.assertEqual(provider.parse_output_line.call_args_list,
                                 [mock.call(line) for line in raw])
                self.assertEqual(sink.call_args_list, [mock.call(item) for item in events])
                self.assertEqual(console.getvalue(), "один\nдва\nтри\nчетыре\n")
                self.assertEqual(log.calls, ["один\n", "два\n"][:fail_at])
                self.assertEqual(log.written, ["один\n"][:fail_at - 1])
                self.assertEqual(log.closed, 1)
                self.assertIs(pump.error, log.error)
                self.assertTrue(pump.saw_usage_event)
                self.assertEqual(pump.partial_tokens,
                                 {"input": 23, "output": 18, "cache_read": 17})
                if with_result:
                    self.assertEqual(pump.cost, {"usd": 0.37, "tokens": 42,
                                                "tokens_by_type": {"input": 23, "output": 19}})
                else:
                    self.assertIsNone(pump.cost)

    def test_pump_is_daemon(self):
        """Не-демон не дал бы интерпретатору выйти, если EOF не пришёл."""
        pump = agent_log.OutputPump(iter([]), agent_log.new_agent_log("T005", "developer"))

        self.assertTrue(pump.daemon)

    def test_log_failure_is_kept_and_console_survives(self):
        unreachable = config.LOGS / "нет-такого-каталога" / "шаг.log"
        pump = agent_log.OutputPump(iter(["агент жив\n"]), unreachable)

        buf = io.StringIO()
        with redirect_stdout(buf):
            pump.start()
            pump.join(5)

        self.assertIsInstance(pump.error, OSError)
        self.assertEqual(buf.getvalue(), "агент жив\n",
                         "пайп дочитывается в консоль даже без лога")

    def test_clean_run_leaves_no_error(self):
        log = agent_log.new_agent_log("T005", "developer")
        pump = agent_log.OutputPump(iter(["готово\n"]), log)

        with redirect_stdout(io.StringIO()):
            pump.start()
            pump.join(5)

        self.assertIsNone(pump.error)
        self.assertEqual(log.read_text(encoding="utf-8"), "готово\n")

    def test_partial_tokens_survive_a_broken_pipe(self):
        """tasks/T040, AC-2: usage-события до обрыва пайпа не теряются —
        читать их после обрыва больше неоткуда. Ловит мутацию: несколько
        видов токена (`input`/`output`) схлопываются в одну сумму вместо
        разбивки по видам (01M1PP0VYRT55WN8GGVG66X89Y, требование 2).

        Имена видов — ОБЩИЕ (`models.PRICE_KINDS`, SPEC
        01M31ZHSA6HMH40C2JTDPQJQNZ требование 1): счётчики своего CLI
        провайдер переводит в них при разборе строки, и накопленная
        разбивка тарифицируется каталогом без переводчика посередине."""
        log = agent_log.new_agent_log("T005", "developer")
        stream = BrokenPipeStream([
            event(type="assistant",
                 message={"role": "assistant", "content": [],
                         "usage": {"input_tokens": 30, "output_tokens": 12}}),
        ])
        pump = agent_log.OutputPump(stream, log)

        with redirect_stdout(io.StringIO()):
            pump.start()
            pump.join(5)

        self.assertIsInstance(pump.error, OSError)
        self.assertEqual(pump.partial_tokens, {"input": 30, "output": 12})
        self.assertTrue(pump.saw_usage_event)

    def test_no_usage_events_leaves_partial_tokens_at_zero(self):
        """Ловит мутацию: `partial_tokens` остаётся плоским `0`, а не
        пустым словарём, при отсутствии usage-событий — ломает `.get()`
        вызывающего кода (01M1PP0VYRT55WN8GGVG66X89Y, требование 2)."""
        pump = agent_log.OutputPump(iter(["просто вывод\n"]),
                                    agent_log.new_agent_log("T005", "developer"))

        with redirect_stdout(io.StringIO()):
            pump.start()
            pump.join(5)

        self.assertEqual(pump.partial_tokens, {})
        self.assertFalse(pump.saw_usage_event)

    def test_friction_is_computed_from_the_raw_stream_not_the_rendered_log(self):
        """Ответ Оператора 01.09 (tasks/T095/ANSWER-1.md): персистентный
        лог несёт только рендер (`render_agent_line`) — сигналов ТЗ в нём
        нет. `pump.friction` обязана увидеть повторный `Read` по сырому
        потоку живьём, даже когда пост-фактум разбор того же файла лога
        честно даёт 0.0 (тот самый дефект, который чинит T095)."""
        log = agent_log.new_agent_log("T005", "developer")
        stream = iter([
            assistant_event({"type": "tool_use", "id": "t1", "name": "Read",
                            "input": {"file_path": "a.py"}}),
            assistant_event({"type": "tool_use", "id": "t2", "name": "Read",
                            "input": {"file_path": "a.py"}}),
        ])
        pump = agent_log.OutputPump(stream, log)

        with redirect_stdout(io.StringIO()):
            pump.start()
            pump.join(5)

        self.assertEqual(agent_log.step_friction(log), 0.0,
                         "лог на диске — рендер, а не сырой поток")
        self.assertEqual(pump.friction, 0.5,
                         "трение вживую обязано увидеть повтор Read")

    def test_friction_defaults_to_zero_without_a_single_tool_call(self):
        pump = agent_log.OutputPump(iter(["просто вывод\n"]),
                                    agent_log.new_agent_log("T005", "developer"))

        with redirect_stdout(io.StringIO()):
            pump.start()
            pump.join(5)

        self.assertEqual(pump.friction, 0.0)


class RealSubprocessPumpTest(TmpRootTest):
    """Настоящий пайп и настоящий поток: фейки эту связку не проверяют."""

    def test_first_line_lands_in_log_while_process_is_alive(self):
        log = agent_log.new_agent_log("T005", "developer")
        proc = subprocess.Popen(
            [sys.executable, "-c",
             "import time; print('step-1', flush=True); time.sleep(30)"],
            text=True, bufsize=1,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        self.addCleanup(proc.stdout.close)
        self.addCleanup(proc.wait)
        self.addCleanup(proc.kill)

        with redirect_stdout(io.StringIO()):
            pump = agent_log.OutputPump(proc.stdout, log)
            pump.start()
            deadline = time.monotonic() + 10
            while not log.read_text(encoding="utf-8").endswith("\n"):
                if time.monotonic() > deadline:
                    break
                time.sleep(0.02)
            written = log.read_text(encoding="utf-8")
            still_running = proc.poll() is None
            proc.kill()
            pump.join(5)

        self.assertEqual(written, "step-1\n")
        self.assertTrue(still_running,
                        "строка обязана лечь в файл, пока процесс ещё работает")


class CmdRunLoggingTest(TmpRootTest):
    def test_ac2_write_failure_accounts_late_result_or_usage_once(self):
        """Успешная попытка сохраняет поздние деньги при неполном логе.

        Группа: долгоживущий
        Связка: cmd_run в in_dev — OutputPump — журнал и изолированная БД.
        Каждый вход создаёт PLAN при запуске имитатора; журнал и сумма
        сравниваются относительно начала этого входа. close_pump и обе
        ветви учёта работают штатно, файл открывается успешно.
        Ловит мутацию: остановка чтения теряет итог или поздние usage,
        меняя единственное списание; повтор доставки завышает сумму;
        подавление ошибки убирает INCOMPLETE, замена ошибкой close меняет
        диагностику, незавершённая перекачка оставляет stdout незакрытым.
        """
        from tests.sandbox import patch_sleep

        class ObservedStream(FakeStream):
            def __init__(self, lines):
                super().__init__(lines)
                self.eof = False
                self.close_after_eof = []

            def __next__(self):
                try:
                    return super().__next__()
                except StopIteration:
                    self.eof = True
                    raise

            def close(self):
                self.close_after_eof.append(self.eof)
                super().close()

        class OpenedLog:
            def __init__(self, fail_at, close_error):
                self.fail_at = fail_at
                self.close_error = close_error
                self.calls = []
                self.closed = 0

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.close()

            def write(self, text):
                self.calls.append(text)
                if len(self.calls) == self.fail_at:
                    raise OSError("write-first")
                return len(text)

            def close(self):
                self.closed += 1
                if self.close_error:
                    raise OSError("close-second")

        self.use_role_map()
        self.use_catalog_fixture()
        conn = store.db()
        # Итог 0.37 отличим от тарифа полного usage и далеко от бюджета.
        for fail_at, with_result, close_error in [(1, True, False), (2, False, True)]:
            with self.subTest(fail_at=fail_at, with_result=with_result):
                before_steps = len(store.task_steps(conn, self.TASK))
                before_spent = store.get_task(conn, self.TASK)["spent_usd"]
                lines = [
                    event(type="assistant", message={"role": "assistant",
                          "content": [{"type": "text", "text": "один"}],
                          "usage": {"input_tokens": 2000}}),
                    event(type="assistant", message={"role": "assistant",
                          "content": [{"type": "text", "text": "два"}],
                          "usage": {"input_tokens": 3000, "output_tokens": 500}}),
                    "три\n", "четыре\n",
                    event(type="assistant", message={"role": "assistant", "content": [],
                          "usage": {"input_tokens": 7000, "output_tokens": 1100}}),
                    event(type="assistant", message={"role": "assistant", "content": [],
                          "usage": {"input_tokens": 11000, "cache_read_input_tokens": 1700}}),
                ]
                if with_result:
                    lines.append(event(type="result", total_cost_usd=0.37, is_error=False,
                                       usage={"input_tokens": 23000, "output_tokens": 1900}))
                stream = ObservedStream(lines)
                proc = FakeProc([], 0)
                log = OpenedLog(fail_at, close_error)
                total_usage = {"input": 23000, "output": 1600, "cache_read": 1700}
                fallback = spend.partial_cost_usd(
                    "developer", total_usage, store.get_task(conn, self.TASK))
                self.assertIsNotNone(fallback)
                self.assertNotEqual(fallback, 0.37)
                expected = 0.37 if with_result else fallback
                self.assertLess(before_spent + expected,
                                store.get_task(conn, self.TASK)["budget_usd"])

                def spawn(*args, **kwargs):
                    docs = self.root / ".artel" / "projects" / config.DEFAULT_TARGET / "tasks" / self.TASK
                    docs.mkdir(parents=True, exist_ok=True)
                    (docs / "PLAN.md").write_text("маркер\n", encoding="utf-8")
                    return proc

                with mock.patch.object(proc, "stdout", stream), \
                        mock.patch.object(agent_log, "open", return_value=log, create=True), \
                        mock.patch.object(runner, "spawn_agent", side_effect=spawn) as started, \
                        patch_sleep(runner, lambda _: None):
                    out = self.capture(runner.cmd_run, self.TASK)

                self.assertTrue(stream.eof, "поздние события должны быть дочитаны")
                self.assertTrue(stream.closed)
                self.assertEqual(stream.close_after_eof, [True])
                self.assertEqual(log.closed, 1)
                self.assertEqual(len(log.calls), fail_at)
                self.assertEqual(started.call_count, 1)
                steps = store.task_steps(conn, self.TASK)[before_steps:]
                incomplete = [r for r in steps if r["action"] == "agent log INCOMPLETE"]
                self.assertEqual(len(incomplete), 1)
                self.assertIn("write-first", incomplete[0]["detail"])
                self.assertNotIn("close-second", incomplete[0]["detail"])
                self.assertIn("лог не записан: write-first", out)
                self.assertNotIn("перекачка не завершилась", out)
                self.assertNotIn("таймаут шага", out)
                costs = [r for r in steps if r["action"].startswith("agent cost ")]
                self.assertEqual([r["action"] for r in costs],
                                 ["agent cost KNOWN" if with_result else "agent cost PARTIAL"])
                self.assertAlmostEqual(store.get_task(conn, self.TASK)["spent_usd"] - before_spent,
                                       expected)
                finished = [r for r in steps if r["action"] == "agent run finished"]
                self.assertEqual(len(finished), 1)
                self.assertIn("rc=0", finished[0]["detail"])

    def setUp(self):
        super().setUp()
        # ДО `cmd_new` (SPEC T048) — сам заводит ветку/worktree через
        # `gitcmd`, без фейка ушёл бы в реальный репозиторий пульта.
        patcher = mock.patch.object(gitcmd, "git", fake_git)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.capture(catalog.cmd_init)
        # `cmd_new` возвращает id ULID (SPEC T094, требование 2), больше не
        # предсказуемый "T001" — забираем реальный через
        # `capture_new_task_id`, а не `self.capture` (та отбрасывает возврат).
        _, self.TASK = capture_new_task_id(catalog.cmd_new, "Лог агента")
        sync_spec_from_worktree(self.TASK)
        conn = store.db()
        conn.execute("UPDATE tasks SET state='in_dev' WHERE id=?", (self.TASK,))
        conn.commit()
        kc_patcher = mock.patch.object(runner.keychain, "token",
                                       lambda slot: "tok-test")
        kc_patcher.start()
        self.addCleanup(kc_patcher.stop)
        pf_patcher = mock.patch(
            "orchestrator.doctor.preflight_checks",
            lambda role, target: [])
        pf_patcher.start()
        self.addCleanup(pf_patcher.stop)
        # Обязательный артефакт роли этого состояния (SPEC
        # 01M1RQ12JVHE3PQYDFV1XPSTQ3, требование 3) — без него на диске
        # рабочего каталога роли успешная попытка (rc=0) честно ретраится
        # вместо одного тихого успеха, которого ждёт этот класс (все тесты
        # здесь — про лог/журнал шага, не про факт отказа без артефакта).
        # Класс держит один и тот же state='in_dev' на всём протяжении —
        # сидирование один раз в setUp достаточно.
        tdir = artifact_branch.docs_dir(self.TASK, config.DEFAULT_TARGET)
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "PLAN.md").write_text("маркер\n", encoding="utf-8")

    def run_agent(self, lines, returncode: int = 0):
        with mock.patch.object(runner, "spawn_agent") as popen:
            popen.return_value = FakeProc(lines, returncode)
            return self.capture(runner.cmd_run, self.TASK)

    def journal_details(self, action: str) -> list[str]:
        return [r["detail"] for r in store.db().execute(
            "SELECT detail FROM steps WHERE task_id=? AND action=? ORDER BY id",
            (self.TASK, action))]

    def log_file(self, n: int) -> Path:
        return config.LOGS / f"{self.TASK}-developer-{n}.log"

    def test_agent_output_lands_in_log_file(self):
        self.run_agent(["шаг 1\n", "шаг 2\n"])

        self.assertEqual(self.log_file(1).read_text(encoding="utf-8"),
                         "шаг 1\nшаг 2\n")

    def test_agent_output_still_printed(self):
        out = self.run_agent(["шаг 1\n"])

        self.assertIn("шаг 1\n", out)
        self.assertIn("developer завершил (rc=0)", out)

    def test_log_path_printed_at_start(self):
        out = self.run_agent(["шаг 1\n"])

        self.assertIn(str(self.log_file(1)), out.splitlines()[0])

    def test_log_path_journaled_at_start(self):
        self.run_agent(["шаг 1\n"])

        details = self.journal_details("agent run started")
        self.assertEqual(len(details), 1)
        self.assertIn(str(self.log_file(1)), details[0])

    def test_environment_fingerprint_is_journaled_on_start_and_finish(self):
        """SPEC T101, требования 1, 4а/AC-4 — fingerprint в обоих
        журнальных событиях агентного шага, значением ОДНОГО и того же
        сбора (AC-6 проверяется отдельно — здесь только присутствие)."""
        def fake_run(cmd, **kw):
            # Только `--version`: `check_ignore` (SPEC 01M1RQ12JVHE3PQYDFV1XPSTQ3,
            # PLAN.md маркер в setUp теперь даёт автокоммиту что переносить)
            # тоже зовёт `subprocess.run` с командой `git ...` — ей нужен
            # настоящий `self.git_spy` (байты, не текстовая версия).
            if cmd[:2] == ["git", "--version"]:
                return subprocess.CompletedProcess(cmd, 0, "git version 9.9.9\n", "")
            if cmd[:2] == ["claude", "--version"]:
                return subprocess.CompletedProcess(
                    cmd, 0, f"{config.CLI_VERSION_PIN} (Claude Code)\n", "")
            return self.git_spy(cmd, **kw)

        agent_log._environment_fingerprint_cache = None
        self.addCleanup(setattr, agent_log, "_environment_fingerprint_cache", None)
        with mock.patch.object(agent_log.subprocess, "run", side_effect=fake_run):
            self.run_agent(["шаг 1\n"])

        started = self.journal_details("agent run started")
        finished = self.journal_details("agent run finished")
        self.assertEqual(len(started), 1)
        self.assertEqual(len(finished), 1)
        for detail in (started[0], finished[0]):
            self.assertIn("9.9.9", detail)
            self.assertIn(config.CLI_VERSION_PIN, detail)

    def test_missing_git_during_fingerprint_does_not_change_the_step_outcome(self):
        """SPEC T101, требование 2/AC-3 — сбой снятия fingerprint (бинарь
        не найден) не меняет исход шага: тот же rc=0, то же завершение."""
        agent_log._environment_fingerprint_cache = None
        self.addCleanup(setattr, agent_log, "_environment_fingerprint_cache", None)
        with mock.patch.object(agent_log.subprocess, "run",
                               side_effect=FileNotFoundError("git не найден")):
            out = self.run_agent(["шаг 1\n"])

        self.assertIn("developer завершил (rc=0)", out)
        finished = self.journal_details("agent run finished")
        self.assertEqual(len(finished), 1)
        self.assertIn("rc=0", finished[0])
        self.assertIn("недоступно:", finished[0])
        self.assertEqual(self.journal_details("agent run FAILED"), [])

    def test_second_run_writes_new_file(self):
        self.run_agent(["прогон 1\n"])
        self.run_agent(["прогон 2\n"])

        self.assertEqual(self.log_file(1).read_text(encoding="utf-8"), "прогон 1\n")
        self.assertEqual(self.log_file(2).read_text(encoding="utf-8"), "прогон 2\n")

    def test_stderr_merged_into_the_same_file(self):
        with mock.patch.object(runner, "spawn_agent") as popen:
            popen.return_value = FakeProc([])
            self.capture(runner.cmd_run, self.TASK)

        kwargs = popen.call_args.kwargs
        self.assertEqual(kwargs["stdout"], runner.subprocess.PIPE)
        self.assertEqual(kwargs["stderr"], runner.subprocess.STDOUT)

    def test_agent_started_in_streaming_mode(self):
        """Без stream-json строки приходят одним куском в конце — см. PLAN.md."""
        with mock.patch.object(runner, "spawn_agent") as popen:
            popen.return_value = FakeProc([])
            self.capture(runner.cmd_run, self.TASK)

        argv = popen.call_args.args[0]
        self.assertIn("--output-format", argv)
        self.assertEqual(argv[argv.index("--output-format") + 1], "stream-json")
        self.assertIn("--verbose", argv, "без него CLI выходит с rc=1")

    def test_pipe_closed_after_pump_finished(self):
        with mock.patch.object(runner, "spawn_agent") as popen:
            proc = FakeProc(["шаг 1\n"])
            popen.return_value = proc
            self.capture(runner.cmd_run, self.TASK)

        self.assertTrue(proc.stdout.closed)

    def test_missing_cli_saves_prompt_to_a_file_and_journals_skip(self):
        """Ручной прогон роли: промпт в файле, путь — в выводе и в журнале."""
        with mock.patch.object(runner, "spawn_agent", side_effect=FileNotFoundError):
            out = self.capture(runner.cmd_run, self.TASK)

        saved = list(config.LOGS.glob("*.prompt.txt"))
        self.assertEqual(len(saved), 1)
        self.assertIn("Роль: разработчик", saved[0].read_text(encoding="utf-8"))
        self.assertIn(str(saved[0]), out, "Оператор видит, где взять промпт")
        self.assertNotIn("Роль: разработчик", out, "простыня не летит в терминал")
        self.assertEqual(self.journal_details("agent run SKIPPED"),
                         [f"claude CLI не найден, промпт: {saved[0]}"])

    def test_timeout_kills_process_and_journals(self):
        proc = mock.Mock(stdout=FakeStream([]))
        proc.wait.side_effect = [
            runner.subprocess.TimeoutExpired(cmd="claude", timeout=config.AGENT_TIMEOUT_SEC),
            -9,
        ]
        with mock.patch.object(runner, "spawn_agent", return_value=proc):
            out = self.capture(runner.cmd_run, self.TASK)

        proc.kill.assert_called_once()
        self.assertIn("таймаут шага", out)
        self.assertEqual(self.journal_details("agent run TIMEOUT"),
                         [f"{config.AGENT_TIMEOUT_SEC // 60} мин, "
                          f"попытка 1/{config.AGENT_ATTEMPTS} (без ретрая)"])
        self.assertEqual(self.journal_details("agent run finished"), [])

    def test_stuck_pump_does_not_hang_run(self):
        """EOF не пришёл (пайп держит чужой процесс) — run всё равно вернётся."""
        proc = FakeProc([])
        proc.stdout = BlockingStream()
        self.addCleanup(proc.stdout.released.set)

        with mock.patch.object(config, "PUMP_JOIN_TIMEOUT_SEC", 0.05), \
                mock.patch.object(runner, "spawn_agent", return_value=proc):
            out = self.capture(runner.cmd_run, self.TASK)

        self.assertIn("лог неполный", out)
        self.assertIn("developer завершил (rc=0)", out, "управление вернулось")
        self.assertFalse(proc.stdout.closed,
                         "пайп с живым читателем не закрываем — close() ждал бы лок")
        details = self.journal_details("agent log INCOMPLETE")
        self.assertEqual(len(details), 1)
        self.assertIn("лог неполный", details[0])

    def test_broken_log_is_journaled_not_silent(self):
        with mock.patch.object(agent_log, "stream_to_log",
                               side_effect=OSError("No space left on device")), \
                mock.patch.object(runner, "spawn_agent") as popen:
            popen.return_value = FakeProc(["шаг 1\n"])
            out = self.capture(runner.cmd_run, self.TASK)

        details = self.journal_details("agent log INCOMPLETE")
        self.assertEqual(len(details), 1)
        self.assertIn("No space left on device", details[0])
        self.assertIn("лог не записан", out)


def tool_use_call(call_id: str, name: str, **input_kwargs) -> dict:
    return {"type": "tool_use", "id": call_id, "name": name, "input": input_kwargs}


def tool_result_event(call_id: str, content: str, is_error: bool = False) -> str:
    return event(type="user", message={"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call_id, "content": content,
         "is_error": is_error}]})


class StepFrictionTest(unittest.TestCase):
    """tasks/T095/SPEC.md, AC-1 — детали помимо направления/детерминизма,
    уже покрытых `tasks/T095/acceptance_tests/test_ac1_*.py`."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp_dir = Path(tmp.name)
        self._n = 0

    def write(self, lines: list) -> Path:
        self._n += 1
        path = self.tmp_dir / f"step-{self._n}.log"
        path.write_text("".join(lines), encoding="utf-8")
        return path

    def test_empty_log_has_zero_friction(self):
        path = self.write([])

        self.assertEqual(agent_log.step_friction(path), 0.0)

    def test_log_without_a_single_tool_call_has_zero_friction(self):
        path = self.write([assistant_event({"type": "text", "text": "Читаю SPEC."})])

        self.assertEqual(agent_log.step_friction(path), 0.0)

    def test_non_json_lines_are_ignored_not_counted_as_calls(self):
        path = self.write([
            "Traceback (most recent call last):\n",
            assistant_event(tool_use_call("t1", "Read", file_path="a.py")),
        ])

        self.assertEqual(agent_log.step_friction(path), 0.0)

    def test_a_call_flagged_by_two_signals_is_not_counted_twice(self):
        """Повторный Read того же файла + ошибка на том же вызове — один
        и тот же вызов не должен удвоить непродуктивную долю."""
        path = self.write([
            assistant_event(tool_use_call("t1", "Read", file_path="a.py")),
            assistant_event(tool_use_call("t2", "Read", file_path="a.py")),
            tool_result_event("t2", "permission denied", is_error=True),
            assistant_event(tool_use_call("t3", "Bash", command="pytest")),
            assistant_event(tool_use_call("t4", "Edit", file_path="c.py")),
        ])

        self.assertEqual(agent_log.step_friction(path), 0.25)

    def test_different_files_read_once_each_are_not_repeats(self):
        path = self.write([
            assistant_event(tool_use_call("t1", "Read", file_path="a.py")),
            assistant_event(tool_use_call("t2", "Read", file_path="b.py")),
            assistant_event(tool_use_call("t3", "Read", file_path="c.py")),
        ])

        self.assertEqual(agent_log.step_friction(path), 0.0)

    def test_retry_of_a_different_command_after_an_error_is_not_flagged(self):
        """Ошибка одного вызова не обязана метить НЕ похожий на него
        следующий вызов — сигнал 2 ТЗ это «тот же вызов повторно», не
        «любой вызов после сбоя»."""
        path = self.write([
            assistant_event(tool_use_call("t1", "Bash", command="pytest")),
            tool_result_event("t1", "ModuleNotFoundError", is_error=True),
            assistant_event(tool_use_call("t2", "Read", file_path="a.py")),
        ])

        self.assertEqual(agent_log.step_friction(path), 0.5)

    def test_friction_of_a_call_without_its_result_is_not_a_signal(self):
        """Вызов, результата которого в потоке нет вовсе (шаг оборвался
        между ними), непродуктивным не считается.

        Ловит мутацию: связка «вызов -> результат» после переезда
        разбора к провайдеру берёт результат по ПОРЯДКУ появления, а не
        по идентификатору вызова — оборванный шаг начинает приписывать
        последнему вызову чужой результат, и трение реального шага
        поедет ровно там, где о нём нельзя судить."""
        path = self.write([
            assistant_event(tool_use_call("t1", "Bash", command="pytest")),
            tool_result_event("t1", "ModuleNotFoundError", is_error=True),
            assistant_event(tool_use_call("t2", "Bash", command="pytest")),
        ])

        self.assertEqual(agent_log.step_friction(path), 1.0,
                         "ошибка t1 и ретрай t2 — оба сигнала")

        without_result = self.write([
            assistant_event(tool_use_call("t1", "Bash", command="pytest")),
            assistant_event(tool_use_call("t2", "Read", file_path="a.py")),
        ])

        self.assertEqual(agent_log.step_friction(without_result), 0.0)

    def test_repeated_large_result_from_different_tools_is_flagged(self):
        """Сигнал 3 ТЗ не привязан к конкретному инструменту/файлу — тот
        же большой текст, полученный ЛЮБЫМ инструментом дважды, считается."""
        big = "y" * (agent_log.LARGE_TOOL_RESULT_CHARS + 1)
        path = self.write([
            assistant_event(tool_use_call("t1", "Bash", command="cat log")),
            tool_result_event("t1", big),
            assistant_event(tool_use_call("t2", "Read", file_path="other.log")),
            tool_result_event("t2", big),
        ])

        self.assertEqual(agent_log.step_friction(path), 0.5)


class _OtherFormatProvider(providers.RoleExecutorProvider):
    """Провайдер, чей исполнитель пишет вывод СВОИМ форматом: одна
    строка `<имя инструмента>|<аргумент>` — вызов инструмента, всё
    остальное идёт в лог как есть."""

    name = "stub-other-format"

    def parse_output_line(self, raw_line):
        name, sep, argument = raw_line.strip().partition("|")
        if not sep:
            return providers.StreamEvent(raw_line, None, (), (), None, None)
        return providers.StreamEvent(
            "", None, (providers.ToolCall(raw_line, name, argument),), (),
            None, None)


class ProviderDrivenLogTest(unittest.TestCase):
    """Лог и трение читают строку ГЛАЗАМИ ПРОВАЙДЕРА (SPEC
    01M31ZHSA6HMH40C2JTDPQJQNZ, требование 3).

    Планка задачи строит заглушку НАД `ClaudeProvider` (тот же формат с
    префиксом); здесь формат другой по-настоящему — так видно, что
    пульт не делает о строке никаких собственных предположений."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tdir = Path(tmp.name)
        self.provider = _OtherFormatProvider()

    def test_json_of_another_provider_is_not_read_as_claude_events(self):
        """Строка формата Claude под чужим провайдером — просто текст:
        ни вызова инструмента, ни стоимости пульт из неё не достаёт.

        Ловит мутацию: хоть одна из точек разбора оставлена на литералах
        формата Claude — тогда событие чужого провайдера, случайно
        похожее на JSON Claude, начинает считаться вызовом инструмента
        или итогом запуска, и лог со стоимостью шага врут молча.
        """
        raw = assistant_event({"type": "tool_use", "id": "t1", "name": "Read",
                               "input": {"file_path": "a.py"}})

        line = agent_log.render_agent_line(raw, self.provider)

        self.assertEqual(line, raw, "чужая строка идёт в лог как есть")
        self.assertIsNone(spend.stream_usage_by_type(raw, self.provider))
        self.assertIsNone(spend.parse_run_result(raw, self.provider))

    def test_friction_counts_the_calls_of_the_providers_own_format(self):
        """Повтор вызова в СВОЁМ формате провайдера трением считается.

        Ловит мутацию: разбор строки доехал до провайдера, а метрика
        трения продолжает искать вызовы в блоках `tool_use` формата
        Claude — у второго провайдера метрика шага навсегда 0.0, и
        отсутствие сигнала неотличимо от чистой работы.
        """
        path = self.tdir / "step.log"
        path.write_text("Read|a.py\nRead|a.py\n", encoding="utf-8")

        self.assertEqual(agent_log.step_friction(path, self.provider), 0.5)
        self.assertEqual(agent_log.step_friction(path), 0.0,
                         "провайдером по умолчанию это просто текст")


if __name__ == "__main__":
    unittest.main()
