"""Локальные имитаторы разовых проб; не источник ожиданий."""
import copy
import contextlib
import importlib.util
import itertools
import json
import os
import select
import signal
import sqlite3
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from types import SimpleNamespace
from pathlib import Path
from unittest import mock



def read_message(fd, timeout=15):
    """Одно ограниченное ожидание события, не опрос времени реализации."""
    data = bytearray()
    while not data.endswith(b"\n"):
        if not select.select([fd], [], [], timeout)[0]:
            raise TimeoutError("стенд не получил событие")
        byte = os.read(fd, 1)
        if not byte:
            raise EOFError(f"канал закрыт на {data!r}")
        data.extend(byte)
    return json.loads(data)


def write_message(fd, kind, **values):
    """Короткие события pipe; имитатор не посылает полномочий на сигнал."""
    os.write(fd, (json.dumps({"event": kind, **values}) + "\n").encode())


ROLE_SCRIPT = r'''
import json, os, select, signal, sys
events, control, stubborn = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3] == "yes"
# Дескриптор жизни наследуют только роль и потомок; EOF означает их выход.
life = int(sys.argv[4])
safety, witness = int(sys.argv[5]), int(sys.argv[6])
def note(kind, **data):
    os.write(events, (json.dumps(dict(event=kind, **data)) + "\n").encode())
ready_r, ready_w = os.pipe()
child = os.fork()
if child == 0:
    os.close(ready_r)
    def term(signum, frame):
        note("descendant_term", pid=os.getpid(), pgid=os.getpgrp())
        if not stubborn:
            sys.exit(0)
    signal.signal(signal.SIGTERM, term)
    os.write(ready_w, b"R")
    os.close(ready_w)
    select.select([safety], [], [], 90)
    os._exit(0)
os.close(ready_w)
if not select.select([ready_r], [], [], 10)[0] or os.read(ready_r, 1) != b"R":
    raise RuntimeError("потомок не готов")
os.close(ready_r)
note("role_ready", pid=os.getpid(), pgid=os.getpgrp(), descendant=child)
select.select([safety], [], [], 90)
os._exit(0)
'''


def safety_watch(settings):
    """Закрытие канала владельцем завершает имитатор даже до публикации PID.

    Только тестовый finally закрывает канал. До него сторож не участвует
    в проверяемой остановке. Дескриптор witness удерживается до выхода ОС.
    """
    def watch():
        select.select([settings["safety_read"]], [], [], 90)
        os._exit(97)
    threading.Thread(target=watch, daemon=True).start()


