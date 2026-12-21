"""Устойчивое назначение версии и сохранение согласованного основания.

Группа: разовый
Красен до реализации: отсутствует устойчивый протокол и его передача в evaluate.
"""
import copy
import importlib.util
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _submission_commands import command_sandbox
from orchestrator import artifact_branch, config, preflight, store


def _publish_disk(case, spec, files, submission):
    docs = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "SPEC.md").write_bytes(spec)
    for rel, data in files.items():
        path = docs / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (docs / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
    return docs


def _observe(case, module):
    calls = []
    evaluate = module.evaluate
    def observed(context):
        verdict = evaluate(context)
        calls.append((copy.deepcopy(context), copy.deepcopy(verdict)))
        return verdict
    output = io.StringIO()
    before = dict(case.row()), case.git("show-ref")
    with patch.object(module, "evaluate", side_effect=observed), redirect_stdout(output):
        try:
            preflight.cmd_preflight(case.TASK)
        except SystemExit as exc:
            assert exc.code in (0, 1), output.getvalue()
    assert calls, output.getvalue()
    assert (dict(case.row()), case.git("show-ref")) == before
    return calls[-1], output.getvalue()


@pytest.mark.parametrize("change", ["submission-deleted", "basis-deleted", "author-downgrade"])
def test_ac13_new_protocol_survives_reopen_and_author_changes(change):
    """До первого автора меняются документы; новое соединение видит прежнюю версию.

    Ловит мутацию: отсутствие сдачи/основания или protocol=0 автора
    превращает новую задачу в legacy; наблюдаемый context теряет protocol=1.
    Идемпотентность миграции проверяется двумя повторными открытиями БД.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission
    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    with command_sandbox() as (case, spec, files, submission):
        docs = _publish_disk(case, spec, files, submission)
        (initial, verdict), output = _observe(case, test_submission)
        assert initial["protocol"] == 1, output
        assert bytes(initial["approved_spec"]) == spec
        generation = initial["generation"]
        if change == "submission-deleted":
            (docs / "TEST-SUBMISSION.json").unlink()
        elif change == "basis-deleted":
            (docs / "SPEC.md").write_bytes(spec.split("## Обязательства проверок".encode())[0])
        else:
            submission["protocol"] = 0
            (docs / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
        before = dict(case.row())
        for session in ["submission-session-a", "submission-session-b"]:
            # Каждый db() открывает новое sqlite-соединение и запускает migrate.
            connection = store.db()
            store.migrate(connection)
            connection.close()
            with patch.dict(os.environ, {"ARTEL_SESSION_ID": session}):
                (context, verdict), output = _observe(case, test_submission)
            assert context["protocol"] == 1, output
            assert context["generation"] == generation
            assert bytes(context["approved_spec"]) == spec
            assert verdict["outcome"] == "refuse", output
            assert verdict["issues"]
            assert dict(case.row()) == before
            assert case.row()["tests_locked_sha"] is None


@pytest.mark.parametrize("basis", ["empty", "unclear"])
def test_ac13_invalid_basis_is_approved_but_refused_at_delivery(basis):
    """Пустой или неясный перечень проходит approve и остаётся исходным основанием.

    Ловит мутацию: новый отказ перенесён в approve либо перечень восстанавливается
    из авторского файла; исходная цепочка не достигает tests_writing или
    preflight разрешает сдачу вместо диагностированного отказа obligations.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission
    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    with command_sandbox(basis=basis) as (case, spec, files, submission):
        assert case.state() == "tests_writing"
        _publish_disk(case, spec, files, submission)
        (context, verdict), output = _observe(case, test_submission)
        assert context["protocol"] == 1
        assert bytes(context["approved_spec"]) == spec
        assert verdict["outcome"] == "refuse", output
        assert any(issue["code"] == "obligations" for issue in verdict["issues"]), verdict
        for issue in verdict["issues"]:
            assert issue["reason"] in output
            assert issue["action"] in output
        assert case.row()["tests_locked_sha"] is None
