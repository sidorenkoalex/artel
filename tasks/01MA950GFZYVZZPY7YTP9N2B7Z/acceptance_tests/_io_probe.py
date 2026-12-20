"""Имитаторы границ I/O; выбор итоговой ошибки оставлен проверяемому коду."""

from types import SimpleNamespace
from unittest import mock

from orchestrator import agent_log
from orchestrator.providers.base import StreamEvent


def observe(fault, fail_write, mode, path, monkeypatch):
    """Исполнить штатный путь на свежих имитаторах, вернуть наблюдения."""
    seen = SimpleNamespace(requests=[], parsed=[], delivered=[], writes=[],
                           console=[], flushes=0, closed=0, eof=False,
                           reached=[], error=None)
    lines = ["1\n", "2\n", "3\n", "4\n"]
    prefix = "late-" if fail_write else "healthy-"
    error = OSError(prefix + fault)

    def fail_here(source):
        if source == fault:
            seen.reached.append(source)
            raise error

    class Stream:
        def __iter__(self):
            return self

        def __next__(self):
            index = len(seen.requests)
            if index == len(lines):
                seen.eof = True
                raise StopIteration
            line = lines[index]
            seen.requests.append(line)
            if index == 1:
                fail_here("read")
            return line

    class Provider:
        def parse_output_line(self, line):
            seen.parsed.append(line)
            if line == "2\n":
                fail_here("parse")
            return StreamEvent(line, None, (), (), None, None)

    class Log:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.close()

        def close(self):
            seen.closed += 1

        def write(self, text):
            seen.writes.append(text)
            if fail_write and len(seen.writes) == 1:
                raise OSError("write-first")
            return len(text)

    class Console:
        def write(self, text):
            seen.console.append(text)
            if text == "2\n":
                fail_here("console-write")
            return len(text)

        def flush(self):
            seen.flushes += 1
            if seen.console[-1:] == ["2\n"]:
                fail_here("console-flush")

    stream, provider, log = Stream(), Provider(), Log()
    pump = agent_log.OutputPump(stream, path, provider)
    catch = pump.catch_event

    def sink(event):
        seen.delivered.append(event.log_text)
        if event.log_text == "2\n":
            fail_here("sink")
        catch(event)

    with monkeypatch.context() as patch:
        patch.setattr(agent_log, "open", mock.Mock(return_value=log), raising=False)
        patch.setattr(agent_log.sys, "stdout", Console())
        if mode == "stream":
            try:
                agent_log.stream_to_log(stream, path, sink, provider)
            except Exception as exc:
                seen.error = exc
        else:
            patch.setattr(pump, "catch_event", sink)
            pump.run()
            seen.error = pump.error
    return seen
