"""Решения об остановке собственной роли и сохранении расходов канарейки.

Группа: долгоживущий
"""

import copy
import contextlib
import importlib.util
import itertools
import json
import os
import select
import signal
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

import pytest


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


IDENTITY = {"run_id": "run-A", "clone": "/tmp/clone-A", "origin": "/tmp/origin-A",
            "task_id": "task-A", "attempt_id": "attempt-1"}


def record(identity, amount, complete, outcome="оборвана сигналом SIGTERM"):
    """Явные входные данные публичного кодека; скрытого формата здесь нет."""
    return {"identity": copy.deepcopy(identity),
            "expense": {"known_usd": amount, "complete": complete},
            "row": {"run_stamp": "20311203T101112Z", "title": "synthetic",
                    "task_id": identity["task_id"], "steps": 1, "cost_usd": amount,
                    "review_iterations": 0, "escalations": 0, "outcome": outcome,
                    "expected_escalation": None, "actual_escalation": False,
                    "marker_mismatch": False, "created_at": "2031-12-03 10:11:12Z",
                    "main_sha": "a" * 40, "verdict": "red" if not complete else "green",
                    "set_name": "synthetic-set", "models_summary": "local imitations",
                    "acceptance_route": None, "autogate_refusal": None,
                    "escalation_roles": None}}


@pytest.mark.parametrize("case,term,kill,now,expected_signal,expected_state", [
    ("own", False, False, 11, "SIGTERM", "live"),
    ("own", True, False, 11, None, "live"),
    ("own", True, False, 13, "SIGKILL", "live"),
    ("own", True, True, 15, None, "live"),
    ("empty", True, False, 13, None, "stopped"),
    ("empty", False, False, 11, None, "stopped"),
    ("never_started", False, False, 11, None, "never_started"),
    ("foreign_source", False, False, 11, None, "unconfirmed"),
    ("foreign_identity", False, False, 11, None, "unconfirmed"),
    ("foreign_group", False, False, 11, None, "unconfirmed"),
    ("no_proof", False, False, 11, None, "unconfirmed"),
    ("unknown_state", False, False, 11, None, "unconfirmed"),
    ("pult", False, False, 11, None, "unconfirmed"),
    ("foreign_group", True, False, 13, None, "unconfirmed"),
    ("no_proof", True, False, 13, None, "unconfirmed"),
    ("foreign_identity", True, False, 13, None, "unconfirmed"),
    ("missing", False, False, 11, None, "unconfirmed"),
])
def test_ac1_group_phases(case, term, kill, now, expected_signal, expected_state):
    """Срок один для TERM и KILL; повтор не открывает уже пройденную фазу.

    Ловит мутацию: пустая группа получает KILL, повтор посылает TERM заново,
    а потерянное перед KILL доказательство позволяет воздействовать на соседа.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "модуля ещё нет"
    from orchestrator import canary_interruption as subject

    assert hasattr(subject, "group_decision"), "group_decision ещё нет"
    evidence = {"source_identity": dict(IDENTITY), "identity": dict(IDENTITY),
                "group_owned": True, "group_state": "live", "is_pult_group": False,
                "never_started": False}
    if case == "empty":
        evidence["group_state"] = "empty"
    elif case == "never_started":
        evidence.update(group_state="empty", never_started=True)
    elif case == "foreign_source":
        evidence["source_identity"]["run_id"] = "run-B"
    elif case == "foreign_identity":
        evidence["identity"]["attempt_id"] = "attempt-2"
    elif case == "foreign_group":
        evidence["group_owned"] = False
    elif case == "no_proof":
        evidence["group_owned"] = None
    elif case == "unknown_state":
        evidence["group_state"] = "unknown"
    elif case == "pult":
        evidence["is_pult_group"] = True
    elif case == "missing":
        evidence = None
    # Lease отсутствует во всём договоре: собственный источник достаточен.
    result = subject.group_decision(dict(IDENTITY), evidence,
                                    {"term_sent": term, "kill_sent": kill}, now, 13)
    assert result["signal"] == expected_signal
    assert result["state"] == expected_state
    assert result["reason"]


@pytest.mark.parametrize("case,owned,signal,state", [
    ("same", True, "SIGTERM", "live"),
    ("other_group", False, None, "unconfirmed"),
    ("reused_number", False, None, "unconfirmed"),
    ("created_source", False, None, "unconfirmed"),
    ("created_identity", False, None, "unconfirmed"),
    ("pult", False, None, "unconfirmed"),
    ("created_missing", None, None, "unconfirmed"),
    ("observed_missing", None, None, "unconfirmed"),
    ("created_generation_missing", None, None, "unconfirmed"),
    ("observed_generation_missing", None, None, "unconfirmed"),
    ("unknown_state", None, None, "unconfirmed"),
    ("own_empty", True, None, "stopped"),
    ("foreign_empty", False, None, "unconfirmed"),
    ("changed_after_term", False, None, "unconfirmed"),
])
def test_ac1_creation_and_fresh_observation(case, owned, signal, state):
    """Регистрация A сопоставляется с независимым наблюдением адресованной группы.

    Ловит мутацию: совпавший PGID подменяет поколение; композиция ошибочно
    выдаёт TERM либо повторный KILL группе с другой жизнью.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "модуля ещё нет"
    from orchestrator import canary_interruption as subject

    assert hasattr(subject, "ownership_evidence"), "ownership_evidence ещё нет"
    assert hasattr(subject, "group_decision"), "group_decision ещё нет"
    created = {"source_identity": dict(IDENTITY), "identity": dict(IDENTITY),
               "group_id": 4101, "generation": "life-A"}
    observed = {"group_id": 4101, "generation": "life-A", "group_state": "live",
                "is_pult_group": False}
    if case == "other_group":
        observed.update(group_id=4102, generation="life-B")
    elif case in ("reused_number", "changed_after_term"):
        observed["generation"] = "life-B"
    elif case == "created_source":
        created["source_identity"]["run_id"] = "run-B"
    elif case == "created_identity":
        created["identity"]["attempt_id"] = "attempt-2"
    elif case == "pult":
        observed["is_pult_group"] = True
    elif case == "created_missing":
        created = None
    elif case == "observed_missing":
        observed = None
    elif case == "created_generation_missing":
        created["generation"] = None
    elif case == "observed_generation_missing":
        observed["generation"] = None
    elif case == "unknown_state":
        observed["group_state"] = "unknown"
    elif case in ("own_empty", "foreign_empty"):
        observed["group_state"] = "empty"
        if case == "foreign_empty":
            observed["group_id"] = 4102
    evidence = subject.ownership_evidence(dict(IDENTITY), created, observed)
    assert evidence["group_owned"] is owned
    assert evidence["never_started"] is False
    result = subject.group_decision(dict(IDENTITY), evidence,
                                    {"term_sent": case == "changed_after_term", "kill_sent": False},
                                    13, 13)
    assert result["signal"] == signal
    assert result["state"] == state


