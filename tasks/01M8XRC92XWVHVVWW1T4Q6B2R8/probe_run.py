import sys
from pathlib import Path

sys.path.insert(0, ".")
from orchestrator import acceptance, project_profile  # noqa: E402
from orchestrator.advance_gates import acceptance as acc  # noqa: E402
from orchestrator.reporters import outcome  # noqa: E402

TASK = "01M8XRC92XWVHVVWW1T4Q6B2R8"
decision = project_profile.decide("artel")
print("refusal", decision.refusal)
profile = decision.profile
print("profile", profile.component, profile.report, profile.long_lived_dir,
      acc.in_outcome_bounds(profile))
nodes = [
    "tests/test_test_form.py::test_ac4_form_findings_judge_added_function_only",
    "tests/test_test_form.py::test_ac5_form_gate_refuses_foreign_test_call",
    "tests/test_test_lint.py::test_ac1_suite_directory_walk",
]
import shutil, tempfile  # noqa: E401,E402
holder = Path(tempfile.mkdtemp(prefix="artel-appendix-suite-"))
cwd = holder / "tree"
shutil.copytree(Path(".").resolve(), cwd, ignore=shutil.ignore_patterns(
    "__pycache__", ".artel", "node_modules"))
print("tree", cwd)
records = []
tdir = Path(__file__).parent / "nonexistent-plank"
green, tail = acceptance.run(tdir, cwd=cwd, extra=nodes,
                             command=acceptance.place_channel(profile),
                             records=records)
print("green", green)
print(tail[-600:])
cases = [r for r in records if isinstance(r, outcome.CaseResult)]
print("cases", len(cases))
for r in cases[:5]:
    print(repr(r.id))
files = acc.criterion_files(TASK, tdir, cwd, project_profile.plank_rule("artel"),
                            [profile], nodes, "artel")
for f in files:
    print(f.rel, f.name, sorted(f.numbers), f.problem)
print(acc.branch_criterion_problems(files, {profile.component: cases}))
