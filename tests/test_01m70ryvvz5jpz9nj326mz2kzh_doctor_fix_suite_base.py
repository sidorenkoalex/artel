"""`doctor --fix` и база живого suite-run: защита при неузнанном cwd и удаление сирот.

Группа: долгоживущий
Красен до реализации: константы `orphans.SYSTEM_LSOF` ещё нет — её подмена в тестах AC-1 падает на `AttributeError`, а без подмены прежний `continue` удаляет базу живого прогона без предупреждения; тесты AC-3 зелены с рождения — держат удаление сирот при узнанном cwd и мёртвом pid.

Связка «команда `doctor --fix` — живой дочерний процесс — `run.json` в
`config.LOGS` — временные каталоги ОС»: владелец прогона — настоящий
дочерний процесс теста в своей группе процессов (снимается `os.killpg`).
Песочница — `real_git` (`config.LOGS`, БД и корень пульта — во временном
каталоге), временный каталог ОС — под её корнем. Случай образа без `lsof` и
без `/proc` воспроизводится подменой `orphans.SYSTEM_LSOF` несуществующим
путём, `PATH` без каталогов с `lsof` и `os.readlink`, отказывающим для
`/proc/<pid>/cwd`. Подменённый `lsof` — сценарий `/bin/sh`, пишущий журнал
вызовов и выходящий с кодом 1; git и сам тест он не вызывает.
"""
import errno
import json
import os
import random
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from orchestrator import config, doctor
from orchestrator.doctor import orphans
from tests.sandbox import capture

pytestmark = pytest.mark.size("large")

REAL_READLINK = os.readlink
PROC_CWD = re.compile(r"^/proc/(\d+)/cwd$")
NOT_RECOGNIZED = "каталог процесса не узнан"


def readlink_without_proc(path, *args, **kwargs):
    """`os.readlink`, для которого ссылка `/proc/<pid>/cwd` недоступна."""
    if PROC_CWD.match(os.fspath(path)):
        raise OSError(errno.ENOENT, "ссылка недоступна", os.fspath(path))
    return REAL_READLINK(path, *args, **kwargs)


@pytest.fixture
def stand(real_git):
    """Временный каталог ОС под корнем песочницы и уборка дочерних процессов."""
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    temp_root = real_git.root / ".artel" / "suite-base-test-tmp"
    temp_root.mkdir(parents=True)
    procs = []
    with mock.patch.object(tempfile, "tempdir", str(temp_root)), \
         mock.patch.dict(os.environ, {"TMPDIR": str(temp_root)}):
        yield SimpleNamespace(seed=seed, rng=random.Random(seed),
                              root=real_git.root, temp_root=temp_root,
                              procs=procs)
    for proc in procs:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        proc.wait(timeout=5)


def process_in(stand, cwd):
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(90)"],
                            cwd=cwd, start_new_session=True,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    stand.procs.append(proc)
    return proc


def write_run(stand, pid):
    run = (config.LOGS / "suite-run" / f"run-{stand.rng.randrange(1 << 20)}"
           / "run.json")
    run.parent.mkdir(parents=True, exist_ok=True)
    run.write_text(json.dumps({"pid": pid}), encoding="utf-8")
    return run


def doctor_fix():
    with mock.patch.object(doctor, "all_checks", return_value=[]):
        return capture(lambda: doctor.cmd_doctor(fix=True))


