"""Проверка страховки стенда, не проверка реализации и не покрытие AC."""
import json
import os
from pathlib import Path
import runpy
import select
import subprocess
import sys

helper = runpy.run_path(str(Path.cwd() / "tests/test_canary_interruption.py"))
for stage in ("before_registration", "after_ready"):
    events_r, events_w = os.pipe()
    control_r, control_w = os.pipe()
    life_r, life_w = os.pipe()
    safety_r, safety_w = os.pipe()
    witness_r, witness_w = os.pipe()
    proc = None
    try:
        command = [sys.executable, "-u", "-c", helper["ROLE_SCRIPT"],
                   str(events_w), str(control_r), "yes", str(life_w), str(safety_r), str(witness_w)]
        # Промежуточный создатель теряется без регистрации группы роли.
        script = "import json,os,subprocess,sys; subprocess.Popen(json.loads(sys.argv[1]),pass_fds=tuple(json.loads(sys.argv[2])),start_new_session=True); os._exit(86)"
        fds = (events_w, control_r, life_w, safety_r, witness_w)
        proc = subprocess.Popen([sys.executable, "-c", script, json.dumps(command), json.dumps(fds)],
                                pass_fds=fds, start_new_session=True)
        proc.wait(timeout=10)
        assert proc.returncode == 86
        if stage == "after_ready":
            assert helper["read_message"](events_r)["event"] == "role_ready"
        raise RuntimeError("intentional failure before normal cleanup")
    except RuntimeError as exc:
        assert str(exc) == "intentional failure before normal cleanup"
    finally:
        os.close(safety_w)
        os.close(witness_w)
        os.close(life_w)
        try:
            assert select.select([witness_r], [], [], 12)[0], "нет общего EOF"
            assert os.read(witness_r, 1) == b""
            assert select.select([life_r], [], [], 12)[0], "нет EOF роли/потомка"
            assert os.read(life_r, 1) == b""
            if proc is not None:
                proc.wait(timeout=10)
        finally:
            for fd in (events_r, events_w, control_r, control_w, life_r, safety_r, witness_r):
                os.close(fd)
    print(stage, "intentional failure; intermediary reaped; role and descendant EOF")