@pytest.mark.parametrize("case,amount,complete,source", [
    ("final", 3.75, False, "final"),
    ("finished", 3.75, True, "final"),
    ("previous", 3.75, False, "previous"),
    ("zero", 0.0, False, "final"),
    ("unknown", None, False, "unknown"),
    ("run_id", None, False, "unknown"),
    ("clone", None, False, "unknown"),
    ("origin", None, False, "unknown"),
    ("task_id", None, False, "unknown"),
    ("attempt_id", None, False, "unknown"),
    ("bad_final", 1.25, False, "previous"),
    ("missing", None, False, "unknown"),
])
def test_ac2_expense_uses_only_own_confirmed_snapshot(case, amount, complete, source):
    """Committed 3,75 не зависят от завершения второго шага и не оцениваются заново.

    Ловит мутацию: игнорирование финального чтения оставляет 1,25; чужой
    снимок той же стоимости либо недостоверный ноль становится своим расходом.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "модуля ещё нет"
    from orchestrator import canary_interruption as subject

    assert hasattr(subject, "expense_decision"), "expense_decision ещё нет"
    final = {"identity": dict(IDENTITY), "spent_usd": 3.75, "read_ok": True}
    previous = {"identity": dict(IDENTITY), "spent_usd": 1.25, "read_ok": True}
    if case == "zero":
        final["spent_usd"] = 0.0
    elif case in ("previous", "unknown", *IDENTITY):
        final["read_ok"] = False
        previous["spent_usd"] = 3.75
        if case == "unknown":
            previous["read_ok"] = False
        elif case in IDENTITY:
            previous["identity"][case] = "other-value"
    elif case == "bad_final":
        final["identity"]["attempt_id"] = "attempt-2"
    elif case == "missing":
        final = previous = None
    result = subject.expense_decision(dict(IDENTITY), final, previous, case != "finished")
    assert result["task_id"] == "task-A"
    assert result["known_usd"] == amount
    assert result["complete"] is complete
    assert result["source"] == source
    assert result["reason"]


@pytest.mark.parametrize("case,started,action", [
    ("absent", True, "insert"), ("absent", False, "skip"),
    ("same", True, "keep"), ("same", False, "keep"),
    ("normal", True, "keep"), ("unknown_ids", True, "keep"),
    ("another_attempt", True, "keep"),
    ("run_id", True, "insert"), ("clone", True, "insert"),
    ("origin", True, "insert"),
])
def test_ac3_final_result_identity_is_the_started_job(case, started, action):
    """Поздние уточнения и попытки не заменяют строку одного начатого задания.

    Ловит мутацию: ключ включает attempt_id и создаёт второй расход;
    ключ равен серии либо сумме и ошибочно подавляет независимое задание.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "модуля ещё нет"
    from orchestrator import canary_interruption as subject

    assert hasattr(subject, "result_decision"), "result_decision ещё нет"
    candidate = record(IDENTITY, 3.75, False)
    existing = record(IDENTITY, 3.75, False)
    if case == "absent":
        existing = None
    elif case == "normal":
        existing = record(IDENTITY, 2.0, True, "killed")
    elif case == "unknown_ids":
        existing = record({**IDENTITY, "task_id": None, "attempt_id": None}, None, False)
    elif case == "another_attempt":
        existing["identity"]["attempt_id"] = "attempt-0"
    elif case in ("run_id", "clone", "origin"):
        existing["identity"][case] = "other-value"
    before = copy.deepcopy((candidate, existing))
    result = subject.result_decision(dict(IDENTITY), started, existing, candidate)
    assert result["action"] == action
    assert result["result"] == (existing if action == "keep" else candidate if action == "insert" else None)
    assert result["reason"]
    assert (candidate, existing) == before


@pytest.mark.parametrize("amount,complete,task_id", [
    (3.75, False, "task-A"), (None, False, None),
    (0.0, False, "task-A"), (0.0, True, "task-A"), (2.0, True, "task-A"),
])
def test_ac4_history_roundtrip_preserves_explicit_record(amount, complete, task_id):
    """Сырые колонки должны самостоятельно нести полноту, identity и исходную строку.

    Ловит мутацию: кодек теряет частичность нуля или identity, либо превращает
    отсутствующий ID в текстовый адрес диагностики.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "модуля ещё нет"
    from orchestrator import canary_interruption as subject

    assert hasattr(subject, "history_row"), "history_row ещё нет"
    assert hasattr(subject, "history_view"), "history_view ещё нет"
    expected = record({**IDENTITY, "task_id": task_id}, amount, complete)
    saved = copy.deepcopy(expected)
    raw = subject.history_row(expected)
    assert set(raw) <= set(expected["row"])
    assert raw["cost_usd"] == amount
    raw_before = copy.deepcopy(raw)
    result = subject.history_view([raw])
    assert result["known_usd"] == amount
    assert result["complete"] is complete
    row = result["rows"][0]
    assert row["identity"] == saved["identity"]
    assert row["row"] == saved["row"]
    assert (row["known_usd"], row["complete"]) == (amount, complete)
    assert row["task_id"] == task_id
    assert row["diagnostic_task_id"] == task_id
    assert expected == saved and raw == raw_before


@pytest.mark.parametrize("case,amount,complete", [
    ("partial_and_full", 5.75, False), ("zero_and_full", 2.0, False),
    ("three_zeros", 0.0, False), ("old_unknown", None, False),
    ("old_full_zero", 0.0, True),
])
def test_ac4_history_aggregates_known_parts_in_every_order(case, amount, complete):
    """Исторический ноль и подтверждённый ноль различаются при всех перестановках.

    Ловит мутацию: фильтр по truthiness выбрасывает известный 0,0, а полнота
    от первой строки делает одну из перестановок полной.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "модуля ещё нет"
    from orchestrator import canary_interruption as subject

    assert hasattr(subject, "history_row"), "history_row ещё нет"
    assert hasattr(subject, "history_view"), "history_view ещё нет"
    old_unknown = record({**IDENTITY, "task_id": None}, 0.0, False)["row"]
    old_full = record(IDENTITY, 0.0, True, "killed")["row"]
    if case == "partial_and_full":
        rows = [subject.history_row(record(IDENTITY, 3.75, False)),
                subject.history_row(record({**IDENTITY, "run_id": "run-B"}, 2.0, True))]
    elif case == "zero_and_full":
        rows = [subject.history_row(record(IDENTITY, 0.0, False)),
                subject.history_row(record({**IDENTITY, "run_id": "run-B"}, 2.0, True))]
    elif case == "three_zeros":
        rows = [old_unknown, subject.history_row(record(IDENTITY, 0.0, False)), old_full]
    else:
        rows = [old_unknown if case == "old_unknown" else old_full]
    before = copy.deepcopy(rows)
    for ordered in itertools.permutations(rows):
        result = subject.history_view(list(ordered))
        assert (result["known_usd"], result["complete"]) == (amount, complete)
        for raw, view in zip(ordered, result["rows"], strict=True):
            if raw is old_unknown:
                assert (view["known_usd"], view["complete"], view["diagnostic_task_id"]) == (None, False, None)
                assert view["identity"] is None and view["row"] == old_unknown
            if raw is old_full:
                assert (view["known_usd"], view["complete"]) == (0.0, True)
                assert view["identity"] is None and view["row"] == old_full
    assert rows == before


