"""Управляемый командный стенд AC-10 без git и дочерних процессов."""
import contextlib
import io
import json
import subprocess
from pathlib import Path
from unittest.mock import Mock

from orchestrator import config, gitcmd, measure, runner, suite_hold, workspace


class CommandStand:
    def __init__(self, root, monkeypatch):
        self.root = root
        self.out = root / "out"
        self.ids = tuple("tests/test_sample.py::test_" + x for x in "abc")
        self.source = "def F(n):\n    return n > 1\n"
        self.calls = []
        self.selected = set(self.ids)
        self.phase = "interrupt"
        self.cut = set()
        self.defining = None
        self.first_group = None
        self.target_group = None
        self.first_overlay = None
        mapping = dict(revision="revision", seed="s1", tests={
            tid: dict(outcome="passed", cost=1, functions=[["orchestrator/calc.py", "F"]],
                      processes=0, python_processes=0) for tid in self.ids},
            outside_tests={}, outside_files={}, general_order_files=[])
        self.map_path = root / "map.json"
        self.map_path.write_text(json.dumps(mapping))
        monkeypatch.setattr(runner, "in_role_environment", lambda: False)
        monkeypatch.setattr(config, "ROOT", root / "repo")
        monkeypatch.setattr(config, "LOGS", root / "logs")
        monkeypatch.setattr(config, "FULL_SUITE_TIMEOUT_SEC", 600)
        monkeypatch.setattr(config, "FULL_SUITE_LOCK_WAIT_SEC", 1200)
        monkeypatch.setattr(workspace, "repo", lambda *a, **k: root / "repo")
        monkeypatch.setattr(gitcmd, "read", self.read)
        monkeypatch.setattr(gitcmd, "read_env", self.read_env)
        monkeypatch.setattr(measure, "make_copies", lambda *a, **k: [root / "copy"])
        monkeypatch.setattr(measure, "lock_windows", self.windows)
        monkeypatch.setattr(measure, "run_job", self.run)
        for obj, name in [(subprocess, "Popen"), (measure, "reset_copy")]:
            monkeypatch.setattr(obj, name, Mock(side_effect=AssertionError("внешнее действие " + name)))

    def read(self, repo, *args, **kwargs):
        if args[0] == "rev-parse":
            value = "revision\n"
        elif args[0] == "ls-tree":
            value = "tests/test_sample.py\n"
        elif args[0] == "show":
            value = self.source
        else:
            raise AssertionError(("неожиданный git", args))
        return subprocess.CompletedProcess(args, 0, value, "")

    def read_env(self, repo, env, *args, **kwargs):
        return self.read(repo, *args, **kwargs)

    def windows(self, *args, **kwargs):
        class Window:
            deadline = suite_hold.limit_bound()
            def clock(self):
                return 0
            def close(self):
                pass
        while True:
            yield Window()

    def run(self, copy, revision, job, window):
        self.calls.append(dict(key=job.key, group=job.group, ids=list(job.ids)))
        if job.overlay and job.seed == "s1" and self.first_group is None:
            self.first_group, self.first_overlay = job.group, job.overlay
        if (job.overlay and job.seed == "s1" and job.overlay == self.first_overlay
                and job.group != self.first_group):
            self.target_group = job.group
        target = job.group == self.target_group and self.target_group is not None
        if job.group == self.first_group:
            self.defining = job.key
        if target and self.phase == "interrupt":
            raise measure.Interrupted(15)
        cut = target and self.phase == "cut" and job.ids[0] not in self.cut
        records = []
        if cut:
            self.cut.add(job.ids[0])
            records.append(dict(kind="start", id=job.ids[0]))
        else:
            for tid in job.ids:
                outcome = "passed"
                if job.group == self.first_group and tid in self.selected:
                    outcome = "failed"
                records.append(dict(kind="start", id=tid))
                for stage in ("setup", "call", "teardown"):
                    records.append(dict(kind="stage", id=tid, stage=stage,
                        outcome=outcome if stage == "call" else "passed", duration=1/3,
                        functions=[["orchestrator/calc.py", "F"]], processes=0,
                        python_processes=0, timeout=False))
        status = measure.job_status(job.ids, records, cut)
        return dict(status=status["status"], tests=status["tests"], records=records, seconds=0)

    def select(self, letters):
        self.selected = {self.ids["abc".index(x)] for x in letters}
        (self.out / "jobs" / (self.defining + ".status.json")).unlink()

    def invoke(self):
        self.calls.clear()
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = measure.cmd_measure(["tests/test_sample.py", "--no-declared",
                "--rev", "revision", "--map", str(self.map_path), "--procs", "1",
                "--out", str(self.out)])
        return dict(code=code, stderr=stderr.getvalue(), calls=list(self.calls))

