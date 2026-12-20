"""Принадлежность групп, расходы и окончательный итог канарейки."""
import copy
import contextlib
import sqlite3
import json
import math
import os
import signal
import subprocess
import time
from contextvars import ContextVar
from uuid import uuid4


JOB_KEYS = ("run_id", "clone", "origin")


def same_job(left, right):
    return bool(left and right and all(left.get(k) and left.get(k) == right.get(k)
                                      for k in JOB_KEYS))


def ownership_evidence(identity, created, observed):
    owned = None
    if created and observed:
        if (created.get("source_identity") != identity or created.get("identity") != identity
                or created.get("group_id") != observed.get("group_id")
                or observed.get("is_pult_group") is True):
            owned = False
        elif (created.get("generation") and observed.get("generation")
              and observed.get("group_state") in ("live", "empty")):
            owned = created["generation"] == observed["generation"]
    return {"source_identity": (created or {}).get("source_identity"),
            "identity": (created or {}).get("identity"), "group_owned": owned,
            "group_state": (observed or {}).get("group_state", "unknown"),
            "is_pult_group": (observed or {}).get("is_pult_group", False),
            "never_started": False}


def group_decision(identity, evidence, progress, now, deadline):
    state, action = "unconfirmed", None
    if (evidence and evidence.get("source_identity") == identity
            and evidence.get("identity") == identity and not evidence.get("is_pult_group")):
        if evidence.get("never_started"):
            state = "never_started"
        elif evidence.get("group_owned") is True:
            if evidence.get("group_state") == "empty":
                state = "stopped"
            elif evidence.get("group_state") == "live":
                state = "live"
                if not progress.get("term_sent"):
                    action = "SIGTERM"
                elif now >= deadline and not progress.get("kill_sent"):
                    action = "SIGKILL"
    return {"signal": action, "state": state, "reason": state}


def expense_decision(identity, final_snapshot, previous_snapshot, unfinished):
    for source, snapshot in (("final", final_snapshot), ("previous", previous_snapshot)):
        if (snapshot and snapshot.get("identity") == identity and snapshot.get("read_ok")
                and isinstance(snapshot.get("spent_usd"), (int, float))
                and math.isfinite(snapshot["spent_usd"]) and snapshot["spent_usd"] >= 0):
            return {"task_id": identity.get("task_id"), "known_usd": snapshot["spent_usd"],
                    "complete": source == "final" and not unfinished,
                    "source": source, "reason": source}
    return {"task_id": identity.get("task_id"), "known_usd": None, "complete": False,
            "source": "unknown", "reason": "нет собственного достоверного снимка"}


def result_decision(identity, started, existing, candidate):
    if existing and same_job(identity, existing.get("identity")):
        action, result = "keep", existing
    elif started and candidate and candidate.get("identity") == identity:
        action, result = "insert", candidate
    else:
        action, result = "skip", None
    return {"action": action, "result": copy.deepcopy(result), "reason": action}


_HISTORY_PREFIX = "artel-canary-v1:"


def history_row(record):
    row = copy.deepcopy(record["row"])
    summary = row.get("models_summary")
    prefix = summary or ""
    if "; источник: " not in prefix:
        prefix += "; источник: "
    row["models_summary"] = prefix + "\n" + _HISTORY_PREFIX + json.dumps(
        {"identity": record["identity"], "expense": record["expense"],
         "models_summary": summary}, ensure_ascii=False, separators=(",", ":"))
    return row


def history_view(rows):
    views = []
    for raw in rows:
        row = dict(raw)
        row.pop("id", None)
        identity = None
        encoded = row.get("models_summary")
        marker = "\n" + _HISTORY_PREFIX
        if isinstance(encoded, str) and marker in encoded:
            data = json.loads(encoded.rsplit(marker, 1)[1])
            identity, expense = data["identity"], data["expense"]
            row["models_summary"] = data["models_summary"]
            amount, complete = expense["known_usd"], expense["complete"]
        else:
            amount = row.get("cost_usd")
            interrupted = ("сигнал" in (row.get("outcome") or "")
                           or "не доведена" in (row.get("outcome") or "")
                           or "таймаут" in (row.get("outcome") or "")
                           or row.get("outcome") == "drive_failed")
            if interrupted:
                if amount == 0:
                    amount = None
                complete = False
            else:
                # Обычные исторические NULL отображались как полный ноль.
                # Новый протокол и доказанные старые обрывы сюда не попадают.
                amount = amount if amount is not None else 0.0
                complete = True
        views.append({"identity": identity, "row": row, "task_id": row.get("task_id"),
                      "diagnostic_task_id": row.get("task_id"),
                      "known_usd": amount, "complete": complete})
    amounts = [v["known_usd"] for v in views if v["known_usd"] is not None]
    return {"rows": views, "known_usd": math.fsum(amounts) if amounts else None,
            "complete": all(v["complete"] for v in views)}