@pytest.mark.parametrize("reason,first_signal,finished,code,interrupted,stop", [
    ("external_interrupt", 15, False, 143, True, True),
    ("external_interrupt", 1, False, 129, True, True),
    ("external_interrupt", 2, False, 130, True, True),
    ("external_interrupt", 2, True, 130, True, True),
    ("timeout", None, False, 1, True, True),
    ("normal", None, True, 0, False, False),
])
def test_ac9_exit_retains_first_cause(reason, first_signal, finished, code, interrupted, stop):
    """Нормальная строка участника не отменяет обрыв серии; плановый конец успешен.

    Ловит мутацию: таймаут разрешает продолжение очереди либо нормальный
    итог последнего участника обнуляет код серии, прерванной SIGINT.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "модуля ещё нет"
    from orchestrator import canary_interruption as subject

    assert hasattr(subject, "exit_decision"), "exit_decision ещё нет"
    result = subject.exit_decision(reason, first_signal, finished)
    assert result["exit_code"] == code
    assert result["interrupted"] is interrupted
    assert result["stop_queue"] is stop
    assert result["reason"] == reason


@pytest.mark.parametrize("mode", ["stamp", "since"])
def test_ac8_runs_reads_partial_history_without_missing_id_path(mode, monkeypatch, capsys):
    """Оба режима читают одну историю; неполнота видна и без клона/писателя.

    Ловит мутацию: команда оставляет прежнюю сумму без пометки неполноты,
    строит путь из None или пытается записать историю во время чтения.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "модуля ещё нет"
    from orchestrator import canary_interruption as subject
    from orchestrator import canary, config, store

    assert hasattr(subject, "history_row"), "history_row ещё нет"
    assert hasattr(subject, "history_view"), "history_view ещё нет"
    missing = record({**IDENTITY, "task_id": None}, 3.75, False)
    full = record({**IDENTITY, "run_id": "run-B", "task_id": "task-B"}, 2.0, True, "killed")
    partial_zero = record({**IDENTITY, "run_id": "run-Z"}, 0.0, False)
    partial_zero["row"]["title"] = "partial-zero"
    full_zero = record({**IDENTITY, "run_id": "run-F"}, 0.0, True, "killed")
    full_zero["row"]["title"] = "full-zero"
    old_zero = record({**IDENTITY, "task_id": None}, 0.0, False)["row"]
    old_zero["title"] = "unknown-zero"
    rows = [subject.history_row(item) for item in (missing, full, partial_zero, full_zero)] + [old_zero]
    before = copy.deepcopy(rows)
    decision = subject.history_view(rows)
    assert (decision["known_usd"], decision["complete"]) == (5.75, False)
    assert [(row["known_usd"], row["complete"]) for row in decision["rows"][-3:]] == [
        (0.0, False), (0.0, True), (None, False)]
    # Источник строк полностью подменён; любая SQL-запись через это соединение
    # недоступна. Никакие файлы/таблицы настоящего пульта не нужны чтению.
    conn = mock.Mock(spec=[])
    monkeypatch.setattr(store, "db", lambda: conn)
    source = mock.Mock(side_effect=lambda connection: copy.deepcopy(rows))
    monkeypatch.setattr(store, "all_canary_runs", source)
    monkeypatch.setattr(config, "ROOT", Path("/nonexistent-canary-history-fixture"))
    divides = []
    original_divide = Path.__truediv__

    def divide(path, component):
        divides.append(component)
        return original_divide(path, component)

    with mock.patch.object(Path, "__truediv__", divide), \
            mock.patch.object(Path, "is_dir", return_value=False):
        canary.cmd_canary_runs(**({"run_stamp": "20311203T101112Z"} if mode == "stamp"
                                 else {"since": "2031-12-03"}))
    output = capsys.readouterr().out
    assert "20311203T101112Z" in output
    assert "5.75" in output or "5,75" in output
    partial_words = ("неполн", "частич", "incomplete", "partial")
    assert any(word in output.lower() for word in partial_words)
    # Имена синтетических строк различают представление трёх нулей в CLI,
    # а не только результат history_view, вызванного непосредственно тестом.
    rendered = {name: " ".join(line.lower().replace(name, "") for line in output.splitlines() if name in line)
                for name in ("partial-zero", "full-zero", "unknown-zero")}
    assert all(rendered.values()), "команда не показала строки трёх состояний нуля"
    assert "0" in rendered["partial-zero"] and any(word in rendered["partial-zero"] for word in partial_words)
    assert "0" in rendered["full-zero"] and not any(word in rendered["full-zero"] for word in partial_words)
    assert any(word in rendered["unknown-zero"] for word in ("неизвест", "unknown", "н/д", "n/a", "?", "—"))
    assert None not in divides and "None" not in divides
    assert rows == before
    source.assert_called_once_with(conn)
    assert not conn.mock_calls


