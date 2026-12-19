"""Адресное разрешение уборки и сохранение неподтверждённого запуска.

Группа: долгоживущий
Красен до реализации: публичные cleanup_decision, cleanup_protected и orphan_temp_dirs отсутствуют; тесты сначала проверяют их наличие.
"""

import contextlib
import io
import json
import multiprocessing
import os
import select
import signal
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import canary, catalog, config, doctor, liveness, store
from orchestrator.doctor import orphans


@pytest.mark.parametrize("case,remove,reason", [
    ("never_started", True, "confirmed"),
    ("stopped", True, "confirmed"),
    ("not_started", True, "not_started"),
    ("not_started_bad_message", True, "not_started"),
    ("unknown_confirmed", True, "confirmed"),
    ("unknown_silent", False, "unconfirmed"),
    ("old_driver", False, "unconfirmed"),
    ("foreign_source", False, "unconfirmed"),
    ("foreign_run", False, "unconfirmed"),
    ("foreign_clone", False, "unconfirmed"),
    ("foreign_origin", False, "unconfirmed"),
    ("reused_paths", False, "unconfirmed"),
    ("not_final", False, "unconfirmed"),
    ("integer_final", False, "unconfirmed"),
    ("string_final", False, "unconfirmed"),
    ("live_role", False, "unconfirmed"),
    ("missing_source_run_id", False, "unconfirmed"),
    ("missing_run_id", False, "unconfirmed"),
    ("missing_clone", False, "unconfirmed"),
    ("missing_origin", False, "unconfirmed"),
    ("missing_final", False, "unconfirmed"),
    ("missing_role_state", False, "unconfirmed"),
    ("empty_message", False, "unconfirmed"),
    ("list_message", False, "unconfirmed"),
    ("string_message", False, "unconfirmed"),
    ("pid_only", False, "unconfirmed"),
    ("suite_only", False, "unconfirmed"),
    ("file_only", False, "unconfirmed"),
    ("flag_only", False, "unconfirmed"),
    ("timeout_only", False, "unconfirmed"),
    ("empty_run", False, "unconfirmed"),
    ("none_run", False, "unconfirmed"),
    ("list_run", False, "unconfirmed"),
    ("run_missing_run_id", False, "unconfirmed"),
    ("run_missing_clone", False, "unconfirmed"),
    ("run_missing_origin", False, "unconfirmed"),
    ("run_missing_process_state", False, "unconfirmed"),
    ("run_empty_run_id", False, "unconfirmed"),
    ("run_empty_clone", False, "unconfirmed"),
    ("run_empty_origin", False, "unconfirmed"),
    ("run_number_run_id", False, "unconfirmed"),
    ("run_number_clone", False, "unconfirmed"),
    ("run_number_origin", False, "unconfirmed"),
    ("run_bad_state", False, "unconfirmed"),
])
def test_ac1_cleanup_requires_complete_final_confirmation(case, remove, reason):
    """По одному портим признаки полного собственного подтверждения.

    Ловит мутацию: игнорирование source_run_id, пути, окончательности или
    состояния роли разрешает удаление на соответствующем отрицательном входе;
    приравнивание unknown к not_started разрешает уборку молчащего запуска.
    """
    assert hasattr(canary, "cleanup_decision"), "cleanup_decision ещё нет"
    # Пути одинаковы у двух попыток: старое сообщение нельзя принять заново.
    run = {"run_id": "run-A", "clone": "/tmp/artel-canary-A",
           "origin": "/tmp/artel-canary-origin-A", "process_state": "started"}
    message = {**{key: run[key] for key in ("run_id", "clone", "origin")},
               "source_run_id": "run-A", "final": True,
               "role_state": "never_started"}
    if case == "stopped":
        message["role_state"] = "stopped"
    elif case.startswith("not_started"):
        run["process_state"] = "not_started"
        message = None if case == "not_started" else {"final": False}
    elif case.startswith("unknown_"):
        run["process_state"] = "unknown"
        if case == "unknown_silent":
            message = None
    elif case == "old_driver":
        message = None
    elif case.startswith("foreign_"):
        key = {"source": "source_run_id", "run": "run_id",
               "clone": "clone", "origin": "origin"}[case.removeprefix("foreign_")]
        message[key] = "run-B" if key.endswith("id") else "/tmp/foreign-B"
    elif case == "reused_paths":
        run["run_id"] = "run-B"
    elif case in ("not_final", "integer_final", "string_final"):
        message["final"] = {"not_final": False, "integer_final": 1,
                            "string_final": "true"}[case]
    elif case == "live_role":
        message["role_state"] = "running"
    elif case.startswith("missing_"):
        del message[case.removeprefix("missing_")]
    elif case in ("empty_message", "list_message", "string_message"):
        message = {"empty_message": {}, "list_message": [],
                   "string_message": "never_started"}[case]
    elif case.endswith("_only"):
        message = {"pid_only": {"pid": 4123},
                   "suite_only": {"suite_pid": 4124},
                   "file_only": {"file": "/tmp/role-stopped.json"},
                   "flag_only": {"ARTEL_ROLE_STOPPED": "1"},
                   "timeout_only": {"timeout": True}}[case]
    elif case in ("empty_run", "none_run", "list_run"):
        run = {"empty_run": {}, "none_run": None, "list_run": []}[case]
    elif case.startswith("run_missing_"):
        del run[case.removeprefix("run_missing_")]
    elif case.startswith(("run_empty_", "run_number_")):
        prefix = "run_empty_" if case.startswith("run_empty_") else "run_number_"
        key = case.removeprefix(prefix)
        run[key] = "" if prefix == "run_empty_" else 13
        message[key] = run[key]
        if key == "run_id":
            message["source_run_id"] = run[key]
    elif case == "run_bad_state":
        run["process_state"] = "finished"
    assert canary.cleanup_decision(run, message) == {"remove": remove, "reason": reason}


