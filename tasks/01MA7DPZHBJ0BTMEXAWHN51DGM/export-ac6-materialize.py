"""Сохранение 44 протоколов завершённого plank-run; аргумент — pytest-N."""
import json
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
docs = Path(__file__).resolve().parent
head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
diff = subprocess.check_output(["git", "diff", "--", "orchestrator/amend.py"], text=True)
entries = {}
for path in sorted({p.resolve() for p in root.glob("test_ac6*/*.json")}):
    entry = json.loads(path.read_text())
    assert entry["result_sha"] == head, path
    assert entry["uncommitted_diff"] == diff, path
    assert "result" in entry and "manual" in entry, path
    key = (entry["scenario"], entry["from_branch"])
    assert key not in entries, key
    entries[key] = entry
assert len(entries) == 44, len(entries)
output = docs / "AC6-materialize-protocol.json"
output.write_text(json.dumps(list(entries.values()), ensure_ascii=False, indent=2))
print(f"Сохранено {len(entries)} протоколов; HEAD и diff совпадают: {output}")
