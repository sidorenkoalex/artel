"""Подключение команд к общему решению о дисковой сдаче.

Группа: разовый
Красен до реализации: preflight ещё не получает решение evaluate о сдаче.
"""
import copy
import importlib.util
import io
import json
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _submission_commands import command_sandbox
from orchestrator import artifact_branch, config, preflight, runner, store


def _snapshot(case, docs):
    return {
        "database": list(store.db().iterdump()),
        "refs": case.git("show-ref"),
        "docs": {p.relative_to(docs).as_posix(): p.read_bytes()
                 for p in docs.rglob("*") if p.is_file()},
    }


def _preflight(case, docs, expected):
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission
    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    evaluate = test_submission.evaluate
    observed = []
    def spy(context):
        result = evaluate(context)
        observed.append((copy.deepcopy(context), copy.deepcopy(result)))
        return result
    before = _snapshot(case, docs)
    output = io.StringIO()
    exit_code = 0
    with patch.object(test_submission, "evaluate", side_effect=spy), patch.object(
            runner, "cmd_run", side_effect=AssertionError("preflight вызвал роль")), redirect_stdout(output), redirect_stderr(output):
        try:
            preflight.cmd_preflight(case.TASK)
        except SystemExit as exc:
            exit_code = exc.code
    assert _snapshot(case, docs) == before
    assert observed, output.getvalue()
    context, verdict = observed[-1]
    assert context["mode"] == "preflight"
    assert verdict == evaluate(context)
    assert verdict["outcome"] == expected
    if expected == "refuse":
        assert exit_code == 1
    else:
        assert exit_code == 0
    for issue in verdict["issues"]:
        assert issue["reason"] in output.getvalue()
        assert issue["action"] in output.getvalue()
        if issue["scenario"]:
            assert issue["scenario"] in output.getvalue()
    return verdict, output.getvalue()


def test_ac10_preflight_reads_incomplete_disk_against_complete_ref():
    """Полная опубликованная сдача не скрывает потерю command в черновике.

    Ловит мутацию: preflight берёт полную ссылку вместо неполного диска;
    результат ready ошибочно заменяет отказ с channel-command.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    with command_sandbox() as (case, spec, files, submission):
        docs = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "SPEC.md").write_bytes(spec)
        for rel, data in files.items():
            target = docs / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        submission["evidence"] = submission["evidence"][1:]
        (docs / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
        verdict, output = _preflight(case, docs, "refuse")
        assert any(i["scenario"] == "channel-command" and i["ac"] == 1 for i in verdict["issues"])


@pytest.mark.parametrize("basis, expected", [("trace", "ready"), ("mixed", "not_checked")])
def test_ac11_preflight_distinguishes_readable_form_from_unexecuted_command(basis, expected):
    """Диск содержит ready, ссылка — draft того же утверждённого основания.

    Ловит мутацию: неизвестное исполнение command называется ready либо
    читаемая source-трассировка всегда объявляется NOT_CHECKED.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    with command_sandbox("draft-complete", basis) as (case, spec, files, submission):
        docs = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "SPEC.md").write_bytes(spec)
        for rel, data in files.items():
            target = docs / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        submission["status"] = "ready"
        (docs / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
        verdict, output = _preflight(case, docs, expected)
        if expected == "not_checked":
            assert "NOT_CHECKED" in output
            assert "channel-command" in output
        else:
            assert verdict == {"outcome": "ready", "issues": []}
