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


import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _submission_commands import channel
from _submission_exercises import (DELIVERY, advance, encoded, observed, product, publish,
                                   refresh, sandbox)
from orchestrator import artifact_branch, answer, catalog, config, fsm, idgen, store, workspace
from orchestrator.advance_gates.refusal_classes import SPEC_CHANGED_AFTER_GATE_REFUSAL_ACTION
from tests import test_acceptance_tests_flow as flow
from tests.sandbox import alias_docs_ref_to_branch, capture_new_task_id


def _seed_old_database(case, database):
    """Старая схема до первого store.db(). Источник локов — реальные git-объекты."""
    writing = dict(case.row())
    assert writing["state"] == "tests_writing" and writing["tests_locked_sha"] is None
    history = store.task_steps(store.db(), case.TASK)
    assert any(s["actor"] == "operator" and s["action"] == "created" for s in history)
    seeds = [writing]
    for state, marker in (("in_dev", b"B"), ("done", b"C")):
        task = idgen.new_task_id()
        branch = "task/" + task.lower() + "-previous"
        case.git("branch", branch)
        case.git("checkout", "-qb", "artifact/" + task.lower())
        rel = f"tasks/{task}/acceptance_tests/test_previous.py"
        path = case.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"# " + marker + b"\ndef test_ac1_previous():\n    assert 2 + 2 == 4\n")
        case.git("add", "-f", "--", rel)
        case.git("commit", "-qm", "прежняя планка")
        lock = case.git("rev-parse", "HEAD").strip()
        case.git("update-ref", artifact_branch.branch_name(task), lock)
        case.git("checkout", "-q", config.MAIN_BRANCH)
        tree = workspace.path(task, config.DEFAULT_TARGET)
        tree.parent.mkdir(parents=True, exist_ok=True)
        case.git("worktree", "add", "-q", str(tree), branch)
        (tree / "local.txt").write_bytes(marker)
        seeds.append(dict(writing, id=task, title=state, branch=branch, state=state,
                          tests_locked_sha=lock, fixed_sha=lock, draft_mr_created=1))

    # Не вызывать create_schema до миграции. Не брать новую DDL из реализации
    # и не предполагать, колонкой или отдельной таблицей хранится поколение.
    with closing(sqlite3.connect(database)) as db:
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE tasks (
              id TEXT PRIMARY KEY, title TEXT, state TEXT, branch TEXT, target TEXT DEFAULT 'artel',
              review_iters INTEGER DEFAULT 0, accept_rejects INTEGER DEFAULT 0,
              budget_usd REAL, spent_usd REAL DEFAULT 0, tests_locked_sha TEXT, fixed_sha TEXT,
              draft_mr_created INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT);
            CREATE TABLE steps (
              id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, target TEXT DEFAULT 'artel',
              ts TEXT, actor TEXT, action TEXT, detail TEXT, session_id TEXT);
            CREATE TABLE alerts (
              id INTEGER PRIMARY KEY AUTOINCREMENT, target TEXT, kind TEXT, source TEXT,
              message TEXT, ts TEXT, ack_ts TEXT, ack_by TEXT, ack_resolution TEXT);
        """)
        for seed in seeds:
            db.execute("""INSERT INTO tasks VALUES (
                :id,:title,:state,:branch,:target,:review_iters,:accept_rejects,
                :budget_usd,:spent_usd,:tests_locked_sha,:fixed_sha,:draft_mr_created,
                :created_at,:updated_at)""", seed)
            db.execute("""INSERT INTO steps(task_id,target,ts,actor,action,detail)
                          VALUES (:id,:target,:created_at,'operator','created',:title)""", seed)
            db.execute("""INSERT INTO steps(task_id,target,ts,actor,action,detail)
                          VALUES (:id,:target,:updated_at,'fsm','state -> ' || :state,:state)""", seed)
        db.commit()
        return [dict(row) for row in db.execute("SELECT * FROM tasks ORDER BY rowid")]


def _trees(case, rows):
    result = {}
    for row in rows:
        task = row["id"]
        tree = workspace.path(task, config.DEFAULT_TARGET)
        docs = artifact_branch.docs_dir(task, config.DEFAULT_TARGET)
        ref = artifact_branch.branch_name(task)
        result[task] = (
            case.git("rev-parse", ref, row["branch"]),
            case.git("ls-tree", "-r", ref),
            tuple((root.exists(), {p.relative_to(root): p.read_bytes()
                                   for p in root.rglob("*") if p.is_file()})
                  for root in (tree, docs)))
    return result


def _fresh_task(root, skip):
    case = flow.LockTest("runTest")
    case.root = root
    _, case.TASK = capture_new_task_id(catalog.cmd_new, "Новая задача" + (" без этапа" if skip else ""))
    assert case.state() == "spec_writing"
    case.code_branch = case.row()["branch"]
    case.git("branch", case.code_branch)
    case.branch = alias_docs_ref_to_branch(root, case.TASK)
    case.tdir = root / "tasks" / case.TASK
    spec, files, submission = channel(case.TASK)
    if skip:
        spec = flow.SPEC_V2.format(task=case.TASK, extra="skip_tests: этап не предусмотрен\n").encode()
    publish(case, {"SPEC.md": spec}, "согласуемое основание")
    output = advance(case)
    assert case.state() == "spec_gate", output
    with observed(case) as result:
        output = case.capture(fsm.cmd_approve, case.TASK, case.head())
        assert case.row()["tests_locked_sha"] is None, output
        if skip:
            assert case.state() == "in_dev", output
            steps = store.task_steps(store.db(), case.TASK)
            assert not any(s["action"] == "state -> tests_writing" for s in steps)
            assert len(result.prs) == len(result.transitions()) == 1
            assert "этап не предусмотрен" in result.transitions()[0]["detail"]
            assert not result.checked
        else:
            result.blocked(output)
    return case, spec, files, submission


def test_ac13_old_schema_reopens_without_rewriting_locks_or_changing_routes():
    """Ловит мутацию: миграция назначает новый рубеж старой задаче или меняет
    старый лок, дерево, поколение новой задачи при втором открытии базы.
    """
    module = product()
    old = flow.LockTest("runTest")
    try:
        old.setUp()
        old.enter_tests_writing()
        old.on_artifact_branch()
        old.write_acceptance_tests(flow.AC_TEST_BOTH_COVERED)
        old.commit_task_dir("прежняя планка без сдачи")
        database = old.root / ".artel" / "before-submission.db"
        rows = _seed_old_database(old, database)
        trees = _trees(old, rows)

        def preserved(conn, originals):
            for row in originals:
                actual = dict(store.get_task(conn, row["id"]))
                assert {k: actual[k] for k in row} == row
            assert _trees(old, originals) == {r["id"]: trees[r["id"]] for r in originals}

        with patch.object(config, "DB", database):
            with closing(store.db()) as first:
                preserved(first, rows)
                # Добавить прочие пустые служебные таблицы только ПОСЛЕ проверки
                # первой миграции прежних записей.
                store.create_schema(first)
            new, spec, files, submission = _fresh_task(old.root, False)
            no_stage, _, _, _ = _fresh_task(old.root, True)
            docs = _publish_disk(new, spec, files, submission)
            (initial, _), output = _observe(new, module)
            assert initial["protocol"] == 1 and initial["generation"], output
            assert bytes(initial["approved_spec"]) == spec
            assert not any(s["action"] == "agent run started"
                           for s in store.task_steps(store.db(), new.TASK))
            for index, session in enumerate(("migration-first", "migration-second")):
                with patch.dict(os.environ, {"ARTEL_SESSION_ID": session}):
                    with closing(store.db()) as reopened:
                        preserved(reopened, rows)
                        if index == 0:
                            (docs / DELIVERY).unlink()
                            (docs / "SPEC.md").write_bytes(
                                spec.split("## Обязательства проверок".encode())[0])
                        assert no_stage.state() == "in_dev" and no_stage.row()["tests_locked_sha"] is None
                        (ctx, verdict), output = _observe(new, module)
                        assert ctx["protocol"] == 1 and ctx["generation"] == initial["generation"]
                        assert bytes(ctx["approved_spec"]) == spec
                        assert verdict["outcome"] == "refuse" and verdict["issues"], output
                        if index == 0:
                            store.migrate(reopened)
                            preserved(reopened, rows)

            with observed(old) as effects:
                output = advance(old)
                assert old.state() == "in_dev", output
                assert old.row()["tests_locked_sha"] == old.head()
                assert len(effects.prs) == len(effects.transitions()) == 1, output
                assert effects.prs[0][1]["tests_locked_sha"] == old.head()
                assert effects.checked, output
                ctx, verdict = effects.checked[-1]
                assert ctx["protocol"] == 0 and ctx["has_tests_stage"] is True
                assert verdict == {"outcome": "legacy", "issues": []}
                with closing(store.db()) as db:
                    preserved(db, rows[1:])
    finally:
        old.doCleanups()


@pytest.mark.parametrize("basis", ["empty", "unclear", "mixed"])
def test_ac13_interpretation_does_not_replace_the_approved_basis(basis):
    """Ловит мутацию: после ANSWER неполное основание перестало блокировать
    переход или новая сдача с пересчитанным отпечатком заменила исходный SPEC.
    """
    module = product()
    with sandbox(basis=basis) as (case, spec, files, submission), observed(case) as effects:
        marker = "acceptance_tests/markers.py"
        question = "# AC-1: escalate — уточнить толкование согласованного основания\n".encode()
        refresh(spec, {**files, marker: question}, submission)
        publish(case, {marker: question, DELIVERY: encoded(submission)})
        output = advance(case)
        effects.blocked(output, state="escalated")
        assert case.row()["escalated_from"] == "tests_writing"
        message = "Уточнение касается только толкования. Согласованный SPEC сохранить побайтно."
        reply = case.root / ".artel" / "interpretation.txt"
        reply.write_text(message, encoding="utf-8")
        case.capture(answer.cmd_answer, case.TASK, str(reply))
        assert case.state() == "escalated"
        prefix = f"tasks/{case.TASK}/"
        assert message in case.git("show", f"{case.head()}:{prefix}ANSWER-1.md")
        assert case.git("show", f"{case.head()}:{prefix}SPEC.md").encode() == spec
        output = case.capture(fsm.cmd_approve, case.TASK, case.head())
        effects.blocked(output)
        refresh(spec, files, submission)
        publish(case, {marker: None, DELIVERY: encoded(submission)})
        assert case.git("show", f"{case.head()}:{prefix}SPEC.md").encode() == spec
        docs = _publish_disk(case, spec, files, submission)
        (baseline, decision), output = _observe(case, module)
        assert bytes(baseline["approved_spec"]) == bytes(baseline["current_spec"]) == spec
        assert baseline["protocol"] == 1
        if basis == "mixed":
            assert decision["outcome"] == "not_checked", output
            # Это новая сдача с правильной суммой новых байтов, не внешнее
            # движение ссылки и не устаревший отпечаток в TEST-SUBMISSION.
            changed = spec.replace(b"<!-- A -->", b"<!-- B -->")
            assert changed != spec
            refresh(changed, files, submission)
            (docs / "SPEC.md").write_bytes(changed)
            (docs / DELIVERY).write_bytes(encoded(submission))
            publish(case, {"SPEC.md": changed, DELIVERY: encoded(submission)})
            (context, verdict), output = _observe(case, module)
            assert bytes(context["current_spec"]) == changed
            assert bytes(context["approved_spec"]) == spec
            assert context["generation"] == baseline["generation"]
            assert json.loads(context["submission"]) == submission
            assert verdict["outcome"] == "refuse", output
            assert any(i["code"] == "identity" for i in verdict["issues"]), verdict
        else:
            assert decision["outcome"] == "refuse", output
            assert any(i["code"] == "obligations" for i in decision["issues"]), decision

        count = len(effects.checked)
        row, refs = dict(case.row()), case.git("show-ref")
        output = advance(case)
        effects.blocked(output)
        assert dict(case.row()) == row and case.git("show-ref") == refs
        if basis == "mixed":
            # На компоненте с отчётом проверка опоры предшествует evaluate.
            # Подмена не должна дойти до новой проверки, даже после ANSWER.
            assert len(effects.checked) == count
            steps = store.task_steps(store.db(), case.TASK)
            assert any(s["action"] == SPEC_CHANGED_AFTER_GATE_REFUSAL_ACTION for s in steps), output
        else:
            assert len(effects.checked) > count, output
            context, verdict = effects.checked[-1]
            assert bytes(context["approved_spec"]) == bytes(context["current_spec"]) == spec
            assert context["generation"] == baseline["generation"]
            assert verdict["outcome"] == "refuse", output
            assert any(i["code"] == "obligations" for i in verdict["issues"])
            for issue in verdict["issues"]:
                assert issue["reason"] in output and issue["action"] in output