def controlled_driver(settings, argv):
    """Новый ведущий и реальный runner; подменяется только платная работа.

    Запускается в отдельном интерпретаторе со штатным окружением канала.
    Все подмены принадлежат локальному стенду и снимаются ExitStack.
    """
    from orchestrator import (agent_log, auto, canary_drive, catalog, checkpoint, cleanup,
                              config, models, providers, runner, store, workspace)

    safety_watch(settings)
    event_fd, control_fd = settings["events"], settings["control"]
    task_id = settings["task_id"]
    actual_popen = subprocess.Popen
    groups = []
    role_command = [sys.executable, "-u", "-c", ROLE_SCRIPT,
                    str(event_fd), str(control_fd), "yes" if settings["stubborn"] else "no",
                    str(settings["life_fd"]), str(settings["safety_read"]), str(settings["witness_write"])]
    provider = providers.get("claude")
    # Никакого настоящего провайдера, токенов или окружения пользователя.
    environment = {"PATH": os.environ.get("PATH", ""), "PYTHONUNBUFFERED": "1"}
    for name in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        environment[name] = "local-test"
    original_update = store.update_lease_pgid
    stopping = {"active": False, "term": False, "pid": None}

    def new_task(title, **kwargs):
        with contextlib.closing(store.db()) as conn:
            store.create_schema(conn)
            store.insert_task(conn, task_id, title, "in_dev", "task/synthetic",
                              "artel", 25.0, is_canary=True)
        write_message(event_fd, "task_created", task_id=task_id)
        return task_id

    def launch(cmd, *args, **kwargs):
        if cmd == role_command and groups:
            write_message(event_fd, "extra_role_attempt")
            raise RuntimeError("повторный запуск роли в стенде")
        if cmd == role_command:
            kwargs["pass_fds"] = (*kwargs.get("pass_fds", ()), event_fd, control_fd, settings["life_fd"], settings["safety_read"], settings["witness_write"])
        proc = actual_popen(cmd, *args, **kwargs)
        if cmd == role_command:
            groups.append(proc)
            os.close(settings["life_fd"])
            if settings.get("safety_fd") is not None:
                write_message(settings["safety_fd"], "safety_group", pgid=proc.pid)
        return proc

    def published(conn, current_task, pgid):
        stopping["pid"] = pgid
        write_message(event_fd, "before_publication", task_id=current_task, pgid=pgid,
                      lease_present=store.lease_row(conn, current_task) is not None)
        if settings.get("attack") == "window":
            if read_message(control_fd)["event"] != "interrupt":
                raise RuntimeError("нет сигнала в окне публикации")
            stopping["active"] = True
            os.kill(os.getpid(), signal.SIGTERM)
        command = read_message(control_fd)
        if command["event"] != "continue":
            raise RuntimeError(f"неожиданное событие: {command}")
        stopping["active"] = True
        result = original_update(conn, current_task, pgid)
        write_message(event_fd, "publication_allowed", pgid=pgid)
        return result

    def step(current_task, *args, **kwargs):
        with contextlib.closing(store.db()) as conn:
            if settings.get("no_roles"):
                store.update_task(conn, current_task, state="merge_gate", spent_usd=2.0)
                write_message(event_fd, "merge_gate", task_id=current_task)
                return
            store.update_task(conn, current_task, spent_usd=1.25)
            store.journal(conn, current_task, "developer", "agent run finished", "synthetic first step")
            store.update_task(conn, current_task, spent_usd=3.75)
            write_message(event_fd, "committed", amount=3.75, task_id=current_task)
            runner.run_agent_once(conn, current_task, "developer", "synthetic local role", 1,
                                  project="artel")
        # Если рабочая остановка ошибочно вернула управление как успех,
        # следующий проход тоже наблюдаем, но не оставляем новые процессы.
        write_message(event_fd, "step_returned")
        raise RuntimeError("неожиданное продолжение после прерывания")

    try:
        with contextlib.ExitStack() as stack:
            for name, value in settings.get("paths", {}).items():
                stack.enter_context(mock.patch.object(config, name, Path(value)))
            config.DB.parent.mkdir(parents=True, exist_ok=True)
            with contextlib.closing(store.db()) as conn:
                store.create_schema(conn)
            stack.enter_context(mock.patch.object(catalog, "cmd_new", new_task))
            stack.enter_context(mock.patch.object(workspace, "ensure", return_value=(config.ROOT, None)))
            stack.enter_context(mock.patch.object(auto, "cmd_auto", step))
            if settings.get("no_roles"):
                def finish_task(current_task, *args, **kwargs):
                    with contextlib.closing(store.db()) as conn:
                        store.update_task(conn, current_task, state="killed")
                stack.enter_context(mock.patch.object(cleanup, "cmd_kill", finish_task))
            stack.enter_context(mock.patch.object(models, "resolve_task_role", return_value=None))
            stack.enter_context(mock.patch.object(providers, "for_role", return_value=provider))
            stack.enter_context(mock.patch.object(type(provider), "command", return_value=role_command))
            stack.enter_context(mock.patch.object(runner, "role_env", return_value=environment))
            stack.enter_context(mock.patch.object(runner, "role_cwd", return_value=config.ROOT))
            stack.enter_context(mock.patch.object(checkpoint, "main_copy_watch_start", return_value=None))
            stack.enter_context(mock.patch.object(agent_log, "executor_fingerprint", return_value=("local", "local")))
            stack.enter_context(mock.patch.object(runner, "RoleRequestExecutor"))
            stack.enter_context(mock.patch.object(subprocess, "Popen", launch))
            stack.enter_context(mock.patch.object(store, "update_lease_pgid", published))
            if settings.get("observe_source"):
                from orchestrator import canary_interruption as subject

                address = subject.addressed_group_id
                observe = subject.observe_group
                send = subject.send_group_signal
                if settings.get("attack") in ("own_snapshot", "foreign_snapshot"):
                    original_db = store.db
                    original_expense = subject.expense_decision
                    def database():
                        connection = original_db()
                        def authorize(action, table, column, database_name, source):
                            if action == sqlite3.SQLITE_READ and table == "tasks" and column == "spent_usd" and stopping["term"]:
                                write_message(event_fd, "final_read_denied", task_id=task_id)
                                return sqlite3.SQLITE_DENY
                            return sqlite3.SQLITE_OK
                        connection.set_authorizer(authorize)
                        return connection
                    def expense(identity, final_snapshot, previous_snapshot, unfinished):
                        incoming = copy.deepcopy(previous_snapshot)
                        selected = copy.deepcopy(previous_snapshot)
                        if settings["attack"] == "foreign_snapshot" and selected is not None:
                            selected["identity"]["attempt_id"] = "another-attempt"
                        result = original_expense(identity, final_snapshot, selected, unfinished)
                        write_message(event_fd, "expense_result", identity=identity, final=final_snapshot,
                                      incoming=incoming, selected=selected, result=result)
                        return result
                    stack.enter_context(mock.patch.object(store, "db", database))
                    stack.enter_context(mock.patch.object(subject, "expense_decision", expense))

                def addressed(created):
                    actual = address(created)
                    selected = actual
                    is_a = created.get("group_id") == stopping["pid"]
                    if stopping["active"] and is_a and settings.get("attack") == "neighbour":
                        selected = settings["neighbour"]
                    write_message(event_fd, "addressed", created=copy.deepcopy(created),
                                  actual=actual, selected=selected, phase="late" if stopping["term"] else "initial")
                    return selected

                def observed(group_id, handle):
                    actual = observe(group_id, handle)
                    selected = copy.deepcopy(actual)
                    own_address = group_id == stopping["pid"]
                    change = settings.get("attack") == "generation" or (
                        settings.get("attack") == "late_generation" and stopping["term"])
                    if stopping["active"] and own_address and change:
                        selected["generation"] = str(actual.get("generation")) + "-different-life"
                    write_message(event_fd, "observed", group_id=group_id, actual=actual,
                                  selected=selected, phase="late" if stopping["term"] else "initial")
                    return selected

                def sending(group_id, signum):
                    write_message(event_fd, "signal_attempt", group_id=group_id, signum=int(signum),
                                  phase="late" if stopping["term"] else "initial")
                    if group_id == settings.get("neighbour") and signum != 0:
                        return  # Попытка уже записана и провалит тест; сосед защищён стендом.
                    result = send(group_id, signum)
                    if group_id == stopping["pid"] and signum == signal.SIGTERM:
                        stopping["term"] = True
                        write_message(event_fd, "term_sent", group_id=group_id)
                        command = read_message(control_fd)
                        if command["event"] != "continue":
                            raise RuntimeError(f"нет разрешения снять барьер TERM: {command}")
                    return result

                stack.enter_context(mock.patch.object(subject, "addressed_group_id", addressed))
                stack.enter_context(mock.patch.object(subject, "observe_group", observed))
                stack.enter_context(mock.patch.object(subject, "send_group_signal", sending))
            result = canary_drive.main(argv)
            write_message(event_fd, "driver_returned", result=result)
    except BaseException as exc:
        write_message(event_fd, "driver_exit", exception=type(exc).__name__,
                      code=getattr(exc, "code", None), detail=str(exc), trace=traceback.format_exc())
    finally:
        # Только свидетельство: независимая страховочная уборка принадлежит
        # родителю и начинается после проверки протокола, не маскирует утечку.
        write_message(event_fd, "driver_done", roles=[{"pid": p.pid, "code": p.poll()} for p in groups])


