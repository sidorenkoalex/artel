"""Изолированные опыты и независимый надзор (не механизм готовности стенда).

Отсечка 45 с, верхняя граница 48 с; 8 с на аварийную уборку. Надзор не использует часы,
таймауты или финализаторы испытываемой копии. Периодические снимки ps
нужны только для страховки дерева процессов, не для готовности Docker.
"""
import json
import contextlib
import hashlib
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

PATHS = "tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py"
RUN = "tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py"
EXEC_LIMIT = 45.0
EXEC_BOUND = 48.0
CLEAN_LIMIT = 8.0
FAULT_LIMIT = 8.0
PREPARED = set()
CASES = {
    "paths_context": (PATHS, "test_ac4_env_copy_removed_on_every_exit[socket_refusal]", "context", "hang"),
    "paths_config": (PATHS, "test_ac4_env_copy_removed_on_every_exit[config_timeout]", "config", "hang"),
    "paths_ni": (PATHS, "test_ac4_env_copy_removed_on_every_exit[ni_timeout]", "config_ni", "hang"),
    "paths_second": (PATHS, "test_ac8_second_config_failure_refused_with_argv[timeout]", "config_ni", "hang"),
    "run_code": (RUN, "test_ac5_config_failure_refused_without_stand[code]", "config", "code"),
    "run_json": (RUN, "test_ac5_config_failure_refused_without_stand[not_json]", "config", "not_json"),
    "run_hang": (RUN, "test_ac5_config_failure_refused_without_stand[hang]", "config", "hang"),
    "run_context": (RUN, "test_ac8_hanging_context_inspect_bounded", "context", "hang"),
}


@contextlib.contextmanager
def cleanup_deadline():
    """Независимый жёсткий предел уборки; прежний pytest alarm сохраняется."""
    started = time.monotonic()
    previous = signal.getsignal(signal.SIGALRM)
    remaining, interval = signal.getitimer(signal.ITIMER_REAL)
    def expired(signum, frame):
        raise AssertionError("страховка: уборка опыта превысила 8 с")
    signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, min(CLEAN_LIMIT, remaining) if remaining else CLEAN_LIMIT)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        if remaining:
            signal.setitimer(signal.ITIMER_REAL, max(0.001, remaining - (time.monotonic() - started)), interval)


def table():
    """Идентичность процесса включает время рождения: чужой PID не снимается."""
    p = subprocess.Popen(["/bin/ps", "-axo", "pid=,ppid=,pgid=,lstart=,stat="],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, start_new_session=True)
    try:
        out, err = p.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate(timeout=1)
        raise AssertionError("страховка: ps не ответил за 2 с")
    assert p.returncode == 0, err
    rows = {}
    for line in out.splitlines():
        bits = line.split()
        if len(bits) >= 9:
            rows[int(bits[0])] = (int(bits[1]), int(bits[2]), tuple(bits[3:8]), bits[8])
    return rows


def events(path):
    if not path.exists():
        return []
    answer = []
    for line in path.read_text().splitlines():
        try:
            answer.append(json.loads(line))
        except ValueError:
            # Последняя запись могла оборваться при аварийном SIGKILL.
            continue
    return answer


def family(rows, leader, known, registry):
    """Дополняет семейство потомками и зарегистрированными отдельными сеансами."""
    roots = {leader, *known}
    for e in events(registry):
        if e.get("event") == "spawn":
            roots.add(e["pid"])
    changed = True
    while changed:
        changed = False
        for pid, row in rows.items():
            if pid in roots or row[0] in roots:
                if pid not in roots:
                    roots.add(pid)
                    changed = True
                known.setdefault(pid, row[2])
    return {pid: row for pid, row in rows.items()
            if known.get(pid) == row[2] and "Z" not in row[3]}


