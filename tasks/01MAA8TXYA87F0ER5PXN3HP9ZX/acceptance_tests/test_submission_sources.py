"""Снимки источников и два эффекта одного узла.

Группа: разовый
Красен до реализации: нет перехода с проверкой TEST-SUBMISSION и привязкой к исходным байтам.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _submission_exercises import (TEST, HELPER, DELIVERY, advance, digest, encoded,
                                   observed, product, publish, sandbox)
from test_submission_commands import _preflight
from test_submission_migration import _publish_disk


@pytest.mark.parametrize("variant", ["both", "missing-first", "missing-second",
                                     "wrong-first", "wrong-second"])
def test_ac4_two_command_effects(variant):
    """Ловит мутацию: успешный первый вызов закрывает неподтверждённый второй или наоборот."""
    product()
    with sandbox("two-" + variant) as (case, spec, files, submission), observed(case) as result:
        assert len(files) == 5 and len(submission["files"]) == 5
        output = advance(case)
        assert result.checked, output
        context, verdict = result.checked[-1]
        assert bytes(context["current_spec"]) == spec
        assert json.loads(context["submission"]) == submission
        items = context["obligations"]
        assert {item["id"] for item in items} == {"first-command", "second-command"}
        if variant == "both":
            result.accepted(output)
            assert len({item["nodeid"] for item in submission["evidence"]}) == 1
        else:
            result.blocked(output)
            missing = variant.split("-")[1] + "-command"
            assert verdict["outcome"] == "refuse", output
            assert {i["scenario"] for i in verdict["issues"] if i["code"] == "evidence"} == {missing}
            assert missing in output


def alter(name, data, crlf):
    if name == "SPEC.md":
        assert data.count(b"<!-- A -->") == 1
        return data.replace(b"<!-- A -->", b"<!-- B -->")
    assert data.count(b"# A") == 1
    return data.replace(b"# A", b"# B")


@pytest.mark.parametrize("crlf", [False, True], ids=["lf", "crlf"])
def test_ac5_disk_fingerprints(crlf):
    """Ловит мутацию: совпадение read_text, AC или nodeid подменяет байты диска."""
    product()
    with sandbox(crlf=crlf) as (case, spec, files, submission):
        docs = _publish_disk(case, spec, files, submission)
        _preflight(case, docs, "not_checked")
        for name in ("SPEC.md", TEST, HELPER):
            path = docs / name
            original = path.read_bytes()
            switched = original.replace(b"\r\n", b"\n") if crlf else original.replace(b"\n", b"\r\n")
            assert switched != original
            for mutation in (switched, alter(name, original, crlf)):
                path.write_bytes(mutation)
                verdict, _ = _preflight(case, docs, "refuse")
                assert any(i["code"] in {"files", "basis", "identity"} for i in verdict["issues"])
                path.write_bytes(original)
        helper = docs / HELPER
        helper.unlink()
        _preflight(case, docs, "refuse")
        helper.write_bytes(files[HELPER])
        extra = helper.with_name("_extra.py")
        extra.write_bytes(b"# added\n")
        _preflight(case, docs, "refuse")
        extra.unlink()
        path = docs / DELIVERY
        without = copy.deepcopy(submission)
        del without["files"]["docs/" + HELPER]
        path.write_bytes(encoded(without))
        _preflight(case, docs, "refuse")
        raw = json.dumps(submission)
        pair = json.dumps("docs/" + HELPER) + ": " + json.dumps(digest(files[HELPER]))
        assert raw.count(pair) == 1
        path.write_text(raw.replace(pair, pair + ", " + pair))
        _preflight(case, docs, "refuse")
        if crlf:
            normalized = copy.deepcopy(submission)
            normalized["files"]["docs/" + HELPER] = digest(files[HELPER].replace(b"\r\n", b"\n"))
            path.write_bytes(encoded(normalized))
            _preflight(case, docs, "refuse")
        path.write_bytes(encoded(submission))
        _preflight(case, docs, "not_checked")


@pytest.mark.parametrize("crlf", [False, True], ids=["lf", "crlf"])
@pytest.mark.parametrize("change", ["none", "spec", "test", "helper", "eol", "unavailable"])
def test_ac6_published_bytes_beat_disk(change, crlf):
    """Ловит мутацию: переход нормализует Git либо подбирает отсутствующую сдачу с диска."""
    product()
    with sandbox(crlf=crlf) as (case, spec, files, submission), observed(case) as result:
        actual = dict(files)
        current = spec
        if change == "spec":
            current = alter("SPEC.md", spec, crlf)
            publish(case, {"SPEC.md": current})
        elif change in {"test", "helper", "eol"}:
            name = TEST if change == "test" else HELPER
            old = files[name]
            if change == "eol":
                actual[name] = old.replace(b"\r\n", b"\n") if crlf else old.replace(b"\n", b"\r\n")
            else:
                actual[name] = alter(name, old, crlf)
            publish(case, {name: actual[name]})
        elif change == "unavailable":
            publish(case, {DELIVERY: None})
        disk = copy.deepcopy(submission)
        if change == "none":
            disk["status"] = "draft"
        _publish_disk(case, spec, files, disk)
        output = advance(case)
        if change == "none":
            result.accepted(output)
        else:
            result.blocked(output)
        if change == "spec" and not result.checked:
            from orchestrator import store
            from orchestrator.advance_gates.refusal_classes import SPEC_CHANGED_AFTER_GATE_REFUSAL_ACTION
            steps = store.task_steps(store.db(), case.TASK)
            assert any(row["action"] == SPEC_CHANGED_AFTER_GATE_REFUSAL_ACTION for row in steps), output
            assert case.git("rev-parse", f"{case.head()}:tasks/{case.TASK}/SPEC.md") != ""
            return
        assert result.checked, output
        context, verdict = result.checked[-1]
        assert bytes(context["approved_spec"]) == spec
        assert bytes(context["current_spec"]) == current
        for path, data in actual.items():
            assert bytes(context["files"]["docs/" + path]) == data
        if change == "unavailable":
            assert context["submission"] is None
        else:
            assert json.loads(context["submission"]) == submission
        assert verdict["outcome"] == ("ready" if change == "none" else "refuse")

