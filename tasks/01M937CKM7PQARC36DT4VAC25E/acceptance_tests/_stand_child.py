"""Дочерний сценарий разовых тестов AC-10 и AC-12: узлы `measure` в
отдельном процессе под сигналом.

Аргумент — одна строка JSON: `mode` («queue» — очередь с заданием из
`test_h1`, AC-10; «signal» — только `measure.guarded()` и ожидание, AC-12),
пути стенда и файлов, значения подмен разовой группы (`config` и `measure`).
Подмены процесса теста в дочерний процесс не переходят — сценарий ставит
их сам до первого вызова узла. Код выхода — `128 + signum` пойманного
`measure.Interrupted`, иначе 0.
"""
import json
import signal
import sys
import time
from pathlib import Path


def main() -> int:
    args = json.loads(sys.argv[1])
    from orchestrator import config, measure
    config.LOGS = Path(args["logs"])
    for name, value in args["config"].items():
        setattr(config, name, value)
    for name, value in args["measure"].items():
        setattr(measure, name, value)
    if args["mode"] == "signal":
        return signal_mode(measure, args)
    return queue_mode(measure, args)


def queue_mode(measure, args) -> int:
    try:
        with measure.guarded():
            copies = measure.make_copies(Path(args["clone"]),
                                         args["revision"], 1)
            Path(args["report"]).write_text(
                json.dumps({"copy": str(copies[0])}), encoding="utf-8")
            windows = measure.lock_windows("сценарий сигнала", 1)
            job = measure.Job(
                key="h", paths=("tests/test_hang.py",),
                ids=("tests/test_hang.py::test_h1",),
                env={"PROBE_PID": args["pid_file"], "PROBE_STUBBORN": "1"},
                limit=30)
            measure.run_queue([job], copies, args["revision"],
                              Path(args["state"]), windows)
    except measure.Interrupted as exc:
        return 128 + exc.signum
    return 0


def signal_mode(measure, args) -> int:
    watched = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
    before = {s: signal.getsignal(s) for s in watched}
    signum = None
    code = 0
    try:
        with measure.guarded():
            Path(args["ready"]).write_text("1", encoding="utf-8")
            time.sleep(30)
    except measure.Interrupted as exc:
        signum = exc.signum
        code = 128 + exc.signum
    after = {s: signal.getsignal(s) for s in watched}
    Path(args["report"]).write_text(
        json.dumps({"signum": signum, "restored": after == before}),
        encoding="utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main())
