"""Общий код разовых файлов планки: прогон pytest дочерним процессом в
рабочей копии кода (с пределом времени и в своей группе процессов) и чтение
текста файла кода в базе сравнения ветки задачи."""
import os
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, DIFF_BASE  # noqa: E402

LIMIT_SEC = 100


def run_python(args: list[str]) -> tuple[int, str]:
    """(код выхода, вывод) `python3 <args>` в корне рабочей копии кода;
    по пределу времени снимается вся группа процессов — код `-9`."""
    proc = subprocess.Popen(
        [sys.executable, *args], cwd=CODE_ROOT, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=LIMIT_SEC)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        return -9, (out or "") + f"\n[предел {LIMIT_SEC} с исчерпан]"
    return proc.returncode, out or ""


def run_pytest(*nodes: str) -> tuple[int, str]:
    return run_python(["-m", "pytest", *nodes, "-q", "-p", "no:cacheprovider"])


def head_text(rel: str) -> str:
    return (Path(CODE_ROOT) / rel).read_text(encoding="utf-8")


def base_text(rel: str) -> str:
    """Текст кода `rel` в базе сравнения ветки (`DIFF_BASE` помощника пульта)."""
    proc = subprocess.run(["git", "-C", CODE_ROOT, "show", f"{DIFF_BASE}:{rel}"],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"{rel} не прочитан в базе {DIFF_BASE}: {proc.stderr}")
    return proc.stdout