def exit_decision(reason, first_signal, normal_finished):
    interrupted = reason in ("external_interrupt", "timeout")
    code = 128 + first_signal if reason == "external_interrupt" and first_signal else int(interrupted)
    return {"exit_code": code, "interrupted": interrupted, "stop_queue": interrupted,
            "reason": reason}


# Контекст устанавливает только вход ведущего с собственным каналом.

ACTIVE = ContextVar("canary_role_owner", default=None)


def addressed_group_id(created):
    return created["group_id"]


def send_group_signal(group_id, signum):
    os.killpg(group_id, signum)


class HeldChild:
    """Единственный сборщик ребёнка; WNOWAIT удерживает PID и жизнь группы.

    Popen остаётся сильной ссылкой. Ни poll, ни wait Popen не вызываются до
    отказа от адресации группы; SIGCHLD со сбором несовместим с владением.
    """
    def __init__(self, proc):
        self.proc = proc
        self.pid = proc.pid
        self.generation = uuid4().hex
        self.released = False

    def __getattr__(self, name):
        return getattr(self.proc, name)

    def status(self):
        if self.released or self.proc.returncode is not None:
            raise ChildProcessError("право на несобранного ребёнка утрачено")
        if signal.getsignal(signal.SIGCHLD) not in (signal.SIG_DFL, None):
            raise ChildProcessError("конкурирующий обработчик SIGCHLD")
        return os.waitid(os.P_PID, self.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT)

    def wait(self, timeout=None):
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            status = self.status()
            if status is not None:
                return status.si_status if status.si_code == os.CLD_EXITED else -status.si_status
            if deadline is not None and time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(self.proc.args, timeout)
            time.sleep(0.01)

    def release(self):
        self.released = True
        # Только завершённого лидера можно собрать без нового ожидания.
        return self.proc.poll()


def observe_group(group_id, handle):
    observed = {"group_id": group_id, "generation": None,
                "group_state": "unknown", "is_pult_group": group_id == os.getpgrp()}
    try:
        # TERM группы ведущего не должен обрывать свежую сверку перед
        # KILL роли. run по-прежнему ограничивает и собирает наблюдателя.
        listing = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,pgid=,stat="],
                                 capture_output=True, text=True, timeout=1, check=True,
                                 start_new_session=True)
        members = [line.split() for line in listing.stdout.splitlines()]
        members = [parts for parts in members if len(parts) == 4 and int(parts[2]) == group_id]
        observed["group_state"] = "live" if any(not p[3].startswith("Z") for p in members) else "empty"
        if isinstance(handle, HeldChild) and group_id == handle.pid:
            handle.status()
            # WNOWAIT подтверждает именно собственного всё ещё не собранного
            # ребёнка; ps подтверждает его родителя и адрес реальной группы.
            if any(int(p[0]) == handle.pid and int(p[1]) == os.getpid() for p in members):
                observed["generation"] = handle.generation
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError) as exc:
        observed["group_state"] = "unknown"
        observed["error"] = str(exc)
    return observed


