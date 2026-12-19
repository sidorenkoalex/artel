"""Разовый опыт возврата 083df95b: baseline|original|result из worktree."""
import hashlib
import importlib.util
import json
import subprocess
import sys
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

BASE = "083df95bc91861f456e3a7fbde783064ca1704a6"
ORIGINAL = "3716b67587e8b728126df41d800467803440d8f8"
spec = importlib.util.spec_from_file_location("materialize_stand", DOCS / "acceptance_tests/_manual_stand.py")
stand_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stand_module)
mode = sys.argv[1]
assert mode in ("baseline", "original", "result")
source = (ROOT / "orchestrator/amend.py").read_bytes()
if mode != "result":
    revision = BASE if mode == "baseline" else ORIGINAL
    source = subprocess.check_output(["git", "show", revision + ":orchestrator/amend.py"])
    module = types.ModuleType("orchestrator.amend_materialize_baseline")
    module.__file__ = str(ROOT / "orchestrator/amend.py")
    sys.modules[module.__name__] = module
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    amend = module
report = {"mode": mode, "base": BASE, "original_base": ORIGINAL,
          "head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
          "diff": subprocess.check_output(["git", "diff", "--", "orchestrator/amend.py"], text=True),
          "source_sha256": hashlib.sha256(source).hexdigest(), "runs": []}
output = DOCS / f"materialize-{mode}.json"
for change in (True, False):
    for present in (False, True):
        for label, newline in (("LF", "\n"), ("CRLF", "\r\n"), ("CR", "\r")):
            for branch in ((False, True) if change else (False,)):
                sandbox = _sandbox(RealGitSandbox)
                box = next(sandbox)
                try:
                    with MonkeyPatch.context() as patch:
                        patch.setattr(stand_module, "MANUAL", stand_module.MANUAL.replace("\n", newline))
                        patch.setattr(stand_module, "OTHER", stand_module.OTHER.replace("\n", newline))
                        if not present:
                            patch.setattr(stand_module.Stand, "materialize", lambda *args: None)
                        stand = stand_module.Stand(box, patch, "shared", branch)
                        if present and branch:
                            stand.materialize(stand.candidate)
                        if not change:
                            stand.write_code(stand.shared, stand_module.SHARED, commit=False)
                        directory = stand.work / stand.prefix
                        assert directory.is_dir() == present
                        initial = stand.obligations()
                        assert initial["manual"] == initial["pending"] == [2, 4], initial
                        original = stand.original["markers.py"].encode()
                        old_blob = blob_bytes(stand.row()["tests_locked_sha"], stand.prefix + "markers.py", box.root)
                        assert old_blob == original
                        entry = {"change_shared": change, "directory_present_before": present,
                                 "newline": label, "from_branch": branch,
                                 "original": stand.original, "candidate": stand.candidate,
                                 "original_bytes_hex": original.hex(), "initial_obligations": initial}
                        result = stand.call(amend)
                        raw = blob_bytes(stand.row()["tests_locked_sha"], stand.prefix + "markers.py", box.root)
                        entry.update(result=result, obligations=stand.obligations(),
                                     locked_bytes_hex=raw.hex(), bytes_preserved=raw == original,
                                     lease_released=store.lease_row(stand.conn, stand.task) is None)
                        if directory.is_dir():
                            entry["disk_bytes_hex"] = (directory / "markers.py").read_bytes().hex()
                        report["runs"].append(entry)
                        output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
                        print(mode, change, present, label, branch, "exit", result["code"],
                              "bytes", entry["bytes_preserved"], "unchanged", result["before"] == result["after"], flush=True)
                        assert entry["lease_released"]
                        if mode == "result":
                            assert (result["code"] == 0) == change, result["output"]
                            assert raw == original
                            assert entry["obligations"]["manual"] == entry["obligations"]["pending"] == [2, 4]
                            assert stand.row()["state"] == "in_dev"
                            if change:
                                assert result["before"]["locked"] != result["after"]["locked"]
                                assert "2 + 2 == 4" in result["after"]["code_files"][stand.shared]
                            else:
                                assert result["before"] == result["after"]
                                assert "нет изменений" in result["output"]
                        if mode == "original":
                            assert result["code"] != 0
                            assert result["before"] == result["after"]
                finally:
                    try:
                        next(sandbox)
                    except StopIteration:
                        pass
print(f"Сохранено {len(report['runs'])} опытов: {output}")
