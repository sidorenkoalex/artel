"""Живой источник принадлежности на производственном пути нового ведущего.

Помощник живых проб AC-7 и AC-10.
"""

import contextlib
import copy
import importlib.util
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys

import pytest

from orchestrator import canary, config
from tests.sandbox import ALL_CONFIG_ATTRS
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _source_driver import read_message, write_message


def stop_group(proc):
    if proc is None:
        return
    try:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait(timeout=10)


def source_probe(sandbox, attack):
    """Стенд владеет только своими процессами и парой; протокол не имитируется."""
    clone = sandbox.root / ("clone-" + attack)
    origin = sandbox.root / ("origin-" + attack)
    clone.mkdir()
    origin.mkdir()
    cleanup = canary._CleanupRun(clone, origin, sandbox.root)
    event_r, event_w = os.pipe()
    control_r, control_w = os.pipe()
    life_r, life_w = os.pipe()
    safety_r, safety_w = os.pipe()
    witness_r, witness_w = os.pipe()
    neighbour = driver = None
    relay_r = relay_w = None
    relayed_message = None
    role_pid = None
    events = []
    try:
        neighbour = subprocess.Popen(
            [sys.executable, "-u", "-c",
             "import os,sys; print('ready',flush=True); "
             "[(print('alive',flush=True)) for line in sys.stdin]"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True)
        if not select.select([neighbour.stdout], [], [], 10)[0]:
            raise TimeoutError("сосед не готов")
        ready = neighbour.stdout.readline()
        if ready != b"ready\n":
            raise RuntimeError(f"сосед: {ready!r}")
        # Пути — из общей песочницы, в дочернем интерпретаторе свой store.
        paths = {name: str(getattr(config, name)) for name in ALL_CONFIG_ATTRS}
        for name, value in list(paths.items()):
            try:
                relative = Path(value).relative_to(sandbox.root)
            except ValueError:
                continue
            paths[name] = str(clone / relative)
        paths["ROOT"] = str(clone)
        paths["ROLES"] = str(config.ROLES)
        template = clone / "synthetic.md"
        template.write_text("# synthetic local task\n")
        settings = {"events": event_w, "control": control_r, "life_fd": life_w,
                    "task_id": "01HF7YAT000000000000000001", "paths": paths,
                    "stubborn": attack in ("late_generation", "control", "window", "foreign_source", "foreign_run", "foreign_clone", "foreign_origin"),
                    "observe_source": True, "attack": attack, "no_roles": attack == "no_roles",
                    "neighbour": neighbour.pid, "safety_read": safety_r, "witness_write": witness_w}
        import _source_driver as helper
        argv = ["--template", str(template), "--result", str(clone / "result.json")]
        script = ("import json,runpy,sys; "
                  "runpy.run_path(sys.argv[1])['controlled_driver'](json.loads(sys.argv[2]),json.loads(sys.argv[3]))")
        env = dict(os.environ)
        with cleanup.channel(env) as options:
            channel_fd = int(env["ARTEL_CANARY_CLEANUP_FD"])
            transport_probe = attack in ("foreign_source", "foreign_run", "foreign_clone", "foreign_origin")
            if transport_probe:
                relay_r, relay_w = os.pipe()
                env["ARTEL_CANARY_CLEANUP_FD"] = str(relay_w)
                options = {"pass_fds": (relay_w,)}
            with open(clone / "driver.log", "wb") as log:
                driver = subprocess.Popen(
                    [sys.executable, "-u", "-c", script, helper.__file__, json.dumps(settings), json.dumps(argv)],
                    env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
                    pass_fds=(*options["pass_fds"], event_w, control_r, life_w, safety_r, witness_w))
                os.close(life_w)
                life_w = None
                cleanup.run["process_state"] = "started"
                if attack == "no_roles":
                    while True:
                        event = read_message(event_r)
                        events.append(event)
                        if event["event"] == "driver_done":
                            break
                else:
                    seen = set()
                    while not {"role_ready", "before_publication", "committed"} <= seen:
                        event = read_message(event_r)
                        events.append(event)
                        seen.add(event["event"])
                        if event["event"] == "role_ready":
                            role_pid = event["pgid"]
                        if event["event"] == "driver_done":
                            raise RuntimeError(f"ведущий завершился до готовности: {events}")
                    write_message(control_w, "interrupt" if attack == "window" else "continue")
                    while attack != "window":
                        event = read_message(event_r)
                        events.append(event)
                        if event["event"] == "publication_allowed":
                            break
                    if attack != "window":
                        os.kill(driver.pid, signal.SIGTERM)
                    term_barrier = descendant_term = False
                    while True:
                        event = read_message(event_r)
                        events.append(event)
                        term_barrier |= event["event"] == "term_sent"
                        descendant_term |= event["event"] == "descendant_term"
                        if term_barrier and descendant_term:
                            if attack == "term_exit":
                                if not select.select([life_r], [], [], 10)[0] or os.read(life_r, 1) != b"":
                                    raise RuntimeError("роль и потомок не завершились в барьере TERM")
                            write_message(control_w, "continue")
                            term_barrier = descendant_term = False
                        if event["event"] == "driver_done":
                            break
                driver.wait(timeout=10)
            if transport_probe:
                if not select.select([relay_r], [], [], 10)[0]:
                    raise TimeoutError("новый источник не передал реальное подтверждение")
                relayed_message = json.loads(os.read(relay_r, 4097))
                if attack != "foreign_source":
                    payload = dict(relayed_message)
                    payload["run_id" if attack == "foreign_run" else attack.removeprefix("foreign_")] = "foreign-value"
                    sender = subprocess.Popen(
                        [sys.executable, "-c", "import os,sys; os.write(int(sys.argv[1]),sys.argv[2].encode())",
                         str(channel_fd), json.dumps(payload) + "\n"],
                        pass_fds=(channel_fd,), start_new_session=True)
                    try:
                        sender.wait(timeout=10)
                        if sender.returncode:
                            raise RuntimeError("передача повреждённого подтверждения не состоялась")
                    finally:
                        stop_group(sender)
        role_stopped = attack == "no_roles" or bool(select.select([life_r], [], [], 10 if attack in ("control", "window", "foreign_source", "foreign_run", "foreign_clone", "foreign_origin") else 0)[0]) and os.read(life_r, 1) == b""
        before = {"clone": clone.exists(), "origin": origin.exists()}
        decision = canary.cleanup_decision(cleanup.run, cleanup.confirmation)
        print("SOURCE_TRACE " + json.dumps({"case": attack, "events": events, "decision": decision, "confirmation": cleanup.confirmation}, ensure_ascii=False), flush=True)
        cleanup.cleanup()
        neighbour.stdin.write(b"ping\n")
        neighbour.stdin.flush()
        if not select.select([neighbour.stdout], [], [], 10)[0]:
            raise TimeoutError("сосед не ответил после остановки")
        response = neighbour.stdout.readline()
        return {"events": events, "decision": decision, "confirmation": cleanup.confirmation,
                "run": dict(cleanup.run), "before": before,
                "after": {"clone": clone.exists(), "origin": origin.exists()},
                "neighbour_alive": response == b"alive\n" and neighbour.poll() is None,
                "neighbour": neighbour.pid, "role": role_pid, "role_stopped": role_stopped, "relayed_message": relayed_message}
    finally:
        # Страховочная уборка после снимка результата; send_group_signal не зовётся.
        os.close(safety_w)
        os.close(witness_w)
        if not select.select([witness_r], [], [], 12)[0] or os.read(witness_r, 1) != b"":
            raise RuntimeError("страховочная уборка не получила EOF всей иерархии")
        stop_group(driver)
        stop_group(neighbour)
        print("SOURCE_WITNESS_EOF", attack, "driver and neighbour reaped", flush=True)
        for fd in (event_r, event_w, control_r, control_w, life_r, life_w, relay_r, relay_w, safety_r, witness_r):
            if fd is not None:
                os.close(fd)


