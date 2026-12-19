"""Разовый опыт трёх пунктов возврата merge_gate; запуск из worktree задачи.

python3 <каталог документов>/merge-return-probe.py baseline|result
Использует неизменный помощник планки и изолированный RealGitSandbox.
"""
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
from orchestrator import amend, gitcmd, store
from orchestrator.advance_gates.acceptance import blob_bytes
from scripts import guard

spec = importlib.util.spec_from_file_location("return_stand", DOCS / "acceptance_tests/_manual_stand.py")
stand_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stand_module)
mode = sys.argv[1]
assert mode in ("baseline", "result")
head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
diff = subprocess.check_output(["git", "diff", "--", "orchestrator/amend.py"], text=True)
source = (ROOT / "orchestrator/amend.py").read_bytes()
if mode == "baseline":
    source = subprocess.check_output(["git", "show", "5e6436b5aa821c05470012d9538d63c7ac490177:orchestrator/amend.py"])
    module = types.ModuleType("orchestrator.amend_return_baseline")
    module.__file__ = str(ROOT / "orchestrator/amend.py")
    sys.modules[module.__name__] = module
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    amend = module
report = {"mode": mode, "head": head, "diff": diff,
          "source_sha256": hashlib.sha256(source).hexdigest(),
          "runs": []}
output = DOCS / f"merge-return-{mode}.json"
if mode == "result":
    marker = "# AC-2: manual — отдельная ручная сверка\n"
    old = {"files": {"markers.py": marker, "test_ac2.py": "def test_ac2_old():\n    pass\n"}, "extra_sources": []}
    variants = {
        "literal": ('example = "def test_ac2_old() must run"\n', False),
        "comment": ('# def test_ac2_old():\n', False),
        "nested": ('def helper():\n    def test_ac2_old():\n        pass\n', False),
        "async": ('async def test_ac2_old():\n    pass\n', True),
        "method": ('class TestExample:\n    def test_ac2_old(self):\n        pass\n', True),
    }
    report["definition_probes"] = []
    for name, (source, allowed) in variants.items():
        candidate = {"files": {"markers.py": marker, "test_ac2.py": source}, "extra_sources": []}
        manual, errors = amend.preserved_manual_markers(old, candidate, candidate, True)
        assert (2 in manual) == allowed, (name, manual, errors)
        assert bool(errors) != allowed, (name, manual, errors)
        report["definition_probes"].append({"case": name, "source": source, "manual": manual, "errors": errors})
    fragment = '    def test_ac2_old(self):\n        example = """\ntext at column zero\n"""\n        assert example\n'
    candidate = {"files": {"markers.py": marker}, "extra_sources": [fragment]}
    manual, errors = amend.preserved_manual_markers(old, candidate, candidate, True)
    assert manual == {2: ("manual", "отдельная ручная сверка")} and not errors
    report["definition_probes"].append({"case": "shared_method_fragment", "source": fragment, "manual": manual, "errors": errors})
for case in ("missing3", "kept3", "lost_literal", "kept_literal", "shared_crlf", "shared_lf"):
    for branch in (False, True):
        sandbox = _sandbox(RealGitSandbox)
        box = next(sandbox)
        try:
            with MonkeyPatch.context() as patch:
                if case in ("missing3", "kept3"):
                    patch.setattr(stand_module, "MANUAL", "# AC-2: manual — сверить def test_ac3_old() с исходным отчётом\n")
                    scenario = "missing3"
                elif case in ("lost_literal", "kept_literal"):
                    patch.setattr(stand_module, "PLANK", stand_module.PLANK + 'example = "def test_ac2_old() must run"\n')
                    scenario = "lost_test" if case == "lost_literal" else "kept_test"
                else:
                    scenario = "shared"
                    if case == "shared_crlf":
                        patch.setattr(stand_module, "SHARED", stand_module.SHARED.replace("\n", "\r\n"))
                stand = stand_module.Stand(box, patch, scenario, branch)
                if case == "kept3":
                    stand.candidate["test_ac3.py"] = stand.original["test_ac3.py"]
                    if branch:
                        stand.commit_docs(stand.candidate, stand.spec)
                    else:
                        stand.materialize(stand.candidate)
                entry = {"case": case, "from_branch": branch, "original": stand.original,
                         "candidate": stand.candidate, "initial_obligations": stand.obligations()}
                if scenario == "shared":
                    history = box.git("log", "--format=%H", stand.branch, "--", stand.shared).split()
                    raw = blob_bytes(history[-1], stand.shared, box.root)
                    digests, error = guard.long_lived_function_digests(stand.shared, raw)
                    locked_manifest = stand.original[guard.LONG_LIVED_FUNCTIONS_MANIFEST_NAME]
                    assert guard.render_long_lived_functions_manifest(digests) == locked_manifest, error
                    entry["original_shared_bytes_hex"] = raw.hex()
                    entry["original_shared_digest_matches_lock"] = True
                    assert (b"\r\n" in raw) == (case == "shared_crlf")
                result = stand.call(amend)
                entry["result"] = result
                entry["obligations"] = stand.obligations()
                entry["lease_released"] = store.lease_row(stand.conn, stand.task) is None
                report["runs"].append(entry)
                output.write_text(json.dumps(report, ensure_ascii=False, indent=2))
                print(mode, case, branch, "exit", result["code"],
                      "unchanged", result["before"] == result["after"], flush=True)
                if mode == "baseline":
                    success = (case in ("kept3", "lost_literal", "kept_literal", "shared_lf")
                               or (case == "missing3" and not branch))
                else:
                    success = case in ("kept3", "kept_literal", "shared_crlf", "shared_lf")
                assert (result["code"] == 0) == success, result["output"]
                assert entry["lease_released"]
                if success:
                    assert result["before"]["locked"] != result["after"]["locked"]
                    marker = blob_bytes(result["after"]["locked"], stand.prefix + "markers.py", box.root)
                    assert marker == stand.original["markers.py"].encode()
                    expected = [2, 4] if scenario == "shared" else [2]
                    assert entry["obligations"]["manual"] == expected
                    assert entry["obligations"]["pending"] == expected
                    assert stand.row()["state"] == "in_dev"
                else:
                    assert result["before"] == result["after"]
                    if mode == "result" or case == "missing3":
                        assert ("AC-3" if case == "missing3" else "AC-2") in result["output"]
        finally:
            try:
                next(sandbox)
            except StopIteration:
                pass
print(f"Сохранено {len(report['runs'])} опытов: {output}")