@pytest.mark.parametrize("case,protected", [
    ("clone", True), ("origin", True), ("dead_owner", True),
    ("ordinary_orphan", False), ("copied_marker", False),
    ("foreign_run_id", False), ("foreign_clone", False),
    ("foreign_origin", False), ("confirmed", False),
    ("integer_unconfirmed", False), ("string_unconfirmed", False),
    ("missing_unconfirmed", False),
    ("missing_run_id", False), ("missing_clone", False), ("missing_origin", False),
    ("registration_missing_run_id", False),
    ("registration_missing_clone", False),
    ("registration_missing_origin", False),
    ("no_registration", False), ("no_pair", False),
    ("list_registration", False), ("list_pair", False),
    ("empty_run_id", False), ("number_run_id", False),
    ("empty_clone", False), ("number_clone", False),
    ("empty_origin", False), ("number_origin", False),
    ("none_candidate", False), ("number_candidate", False),
])
def test_ac2_only_registered_retained_pair_is_protected(case, protected):
    """Отдельно удерживаются обе части пары, без доверия копии её записи.

    Ловит мутацию: проверка только клона теряет origin; защита префикса
    сохраняет обычную сироту; пропуск поля регистрации принимает чужую пару.
    """
    assert hasattr(orphans, "cleanup_protected"), "cleanup_protected ещё нет"
    registered = {"run_id": "run-A", "clone": "/tmp/artel-canary-A",
                  "origin": "/tmp/artel-canary-origin-A"}
    retained = {**registered, "unconfirmed": True}
    candidate = registered["origin" if case == "origin" else "clone"]
    if case == "dead_owner":
        # Живость не является входом чистого правила; ноль явно не живой PID.
        registered["owner_pid"] = 0
    elif case in ("ordinary_orphan", "copied_marker"):
        candidate = "/tmp/artel-canary-C"
        if case == "ordinary_orphan":
            registered = retained = None
    elif case.startswith("foreign_"):
        retained[case.removeprefix("foreign_")] = "foreign-B"
    elif case in ("confirmed", "integer_unconfirmed", "string_unconfirmed"):
        retained["unconfirmed"] = {"confirmed": False, "integer_unconfirmed": 1,
                                   "string_unconfirmed": "true"}[case]
    elif case.startswith("missing_"):
        del retained[case.removeprefix("missing_")]
    elif case.startswith("registration_missing_"):
        del registered[case.removeprefix("registration_missing_")]
    elif case in ("no_registration", "list_registration"):
        registered = None if case == "no_registration" else []
    elif case in ("no_pair", "list_pair"):
        retained = None if case == "no_pair" else []
    elif case.startswith(("empty_", "number_")) and case != "number_candidate":
        prefix = "empty_" if case.startswith("empty_") else "number_"
        key = case.removeprefix(prefix)
        registered[key] = retained[key] = "" if prefix == "empty_" else 17
    elif case in ("none_candidate", "number_candidate"):
        candidate = None if case == "none_candidate" else 17
    assert orphans.cleanup_protected(candidate, registered, retained) is protected


