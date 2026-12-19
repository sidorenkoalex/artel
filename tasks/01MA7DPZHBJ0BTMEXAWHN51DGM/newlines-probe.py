"""Разовый опыт возврата verifying: baseline|result, запуск из worktree."""
import hashlib
import importlib.util
import io
import json
import subprocess
import sys
import tokenize
import types
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path.cwd()
DOCS = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from pytest import MonkeyPatch
from tests.fixtures import _sandbox
from tests.sandbox import RealGitSandbox
from orchestrator import amend, store
from orchestrator.advance_gates.acceptance import blob_bytes

BASE = "fe260fc39322a9f54ba7589445e6e1595be7f483"
spec = importlib.util.spec_from_file_location("newline_stand", DOCS / "acceptance_tests/_manual_stand.py")
stand_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stand_module)
mode = sys.argv[1]
assert mode in ("baseline", "result")
source = (ROOT / "orchestrator/amend.py").read_bytes()
if mode == "baseline":
    source = subprocess.check_output(["git", "show", BASE + ":orchestrator/amend.py"])
    module = types.ModuleType("orchestrator.amend_newline_baseline")
    module.__file__ = str(ROOT / "orchestrator/amend.py")
    sys.modules[module.__name__] = module
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    amend = module
report = {"mode": mode, "base": BASE,
          "head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
          "diff": subprocess.check_output(["git", "diff", "--", "orchestrator/amend.py"], text=True),
          "source_sha256": hashlib.sha256(source).hexdigest(), "runs": []}
output = DOCS / f"newlines-{mode}.json"
for kind in ("shadow", "safe"):
    for label, newline in (("LF", "\n"), ("CRLF", "\r\n"), ("CR", "\r")):
        for branch in (False, True):
            sandbox = _sandbox(RealGitSandbox)
            box = next(sandbox)
            try:
                with MonkeyPatch.context() as patch:
                    if kind == "safe":
                        patch.setattr(stand_module, "MANUAL", stand_module.MANUAL.replace("\n", newline))
                    stand = stand_module.Stand(box, patch, "safe", branch)
                    initial = stand.obligations()
                    assert initial["manual"] == initial["pending"] == [2], initial
                    if kind == "shadow":
                        stand.candidate["test_ac1.py"] += "example = '''" + newline + "# AC-2: skip — пример" + newline + "'''\n"
                    else:
                        stand.candidate["test_ac1.py"] = stand.candidate["test_ac1.py"].replace("\n", newline)
                    if branch:
                        stand.commit_docs(stand.candidate, stand.spec)
                    else:
                        stand.materialize(stand.candidate)
                    entry = {"kind": kind, "newline": label, "from_branch": branch,
                             "original": stand.original, "candidate": stand.candidate,
                             "initial_obligations": initial}
                    if kind == "shadow":
                        canonical = stand.candidate["test_ac1.py"].replace("\r\n", "\n").replace("\r", "\n")
                        comments = [t.string for t in tokenize.generate_tokens(io.StringIO(canonical).readline)
                                    if t.type == tokenize.COMMENT]
                        assert not any("AC-" in c for c in comments), comments
                        entry["real_comments"] = comments
                        before = stand.snapshot()
                        if not branch:
                            stand.commit_docs(stand.candidate, stand.spec)
                        entry["candidate_obligations"] = stand.obligations()
                        assert entry["candidate_obligations"]["manual"] == entry["candidate_obligations"]["pending"] == []
                        if not branch:
                            box.git("update-ref", stand.ref, before["docs"])
                            store.record_fixation(stand.conn, stand.task)
                        assert stand.snapshot() == before
                    result = stand.call(amend)
                    entry["result"] = result
                    entry["obligations"] = stand.obligations()
                    entry["lease_released"] = store.lease_row(stand.conn, stand.task) is None
                    report["runs"].append(entry)
                    output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
                    print(mode, kind, label, branch, "exit", result["code"], "unchanged", result["before"] == result["after"], flush=True)
                    success = kind == "safe" or (mode == "baseline" and label == "CR" and not branch)
                    assert (result["code"] == 0) == success, result["output"]
                    assert entry["lease_released"]
                    if success:
                        assert result["before"]["locked"] != result["after"]["locked"]
                        for name in ("markers.py", "test_ac1.py"):
                            raw = blob_bytes(result["after"]["locked"], stand.prefix + name, box.root)
                            assert raw == stand.candidate[name].encode(), (name, raw)
                            entry[name + "_locked_bytes_hex"] = raw.hex()
                        expected = [2] if kind == "safe" else []
                        assert entry["obligations"]["manual"] == entry["obligations"]["pending"] == expected
                        assert stand.row()["state"] == "in_dev"
                    else:
                        assert result["before"] == result["after"]
                        assert "AC-2" in result["output"] and "test_ac1.py" in result["output"]
                        assert "утрата обязательной ручной проверки" in result["output"]
                    output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
            finally:
                try:
                    next(sandbox)
                except StopIteration:
                    pass
print(f"Сохранено {len(report['runs'])} опытов: {output}")
