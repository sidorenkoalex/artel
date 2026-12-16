"""Разовый опыт источников и побочных эффектов прогноза команды.

Группа: разовый
Красен до реализации: acceptance_forecast отсутствует, new не использует политику и пробную причину для сообщения.
"""
import ast
import copy
import inspect
import io
import json
import socket
import sys
import textwrap
from contextlib import ExitStack, redirect_stdout
from unittest import mock

import pytest

from orchestrator import catalog, doctor, gates, models, store, workspace
from orchestrator.doctor import project_checks


@pytest.mark.parametrize("policy,reason", [
    ("auto", "штатная пробная причина: контрольный маркер 731"),
    ("manual", None),
])
def test_ac6_saved_snapshot_and_diagnostic_read_only(real_git, policy, reason):
    """Сохранённый состав A имеет приоритет над текущим каталогом B.

    Ловит мутацию: прогноз повторно загружает каталог B, пересчитывает
    барьер, обходит gates.policy, запускает действия или сохраняет результат.
    Текст причины намеренно не содержит числа завершений: его нельзя
    восстановить собственным счётчиком вместо штатного барьера.
    """
    assert hasattr(models, "acceptance_forecast"), "функции ещё нет"
    real_git.use_role_map()
    real_git.use_catalog_fixture()
    conn = store.db()
    members = {"developer": "model-alfa", "reviewer": "model-beta"}
    current = {"sets": {"amber": {"developer": "model-beta"}}}
    # Настоящий gates.yaml противоречит поданному результату policy.
    policy_file = real_git.root / "gates.yaml"
    policy_file.write_text("gates:\n  acceptance: " + ("manual" if policy == "auto" else "auto") + "\n", encoding="utf-8")
    policies = []
    policy_baselines = []
    snapshots = []
    diagnostic_baselines = []

    def state():
        return (list(conn.iterdump()),
                real_git.git("for-each-ref", "--format=%(refname):%(objectname)"),
                {path.relative_to(real_git.root): path.read_bytes()
                 for path in real_git.root.rglob("*.yaml")})

    def read_policy(gate):
        policies.append(gate)
        if gate == "acceptance":
            policy_baselines.append(state())
        return policy if gate == "acceptance" else "manual"

    def trial(connection, task):
        snapshots.append(dict(task))
        diagnostic_baselines.append(state())
        return reason

    def forbid_actions(frame, event, arg):
        if event == "call":
            module = frame.f_globals.get("__name__", "")
            assert module not in {"orchestrator.fsm_autogate", "orchestrator.ci",
                                  "orchestrator.runner"}, "действие ради прогноза: " + module

    models.model_sets_path().write_text("sets:\n  amber:\n    developer: model-beta\n", encoding="utf-8")
    out = io.StringIO()
    with ExitStack() as stack:
        stack.enter_context(mock.patch.object(project_checks, "commit_author_checks", return_value=[]))
        stack.enter_context(mock.patch.object(workspace, "ensure", return_value=(real_git.root, None)))
        stack.enter_context(mock.patch.object(doctor, "fetch_origin_main_sha", return_value=(None, "нет origin")))
        stack.enter_context(mock.patch.object(models, "admitted_set_members", return_value=members))
        stack.enter_context(mock.patch.object(models, "load_model_sets", return_value=current))
        stack.enter_context(mock.patch.object(gates, "policy", side_effect=read_policy))
        stack.enter_context(mock.patch.object(models, "set_trial_reason", side_effect=trial))
        stack.enter_context(mock.patch.object(socket.socket, "connect", side_effect=AssertionError("сеть ради сообщения")))
        stack.enter_context(mock.patch.object(socket, "create_connection", side_effect=AssertionError("сеть ради сообщения")))
        old_profile = sys.getprofile()
        stack.callback(sys.setprofile, old_profile)
        sys.setprofile(forbid_actions)
        stack.enter_context(redirect_stdout(out))
        task_id = catalog.cmd_new("Источники прогноза", model_set="amber")
    row = dict(store.get_task(conn, task_id))
    assert "acceptance" in policies
    assert state() == policy_baselines[0], "прогноз после политики оставил изменения"
    # manual вправе не запрашивать ненужную пробную причину.
    if policy == "auto":
        assert snapshots, "штатный барьер не прочитан"
        for snapshot in snapshots:
            assert snapshot["id"] == task_id
            assert snapshot["state"] == "spec_writing"
            assert json.loads(snapshot["model_set_members"]) == members
        assert state() == diagnostic_baselines[0], "диагностика оставила изменения"
        assert reason in out.getvalue()
    assert row["state"] == "spec_writing"
    assert json.loads(row["model_set_members"]) == members

    # Исследуется только новая чистая поверхность и вызываемые ею
    # функции своего модуля. Запрет относится к дублированию барьера,
    # а не к форме получения снимка в cmd_new.
    pending = [models.acceptance_forecast]
    visited = set()
    while pending:
        function = pending.pop()
        if function in visited:
            continue
        visited.add(function)
        tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                assert node.id != "SET_TRIAL_TASKS", "копия порога в прогнозе"
            if isinstance(node, ast.Call):
                name = (node.func.id if isinstance(node.func, ast.Name)
                        else node.func.attr if isinstance(node.func, ast.Attribute) else "")
                assert name not in {"all_tasks", "set_trial_reason", "execute", "executemany"}, "пересчёт истории в поверхности"
                helper = vars(models).get(name)
                if inspect.isfunction(helper) and helper.__module__ == models.__name__:
                    pending.append(helper)

    baseline = state()
    original_row = copy.deepcopy(row)
    # Запрет внешнего чтения/действий именно на чистой поверхности;
    # обычные записи new уже завершились вне этого участка.
    with ExitStack() as stack:
        for module, name in [(store, "db"), (store, "all_tasks"),
                             (store, "update_task"), (store, "set_state"),
                             (gates, "policy"), (models, "load_model_sets"),
                             (models, "load_catalog")]:
            stack.enter_context(mock.patch.object(module, name, side_effect=AssertionError("внешнее действие прогноза: " + name)))
        from pathlib import Path
        stack.enter_context(mock.patch.object(Path, "open", side_effect=AssertionError("файл в чистой поверхности")))
        stack.enter_context(mock.patch("builtins.open", side_effect=AssertionError("файл в чистой поверхности")))
        stack.enter_context(mock.patch.object(socket.socket, "connect", side_effect=AssertionError("сеть в чистой поверхности")))
        old_profile = sys.getprofile()
        stack.callback(sys.setprofile, old_profile)
        sys.setprofile(forbid_actions)
        first = models.acceptance_forecast(row, policy, reason, None)
        second = models.acceptance_forecast(row, policy, reason, None)
    assert first == second
    assert first in out.getvalue()
    assert row == original_row
    assert state() == baseline
