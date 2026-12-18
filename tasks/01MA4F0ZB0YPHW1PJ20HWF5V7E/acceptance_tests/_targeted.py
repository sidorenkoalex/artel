"""Целевой прогон пяти названных в AC-4 проверок, с ограниченной группой процессов."""
import os
import signal
import subprocess
import sys

from _structure import P, H, A, R, PREFIX_NODE


def run_targeted_checks(root):
    env = dict(os.environ)
    env.pop("PYTEST_ADDOPTS", None)
    args = [sys.executable, "-m", "pytest", P, H, A, R, PREFIX_NODE,
            "-p", "no:cacheprovider", "-p", "timeout", "-o", "timeout=120", "-q"]
    proc = subprocess.Popen(args, cwd=root, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True,
                            start_new_session=True)
    try:
        output, _ = proc.communicate(timeout=90)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        output, _ = proc.communicate(timeout=10)
        raise AssertionError("Целевые проверки не завершились за 90 секунд:\n" + output)
    return proc.returncode, output
