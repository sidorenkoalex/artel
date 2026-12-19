"""Независимая загрузка notes.py базы для четырёх различающих опытов ANSWER-7.

Запуск из worktree: python3 <документы>/priority_answer7_base_probe.py.
Рабочие исходники не перезаписываются. Код 0 означает четыре подтверждённых
дефекта базы, а не успешную реализацию. Стенд импортируется из нового сценария.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback

sys.path.insert(0, str(Path.cwd()))
import orchestrator

BASE = "35a560b4f4fb54fe158b7191761badd57d797303"
source = subprocess.run(["git", "show", BASE + ":orchestrator/notes.py"],
                        capture_output=True, check=True, timeout=15).stdout
cases = []
with tempfile.TemporaryDirectory(prefix="priority-answer7-base-") as tmp:
    path = Path(tmp) / "notes.py"
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location("orchestrator.notes", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["orchestrator.notes"] = module
    orchestrator.notes = module
    spec.loader.exec_module(module)
    import priority_answer7_probe as probe
    for mode in ("direct-competitor", "flush-competitor", "direct-same-identity", "flush-same-identity"):
        try:
            probe.reproduce(mode)
        except AssertionError as exc:
            frame = exc.__traceback__
            while frame and frame.tb_frame.f_code.co_name != "reproduce":
                frame = frame.tb_next
            assert frame is not None
            context = frame.tb_frame.f_locals
            record = {key: context[key] for key in
                      ("before", "after", "counts", "events", "injections", "outcome")}
            foreign = record["injections"][0]["replaced"]["origin_head"]
            own = record["injections"][0]["committed"]["work_head"]
            assert own != foreign
            assert record["counts"] == {"fetch": 1, "commit": 1, "push": 1}
            assert foreign in record["outcome"]["output"]
            assert "отправлена" in record["outcome"]["output"]
            assert record["after"]["journal"][:-1] == record["before"]["journal"]
            assert foreign in record["after"]["journal"][-1]["action"]
            record.update(mode=mode, result="DEFECT_CONFIRMED", failure=traceback.format_exc())
            cases.append(record)
        else:
            raise AssertionError("База неожиданно прошла опыт " + mode)
print(json.dumps({"code_sha": BASE, "source_sha256": hashlib.sha256(source).hexdigest(),
                  "cases": cases}, ensure_ascii=False, indent=2))
