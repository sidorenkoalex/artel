"""Ограниченные дочерние процессы разовой проверки; по таймауту — вся группа."""
import os
import signal
import subprocess


def run(argv, cwd, timeout=90):
    proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=timeout)
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        raise
    assert proc.returncode == 0, (argv, proc.returncode, out.decode(errors="replace"),
                                  err.decode(errors="replace"))
    return out
