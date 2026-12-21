"""Восстановление после отказа и сохранение прежних рубежей перехода.

Группа: разовый
Красен до реализации: отсутствует evaluate и подключение явной сдачи к advance.
"""
import copy
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _submission_commands import command_sandbox
from orchestrator import fsm, github_adapter, store


def test_ac9_corrected_delivery_transitions_once():
    """После draft пересдаётся тот же комплект; повторный advance не создаёт второй PR.

    Ловит мутацию: отказ оставляет лок либо повторный вход повторяет
    фиксацию и открытие PR; сравниваются строка, ссылки и вызовы хостинга.
    """
    with command_sandbox("draft-complete") as (case, spec, files, submission):
        assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
        from orchestrator import test_submission
        assert hasattr(test_submission, "evaluate"), "функции ещё нет"
        evaluate = test_submission.evaluate
        observations, hosting = [], []
        def observe(context):
            verdict = evaluate(context)
            observations.append((copy.deepcopy(context), copy.deepcopy(verdict)))
            return verdict
        def open_pr(conn, task_id, row):
            hosting.append((task_id, dict(row), copy.deepcopy(observations)))
        with patch.object(test_submission, "evaluate", side_effect=observe), patch.object(
                github_adapter, "ensure_draft_mr", side_effect=open_pr):
            before = dict(case.row())
            refs = case.git("show-ref")
            first = case.capture(fsm.cmd_advance, case.TASK)
            assert observations and observations[-1][1]["outcome"] == "refuse", first
            assert dict(case.row()) == before
            assert case.git("show-ref") == refs
            assert not hosting
            case.on_artifact_branch()
            for rel, data in files.items():
                assert (case.tdir / rel).read_bytes() == data
            assert json.loads((case.tdir / "TEST-SUBMISSION.json").read_text()) == submission
            submission["status"] = "ready"
            (case.tdir / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
            case.commit_task_dir("исправленная явная сдача")
            second = case.capture(fsm.cmd_advance, case.TASK)
            assert observations[-1][1] == {"outcome": "ready", "issues": []}, second
            assert case.state() == "in_dev", second
            locked = case.row()["tests_locked_sha"]
            assert locked and len(hosting) == 1
            assert hosting[0][1]["tests_locked_sha"] == locked
            assert hosting[0][2][-1][1]["outcome"] == "ready"
            third = case.capture(fsm.cmd_advance, case.TASK)
            assert case.state() == "in_dev", third
            assert case.row()["tests_locked_sha"] == locked
            assert len(hosting) == 1
            steps = [dict(row) for row in store.task_steps(store.db(), case.TASK)]
            # Счётчик эффектов не зависит от имён новых записей журнала.
            assert sum(row["action"] == "state -> in_dev" for row in steps) == 1
