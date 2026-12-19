"""Разовые наблюдатели исторических стендов; проверяемые решения не подменяются."""

import contextlib
import importlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from orchestrator import canary


MODULES = {
    "early": "tests.test_01m583rm59dhdrdh877aeravmd_early_signal",
    "lifecycle": "tests.test_01m4axpy1py4ps1yafamd47vby_canary_lifecycle",
    "profile": "tests.test_01m3v4zpb6hfdj36mtdaqg5vnt_canary_profile",
}
CLASSES = {"early": "EarlySignalCanaryTest", "lifecycle": "CanaryLifecycleTest",
           "profile": "CanaryProfileTest"}


def load_case(kind, method="runTest"):
    module = importlib.import_module(MODULES[kind])
    return module, getattr(module, CLASSES[kind])(method)


@contextlib.contextmanager
def observe_decisions(module, directory):
    """Прозрачно записывает вызовы рабочего решения в родителе и старом worker."""
    path = directory / "decisions.jsonl"
    original_decision = canary.cleanup_decision
    original_popen = subprocess.Popen
    workers = []

    def observe(run, confirmation):
        result = original_decision(run, confirmation)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"run": run, "confirmation": confirmation,
                                     "result": result}) + "\n")
        return result

    prefix = f'''
import json as _plank_json
from pathlib import Path as _PlankPath
from orchestrator import canary as _plank_canary
_plank_original = _plank_canary.cleanup_decision
def _plank_observe(run, confirmation):
    result = _plank_original(run, confirmation)
    with _PlankPath({str(path)!r}).open("a", encoding="utf-8") as stream:
        stream.write(_plank_json.dumps({{"run": run, "confirmation": confirmation,
                                        "result": result}}) + "\\n")
    return result
_plank_canary.cleanup_decision = _plank_observe
'''
    sources = [getattr(module, name) for name in ("_EARLY_CHILD", "_CHILD")
               if hasattr(module, name)]

    def launch(argv, *args, **kwargs):
        worker = (len(argv) > 2 and list(argv[:2]) == [sys.executable, "-c"]
                  and argv[2] in sources)
        if worker:
            argv = [*argv[:2], prefix + argv[2], *argv[3:]]
            kwargs["start_new_session"] = True
        proc = original_popen(argv, *args, **kwargs)
        if worker:
            workers.append(proc)
        return proc

    try:
        with mock.patch.object(canary, "cleanup_decision", observe), \
             mock.patch.object(subprocess, "Popen", launch):
            yield path
    finally:
        for proc in workers:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            proc.wait(timeout=5)


def read_decisions(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def execute_historical(kind, method):
    """Запускает прежний метод с его setUp, subTest, утверждениями и уборкой."""
    module, case = load_case(kind, method)
    result = unittest.TestResult()
    output = io.StringIO()
    with tempfile.TemporaryDirectory(prefix="plank-history-") as name:
        with observe_decisions(module, Path(name)) as path, \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            case.run(result)
        observations = read_decisions(path)
    print(output.getvalue())
    print(json.dumps({"case": f"{kind}:{method}", "decisions": observations},
                     ensure_ascii=False))
    assert result.wasSuccessful(), repr(result.failures + result.errors)
    assert result.testsRun == 1 and not result.skipped, "исторический метод не исполнен"
    return observations


def check_confirmed(observations):
    """Сопоставляет фактический приём своего сообщения с чистым правилом AC-1."""
    started = [item for item in observations
               if item["run"]["process_state"] in ("started", "unknown")]
    assert started, "нет наблюдения решения после возможного создания ведущего"
    for item in started:
        run, confirmation = item["run"], item["confirmation"]
        assert confirmation is not None, "безролевой имитатор не подтвердил безопасность"
        assert confirmation["final"] is True
        assert confirmation["role_state"] == "never_started"
        assert confirmation["source_run_id"] == confirmation["run_id"] == run["run_id"]
        assert confirmation["clone"] == run["clone"]
        assert confirmation["origin"] == run["origin"]
        assert item["result"] == canary.cleanup_decision(run, confirmation)
        assert item["result"] == {"remove": True, "reason": "confirmed"}
