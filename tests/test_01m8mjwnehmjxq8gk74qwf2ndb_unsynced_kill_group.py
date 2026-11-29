"""`kill` при ссылке документов, отклонённой `origin`, снимает группу процессов живого шага.

Группа: долгоживущий

Красен до реализации: `kill` при ссылке, которую `origin` отклоняет, пока отказывает `SystemExit` раньше снятия группы — записи «kill: группа процессов шага снята» нет, задача не `killed`.

Песочница — настоящий git (`origin_real_git`) и собственный дочерний процесс
теста (интерпретатор со сном не дольше 25 с) в новой группе: pid и pgid lease — его,
host — свой. Группа снимается и в уборке песочницы (`os.killpg`), чтобы
красная фаза не оставляла живых процессов. Число коммитов, на которые
локальная ссылка опережает `origin`, — из `random`, зерно печатается.
"""
import io
import os
import random
import signal
import socket
import subprocess
import sys
import threading
from contextlib import redirect_stdout
from pathlib import Path

import pytest

from orchestrator import cleanup, config, store

pytestmark = pytest.mark.size("large")

TASK = "01UNITKILLUNSYNCG001"
REF = "refs/artifacts/" + TASK
GROUP_KILLED = "kill: группа процессов шага снята"
REJECT_HOOK = ("#!/bin/sh\n"
               "while read old new ref; do\n"
               "  case \"$ref\" in refs/artifacts/*) exit 1;; esac\n"
               "done\n"
               "exit 0\n")


def new_commit(sb, parent: str, message: str) -> str:
    tree = sb.git("rev-parse", f"{config.MAIN_BRANCH}^{{tree}}").strip()
    args = ["commit-tree", tree, "-m", message]
    if parent:
        args += ["-p", parent]
    return sb.git(*args).strip()


def reap_group(proc: subprocess.Popen, pgid: int) -> None:
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    proc.wait(timeout=10)


@pytest.fixture
def env(origin_real_git):
    """Задача артели `TASK` в `in_dev`; `origin` отклоняет отправку ссылки, локальная ссылка его опережает."""
    sb = origin_real_git
    sb.add_origin()
    sb.git("push", "-q", "origin", f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
    seed = random.randrange(2 ** 32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    store.insert_task(store.db(), TASK, "Задача", "in_dev",
                      f"task/{TASK.lower()}-x", config.DEFAULT_TARGET, 25.0)
    head = new_commit(sb, "", f"{TASK}: документы {seed}")
    sb.git("update-ref", REF, head)
    sb.git("push", "-q", "origin", REF)
    hook = Path(sb.bare) / "hooks" / "pre-receive"
    hook.write_text(REJECT_HOOK, encoding="utf-8")
    hook.chmod(0o755)
    for i in range(rng.randint(1, 3)):
        head = new_commit(sb, head, f"{TASK}: правка {i} {seed}")
    sb.git("update-ref", REF, head)
    store.record_fixation(store.db(), TASK)
    return sb, seed


def test_ac3_unsynced_kill_takes_down_step_group(env):
    """У задачи lease с группой живого шага (свой host, живой pid) — `kill --yes` при расходящейся ссылке снимает группу и закрывает задачу.

    Сценарий: дочерний процесс теста (сон 25 с) в новой группе, его pid и pgid — в
    lease, host — свой; `cleanup.cmd_kill(..., confirmed=True)`. В журнале
    «kill: группа процессов шага снята», процесс группы завершён сигналом,
    задача `killed`.

    Ловит мутацию: путь расхождения закрывает задачу, минуя
    `_group_kill_lease_step` (или снимает lease раньше него), — группа
    шага остаётся жить, записи о её снятии нет.
    """
    sb, seed = env
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(25)"],
                            start_new_session=True)
    pgid = os.getpgid(proc.pid)
    sb.addCleanup(reap_group, proc, pgid)
    # Жнец: завершённый член группы не висит зомби в `ps -g` грейса kill.
    reaper = threading.Thread(target=proc.wait, daemon=True)
    reaper.start()
    conn = store.db()
    store.insert_lease(conn, TASK, "sess-unit-unsynced-group", proc.pid,
                       socket.gethostname(), store.now())
    store.update_lease_pgid(conn, TASK, pgid)

    buf = io.StringIO()
    with redirect_stdout(buf):
        try:
            cleanup.cmd_kill(TASK, confirmed=True)
        except SystemExit as exc:
            buf.write(f"\nSystemExit: {exc}")
    out = f"{buf.getvalue()} (зерно {seed})"

    assert store.get_task(store.db(), TASK)["state"] == "killed", out
    acts = [r["action"] for r in store.task_steps(store.db(), TASK)]
    assert GROUP_KILLED in acts, out
    reaper.join(timeout=10)
    assert proc.returncode is not None and proc.returncode < 0, (
        f"процесс группы жив: {proc.returncode!r}; {out}")