def _receive(connection):
    """Ограниченный барьер IPC, без опроса по времени."""
    if not connection.poll(25):
        raise TimeoutError("стенд не достиг барьера за 25 с")
    event = connection.recv()
    if event.get("event") == "error":
        raise RuntimeError(event["traceback"])
    return event


def _stop_process(proc):
    """Снимает только собственную группу и обязательно забирает ребёнка."""
    if proc is None:
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    if hasattr(proc, "wait"):
        proc.wait(timeout=5)
    else:
        proc.join(5)
        if proc.is_alive():
            raise TimeoutError("собственный процесс не завершился после SIGKILL")


@contextlib.contextmanager
def _child_sandbox(paths, temp_root):
    """В новом интерпретаторе восстановить real_git без соединений родителя."""
    from types import SimpleNamespace
    from tests import sandbox as fixture

    root = temp_root.parent.parent
    assert paths["ROOT"] == root
    assert paths["DB"] == root / ".artel" / "state.db"
    assert all(path.resolve().is_relative_to(root.resolve()) for path in paths.values())
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.multiple(config, **paths))
        stack.enter_context(mock.patch.object(tempfile, "tempdir", str(temp_root)))
        case = SimpleNamespace(root=root, addCleanup=stack.callback)
        fixture.isolate_keychain_and_role(case)
        fixture.isolate_prune_temp(case)
        yield


def _doctor_process(connection, temp_root, home, paths):
    """Реальная починка получает список до старта A и отдаёт его после смерти A."""
    os.setsid()
    output = io.StringIO()
    original = orphans.orphan_temp_dirs
    first = True

    def barrier():
        nonlocal first
        found = original()
        if first:
            first = False
            connection.send({"event": "searched", "paths": [str(p) for p in found]})
            event = _receive(connection)
            if event["event"] != "resume":
                raise RuntimeError("неверная команда барьера починки")
        return found

    try:
        # Для настоящего поиска оставляем локальные инструменты, без CLI
        # провайдеров и хостинга при последующих проверках doctor.
        import shutil

        tools = temp_root / "doctor-bin"
        tools.mkdir()
        for name in ("git", "ps", "sh"):
            (tools / name).symlink_to(shutil.which(name))
        (tools / "python3").symlink_to(sys.executable)
        os.environ["PATH"] = str(tools)
        # У doctor нет внешних проектов; все остальные пути переданы
        # от real_git. Список починки и повторная защита не подменяются.
        empty_targets = temp_root / "doctor-targets.yaml"
        empty_targets.write_text("targets: {}\n", encoding="utf-8")
        with mock.patch.object(Path, "home", return_value=home), \
             _child_sandbox(paths, temp_root), \
             mock.patch.object(config, "TARGETS", empty_targets), \
             mock.patch.object(orphans, "orphan_temp_dirs", barrier), \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            try:
                doctor.cmd_doctor(fix=True)
            except SystemExit as exc:
                # Остальные проверки doctor вправе диагностировать неполный
                # учебный пульт. Их код не является вердиктом AC-3.
                output.write(f"doctor exit: {exc.code}\n")
            found_after = original()
        connection.send({"event": "fixed", "paths": [str(p) for p in found_after],
                         "output": output.getvalue()})
    except BaseException:
        connection.send({"event": "error", "traceback": traceback.format_exc(),
                         "output": output.getvalue()})
    finally:
        connection.close()