def experiment(root, case, delay=0.0, fault="none", safety=False):
    """Возвращает протокол; assertion/ERROR/страховка остаются разными исходами."""
    table()  # Проверка доступности независимого надзора ДО запуска опыта.
    base = Path(tempfile.mkdtemp(prefix="cpx-", dir="/tmp")).resolve()
    repo, temp = base / "repo", base / "t"
    repo.mkdir()
    temp.mkdir()
    registry = base / "events.jsonl"
    proc = None
    write_life = None
    known = {}
    emergency = False
    started = time.monotonic()
    report = {}
    try:
        # Копируются зависимости тестового стенда, а не история/документы задачи.
        for name in ("orchestrator", "scripts", "templates", "skills"):
            shutil.copytree(Path(root) / name, repo / name,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (repo / "tests").mkdir()
        for name in ("__init__.py", "sandbox.py", "fixtures.py",
                     Path(PATHS).name, Path(RUN).name):
            shutil.copy2(Path(root) / "tests" / name, repo / "tests" / name)
        for path in Path(root).iterdir():
            if path.is_file() and (path.suffix in (".yaml", ".toml", ".ini")
                                   or path.name == "conftest.py"):
                shutil.copy2(path, repo / path.name)
        module, node, stage, cause = CASES[case]
        cfg = dict(repo=str(repo), temp=str(temp), registry=str(registry),
                   module=module, node=node, stage=stage, cause=cause,
                   delay=delay, fault=fault, safety=safety)
        config_path = base / "request.json"
        config_path.write_text(json.dumps(cfg))
        env = dict(os.environ)
        env["TMPDIR"] = str(temp)
        harness = str(Path(__file__).resolve().parent)
        env["PYTHONPATH"] = os.pathsep.join([harness, str(repo)])
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        command = [sys.executable, "-c", "import _child; _child.main()", str(config_path)]
        started = time.monotonic()
        with (base / "output.txt").open("w+") as output:
            read_life, write_life = os.pipe()
            env["CPX_PARENT_FD"] = str(read_life)
            try:
                proc = subprocess.Popen(command, cwd=repo, env=env,
                                        stdout=output, stderr=subprocess.STDOUT,
                                        start_new_session=True, pass_fds=(read_life,))
            finally:
                os.close(read_life)
            fault_started = None
            while proc.poll() is None and time.monotonic() - started < EXEC_LIMIT:
                announced = [e for e in events(registry) if e.get("event") == "fault_entered"]
                if announced and fault_started is None:
                    fault_started = time.monotonic()
                if fault_started is not None and time.monotonic() - fault_started >= FAULT_LIMIT:
                    break
                family(table(), proc.pid, known, registry)
                try:
                    proc.wait(timeout=0.08)
                except subprocess.TimeoutExpired:
                    pass
            elapsed = time.monotonic() - started
            assert elapsed < EXEC_BOUND, f"{case}/{fault}: превышен внешний предел {EXEC_BOUND} с"
            emergency = proc.poll() is None
            leftovers = family(table(), proc.pid, known, registry)
            report = dict(case=case, delay=delay, fault=fault,
                          execution_limit=EXEC_BOUND, watchdog_at=EXEC_LIMIT, fault_limit=FAULT_LIMIT, cleanup_limit=CLEAN_LIMIT,
                          elapsed=elapsed, emergency=emergency, rc=proc.poll(),
                          before_cleanup=sorted(leftovers), events=events(registry))
            output.seek(0)
            report["output"] = output.read()
    finally:
        if write_life is not None and proc is not None and proc.poll() is not None:
            os.close(write_life)
            write_life = None
        with cleanup_deadline():
            cleanup_start = time.monotonic()
            if proc is not None:
                while True:
                    live = family(table(), proc.pid, known, registry)
                    for pid in live:
                        try:
                            # Только проверенные собственные PID; охватывает setsid.
                            os.kill(pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                    if proc.poll() is None:
                        try:
                            proc.wait(timeout=0.1)
                        except subprocess.TimeoutExpired:
                            pass
                    if not live:
                        break
                    assert time.monotonic() - cleanup_start < CLEAN_LIMIT - 2, \
                        f"{case}/{fault}: аварийная уборка превысила предел"
            if write_life is not None:
                os.close(write_life)
                write_life = None
            ev = events(registry)
            remaining = [e["path"] for e in ev if e.get("event") == "temp"
                         and Path(e["path"]).exists()]
            report["resources_before_cleanup"] = remaining
            shutil.rmtree(base)
            report["cleanup_elapsed"] = time.monotonic() - cleanup_start
            report["resources_absent"] = not base.exists()
            report["processes_absent"] = (not family(table(), proc.pid, known, registry)
                                          if proc is not None else True)
            assert report["cleanup_elapsed"] < CLEAN_LIMIT, report
            assert report["resources_absent"] and report["processes_absent"], report
    published = dict(report)
    published["events"] = [e for e in report.get("events", [])
                           if e.get("event") not in ("spawn", "communicate") or e.get("own")]
    print("EXPERIMENT " + json.dumps(published, ensure_ascii=False), flush=True)
    return report


def successful(result):
    assert not result["emergency"], ("страховка: предел опыта; этап " +
                                     result["case"], result)
    assert result["rc"] == 0, result
    assert not result["before_cleanup"], ("стенд оставил процессы", result)
    assert not result["resources_before_cleanup"], ("стенд оставил ресурсы", result)


def rejected(result):
    assert not result["emergency"], ("страховка вместо проверки стенда", result)
    failures = [e for e in result["events"] if e.get("event") == "report"
                and e["when"] == "call" and e["outcome"] == "failed"]
    assert result["rc"] == 1 and failures, ("мутация не дала провала проверки", result)
    assert any(e.get("assertion") for e in failures), ("ERROR не краснота", result)
    assert not result["before_cleanup"], result
    assert not result["resources_before_cleanup"], result


def preparation_is_separate(root, case="paths_context"):
    """Общее различающее наблюдение, чтобы каждый опыт был красным на базе.

    Это поведение AC-1–AC-3, не проверка наличия имени нового механизма.
    Отрицательный опыт исполняется ДО этой проверки, в том числе на базе.
    """
    fingerprint = tuple(hashlib.sha256((Path(root) / p).read_bytes()).hexdigest() for p in (PATHS, RUN))
    fingerprint = (case, fingerprint)
    if fingerprint in PREPARED:
        return
    result = experiment(root, case, delay=1.25, fault="order")
    successful(result)
    ev = result["events"]
    commands = [(i, e) for i, e in enumerate(ev)
                if e.get("event") == "communicate" and e.get("own")]
    assert commands, result
    for index, command in commands:
        assert any(e.get("event") == "journal" and e["pid"] == command["pid"]
                   for e in ev[:index]), ("секунда началась до готовности текущего запуска", result)
    PREPARED.add(fingerprint)
