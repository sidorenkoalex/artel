"""Учебная ревизия AC-5–7; подготовка без ожидаемых результатов."""
import os
from pathlib import Path
import signal
import subprocess
import tempfile

CALC = """LOG = []

def note(value):
    LOG.append(value)
    return True

def price(n):
    cost = n * 10
    cheap = n > 10
    if cheap:
        note(n)
        return n * 9
    return cost

def label(n):
    negative = n < 0
    if negative:
        note(n)
        return "minus"
    return "plus"

READY = note(0)
if not READY:
    raise RuntimeError("not ready")
"""

CALC_TEST = """import subprocess
import sys
import time
import pytest
from orchestrator.calc import LOG, note, price, label

def test_price_fast():
    label(1)
    assert price(12) == 108
    assert price(5) == 50

def test_price_slow():
    label(1)
    assert price(12) == 108
    assert price(5) == 50
    time.sleep(0.3)

def test_label():
    assert label(-1) == "minus"
    assert label(1) == "plus"

@pytest.mark.parametrize("value", [1], ids=["a b"])
def test_note(value):
    assert note(value) is True
    assert LOG[-1] == 1

def test_child():
    import os
    import signal
    child = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True)
    try:
        child.wait(timeout=5)
    finally:
        if child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=5)
"""


def command(argv, cwd):
    """Ограниченный по времени процесс с уборкой всей его группы."""
    proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        out, err = proc.communicate(timeout=20)
    except BaseException:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate(timeout=5)
        raise
    if proc.returncode:
        raise RuntimeError(f"{argv}: {proc.returncode}: {err}")
    return out


def git(root, *args):
    return command(["git", "-C", str(root), *args], root)


def prepare(root, event_path=None):
    """Две настоящие ревизии и применимый заявленный патч вне репозитория."""
    repo = root / "repo"
    repo.mkdir()
    files = {
        "orchestrator/__init__.py": "",
        "orchestrator/calc.py": CALC,
        "orchestrator/ring_a.py": "from orchestrator import ring_b\nVALUE = 1\n",
        "orchestrator/ring_b.py": "from orchestrator import ring_a\nCOPY = ring_a.VALUE\n",
        "tests/test_calc.py": CALC_TEST,
        "tests/test_other.py": "from orchestrator import ring_b\nfrom orchestrator.calc import LOG, price\ndef test_note_logged():\n    price(12)\n    assert LOG[-1] == 12\n",
        "tests/test_red.py": "from orchestrator.calc import label\ndef test_always_red():\n    label(-1)\n    assert False\n",
        "tests/test_ring.py": "from orchestrator import ring_a\ndef test_ring():\n    assert ring_a.VALUE == 1\n",
    }
    if event_path is not None:
        files["conftest.py"] = """import json, os, time
from pathlib import Path
EVENTS = Path(%r)
def event(kind):
    with EVENTS.open("a") as out:
        out.write(json.dumps([kind, os.getpid(), time.monotonic()]) + "\\n")
def pytest_sessionstart(session):
    event("start")
def pytest_sessionfinish(session, exitstatus):
    event("end")
""" % str(event_path)
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "stand@example.invalid")
    git(repo, "config", "user.name", "Acceptance stand")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "first")
    first = git(repo, "rev-parse", "HEAD").strip()
    (repo / "orchestrator/calc.py").write_text(CALC + "# second revision\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "second")
    second = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "checkout", "-q", first)
    declared = root / "declared"
    declared.mkdir()
    import difflib
    patch = "".join(difflib.unified_diff(CALC.splitlines(True),
                     CALC.replace("n * 9", "n * 8").splitlines(True),
                     fromfile="a/orchestrator/calc.py", tofile="b/orchestrator/calc.py"))
    (declared / "mutation-001.diff").write_text(patch, encoding="utf-8")
    return repo, first, second, declared