def _owner_process(connection, temp_root, home, clone, origin, sha, paths):
    """Настоящая команда и приёмник; локальные процессы заменяют только ведение."""
    os.setsid()
    output = io.StringIO()
    children = []
    calls = []
    decisions = []
    original_popen = subprocess.Popen
    original_mkdtemp = tempfile.mkdtemp
    original_decision = canary.cleanup_decision
    original_run = subprocess.run
    reservations = {"artel-canary-": clone, "artel-canary-origin-": origin}

    def reserve(*args, **kwargs):
        prefix = kwargs.get("prefix")
        if prefix in reservations:
            return str(reservations.pop(prefix))
        return original_mkdtemp(*args, **kwargs)

    def observe(run, confirmation):
        result = original_decision(run, confirmation)
        # Копия только для наблюдения: вход и выход рабочего решения неизменны.
        decisions.append(json.loads(json.dumps({"run": run, "confirmation": confirmation,
                                               "result": result})))
        return result

    def bounded_run(argv, *args, **kwargs):
        kwargs.setdefault("timeout", 20)
        kwargs.setdefault("start_new_session", True)
        return original_run(argv, *args, **kwargs)

    def launch(argv, *args, **kwargs):
        kwargs.setdefault("start_new_session", True)
        if list(argv[:3]) != [sys.executable, "-m", canary.CANARY_DRIVE_MODULE]:
            return original_popen(argv, *args, **kwargs)
        calls.append(list(argv))
        # Безопасна и ошибочно запущенная вторая задача; все её процессы
        # попадают в ту же обязательную уборку стенда.
        suite = original_popen([sys.executable, "-c", "import signal; signal.pause()"],
                               cwd=kwargs["cwd"], start_new_session=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        children.append(suite)
        run_file = config.LOGS / "suite-run" / "fixture" / "run.json"
        run_file.parent.mkdir(parents=True, exist_ok=True)
        run_file.write_text(json.dumps({"pid": suite.pid}), encoding="utf-8")
        # Ведущий молчит, не получает роль и не посылает подтверждение.
        ready_read, ready_write = os.pipe()
        try:
            drive_kwargs = {**kwargs, "pass_fds": (*kwargs.get("pass_fds", ()), ready_write)}
            drive = original_popen([sys.executable, "-c",
                                   "import os,signal,sys; print('drive-live', flush=True); "
                                   "os.write(int(sys.argv[1]),b'R'); signal.pause()",
                                   str(ready_write)], *args, **drive_kwargs)
            children.append(drive)
            ready, _, _ = select.select([ready_read], [], [], 10)
            if not ready or os.read(ready_read, 1) != b"R":
                raise TimeoutError("ведущий не сообщил готовность")
        finally:
            os.close(ready_read)
            os.close(ready_write)
        env = kwargs.get("env", {})
        if len(calls) == 1:
            required = ["ARTEL_CANARY_CLEANUP_FD", "ARTEL_CANARY_RUN_ID",
                        "ARTEL_CANARY_CLONE", "ARTEL_CANARY_ORIGIN"]
            assert all(name in env for name in required), "нет канала запуска из ANSWER-4"
            fd_a = int(env["ARTEL_CANARY_CLEANUP_FD"])
            assert fd_a > 2 and fd_a in kwargs.get("pass_fds", ())
            assert env["ARTEL_CANARY_RUN_ID"]
            assert env["ARTEL_CANARY_CLONE"] == str(clone)
            assert env["ARTEL_CANARY_ORIGIN"] == str(origin)
            # B открыт при ещё открытом A: его номер не может занять номер A.
            read_b, write_b = os.pipe()
            sender = None
            try:
                assert write_b != fd_a and read_b != fd_a
                message = {"source_run_id": env["ARTEL_CANARY_RUN_ID"],
                           "run_id": env["ARTEL_CANARY_RUN_ID"],
                           "clone": str(clone), "origin": str(origin),
                           "final": True, "role_state": "never_started"}
                payload = json.dumps(message).encode() + b"\n"
                script = (
                    "import errno,os,sys\n"
                    "a,b=int(sys.argv[1]),int(sys.argv[2])\n"
                    "try: os.fstat(a)\n"
                    "except OSError as e:\n"
                    " assert e.errno == errno.EBADF\n"
                    "else: raise AssertionError('fd A неожиданно открыт; отправка запрещена')\n"
                    "os.write(b,sys.argv[3].encode())\n"
                    "print('A=EBADF; B=sent',flush=True)\n"
                )
                sender = original_popen([sys.executable, "-c", script, str(fd_a),
                                         str(write_b), payload.decode()],
                                        close_fds=True, pass_fds=(write_b,),
                                        start_new_session=True, stdout=subprocess.PIPE,
                                        stderr=subprocess.PIPE)
                children.append(sender)
                sent_out, sent_err = sender.communicate(timeout=10)
                assert sender.returncode == 0, sent_err.decode()
                os.close(write_b)
                write_b = None
                received = os.read(read_b, len(payload) + 1)
                assert received == payload
                connection.send({"event": "started", "run_id": message["run_id"],
                                 "fd_a": fd_a, "fd_b": int(sender.args[-2]),
                                 "sender": sent_out.decode(), "payload": message,
                                 "drive": drive.pid, "suite": suite.pid,
                                 "alive": [drive.poll() is None, suite.poll() is None]})
                assert _receive(connection)["event"] == "timeout"
            finally:
                if write_b is not None:
                    os.close(write_b)
                os.close(read_b)
                if sender is not None:
                    _stop_process(sender)
        return drive

    try:
        with mock.patch.object(Path, "home", return_value=home), \
             _child_sandbox(paths, temp_root), \
             mock.patch.object(tempfile, "mkdtemp", reserve), \
             mock.patch.object(catalog, "cmd_init"), \
             mock.patch.object(subprocess, "Popen", launch), \
             mock.patch.object(subprocess, "run", bounded_run), \
             mock.patch.object(canary, "cleanup_decision", observe), \
             mock.patch.object(canary, "CANARY_DRIVE_TIMEOUT_SEC", 0), \
             contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            # Срок лишь в этом процессе исчерпан сразу после барьера F2:
            # настоящий wait(0) даёт TimeoutExpired, рабочая уборка исполняется.
            before = len(store.all_canary_runs(store.db()))
            try:
                canary.cmd_canary(k=2, sha=sha, templates=["first", "second"])
                exit_code = None
            except SystemExit as exc:
                exit_code = exc.code
            rows = [dict(row) for row in store.all_canary_runs(store.db())][before:]
            connection.send({"event": "command_done", "code": exit_code,
                             "calls": calls, "rows": rows, "decisions": decisions,
                             "output": output.getvalue(),
                             "children": [[p.pid, p.poll()] for p in children]})
    except BaseException:
        connection.send({"event": "error", "traceback": traceback.format_exc(),
                         "output": output.getvalue()})
    finally:
        for proc in reversed(children):
            _stop_process(proc)
        connection.close()


def test_ac3_timeout_retains_pair_across_owner_death_and_stale_doctor_search(real_git, monkeypatch):
    """Один запуск связывает канал, команду, БД и оба рубежа защиты doctor.

    Ловит мутацию: продолжение очереди даёт второй запуск, двойной учёт — две
    строки; доверие чужому каналу удаляет A; защита только поиска удаляет A
    после барьера, а защита всего префикса оставляет незарегистрированную C.
    """
    assert hasattr(orphans, "orphan_temp_dirs"), "публичного поиска F3 ещё нет"
    assert hasattr(canary, "cleanup_decision"), "публичного решения F2 ещё нет"
    sandbox = real_git
    sandbox.use_role_map()
    temp_root = sandbox.root / ".artel" / "isolated-temp"
    temp_root.mkdir(parents=True)
    home = sandbox.root / ".artel" / "isolated-home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    pool = home / config.CANARY_POOL_DIRNAME
    pool.mkdir()
    for name in ("first", "second"):
        (pool / f"{name}.md").write_text("# локальная задача\n", encoding="utf-8")
    entry = sandbox.root / canary.CANARY_DRIVE_ENTRY
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text("# Локальный процесс стенда заменяет только ведение.\n", encoding="utf-8")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "local drive fixture")
    sha = sandbox.git("rev-parse", "HEAD").strip()
    # A, origin A и C различают адресную защиту от защиты всего префикса.
    clone = temp_root / "artel-canary-A"
    origin = temp_root / "artel-canary-origin-A"
    ordinary = temp_root / "artel-canary-C"
    for directory in (clone, origin, ordinary):
        directory.mkdir()
    fake_registration = {"run_id": "run-C", "clone": str(ordinary),
                         "origin": str(ordinary), "unconfirmed": True}
    (ordinary / "cleanup-registration.json").write_text(
        json.dumps({"registered_run": fake_registration,
                    "retained_pair": fake_registration}), encoding="utf-8")
    monkeypatch.setenv("TMPDIR", str(temp_root))
    # Чужие унаследованные данные не должны стать каналом нового запуска.
    monkeypatch.setenv("ARTEL_CANARY_RUN_ID", "inherited-run")
    monkeypatch.setenv("ARTEL_CANARY_CLEANUP_FD", "2")
    monkeypatch.setenv("ARTEL_CANARY_CLONE", "/tmp/inherited-clone")
    monkeypatch.setenv("ARTEL_CANARY_ORIGIN", "/tmp/inherited-origin")
    # Передаём только пути. После fork закрытие унаследованной SQLite
    # может аварийно завершить doctor ещё до поиска F3.
    from tests.sandbox import ALL_CONFIG_ATTRS

    paths = {name: getattr(config, name) for name in (*ALL_CONFIG_ATTRS, "ROLES")}
    context = multiprocessing.get_context("spawn")
    fix_parent, fix_child = context.Pipe()
    owner_parent, owner_child = context.Pipe()
    fix_proc = owner_proc = possible_role = neighbour = None
    try:
        # Исполнитель и соседняя группа принадлежат стенду, не владельцу A.
        # EOF stdin задаёт конечную управляемую жизнь без sleep/опроса.
        for kind in ("role", "neighbour"):
            proc = subprocess.Popen([sys.executable, "-c",
                                     "import sys; sys.stdin.buffer.read()"],
                                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, start_new_session=True,
                                    cwd=temp_root)
            if kind == "role":
                possible_role = proc
            else:
                neighbour = proc
        fix_proc = context.Process(target=_doctor_process,
                                   args=(fix_child, temp_root, home, paths))
        fix_proc.start()
        searched = _receive(fix_parent)
        assert searched["event"] == "searched"
        assert {str(clone), str(origin), str(ordinary)} <= set(searched["paths"])
        owner_proc = context.Process(target=_owner_process,
                                     args=(owner_child, temp_root, home, clone, origin, sha, paths))
        owner_proc.start()
        started = _receive(owner_parent)
        assert started["event"] == "started"
        assert started["alive"] == [True, True]
        assert started["run_id"] != "inherited-run"
        assert started["fd_a"] != started["fd_b"]
        assert started["sender"] == "A=EBADF; B=sent\n"
        assert liveness.owner_pid(clone) == owner_proc.pid
        assert liveness.owner_pid(origin) == owner_proc.pid
        owner_parent.send({"event": "timeout"})
        done = _receive(owner_parent)
        assert done["event"] == "command_done"
        owner_proc.join(10)
        assert not owner_proc.is_alive() and owner_proc.exitcode == 0
        assert not liveness.owner_alive(clone)
        assert done["code"] == 1, done
        assert len(done["calls"]) == 1, done
        assert len(done["rows"]) == 1, done
        assert done["rows"][0]["verdict"] != "green"
        observations = [item for item in done["decisions"]
                        if item["run"].get("clone") == str(clone)
                        and item["run"].get("process_state") in ("started", "unknown")]
        assert observations, "рабочий приёмник не передал результат в cleanup_decision"
        for item in observations:
            assert item["result"] == {"remove": False, "reason": "unconfirmed"}
            confirmation = item["confirmation"]
            assert confirmation is None or not (
                confirmation.get("source_run_id") == started["run_id"]
                and confirmation.get("final") is True)
        states = dict(done["children"])
        assert states[started["drive"]] is not None
        assert states[started["suite"]] is not None
        assert possible_role.poll() is None and neighbour.poll() is None
        assert clone.is_dir() and origin.is_dir()
        # Диагностика после смерти владельца должна оставаться доступной.
        log_files = [p for p in (sandbox.root / ".artel").rglob("*")
                     if p.is_file() and not p.is_relative_to(temp_root)
                     and ".git" not in p.parts]
        log_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in log_files)
        diagnostics = done["output"] + log_text
        assert str(clone) in diagnostics and str(origin) in diagnostics
        assert "unconfirmed" in diagnostics or "неподтвержд" in diagnostics or "неизвест" in diagnostics
        assert "drive-live" in log_text
        fix_parent.send({"event": "resume"})
        fixed = _receive(fix_parent)
        fix_proc.join(10)
        assert fixed["event"] == "fixed", fixed
        assert not fix_proc.is_alive() and fix_proc.exitcode == 0
        assert clone.is_dir() and origin.is_dir(), fixed
        assert not ordinary.exists(), fixed
        assert str(clone) not in fixed["paths"] and str(origin) not in fixed["paths"]
        assert possible_role.poll() is None and neighbour.poll() is None
    finally:
        for connection, event in ((fix_parent, "resume"), (owner_parent, "timeout")):
            try:
                connection.send({"event": event})
            except (BrokenPipeError, OSError):
                pass
        for proc in (owner_proc, fix_proc, possible_role, neighbour):
            if proc is not None:
                if hasattr(proc, "join"):
                    proc.join(10)
                _stop_process(proc)
        for connection in (fix_parent, fix_child, owner_parent, owner_child):
            connection.close()
