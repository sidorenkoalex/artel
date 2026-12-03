import sys
from pathlib import Path

sys.path.insert(0, ".")
from orchestrator.reporters import outcome  # noqa: E402
from orchestrator.advance_gates import acceptance as acc  # noqa: E402

report = Path(__file__).with_name("j.xml")
records, why = outcome.parse_junit(report, "default", ".", Path("."))
print(why, len(records))
for r in records:
    print(repr(r.id), acc.record_location(r))