class RoleOwner:
    def __init__(self, identity, fd, result_path):
        self.identity = {**identity, "task_id": None, "attempt_id": None}
        self.fd, self.result_path = fd, result_path
        self.children = []
        self.creating = False
        self.closed = False
        self.previous = None
        self.conn = None
        self.head = None
        self.confirmed = True
        self.requested = False
        self._stops = {}

    def bind(self, conn, task_id, head):
        self.conn, self.head = conn, head
        self.identity["task_id"] = task_id
        self.snapshot()

    def snapshot(self):
        from . import store
        try:
            with contextlib.closing(store.db()) as conn:
                snapshot = store.canary_expense_snapshot(conn, self.identity)
        except sqlite3.Error:
            snapshot = {"identity": dict(self.identity), "spent_usd": None, "read_ok": False}
        if snapshot["read_ok"]:
            self.previous = snapshot
            if not self.closed:
                from .canary_drive import write_result
                write_result(self.result_path, {"protocol": "role-owner-v1", "interruption": {
                    "identity": dict(self.identity), "head": self.head,
                    "expense": {"known_usd": snapshot["spent_usd"], "complete": False},
                    "started": self.identity["task_id"] is not None}})
        return snapshot

    def attempt(self, conn, task_id):
        if self.closed:
            raise RuntimeError("запуски канарейки закрыты")
        self.identity = {**self.identity, "task_id": task_id, "attempt_id": uuid4().hex}
        self.conn = conn
        self.previous = None
        self.snapshot()

    def spawn(self, cmd, kwargs):
        from .canary import _SignalDeferral
        if self.closed:
            raise RuntimeError("запуски канарейки закрыты")
        deferred = _SignalDeferral()
        try:
            self.creating = True
            proc = subprocess.Popen(cmd, **kwargs)
            handle = HeldChild(proc)
            created = {"source_identity": dict(self.identity), "identity": dict(self.identity),
                       "group_id": proc.pid, "generation": handle.generation}
            self.children.append((created, handle))
            self.creating = False
        except OSError:
            self.creating = False
            raise
        finally:
            deferred.release()
        if self.requested:
            from .canary import CanaryInterrupted
            raise CanaryInterrupted(signal.SIGTERM)
        return handle

    def stop(self, handle=None):
        from .canary import _SignalDeferral
        # Запрос ведущего может прийти и при штатной уборке runner. Он
        # доставляется после сохранения отказа/фаз и освобождения держателя.
        deferred = _SignalDeferral((*_SignalDeferral.SIGNALS, signal.SIGUSR1))
        try:
            return self._stop_owned(handle)
        finally:
            deferred.release()

    def _stop_owned(self, handle):
        from . import liveness
        deadline = time.monotonic() + liveness.GROUP_TERMINATE_GRACE_SEC
        selected = [(c, h) for c, h in self.children if handle is None or h is handle]
        if self.creating:
            self.confirmed = False
        for _, held in selected:
            self._stops.setdefault(held, {"deadline": deadline, "term_sent": False,
                                         "kill_sent": False, "state": "live"})
        pending = [(c, h) for c, h in selected if self._stops[h]["state"] == "live"]
        while pending:
            remaining = []
            for created, held in pending:
                progress = self._stops[held]
                address = addressed_group_id(created)
                observed = observe_group(address, held)
                evidence = ownership_evidence(created["identity"], created, observed)
                decision = group_decision(created["identity"], evidence, progress,
                                          time.monotonic(), progress["deadline"])
                state = decision["state"]
                if decision["signal"]:
                    signum = getattr(signal, decision["signal"])
                    try:
                        send_group_signal(address, signum)
                    except OSError:
                        state = "unconfirmed"
                    else:
                        progress["term_sent" if signum == signal.SIGTERM else "kill_sent"] = True
                if (state == "live" and progress["kill_sent"]
                        and time.monotonic() >= progress["deadline"] + 1):
                    state = "unconfirmed"
                if state in ("stopped", "unconfirmed"):
                    # Отказ монотонен и виден ДО утраты права наблюдения.
                    if state == "unconfirmed":
                        self.confirmed = False
                        self.closed = True
                    progress["state"] = state
                    held.release()
                else:
                    remaining.append((created, held))
            pending = remaining
            if pending:
                time.sleep(0.01)
        if not self.confirmed:
            self.closed = True
            print("[canary-drive] unconfirmed: принадлежность или остановка роли не доказана", flush=True)
        return self.confirmed

    def finish(self, unfinished):
        self.closed = True
        stopped = self.stop()
        final = self.snapshot() if self.conn is not None else None
        expense = expense_decision(self.identity, final, self.previous, unfinished or not stopped)
        confirmation = {k: self.identity[k] for k in JOB_KEYS}
        confirmation.update(source_run_id=self.identity["run_id"], final=True,
                            task_started=self.identity["task_id"] is not None,
                            role_state=("stopped" if self.children else "never_started")
                            if stopped else "unconfirmed")
        return {"identity": dict(self.identity), "expense": expense,
                "head": self.head, "confirmation": confirmation,
                "started": self.identity["task_id"] is not None}