@pytest.mark.parametrize("lsof_exit", [None, 1])
def test_ac1_unrecognized_cwd_keeps_live_suite_base_with_warning(stand,
                                                                  lsof_exit):
    """База живого прогона с неузнанным cwd переживает `doctor --fix`, вывод несёт предупреждение.

    `run.json` несёт pid живого дочернего процесса, чей cwd — вне базы.
    Системный `lsof` отключён подменой `orphans.SYSTEM_LSOF`, ссылка
    `/proc/<pid>/cwd` недоступна, в `PATH` нет каталогов с `lsof`; в случае
    `lsof_exit=1` в `PATH` песочницы лежит `lsof`, выходящий с кодом 1.
    После `doctor --fix` каталог `artel-suite-base-*` цел, а строка вывода
    называет pid, путь `run.json`, причину «каталог процесса не узнан» и что
    база не удалена.

    Ловит мутацию: прежний `continue` при `_process_cwd(pid) is None`
    в уборке — база живого прогона удалена, предупреждения нет; либо
    предупреждение без pid или пути `run.json`.
    """
    bin_dir = stand.root / f"bin-{stand.rng.randrange(1 << 20)}"
    bin_dir.mkdir()
    journal = bin_dir / "lsof-journal.txt"
    if lsof_exit is not None:
        fake = bin_dir / "lsof"
        fake.write_text(f"#!/bin/sh\necho \"$@\" >> '{journal}'\n"
                        f"exit {lsof_exit}\n", encoding="utf-8")
        fake.chmod(0o755)
    path_dirs = [str(bin_dir)] + [
        d for d in os.environ.get("PATH", "").split(os.pathsep)
        if d and not (Path(d) / "lsof").exists()]
    base = Path(tempfile.mkdtemp(prefix="artel-suite-base-"))
    owner = process_in(stand, stand.root)
    run = write_run(stand, owner.pid)
    with mock.patch.object(orphans, "SYSTEM_LSOF",
                           str(stand.root / "нет-lsof" / "lsof")), \
         mock.patch.object(os, "readlink", readlink_without_proc), \
         mock.patch.dict(os.environ, {"PATH": os.pathsep.join(path_dirs)}):
        out = doctor_fix()
    context = f"зерно: {stand.seed}; lsof_exit={lsof_exit}; вывод:\n{out}"
    assert owner.poll() is None, context
    if lsof_exit is not None:
        assert journal.is_file(), f"{context}; подменённый lsof не вызван"
    assert base.is_dir(), context
    pid_re = re.compile(rf"(?<!\d){owner.pid}(?!\d)")
    runs = (str(run), str(run.resolve()))
    assert any(pid_re.search(line) and any(r in line for r in runs)
               and NOT_RECOGNIZED in line and re.search(r"не удал[её]н", line)
               for line in out.splitlines()), context


def test_ac3_recognized_cwd_protects_only_its_base(stand):
    """При узнанном cwd живого прогона `doctor --fix` удаляет чужую базу-сироту и сохраняет его базу.

    Две базы `artel-suite-base-*`: в одной работает настоящий дочерний
    процесс (cwd — её подкаталог), его pid в `run.json`; другая без
    владельца. cwd узнаёт боевой путь (системный `lsof` или `/proc`).

    Ловит мутацию: «защищать всё при любом живом прогоне» — сирота
    переживает `--fix`; либо узнанный cwd не сопоставлен с базой — база
    живого прогона удалена.
    """
    live = Path(tempfile.mkdtemp(prefix="artel-suite-base-"))
    work = live / f"work-{stand.rng.randrange(1 << 20)}"
    work.mkdir()
    orphan = Path(tempfile.mkdtemp(prefix="artel-suite-base-"))
    owner = process_in(stand, work)
    write_run(stand, owner.pid)
    out = doctor_fix()
    context = f"зерно: {stand.seed}; вывод:\n{out}"
    assert owner.poll() is None, context
    assert live.is_dir(), context
    assert not orphan.exists(), context


def test_ac3_dead_pid_run_removes_orphan_without_warning(stand):
    """`run.json` с мёртвым pid не защищает базу-сироту и не даёт предупреждения.

    pid в `run.json` — завершённый и собранный дочерний процесс; база
    `artel-suite-base-*` без маркера. После `doctor --fix` её нет, а в
    выводе нет строки «каталог процесса не узнан».

    Ловит мутацию: мёртвый pid принят за живой прогон с неузнанным cwd —
    сирота сохранена с предупреждением.
    """
    finished = subprocess.Popen([sys.executable, "-c", "pass"],
                                start_new_session=True,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
    finished.wait(timeout=30)
    orphan = Path(tempfile.mkdtemp(prefix="artel-suite-base-"))
    write_run(stand, finished.pid)
    out = doctor_fix()
    context = f"зерно: {stand.seed}; pid={finished.pid}; вывод:\n{out}"
    assert not orphan.exists(), context
    assert NOT_RECOGNIZED not in out, context
