"""Общий код планки: дочерний pytest с модулем подмен `_probe.py` и экспорт
дерева базы задачи во временный каталог.

Код задачи — рабочая копия (`_pult.CODE_ROOT`); база задачи — дерево
`_pult.DIFF_BASE`, выложенное `git archive` во временный каталог (без
`tasks/`): репозиторий и рабочая копия не меняются.
"""
import io
import json
import os
import signal
import subprocess
import sys
import tarfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from _pult import CODE_ROOT, DIFF_BASE  # noqa: E402

PYCACHE_FILE = "tests/test_acceptance_pycache_guards.py"
PYCACHE_METHOD = "test_damaged_failure_mark_is_removed_and_build_runs"
DIVISION_FILE = "tests/test_01m5tb6vdvv6am8dwpgvqe8cdw_division_finish.py"
DIVISION_METHOD = "test_ac9_task_id_element_resolved_or_refused"
CHILD_TIMEOUT_SEC = 100
DROPPED_ENV = ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_CURRENT_TEST",
               "PYTEST_XDIST_WORKER", "PYTEST_XDIST_WORKER_COUNT",
               "PYTEST_XDIST_TESTRUNUID")


def code_root() -> Path:
    return Path(CODE_ROOT)


def git(*args: str) -> bytes:
    res = subprocess.run(["git", "-C", CODE_ROOT, *args], capture_output=True,
                         timeout=CHILD_TIMEOUT_SEC)
    assert res.returncode == 0, (args, res.stderr.decode(errors="replace"))
    return res.stdout


def base_text(rel: str) -> str:
    """Текст файла `rel` в дереве базы задачи."""
    assert DIFF_BASE, "база диффа задачи не определена при выкладке"
    return git("show", f"{DIFF_BASE}:{rel}").decode("utf-8")


def base_root(tmp: Path) -> Path:
    """Дерево базы задачи без `tasks/`, выложенное в `tmp/base`."""
    assert DIFF_BASE, "база диффа задачи не определена при выкладке"
    names = [n for n in git("ls-tree", "--name-only", DIFF_BASE)
             .decode("utf-8").splitlines() if n and n != "tasks"]
    blob = git("archive", "--format=tar", DIFF_BASE, "--", *names)
    root = tmp / "base"
    root.mkdir()
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:") as tar:
        tar.extractall(root, filter="data")
    return root


def run_pytest(root: Path, args: list[str], modes: list[str], tmp: Path,
               *, probe: bool = True) -> tuple[int, str, dict]:
    """(код выхода, вывод, итоги `_probe`) дочернего `python -m pytest` в
    `root`; свой предел времени, своя группа процессов — по пределу
    снимается вся группа."""
    out_file = tmp / f"probe-{len(list(tmp.glob('probe-*')))}.json"
    env = {k: v for k, v in os.environ.items() if k not in DROPPED_ENV}
    env["PYTHONPATH"] = os.pathsep.join(
        [str(HERE)] + [p for p in [env.get("PYTHONPATH")] if p])
    env["ARTEL_PROBE_MODES"] = ",".join(modes)
    env["ARTEL_PROBE_OUT"] = str(out_file)
    cmd = [sys.executable, "-m", "pytest", *args, "-p", "no:xdist",
           "-p", "no:cacheprovider", "-p", "timeout",
           "-o", f"timeout={CHILD_TIMEOUT_SEC - 10}"]
    if probe:
        cmd += ["-p", "_probe"]
    proc = subprocess.Popen(cmd, cwd=root, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            start_new_session=True)
    try:
        output, _ = proc.communicate(timeout=CHILD_TIMEOUT_SEC)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        output, _ = proc.communicate()
        raise AssertionError(f"дочерний pytest превысил {CHILD_TIMEOUT_SEC} с:"
                             f" {cmd}\n{output}") from None
    record = {}
    if out_file.exists():
        record = json.loads(out_file.read_text(encoding="utf-8"))
    return proc.returncode, output, record


def collected_ids(output: str) -> list[str]:
    """Идентификаторы тестов вывода `--collect-only -q`."""
    return [line.strip() for line in output.splitlines() if "::" in line]


def outcomes(record: dict) -> dict:
    """{«число»|«не число»: (исход вызова, текст провала)} вариантов метода
    байткода по итогам `_probe`."""
    out = {}
    for rep in record.get("reports", []):
        content = rep.get("content")
        if not isinstance(content, str):
            continue
        key = "число" if content.isdigit() else "не число"
        if rep["when"] == "call" or rep["outcome"] == "failed":
            out[key] = (rep["outcome"], rep["text"])
    return out
