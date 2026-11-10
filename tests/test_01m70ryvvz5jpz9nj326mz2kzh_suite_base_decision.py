"""Решение защиты базы suite-run, источник cwd процесса и сторож при неузнанном cwd.

Группа: долгоживущий
Красен до реализации: функций `orphans.live_suite_run_in` и `hung_test_watchdog.process_cwd` ещё нет — тесты AC-2 и AC-4 падают на `AttributeError`; тест AC-5 зелен с рождения — он держит прежнее поведение сторожа.

Малые проверки без процессов, git и БД пульта. Каталог процесса задаётся
публичными подменами, через которые его узнаёт сам код: `subprocess.run`
отвечает за `lsof`, `os.readlink` отказывает только для `/proc/<pid>/cwd`
(остальные пути — настоящей функцией, иначе `Path.resolve()` не раскроет
симлинки ОС). Живой pid — процесс самого теста, мёртвый — pid, на который
`os.kill(pid, 0)` отвечает `ProcessLookupError`.
"""
import errno
import json
import os
import random
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from orchestrator import config, doctor
from orchestrator.doctor import hung_test_watchdog, orphans

pytestmark = pytest.mark.size("small")

REAL_READLINK = os.readlink
PROC_CWD = re.compile(r"^/proc/(\d+)/cwd$")


def readlink_without_proc(path, *args, **kwargs):
    """`os.readlink`, для которого ссылка `/proc/<pid>/cwd` недоступна."""
    if PROC_CWD.match(os.fspath(path)):
        raise OSError(errno.ENOENT, "ссылка недоступна", os.fspath(path))
    return REAL_READLINK(path, *args, **kwargs)


def lsof_run(answers, journal):
    """`subprocess.run`: запрос cwd `lsof` по pid из `answers` — ответ с
    путём, иначе код 1; каждый вызов пишется в `journal`."""
    def run(argv, *args, **kwargs):
        argv = [str(part) for part in argv]
        journal.append(argv)
        if "-p" in argv and "cwd" in argv:
            pid = int(argv[argv.index("-p") + 1])
            if pid in answers:
                return doctor.subprocess.CompletedProcess(
                    argv, 0, f"p{pid}\nfcwd\nn{answers[pid]}\n", "")
        return doctor.subprocess.CompletedProcess(argv, 1, "", "")
    return run


def dead_pid(rng):
    while True:
        pid = rng.randrange(1 << 22, 1 << 30)
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return pid
        except PermissionError:
            continue


@pytest.fixture
def stand(tmp_path):
    """Песочница `config.LOGS` и временного каталога ОС под `tmp_path`."""
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    temp_root = tmp_path / "tmp"
    temp_root.mkdir()
    logs = tmp_path / "logs"
    with mock.patch.object(tempfile, "tempdir", str(temp_root)), \
         mock.patch.object(config, "LOGS", logs), \
         mock.patch.object(os, "readlink", readlink_without_proc):
        yield SimpleNamespace(seed=seed, rng=random.Random(seed), root=tmp_path,
                              temp_root=temp_root, logs=logs)


def write_run(stand, pid):
    run = stand.logs / "suite-run" / f"run-{stand.rng.randrange(1 << 20)}" / "run.json"
    run.parent.mkdir(parents=True)
    run.write_text(json.dumps({"pid": pid}), encoding="utf-8")
    return run


@pytest.mark.parametrize("pid_state, cwd_state, cleanup, expected", [
    ("dead", "inside", True, False),
    ("dead", "inside", False, False),
    ("alive", "unknown", True, True),
    ("alive", "unknown", False, False),
    ("alive", "inside", True, True),
    ("alive", "inside", False, True),
    ("alive", "outside", True, False),
    ("alive", "outside", False, False),
])
def test_ac2_live_suite_run_decision(stand, pid_state, cwd_state, cleanup,
                                     expected):
    """Таблица решения защиты базы по живости pid, узнанности cwd и роли вызова.

    В песочнице `config.LOGS` один `run.json`, рядом каталог
    `artel-suite-base-*`. Pid — процесс теста (жив) либо несуществующий
    (мёртв); cwd отдаёт подменённый `lsof`: внутри базы, вне её или код 1
    (не узнан). Для мёртвого pid `lsof` отвечает путём внутри базы — живость
    обязана решать раньше cwd. Решение `live_suite_run_in(path, cleanup)`
    сверяется с таблицей критерия.

    Ловит мутацию: неузнанный cwd оставлен прежним `continue` (уборка
    получает `False` и удаляет базу живого прогона) либо защищает и при
    `cleanup=False` (сторож теряет находку), либо мёртвый pid не отсеян.
    """
    base = tempfile.mkdtemp(prefix="artel-suite-base-")
    pid = os.getpid() if pid_state == "alive" else dead_pid(stand.rng)
    inside = os.path.join(base, f"work-{stand.rng.randrange(1 << 20)}")
    os.mkdir(inside)
    outside = stand.root / f"elsewhere-{stand.rng.randrange(1 << 20)}"
    outside.mkdir()
    answers = {"inside": {pid: inside}, "outside": {pid: str(outside)},
               "unknown": {}}[cwd_state]
    write_run(stand, pid)
    journal = []
    with mock.patch.object(doctor.subprocess, "run", lsof_run(answers, journal)):
        decision = orphans.live_suite_run_in(Path(base), cleanup)
    assert decision is expected, (
        f"зерно: {stand.seed}; pid={pid_state}, cwd={cwd_state}, "
        f"cleanup={cleanup}; вызовы: {journal}")


