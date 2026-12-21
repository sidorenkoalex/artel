"""Исполнение сторожей на изолированном совмещённом дереве приложения."""
import builtins
import copy
import io
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

DOCUMENTS = {
    "skills/test-authoring.md": "test_submission_author_contract",
    "skills/spec-authoring.md": "test_submission_analyst_contract",
    "skills/spec-audit.md": "test_submission_auditor_contract",
    "templates/SPEC.md": "test_submission_spec_template_contract",
    "templates/SPEC-AUDIT.md": "test_submission_audit_template_contract",
}
KEYS = ("basis", "delivery", "evidence", "sources", "recovery")
KINDS = ["rule", "command", "migration", "fault", "race"]
EXAMPLES = [
    ("skills/test-authoring.md", "delivery",
     {"status": "ready", "required": KINDS, "provided": KINDS, "outcome": "ready"},
     [("provided", ["rule"])]),
    ("skills/spec-audit.md", "evidence",
     {"required": "command", "provided": "command", "outcome": "ready"},
     [("provided", "rule")]),
    ("templates/SPEC-AUDIT.md", "sources",
     {"submitted": [65, 10], "current": [65, 10], "equal": True},
     [("current", [65, 13, 10])]),
    ("templates/SPEC.md", "basis",
     {"ac": [12], "required": KINDS, "obligations": KINDS, "complete": True},
     [("obligations", [other for other in KINDS if other != kind]) for kind in KINDS]),
]


def bounds(data, key):
    begin = f"<!-- test-submission:{key}:begin -->".encode()
    end = f"<!-- test-submission:{key}:end -->".encode()
    assert data.count(begin) == data.count(end) == 1, key
    left, right = data.index(begin) + len(begin), data.index(end)
    assert left < right and data[left:right].strip(), key
    return left, right


def run_probe(root):
    from tests.test_invariants import ProtectedTestFilesFormTest

    for method in DOCUMENTS.values():
        assert hasattr(ProtectedTestFilesFormTest, method), method
    originals = {rel: (root / rel).read_bytes() for rel in DOCUMENTS}
    observations = []

    def run(rel, expected_failure, label):
        target = (root / rel).resolve()
        expected = target.read_bytes()
        reads = []
        real_builtin, real_io = builtins.open, io.open

        class Reader:
            def __init__(self, stream):
                self.stream = stream
            def __enter__(self):
                self.stream.__enter__()
                return self
            def __exit__(self, *args):
                return self.stream.__exit__(*args)
            def __getattr__(self, name):
                return getattr(self.stream, name)
            def read(self, *args):
                result = self.stream.read(*args)
                reads.append(result)
                return result
            def readline(self, *args):
                result = self.stream.readline(*args)
                reads.append(result)
                return result
            def readlines(self, *args):
                result = self.stream.readlines(*args)
                reads.extend(result)
                return result
            def __iter__(self):
                return self
            def __next__(self):
                result = next(self.stream)
                reads.append(result)
                return result

        def opener(original):
            def tracked(file, *args, **kwargs):
                stream = original(file, *args, **kwargs)
                if isinstance(file, (str, bytes, Path)) and Path(file).resolve() == target:
                    return Reader(stream)
                return stream
            return tracked

        case = ProtectedTestFilesFormTest(DOCUMENTS[rel])
        result = unittest.TestResult()
        with patch("builtins.open", opener(real_builtin)), patch("io.open", opener(real_io)):
            case.run(result)
        assert not result.errors, (label, result.errors)
        assert not result.skipped, (label, result.skipped)
        assert result.testsRun == 1, label
        failures = [item.id() for item, _ in result.failures]
        assert failures == ([case.id()] if expected_failure else []), (label, result.failures)
        # Read-through instrumentation: наблюдается реально возвращённое содержимое,
        # а не только открытие файла либо самостоятельное чтение планкой.
        consumed = b"".join(x if isinstance(x, bytes) else x.encode() for x in reads)
        assert expected in consumed, (label, "сторож не прочитал изменённые байты")
        observations.append({"case": label, "path": rel, "read": list(expected),
                             "failures": failures, "errors": [], "skipped": []})

    for rel, original in originals.items():
        run(rel, False, "original")
        for key in KEYS:
            left, right = bounds(original, key)
            try:
                (root / rel).write_bytes(original[:left] + b"\n" + original[right:])
                run(rel, True, "empty-" + key)
            finally:
                (root / rel).write_bytes(original)
            run(rel, False, "restored-" + key)

    for rel, key, expected, changes in EXAMPLES:
        original = originals[rel]
        left, right = bounds(original, key)
        body = original[left:right]
        marker = b"<!-- test-submission:example -->"
        assert body.count(marker) == 1, (rel, key)
        match = re.search(rb"(?m)^<!-- test-submission:example -->\n```json\n(.*?)\n```$", body, re.S)
        assert match, (rel, key, "нет адресуемого JSON")
        assert json.loads(match[1]) == expected, (rel, key)
        start, stop = left + match.start(1), left + match.end(1)
        def write_example(value):
            encoded = json.dumps(value, ensure_ascii=False, indent=2).encode()
            (root / rel).write_bytes(original[:start] + encoded + original[stop:])
        try:
            write_example(dict(reversed(list(expected.items()))))
            run(rel, False, "reformatted")
            for field, replacement in changes:
                write_example(expected)
                run(rel, False, "pair-positive-" + field)
                mutant = copy.deepcopy(expected)
                mutant[field] = replacement
                write_example(mutant)
                run(rel, True, "semantic-" + field + "-" + str(replacement))
                (root / rel).write_bytes(original)
                run(rel, False, "semantic-restored-" + field)
        finally:
            (root / rel).write_bytes(original)
    return observations


if __name__ == "__main__":
    print(json.dumps(run_probe(Path.cwd()), ensure_ascii=False))