class CanaryScenario:
    """Локальная команда, свои шаблоны и действительный код ведущего в клоне."""

    def __init__(self, sandbox, monkeypatch):
        from orchestrator import canary, catalog, config, store

        self.sandbox = sandbox
        self.monkeypatch = monkeypatch
        self.safety_read, self.safety_write = os.pipe()
        self.witness_read, self.witness_write = os.pipe()
        self.owned_processes = []
        self.closed = False
        self.workers = []
        self.events = []
        self.decisions = []
        self.removals = []
        self.writes = []
        self.errors = []
        self.outer_db = config.DB
        self.signum = signal.SIGTERM
        self.stubborn = False
        self.neighbour = None
        self.signal_at_ready = True
        self.normal = False
        self.external_events = None
        self.original_popen = subprocess.Popen
        self.original_run = subprocess.run
        self.original_mkdtemp = tempfile.mkdtemp
        self.original_rmtree = shutil.rmtree
        self.original_decision = canary.cleanup_decision
        sandbox.use_role_map()
        sandbox.use_catalog_fixture()
        self.home = sandbox.root / ".artel" / "local-home"
        self.home.mkdir()
        self.temp = sandbox.root / ".artel" / "local-temp"
        self.temp.mkdir()
        monkeypatch.setenv("HOME", str(self.home))
        monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
        pool = self.home / config.CANARY_POOL_DIRNAME
        pool.mkdir()
        for name in ("alfa", "bravo", "charlie"):
            (pool / (name + ".md")).write_text("# synthetic local task\n")
        # Точная копия текущих исходников, включая незакоммиченную реализацию;
        # git этого стенда не обращается к репозиторию пульта или сети.
        for package in ("orchestrator", "scripts"):
            source = Path(next(iter(importlib.util.find_spec(package).submodule_search_locations)))
            shutil.copytree(source, sandbox.root / package,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"), dirs_exist_ok=True)
        sandbox.git("add", "orchestrator", "scripts")
        sandbox.git("commit", "-q", "-m", "synthetic current source")
        self.sha = sandbox.git("rev-parse", "HEAD").strip()
        monkeypatch.setattr(catalog, "cmd_init", lambda: store.create_schema(store.db()))
        monkeypatch.setattr(tempfile, "mkdtemp", self.reserve)
        monkeypatch.setattr(subprocess, "Popen", self.launch)
        monkeypatch.setattr(subprocess, "run", self.bounded_run)
        monkeypatch.setattr(shutil, "rmtree", self.remove)
        monkeypatch.setattr(canary, "cleanup_decision", self.decide)

    def reserve(self, *args, **kwargs):
        if kwargs.get("prefix", "").startswith("artel-canary-"):
            kwargs["dir"] = self.temp
        return self.original_mkdtemp(*args, **kwargs)

    def bounded_run(self, *args, **kwargs):
        kwargs.setdefault("timeout", 20)
        kwargs.setdefault("start_new_session", True)
        return self.original_run(*args, **kwargs)

    def decide(self, run, confirmation):
        result = self.original_decision(run, confirmation)
        self.decisions.append(copy.deepcopy({"run": run, "confirmation": confirmation, "result": result}))
        if self.external_events is not None:
            write_message(self.external_events, "decision", observation=self.decisions[-1])
        return result

    def rows(self):
        from orchestrator import config, store

        with mock.patch.object(config, "DB", self.outer_db), contextlib.closing(store.db()) as conn:
            return [dict(row) for row in store.all_canary_runs(conn)]

    def remove(self, path, *args, **kwargs):
        for worker in self.workers:
            if str(path) in (worker["clone"], worker["origin"]):
                stopped = bool(select.select([worker["life_r"]], [], [], 0)[0])
                self.removals.append({"path": str(path), "role_stopped": stopped,
                                      "rows": self.rows(), "driver_stopped": worker["proc"].poll() is not None,
                                      "suite_stopped": worker["suite"].poll() is not None})
                if self.external_events is not None:
                    write_message(self.external_events, "removal", observation=self.removals[-1])
        for child in getattr(self, "children", []):
            if str(path) not in (child.get("clone"), child.get("origin")):
                continue
            absent = {}
            for name in ("driver", "suite", "role"):
                pid = child.get(name)
                if pid is None:
                    absent[name] = True
                    continue
                try:
                    os.killpg(pid, 0)
                except ProcessLookupError:
                    absent[name] = True
                else:
                    absent[name] = False
            self.removals.append({"path": str(path), "role_stopped": absent["role"],
                                  "driver_stopped": absent["driver"], "suite_stopped": absent["suite"],
                                  "rows": self.rows()})
        return self.original_rmtree(path, *args, **kwargs)

    def drain(self, worker):
        term_sent = descendant_term = False
        try:
            while True:
                event = read_message(worker["event_r"])
                worker["events"].append(event)
                if self.external_events is not None:
                    write_message(self.external_events, "driver_event", data=event)
                term_sent |= event["event"] == "term_sent"
                descendant_term |= event["event"] == "descendant_term"
                if term_sent and descendant_term:
                    write_message(worker["control_w"], "continue")
                    term_sent = descendant_term = False
                if event["event"] == "driver_done":
                    return
        except BaseException:
            self.errors.append(traceback.format_exc())

    def launch(self, argv, *args, **kwargs):
        from orchestrator import canary, config

        kwargs.setdefault("start_new_session", True)
        if not isinstance(argv, (list, tuple)) or list(argv[:3]) != [sys.executable, "-m", canary.CANARY_DRIVE_MODULE]:
            return self.original_popen(argv, *args, **kwargs)
        event_r, event_w = os.pipe()
        control_r, control_w = os.pipe()
        life_r, life_w = os.pipe()
        env = kwargs["env"]
        worker = {"events": [], "event_r": event_r, "control_w": control_w,
                  "life_r": life_r, "clone": env["ARTEL_CANARY_CLONE"],
                  "origin": env["ARTEL_CANARY_ORIGIN"], "role_pid": None}
        suite_r, suite_w = os.pipe()
        suite = self.original_popen(
            [sys.executable, "-c", "import os,select,sys; os.write(int(sys.argv[1]),b'R'); select.select([int(sys.argv[2])],[],[],90)", str(suite_w), str(self.safety_read)],
            pass_fds=(suite_w, self.safety_read, self.witness_write), start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(suite_w)
        self.owned_processes.append(suite)
        worker["suite"] = suite
        if not select.select([suite_r], [], [], 10)[0] or os.read(suite_r, 1) != b"R":
            raise TimeoutError("suite не готова")
        os.close(suite_r)
        suite_record = Path(worker["clone"]) / ".artel" / "logs" / "suite-run" / "synthetic" / "run.json"
        suite_record.parent.mkdir(parents=True, exist_ok=True)
        suite_record.write_text(json.dumps({"pid": suite.pid}))
        settings = {"events": event_w, "control": control_r, "life_fd": life_w,
                    "task_id": "01HF7YAT000000000000000002" if self.normal else "01HF7YAT000000000000000001", "stubborn": self.stubborn,
                    "observe_source": True, "attack": "control", "neighbour": self.neighbour.pid,
                    "paths": {"ROLES": str(config.ROLES)}, "no_roles": self.normal,
                    "safety_fd": None, "safety_read": self.safety_read,
                    "witness_write": self.witness_write}
        settings.update(getattr(self, "driver_settings", {}))
        script = "import json,runpy,sys; runpy.run_path(sys.argv[1])['controlled_driver'](json.loads(sys.argv[2]),json.loads(sys.argv[3]))"
        options = {**kwargs, "pass_fds": (*kwargs.get("pass_fds", ()), event_w, control_r, life_w, self.safety_read, self.witness_write)}
        proc = self.original_popen([sys.executable, "-u", "-c", script, str(getattr(self, "driver_script_path", Path(__file__).resolve())),
                                   json.dumps(settings), json.dumps(list(argv[3:]))], *args, **options)
        self.owned_processes.append(proc)
        worker["proc"] = proc
        self.workers.append(worker)
        for fd in (event_w, control_r, life_w):
            os.close(fd)
        seen = set()
        while not self.normal and not {"role_ready", "before_publication", "committed"} <= seen:
            event = read_message(event_r)
            worker["events"].append(event)
            seen.add(event["event"])
            if event["event"] == "role_ready":
                worker["role_pid"] = event["pgid"]
            if event["event"] == "driver_done":
                raise RuntimeError(f"ведущий завершился до готовности: {worker['events']}")
        if not self.normal:
            write_message(control_w, "continue")
        while not self.normal:
            event = read_message(event_r)
            worker["events"].append(event)
            if event["event"] == "publication_allowed":
                break
        thread = threading.Thread(target=self.drain, args=(worker,), daemon=True)
        worker["thread"] = thread
        thread.start()
        # Команда уже поставила свой обработчик. Её защита окна Popen
        # получает реальный сигнал и затем видит возвращённый процесс.
        if self.signal_at_ready:
            os.kill(os.getpid(), self.signum)
        elif self.external_events is not None:
            write_message(self.external_events, "driver_ready", clone=worker["clone"], origin=worker["origin"],
                          driver=proc.pid, suite=suite.pid, role=worker["role_pid"])
        return proc

    def run(self, signum, stubborn):
        from orchestrator import canary, store

        self.signum, self.stubborn = signum, stubborn
        self.neighbour = self.original_popen(
            [sys.executable, "-u", "-c", "import sys; print('ready',flush=True); [print('alive',flush=True) for line in sys.stdin]"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        if not select.select([self.neighbour.stdout], [], [], 10)[0] or self.neighbour.stdout.readline() != b"ready\n":
            raise TimeoutError("сосед не готов")
        original_finalize = store.finalize_canary_run

        def finalized(conn, identity, started, candidate):
            result = original_finalize(conn, identity, started, candidate)
            self.writes.append({"identity": copy.deepcopy(identity), "candidate": copy.deepcopy(candidate),
                                "result": copy.deepcopy(result), "clone": Path(identity["clone"]).exists(),
                                "origin": Path(identity["origin"]).exists()})
            return result

        with mock.patch.object(store, "finalize_canary_run", finalized):
            try:
                canary.cmd_canary(k=2, sha=self.sha, templates=["alfa", "charlie"])
                code = 0
            except SystemExit as exc:
                code = exc.code
        for worker in self.workers:
            worker["thread"].join(15)
            if worker["thread"].is_alive():
                raise TimeoutError("наблюдатель ведущего не завершился")
        self.neighbour.stdin.write(b"ping\n")
        self.neighbour.stdin.flush()
        neighbour_alive = bool(select.select([self.neighbour.stdout], [], [], 10)[0]) and self.neighbour.stdout.readline() == b"alive\n"
        return {"code": code, "rows": self.rows(), "neighbour_alive": neighbour_alive}

    def close(self):
        if self.closed:
            return
        self.closed = True
        print("CANARY_TRACE " + json.dumps({
            "parallel": getattr(self, "parallel_observations", None),
            "events": [worker["events"] for worker in self.workers],
            "errors": self.errors, "decisions": self.decisions, "removals": self.removals,
        }, ensure_ascii=False), flush=True)
        # EOF не зависит от публикации PID; его видят также потомки роли.
        os.close(self.safety_write)
        os.close(self.witness_write)
        try:
            if not select.select([self.witness_read], [], [], 12)[0]:
                raise TimeoutError("имитаторы не закрыли общий дескриптор жизни")
            if os.read(self.witness_read, 1) != b"":
                raise RuntimeError("в канал жизни ошибочно записаны данные")
            for proc in self.owned_processes:
                proc.wait(timeout=10)
            for child in getattr(self, "children", []):
                if child["proc"] is not None:
                    child["proc"].wait(timeout=10)
                    print("CHILD_REAPED", child["name"], child["proc"].returncode, flush=True)
            print("WITNESS_EOF", flush=True)
            if getattr(self, "coordinator", None) is not None:
                self.coordinator.join(22)
            for worker in self.workers:
                if "thread" in worker:
                    worker["thread"].join(16)
        finally:
            if self.neighbour is not None and hasattr(self.neighbour, "wait"):
                if self.neighbour.poll() is None:
                    os.killpg(self.neighbour.pid, signal.SIGKILL)
                self.neighbour.wait(timeout=10)
            for child in getattr(self, "children", []):
                for fd in (child["event_r"], child["control_w"]):
                    if fd is not None:
                        os.close(fd)
            for worker in self.workers:
                for fd in (worker["event_r"], worker["control_w"], worker["life_r"]):
                    os.close(fd)
            for fd in getattr(self, "coordination_fds", ()):
                os.close(fd)
            os.close(self.safety_read)
            os.close(self.witness_read)



def controlled_run_task(settings, argv):
    """Свой настоящий run-task; барьер штатной записи B и потеря писателя A."""
    from orchestrator import canary, canary_interruption, catalog, config, store

    safety_watch(settings)
    scenario = object.__new__(CanaryScenario)
    scenario.workers, scenario.events, scenario.decisions = [], [], []
    scenario.owned_processes = []
    scenario.safety_read = settings["safety_read"]
    scenario.witness_write = settings["witness_write"]
    scenario.removals, scenario.writes, scenario.errors = [], [], []
    scenario.outer_db = Path(settings["paths"]["DB"])
    scenario.original_popen, scenario.original_run = subprocess.Popen, subprocess.run
    scenario.original_mkdtemp, scenario.original_rmtree = tempfile.mkdtemp, shutil.rmtree
    scenario.original_decision = canary.cleanup_decision
    scenario.temp = Path(settings["temp"])
    scenario.neighbour = SimpleNamespace(pid=settings["neighbour"])
    scenario.stubborn, scenario.signal_at_ready = True, False
    scenario.normal = settings["name"] == "bravo"
    scenario.external_events = settings["events"]
    control = settings["control"]
    original_finalize = store.finalize_canary_run
    clock = {"offset": 0.0}
    original_monotonic = time.monotonic

    def finalized(conn, identity, started, candidate):
        if scenario.normal:
            if not scenario.writes:
                write_message(scenario.external_events, "normal_pending", identity=identity, candidate=candidate)
                command = read_message(control)
                if command["event"] != "write":
                    raise RuntimeError("нет освобождения барьера нормального результата B")
            result = original_finalize(conn, identity, started, candidate)
            scenario.writes.append(copy.deepcopy(result))
            write_message(scenario.external_events, "normal_written", result=result,
                          rows=[dict(row) for row in store.all_canary_runs(conn)])
            return result
        stopped = [bool(select.select([worker["life_r"]], [], [], 0)[0]) for worker in scenario.workers]
        write_message(scenario.external_events, "candidate_ready", identity=identity, candidate=candidate,
                      roles_stopped=stopped, rows=[dict(row) for row in store.all_canary_runs(conn)])
        if read_message(control)["event"] != "exit":
            raise RuntimeError("нет разрешения изолированно потерять писателя A")
        write_message(scenario.external_events, "writer_lost")
        os._exit(86)

    def launch(cmd, *args, **kwargs):
        proc = scenario.launch(cmd, *args, **kwargs)
        if isinstance(cmd, (list, tuple)) and list(cmd[:3]) == [sys.executable, "-m", canary.CANARY_DRIVE_MODULE] and not scenario.normal:
            actual_wait = proc.wait
            waiting = {"announced": False}

            def wait(timeout=None):
                if timeout is not None and not waiting["announced"]:
                    waiting["announced"] = True
                    write_message(scenario.external_events, "drive_waiting")
                    if settings["mode"] == "timeout":
                        if read_message(control)["event"] != "timeout":
                            raise RuntimeError("не получено событие продвижения часов")
                        clock["offset"] += canary.CANARY_DRIVE_TIMEOUT_SEC + 1
                        write_message(scenario.external_events, "timeout_reached", offset=clock["offset"])
                        raise subprocess.TimeoutExpired(cmd, timeout)
                return actual_wait(timeout=timeout)
            proc.wait = wait
        return proc

    try:
        with contextlib.ExitStack() as stack:
            for name, value in settings["paths"].items():
                stack.enter_context(mock.patch.object(config, name, Path(value)))
            stack.enter_context(mock.patch.object(catalog, "cmd_init", lambda: store.create_schema(store.db())))
            stack.enter_context(mock.patch.object(tempfile, "mkdtemp", scenario.reserve))
            stack.enter_context(mock.patch.object(subprocess, "Popen", launch))
            stack.enter_context(mock.patch.object(subprocess, "run", scenario.bounded_run))
            stack.enter_context(mock.patch.object(shutil, "rmtree", scenario.remove))
            stack.enter_context(mock.patch.object(canary, "cleanup_decision", scenario.decide))
            stack.enter_context(mock.patch.object(canary, "time", SimpleNamespace(
                monotonic=lambda: original_monotonic() + clock["offset"], sleep=time.sleep, time=time.time)))
            stack.enter_context(mock.patch.object(store, "finalize_canary_run", finalized))
            values = dict(zip(argv[0::2], argv[1::2], strict=True))
            canary.cmd_canary_run_task(run_stamp=values["--stamp"], template_path=Path(values["--template"]),
                                      target_sha=values["--sha"], set_name=values["--set"], summary=values["--summary"])
        code = 0
    except SystemExit as exc:
        code = exc.code
    except BaseException:
        write_message(scenario.external_events, "child_error", trace=traceback.format_exc())
        code = 99
    write_message(scenario.external_events, "child_done", code=code, errors=scenario.errors)
    raise SystemExit(code)


def parallel_command(scenario, mode):
    """Координатор событий не решает, кому писать итог и удалять пару."""
    from orchestrator import canary, config, store
    from tests.sandbox import ALL_CONFIG_ATTRS

    scenario.children, scenario.parallel_groups = [], []
    scenario.coordinator = None
    normal_visible = threading.Event()
    release_normal = threading.Event()
    observations = {"normal": None, "candidate": None, "before_loss": None,
                    "race": [], "early_reserve": False, "events": [], "errors": []}
    candidate_ready = threading.Event()
    stop_r, stop_w = os.pipe()
    scenario.coordination_fds = (stop_r, stop_w)
    scenario.neighbour = scenario.original_popen(
        [sys.executable, "-u", "-c", "import sys; print('ready',flush=True); [print('alive',flush=True) for line in sys.stdin]"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    if not select.select([scenario.neighbour.stdout], [], [], 10)[0] or scenario.neighbour.stdout.readline() != b"ready\n":
        raise TimeoutError("сосед не готов")

    def coordinate():
        waiting = normal_pending = triggered = writer_released = False
        active = {child["event_r"]: child for child in scenario.children}
        active[stop_r] = None
        try:
            while any(child is not None for child in active.values()):
                selected = select.select(list(active), [], [], 20)[0]
                if not selected:
                    raise TimeoutError("нет следующего события параллельного стенда")
                for fd in selected:
                    child = active[fd]
                    if child is None:
                        event = read_message(fd)
                        observations["events"].append(event)
                        release_normal.set()
                        b = next(item for item in scenario.children if item["name"] == "bravo")
                        if not observations.get("normal_released"):
                            observations["normal_released"] = True
                            write_message(b["control_w"], "write")
                        continue
                    try:
                        event = read_message(fd)
                    except EOFError:
                        del active[fd]
                        continue
                    observations["events"].append({"name": child["name"], **event})
                    kind = event["event"]
                    if kind == "safety_group":
                        scenario.parallel_groups.append(event["pgid"])
                    elif kind == "driver_ready":
                        child.update(event)
                        scenario.parallel_groups.extend([event["driver"], event["suite"]])
                    elif kind == "drive_waiting":
                        waiting = True
                    elif kind == "normal_pending":
                        normal_pending = True
                    elif kind == "normal_written":
                        if observations["normal"] is None:
                            observations["normal"] = event
                            observations["normal_visible"] = scenario.rows()
                        normal_visible.set()
                    elif kind == "timeout_reached":
                        release_normal.set()
                    elif kind == "candidate_ready":
                        observations["candidate"] = event
                        observations["before_loss"] = scenario.rows()
                        candidate_ready.set()
                    elif kind == "removal":
                        scenario.removals.append(event["observation"])
                    elif kind == "decision":
                        scenario.decisions.append(event["observation"])
                    elif kind == "child_error":
                        observations["errors"].append(event["trace"])
                    elif kind == "child_done":
                        observations["errors"].extend(event["errors"])
                        child["terminal"] = event
                        # Терминальное сообщение не является EOF. Дальше
                        # читаем канал до реального закрытия всех писателей.
                    a = next(item for item in scenario.children if item["name"] == "alfa")
                    b = next(item for item in scenario.children if item["name"] == "bravo")
                    if waiting and normal_pending and not triggered:
                        triggered = True
                        if mode == "sigint":
                            os.kill(os.getpid(), signal.SIGINT)
                        else:
                            write_message(a["control_w"], "timeout")
                    if release_normal.is_set() and not observations.get("normal_released"):
                        observations["normal_released"] = True
                        write_message(b["control_w"], "write")
                    if observations["candidate"] and observations["normal"] and not writer_released:
                        writer_released = True
                        if mode == "sigint":
                            os.kill(os.getpid(), signal.SIGINT)
                        write_message(a["control_w"], "exit")
        except BaseException:
            observations["errors"].append(traceback.format_exc())

    def launch(argv, *args, **kwargs):
        if not isinstance(argv, (list, tuple)) or list(argv[3:5]) != ["canary", "run-task"]:
            return scenario.original_popen(argv, *args, **kwargs)
        arguments = list(argv[5:])
        name = Path(arguments[arguments.index("--template") + 1]).stem
        if name not in ("alfa", "bravo"):
            # Даже на ошибочной реализации попытка C обязана провалить
            # утверждение о составе запусков. Ненужную третью иерархию
            # процессов стенд не создаёт: она ничего не добавляет проверке.
            child = {"name": name, "proc": None, "event_r": None, "control_w": None}
            scenario.children.append(child)
            options = {**kwargs, "start_new_session": True}
            proc = scenario.original_popen([sys.executable, "-c", "pass"], *args, **options)
            child["proc"] = proc
            return proc
        event_r, event_w = os.pipe()
        control_r, control_w = os.pipe()
        settings = {"name": name, "events": event_w, "control": control_r, "mode": mode,
                    "neighbour": scenario.neighbour.pid, "temp": str(scenario.temp),
                    "safety_read": scenario.safety_read, "witness_write": scenario.witness_write,
                    "paths": {key: str(getattr(config, key)) for key in (*ALL_CONFIG_ATTRS, "ROLES", "MODELS")}}
        script = "import json,runpy,sys; runpy.run_path(sys.argv[1])['controlled_run_task'](json.loads(sys.argv[2]),json.loads(sys.argv[3]))"
        options = {**kwargs, "start_new_session": True,
                   "pass_fds": (*kwargs.get("pass_fds", ()), event_w, control_r, scenario.safety_read, scenario.witness_write)}
        proc = scenario.original_popen([sys.executable, "-u", "-c", script, str(Path(__file__).resolve()),
                                        json.dumps(settings), json.dumps(arguments)], *args, **options)
        os.close(event_w)
        os.close(control_r)
        scenario.children.append({"name": name, "proc": proc, "event_r": event_r, "control_w": control_w})
        if len(scenario.children) == 2:
            scenario.coordinator = threading.Thread(target=coordinate, daemon=True)
            scenario.coordinator.start()
        return proc

    original_finalize = store.finalize_canary_run

    def reserve(conn, identity, started, candidate):
        if identity.get("task_id") == "01HF7YAT000000000000000002":
            return original_finalize(conn, identity, started, candidate)
        a = next(child for child in scenario.children if child["name"] == "alfa")
        if a["proc"].poll() is None:
            observations["early_reserve"] = True
            raise AssertionError("резервная запись вызвана до подтверждённого выхода A")
        if not candidate_ready.wait(15):
            raise TimeoutError("не наблюдался готовый candidate A")
        observations["after_exit_before_reserve"] = scenario.rows()
        observations["reserve_input"] = copy.deepcopy(candidate)
        observations["writer_exit_code"] = a["proc"].returncode
        saved = observations["candidate"]["candidate"]
        barrier = threading.Barrier(2, timeout=10)
        errors = []

        def contender():
            try:
                with contextlib.closing(store.db()) as other:
                    barrier.wait()
                    result = original_finalize(other, saved["identity"], True, saved)
                    observations["race"].append(result)
            except BaseException:
                errors.append(traceback.format_exc())

        thread = threading.Thread(target=contender, daemon=True)
        thread.start()
        barrier.wait()
        result = original_finalize(conn, identity, started, candidate)
        observations["race"].append(result)
        thread.join(15)
        if thread.is_alive() or errors:
            raise RuntimeError(f"конкурент не завершился: {errors}")
        return result

    original_killpg = os.killpg

    def send(group_id, signum):
        # Детерминированное расписание гонки: родитель уже обрабатывает
        # SIGINT, но физическая доставка его первого TERM ещё не началась.
        # B получает квант на свою готовую запись. Каждая попытка после
        # барьера делегируется без изменения адреса/сигнала, включая B.
        children = [child["proc"].pid for child in scenario.children if child["proc"]]
        if mode == "sigint" and signum == signal.SIGTERM and group_id in children:
            if not release_normal.is_set():
                write_message(stop_w, "parent_stopping", group_id=group_id, signum=int(signum))
                if not normal_visible.wait(15):
                    raise TimeoutError("B не записал готовый нормальный итог после начала остановки")
        observations["events"].append({"event": "parent_signal_attempt", "group_id": group_id, "signum": int(signum)})
        return original_killpg(group_id, signum)

    scenario.parallel_observations = observations
    with mock.patch.object(subprocess, "Popen", launch), mock.patch.object(store, "finalize_canary_run", reserve), mock.patch.object(os, "killpg", send):
        try:
            canary.cmd_canary(k=3, sha=scenario.sha, templates=["alfa", "bravo", "charlie"], parallel=True)
            observations["code"] = 0
        except SystemExit as exc:
            observations["code"] = exc.code
    if scenario.coordinator is not None:
        scenario.coordinator.join(25)
        if scenario.coordinator.is_alive():
            raise TimeoutError("координатор не завершился")
    scenario.neighbour.stdin.write(b"ping\n")
    scenario.neighbour.stdin.flush()
    observations["neighbour_alive"] = bool(select.select([scenario.neighbour.stdout], [], [], 10)[0]) and scenario.neighbour.stdout.readline() == b"alive\n"
    observations["rows"] = scenario.rows()
    return observations


@pytest.fixture
def canary_scenario(real_git, monkeypatch):
    """Только изолированная подготовка; ожидаемые результаты задаёт тест."""
    scenario = CanaryScenario(real_git, monkeypatch)
    try:
        yield scenario
    finally:
        scenario.close()


@pytest.mark.parametrize("signum,stubborn", [(15, False), (1, True)])
def test_ac5_sequential_command_stops_roles_before_record_and_removal(canary_scenario, signum, stubborn):
    """Команда связывает ведущего, runner, канал, внешний store и удаление пары.

    Ловит мутацию: снят только ведущий, либо расход записан после удаления:
    наблюдатель удаления видит живого потомка или отсутствие единственной строки 3,75.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "нового протокола ещё нет"
    from orchestrator import canary_interruption as subject, store

    assert callable(getattr(store, "finalize_canary_run", None)), "finalize_canary_run ещё нет"
    scenario = canary_scenario
    result = scenario.run(signum, stubborn)
    decision = subject.exit_decision("external_interrupt", signum, False)
    assert result["code"] == decision["exit_code"] == 128 + signum
    assert decision["stop_queue"] is True
    assert len(scenario.workers) == 1, "очередь запустила следующее задание"
    assert not scenario.errors, scenario.errors
    worker = scenario.workers[0]
    assert any(event["event"] == "committed" and event["amount"] == 3.75 for event in worker["events"])
    assert any(event["event"] == "role_ready" for event in worker["events"])
    assert not any(event["event"] in ("step_returned", "extra_role_attempt") for event in worker["events"])
    assert result["neighbour_alive"]
    assert len(result["rows"]) == 1
    history = subject.history_view(result["rows"])
    row = history["rows"][0]
    assert row["task_id"] == "01HF7YAT000000000000000001"
    assert (history["known_usd"], history["complete"]) == (3.75, False)
    assert row["row"]["verdict"] == "red"
    assert row["row"]["main_sha"] == scenario.sha
    assert row["identity"]["clone"] == worker["clone"]
    assert row["identity"]["origin"] == worker["origin"]
    assert row["identity"]["task_id"] == row["task_id"]
    assert row["identity"]["attempt_id"]
    assert scenario.writes and all(item["clone"] and item["origin"] for item in scenario.writes)
    assert scenario.removals
    for removal in scenario.removals:
        assert removal["role_stopped"] and removal["driver_stopped"] and removal["suite_stopped"], removal
        assert len(removal["rows"]) == 1
        assert subject.history_view(removal["rows"])["known_usd"] == 3.75
    confirmations = [item for item in scenario.decisions if item["run"].get("clone") == worker["clone"]]
    assert confirmations and confirmations[-1]["result"] == {"remove": True, "reason": "confirmed"}
    assert confirmations[-1]["confirmation"]["role_state"] == "stopped"
    assert not Path(worker["clone"]).exists() and not Path(worker["origin"]).exists()


@pytest.mark.parametrize("mode", ["sigint", "timeout"])
def test_ac6_parallel_command_and_atomic_recovery_keep_one_result(canary_scenario, mode):
    """Команда связывает два run-task, остановку, резерв и настоящую гонку store.

    Ловит мутацию: ранний резерв виден до смерти A; раздельные SELECT/INSERT
    дают два insert; поздний писатель удваивает 3,75 либо заменяет нормальный B.
    Ключ с attempt_id создаёт новую строку при уточнении U, ключ серии подавляет V.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "нового протокола ещё нет"
    from orchestrator import canary_interruption as subject, store

    assert callable(getattr(store, "finalize_canary_run", None)), "finalize_canary_run ещё нет"
    scenario = canary_scenario
    observed = parallel_command(scenario, mode)
    assert not observed["errors"], observed["errors"]
    assert observed["code"] == subject.exit_decision(
        "external_interrupt" if mode == "sigint" else "timeout", 2 if mode == "sigint" else None, False)["exit_code"]
    assert [child["name"] for child in scenario.children] == ["alfa", "bravo"]
    assert not any(event.get("data", {}).get("event") == "extra_role_attempt" for event in observed["events"])
    assert observed["neighbour_alive"] and not observed["early_reserve"]
    candidate = observed["candidate"]
    assert candidate and candidate["roles_stopped"] and all(candidate["roles_stopped"])
    saved = candidate["candidate"]
    assert saved["identity"]["task_id"] == "01HF7YAT000000000000000001"
    assert saved["expense"] == {"known_usd": 3.75, "complete": False}
    before_loss = subject.history_view(observed["before_loss"])
    assert not any(item["task_id"] == saved["identity"]["task_id"] for item in before_loss["rows"])
    normal = observed["normal"]
    assert normal and normal["result"]["action"] == "insert"
    normal_record = normal["result"]["result"]
    assert any(row["id"] == normal["result"]["row_id"] for row in observed["normal_visible"]), "нормальная запись B не видна независимому соединению"
    normal_raw = next(row for row in observed["normal_visible"] if row["id"] == normal["result"]["row_id"])
    assert normal_record["row"]["verdict"] == "green"
    assert normal_record["row"]["outcome"] == "killed"
    assert observed["writer_exit_code"] == 86
    assert observed["reserve_input"] == saved
    after_exit = subject.history_view(observed["after_exit_before_reserve"])
    assert not any(item["identity"] and item["identity"]["run_id"] == saved["identity"]["run_id"] for item in after_exit["rows"])
    assert next(row for row in observed["after_exit_before_reserve"] if row["id"] == normal_raw["id"]) == normal_raw
    assert normal_record["identity"]["task_id"] == "01HF7YAT000000000000000002"
    assert normal_record["expense"] == {"known_usd": 2.0, "complete": True}
    persisted_a = [row for row in subject.history_view(observed["rows"])["rows"]
                   if row["identity"] and row["identity"]["run_id"] == saved["identity"]["run_id"]]
    assert len(persisted_a) == 1, "резерв и повтор создали больше одной строки задания A"
    if mode == "timeout":
        assert any(word in saved["row"]["outcome"].lower() for word in ("таймаут", "timeout"))
    assert sorted(item["action"] for item in observed["race"]) == ["insert", "keep"]
    assert len({item["row_id"] for item in observed["race"]}) == 1
    assert isinstance(observed["race"][0]["row_id"], int)
    assert observed["race"][0]["result"] == observed["race"][1]["result"] == saved
    assert len(observed["rows"]) == 2
    assert next(row for row in observed["rows"] if row["id"] == normal_raw["id"]) == normal_raw
    history = subject.history_view(observed["rows"])
    assert (history["known_usd"], history["complete"]) == (5.75, False)
    assert {item["task_id"]: (item["known_usd"], item["complete"]) for item in history["rows"]} == {
        "01HF7YAT000000000000000001": (3.75, False), "01HF7YAT000000000000000002": (2.0, True)}
    # Новое соединение после обоих писателей: сырые строки должны остаться
    # целиком неизменными, не только их сумма или выбранные поля.
    with contextlib.closing(store.db()) as later:
        repeated = store.finalize_canary_run(later, saved["identity"], True, saved)
        assert repeated["action"] == "keep"
        assert repeated["row_id"] == observed["race"][0]["row_id"]
        interrupted_b = copy.deepcopy(normal_record)
        interrupted_b["expense"] = {"known_usd": 3.75, "complete": False}
        interrupted_b["row"].update(cost_usd=3.75, verdict="red", outcome="оборвана сигналом SIGINT")
        kept_b = store.finalize_canary_run(later, interrupted_b["identity"], True, interrupted_b)
        assert kept_b["action"] == "keep" and kept_b["row_id"] == normal["result"]["row_id"]
        assert kept_b["result"] == normal_record
        assert [dict(row) for row in store.all_canary_runs(later)] == observed["rows"]
    assert scenario.removals, "нет наблюдения порядка удаления пары"
    removed_pairs = set()
    for removal in scenario.removals:
        assert removal["role_stopped"] and removal["driver_stopped"] and removal["suite_stopped"], removal
        own = [row for row in subject.history_view(removal["rows"])["rows"]
               if row["identity"] and removal["path"] in (row["identity"]["clone"], row["identity"]["origin"])]
        assert len(own) == 1, removal
        expected = saved if own[0]["task_id"] == saved["identity"]["task_id"] else normal_record
        assert own[0]["identity"] == expected["identity"]
        assert (own[0]["known_usd"], own[0]["complete"]) == (expected["expense"]["known_usd"], expected["expense"]["complete"])
        assert any(item["run"].get("clone") == own[0]["identity"]["clone"]
                   and item["result"] == {"remove": True, "reason": "confirmed"} for item in scenario.decisions)
        removed_pairs.add(removal["path"])
    for child in scenario.children:
        assert child["clone"] in removed_pairs and child["origin"] in removed_pairs
        assert not Path(child["clone"]).exists() and not Path(child["origin"]).exists()

    # U/V — другая синтетическая серия в той же БД, без новых процессов.
    u_identity = {"run_id": "job-U", "clone": "/tmp/job-U", "origin": "/tmp/origin-U",
                  "task_id": None, "attempt_id": None}
    u = record(u_identity, None, False)
    v_identity = {**u_identity, "run_id": "job-V"}
    v = record(v_identity, 0.0, False)
    with contextlib.closing(store.db()) as first:
        first_u = store.finalize_canary_run(first, u_identity, True, u)
        assert first_u["action"] == "insert"
        first_rows = [dict(row) for row in store.all_canary_runs(first)]
        u_raw = next(row for row in first_rows if row["id"] == first_u["row_id"])
    with contextlib.closing(store.db()) as second:
        for attempt in ("attempt-1", "attempt-2"):
            detailed = record({**u_identity, "task_id": "task-U", "attempt_id": attempt}, 3.75, True)
            kept = store.finalize_canary_run(second, detailed["identity"], True, detailed)
            assert kept["action"] == "keep" and kept["row_id"] == first_u["row_id"]
            assert kept["result"] == u
        unchanged = store.finalize_canary_run(second, u_identity, False, None)
        assert unchanged["action"] == "keep" and unchanged["result"] == u
        first_v = store.finalize_canary_run(second, v_identity, True, v)
        assert first_v["action"] == "insert" and first_v["row_id"] != first_u["row_id"]
        v_raw = next(dict(row) for row in store.all_canary_runs(second) if row["id"] == first_v["row_id"])
    with contextlib.closing(store.db()) as reader:
        detailed_v = record({**v_identity, "task_id": "task-U", "attempt_id": "attempt-2"}, 3.75, True)
        kept_v = store.finalize_canary_run(reader, detailed_v["identity"], True, detailed_v)
        assert kept_v["action"] == "keep" and kept_v["row_id"] == first_v["row_id"]
        assert kept_v["result"] == v
        raw = [dict(row) for row in store.all_canary_runs(reader)]
        assert next(row for row in raw if row["id"] == first_u["row_id"]) == u_raw
        assert next(row for row in raw if row["id"] == first_v["row_id"]) == v_raw
        viewed = subject.history_view([u_raw, v_raw])
        assert [(row["identity"], row["known_usd"], row["complete"]) for row in viewed["rows"]] == [
            (u_identity, None, False), (v_identity, 0.0, False)]