@pytest.mark.parametrize("platform, link_readable, via_link", [
    ("linux", True, True),
    ("linux", False, False),
    ("darwin", True, False),
])
def test_ac4_process_cwd_source_by_platform(platform, link_readable, via_link):
    """Linux берёт cwd из `/proc/<pid>/cwd`, без ссылки и на macOS — из `lsof`.

    `sys.platform` подменён; `os.readlink` для `/proc/<pid>/cwd` отдаёт
    случайный путь либо бросает `OSError`; `subprocess.run` отвечает за
    `lsof` другим случайным путём и пишет журнал вызовов. Сверяется
    возвращённый cwd, журнал вызовов `lsof` и чтения ссылки `/proc`.

    Ловит мутацию: ссылка `/proc` не читается на Linux (cwd из `lsof`,
    журнал непуст), читается и на macOS (cwd из ссылки), либо её отказ не
    ведёт к `lsof` (cwd `None`).
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    pid = rng.randrange(2, 1 << 22)
    link_path = f"/artel-link-{rng.randrange(1 << 30)}/cwd"
    lsof_path = f"/artel-lsof-{rng.randrange(1 << 30)}/cwd"
    executable = f"lsof-{rng.randrange(1 << 30)}"
    journal = []
    proc_reads = []

    def readlink(path, *args, **kwargs):
        if os.fspath(path) == f"/proc/{pid}/cwd":
            proc_reads.append(os.fspath(path))
            if link_readable:
                return link_path
            raise OSError(errno.ENOENT, "ссылка недоступна", os.fspath(path))
        return REAL_READLINK(path, *args, **kwargs)

    with mock.patch.object(sys, "platform", platform), \
         mock.patch.object(os, "readlink", readlink), \
         mock.patch.object(doctor.subprocess, "run",
                           lsof_run({pid: lsof_path}, journal)):
        cwd = hung_test_watchdog.process_cwd(pid, executable)
    lsof_calls = [argv for argv in journal if argv and argv[0] == executable]
    context = f"зерно: {seed}; {platform}; вызовы: {journal}; /proc: {proc_reads}"
    if via_link:
        assert cwd == link_path, context
        assert lsof_calls == [], context
    else:
        assert cwd == lsof_path, context
        assert lsof_calls, context
    if platform == "darwin":
        assert proc_reads == [], context


def test_ac5_watchdog_reports_hung_pytest_despite_unknown_cwd_run(stand):
    """Сторож сообщает зависший pytest в базе без маркера при живом прогоне с неузнанным cwd.

    В `config.LOGS` — `run.json` с pid теста, его cwd не узнан (`lsof` —
    код 1, ссылка `/proc` недоступна). `ps` отдаёт pytest старше
    `config.HUNG_TEST_RUN_AGE_SEC`, `lsof` — его cwd внутри
    `artel-suite-base-*` без маркера владельца и канарейки. Алерты —
    подмена `doctor.alerts`. `check_hung_test_runs` (через
    `_find_hung_test_runs`) обязан дать находку `fail` с pid pytest и
    поднять алерт.

    Ловит мутацию: сторож зовёт защиту уборки (`cleanup=True`) — живой
    прогон с неузнанным cwd защищает базу, находки и алерта нет.
    """
    base = tempfile.mkdtemp(prefix="artel-suite-base-")
    hung_cwd = os.path.join(base, f"work-{stand.rng.randrange(1 << 20)}")
    os.mkdir(hung_cwd)
    write_run(stand, os.getpid())
    hung_pid = dead_pid(stand.rng)
    age = int(config.HUNG_TEST_RUN_AGE_SEC) + stand.rng.randrange(1, 3600)
    etime = f"{age // 3600}:{age // 60 % 60:02}:{age % 60:02}"
    journal = []
    lsof = lsof_run({hung_pid: hung_cwd}, journal)

    def run(argv, *args, **kwargs):
        if list(argv[:2]) == ["ps", "-axww"]:
            journal.append([str(part) for part in argv])
            return doctor.subprocess.CompletedProcess(
                argv, 0, f"{hung_pid} {etime} python -m pytest -q\n", "")
        return lsof(argv, *args, **kwargs)

    raised = []
    alerts = SimpleNamespace(
        raise_alert=lambda conn, *args, **kwargs: raised.append(args),
        open_alerts=lambda *args, **kwargs: [],
        auto_ack=lambda *args, **kwargs: None)
    with mock.patch.object(doctor.subprocess, "run", run), \
         mock.patch.object(doctor, "alerts", alerts):
        checks = doctor.check_hung_test_runs(object())
    context = f"зерно: {stand.seed}; {checks}; вызовы: {journal}"
    assert any(c.status == "fail" and re.search(rf"(?<!\d){hung_pid}(?!\d)", c.detail)
               for c in checks), context
    assert any(any(str(hung_pid) in str(part) for part in args)
               for args in raised), f"{context}; алерты: {raised}"
