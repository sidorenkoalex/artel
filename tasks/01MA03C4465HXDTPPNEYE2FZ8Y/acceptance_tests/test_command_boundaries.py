"""Сохранение границ команды при добавлении диагностики.

Группа: разовый
Зелёный с рождения: AC-9 сохраняет путь без набора и прежние ошибки допуска/создания.
"""
import io
import sqlite3
from contextlib import ExitStack, redirect_stdout
from unittest import mock

import pytest

from orchestrator import catalog, doctor, models, store, workspace
from orchestrator.doctor import project_checks


@pytest.mark.parametrize("case", ["plain", "admission", "insert", "insert_exit"])
def test_ac9_existing_creation_boundaries(real_git, case):
    """Ошибка создания остаётся ошибкой, отказ допуска не оставляет следов.

    Ловит мутацию: общий except превращает исключение вставки или отказ
    допуска в успешный прогноз; обычная задача вынуждена читать историю.
    Проверяются исходы базы без дополнительных гарантий отката вставки.
    """
    real_git.use_role_map()
    real_git.use_catalog_fixture()
    conn = store.db()
    before = [dict(row) for row in store.all_tasks(conn)]
    refs = real_git.git("for-each-ref", "--format=%(refname):%(objectname)")
    documents = {path.relative_to(real_git.root): path.read_bytes()
                 for path in real_git.root.rglob("*.md")}
    out = io.StringIO()
    members = {"developer": "model-alfa"}
    with ExitStack() as stack:
        stack.enter_context(mock.patch.object(project_checks, "commit_author_checks", return_value=[]))
        stack.enter_context(mock.patch.object(workspace, "ensure", return_value=(real_git.root, None)))
        stack.enter_context(mock.patch.object(doctor, "fetch_origin_main_sha", return_value=(None, "нет origin")))
        trial = stack.enter_context(mock.patch.object(models, "set_trial_reason", side_effect=AssertionError("лишнее чтение истории")))
        admission = stack.enter_context(mock.patch.object(models, "admitted_set_members", return_value=members))
        if case == "admission":
            admission.side_effect = models.TaskSetError("набор amber не допущен")
        if case in ("insert", "insert_exit"):
            error = (sqlite3.OperationalError("ошибка настоящей вставки") if case == "insert"
                     else SystemExit("отказ настоящей вставки"))
            stack.enter_context(mock.patch.object(store, "insert_task", side_effect=error))
        stack.enter_context(redirect_stdout(out))
        if case == "plain":
            task_id = catalog.cmd_new("Без набора")
            row = store.get_task(conn, task_id)
            assert row["state"] == "spec_writing"
            assert not row["model_set"]
            assert not row["model_set_members"]
            assert task_id in out.getvalue()
            assert "набор задачи:" not in out.getvalue()
            assert "прогноз" not in out.getvalue().lower()
            admission.assert_not_called()
        elif case == "admission":
            with pytest.raises(SystemExit) as caught:
                catalog.cmd_new("Отказ допуска", model_set="amber")
            assert str(caught.value) == "new: набор amber не допущен — задача не заведена"
            assert [dict(row) for row in store.all_tasks(conn)] == before
            assert real_git.git("for-each-ref", "--format=%(refname):%(objectname)") == refs
            assert {path.relative_to(real_git.root): path.read_bytes()
                    for path in real_git.root.rglob("*.md")} == documents
        else:
            with pytest.raises(type(error)) as caught:
                catalog.cmd_new("Ошибка создания", model_set="amber")
            assert caught.value is error
            assert "создана (target" not in out.getvalue()
            assert "прогноз" not in out.getvalue().lower()
        trial.assert_not_called()
