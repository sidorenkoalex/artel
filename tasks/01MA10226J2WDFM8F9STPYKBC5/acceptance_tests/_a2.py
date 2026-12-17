"""Временный стенд A2: настоящие команды, БД, git и журнал.

Заимствована существующая подготовка аудита, а не его тестовые методы.
Ни поверхность решения, ни журнал не подменяются, кроме явно заданной
контрольной пары подключения в AC-4/6/8/10.
"""
import contextlib
import hashlib
import json
from unittest import mock

from orchestrator import (artifact_branch, artifact_source, config, fsm,
                          plan_route, repo_context, runner, store, workspace)
from orchestrator.advance_gates import refusal_classes, spec_audit
from tests.test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow import SpecAuditSandbox

STAGES = {
    "analyst_submit": ("advance", "spec_writing", "spec_audit", "analyst"),
    "operator_submit": ("advance", "spec_writing", "spec_gate", None),
    "manual_audit": ("spec-audit", "spec_gate", "spec_audit", None),
    "audit_return": ("approve", "escalated", "spec_audit", None),
    "spec_approve": ("approve", "spec_gate", "tests_writing", None),
}


@contextlib.contextmanager
def stand():
    sandbox = SpecAuditSandbox()
    try:
        sandbox.setUp()
        yield sandbox
    finally:
        sandbox.doCleanups()


def prepare(s, stage, *, zones="app/core.py", source="spec", text_missing=False,
            tz="Зоны: app/core.py\nПриложением: skills/spec-authoring.md\n"):
    task = s.new_task(tz=None if stage == "operator_submit" else tz)
    old = s.spec(task, budget=19, marker="прежняя разрешённая редакция")
    s.commit_docs(task, {"SPEC.md": old}, "прежняя редакция")
    conn = store.db()
    # Ненулевые прошлые визит и счётчик делают видимыми сброс и дубль.
    spec_audit.record_entry(conn, task)
    store.journal(conn, task, "fsm", spec_audit.VERDICT_ACTION,
                  "вердикт pass; сигналы: нет")
    store.journal(conn, task, "fsm", spec_audit.RETURN_ACTION, "прежний возврат")
    text = s.spec(task, zones=zones, budget=37,
                  marker='новая редакция «цитата» "строка"\nпродолжение')
    if text_missing:
        # Удаляется только SPEC временного репозитория.
        old_ref = s.ref_head(task)
        tree = s.scratch / ("missing-" + task)
        s.git_in_clone("worktree", "add", "-q", "--detach", str(tree), old_ref)
        try:
            (tree / "tasks" / task / "SPEC.md").unlink()
            s.git("-C", str(tree), "add", "-A")
            s.git("-C", str(tree), "commit", "-qm", "SPEC недоступен")
            new_ref = s.git("-C", str(tree), "rev-parse", "HEAD").strip()
        finally:
            s.git_in_clone("worktree", "remove", "--force", str(tree))
        s.git_in_clone("update-ref", s.ref(task), new_ref, old_ref)
        text = None
    else:
        s.commit_docs(task, {"SPEC.md": text}, "утверждаемая редакция")
    store.update_task(conn, task, budget_usd=19, budget_source=source,
                      zones="app/previous.py")
    s.set_state(task, STAGES[stage][1])
    if stage == "audit_return":
        store.update_task(conn, task, escalated_from="spec_audit", answer_baseline=0)
        store.journal(conn, task, "fsm", "state -> escalated", "вопрос аудитора")
        s.add_answer(task, 1, "Согласовано продолжение аудита.")
    store.record_fixation(conn, task)
    return task, text


def context(s, task, stage):
    command, state, next_state, role = STAGES[stage]
    return dict(command=command, state=state, next_state=next_state, role=role,
                tz_text=s.ref_text(task, "TZ.md"))


def profile(s, task):
    row = s.row(task)
    ctx = repo_context.resolve(row["target"])
    if ctx is None:
        return None
    return dict(target=row["target"], canary=bool(row["is_canary"]),
                protected_paths=list(repo_context.protected_paths(ctx)),
                route_available=False)


def decision(s, task, stage, text):
    assert hasattr(plan_route, "spec_zone_decision"), "функции решения ещё нет"
    return plan_route.spec_zone_decision(text, profile(s, task), context(s, task, stage))


def invoke(s, task, stage, **kwargs):
    fn = {"advance": fsm.cmd_advance, "spec-audit": fsm.cmd_spec_audit,
          "approve": fsm.cmd_approve}[STAGES[stage][0]]
    return s.run_cmd(fn, task, **kwargs)


def snapshot(s, task):
    row = dict(s.row(task))
    worktree = workspace.path(task)
    code = None
    if worktree.is_dir():
        code = {"head": s.git("-C", str(worktree), "rev-parse", "HEAD"),
                "status": s.git("-C", str(worktree), "status", "--porcelain"),
                "diff": s.git("-C", str(worktree), "diff", "HEAD", "--binary")}
    return {
        "row": row,
        "code": code,
        "lease": dict(store.lease_row(store.db(), task)) if store.lease_row(store.db(), task) else None,
        "refs": s.git_in_clone("for-each-ref", "--format=%(refname) %(objectname)"),
        "head": s.git_in_clone("rev-parse", "HEAD"),
        "status": s.git_in_clone("status", "--porcelain"),
        "docs": {str(p.relative_to(s.docs_dir(task))): p.read_bytes()
                 for p in s.docs_dir(task).rglob("*") if p.is_file()},
        "entries": [r["id"] for r in s.steps(task)
                    if r["action"] == spec_audit.ENTRY_ACTION],
        "returns": spec_audit.return_count(store.db(), task),
    }


def check_refusal(s, task, stage, text, *, expected=None, **kwargs):
    expected = decision(s, task, stage, text) if expected is None else expected
    assert expected["refusal"], expected
    assert hasattr(plan_route, "spec_zone_refusal_event"), "функции события ещё нет"
    event = plan_route.spec_zone_refusal_event(expected, stage, text)
    before = snapshot(s, task)
    steps = s.steps(task)
    with mock.patch.object(runner, "cmd_run") as paid:
        out = invoke(s, task, stage, **kwargs)
    assert paid.call_count == 0
    assert expected["refusal"] in out, out
    assert snapshot(s, task) == before
    assert [dict(r) for r in s.steps(task)[:len(steps)]] == [dict(r) for r in steps]
    # Штатное получение lease — отдельное событие механики команды, не A2.
    new = [r for r in s.steps(task)[len(steps):]
           if not (r["actor"] == "lease" and r["action"] == "lease взят")]
    # Нельзя принять старую строку или спрятать вторую рядом с JSON.
    assert len(new) == 1, [dict(r) for r in new]
    row = new[0]
    assert row["actor"] == event["actor"]
    assert row["action"] == event["action"]
    try:
        detail = json.loads(row["detail"])
    except (ValueError, TypeError) as exc:
        raise AssertionError("steps.detail должен быть одним JSON-объектом") from exc
    assert isinstance(detail, dict)
    for key, value in event["detail"].items():
        assert key in detail and detail[key] == value, (key, detail)
    assert type(detail["version"]) is int and detail["version"] == 1
    assert type(detail["stage"]) is str and detail["stage"] == stage
    assert type(detail["reason_code"]) is str and detail["reason_code"] == expected["reason_code"]
    assert type(detail["explanation"]) is str and detail["explanation"] == expected["refusal"]
    assert detail["spec_sha"] == (None if text is None else
                                   hashlib.sha256(text.encode("utf-8")).hexdigest())
    if text is not None:
        assert type(detail["spec_sha"]) is str
    if stage in ("analyst_submit", "operator_submit"):
        assert row["actor"] == "fsm"
        assert row["action"].startswith("переход отклонён")
    else:
        assert not row["action"].startswith("переход отклонён")
        assert refusal_classes.refusal_class(row["action"]) == "чинит Оператор"
        if stage == "spec_approve":
            assert row["actor"] == "operator"
            assert row["action"] == "approve отклонён"
        else:
            assert STAGES[stage][0] in row["action"]
    return dict(actor=row["actor"], action=row["action"], detail=detail)


def check_success(s, task, stage, text, source="spec"):
    expected = decision(s, task, stage, text)
    assert expected["refusal"] is None, expected
    before = snapshot(s, task)
    out = invoke(s, task, stage)
    assert s.state(task) == STAGES[stage][2], out
    after = snapshot(s, task)
    assert after["returns"] == before["returns"]
    new_entries = len(after["entries"]) - len(before["entries"])
    assert new_entries == (1 if STAGES[stage][2] == "spec_audit" else 0)
    if new_entries:
        assert spec_audit.entry(store.db(), task)["sha"] == spec_audit.blob_sha(text)
    if stage != "audit_return":
        assert s.row(task)["budget_usd"] == (19 if source == "operator" else 37)
        assert s.row(task)["budget_source"] == source
    if stage == "audit_return":
        assert s.row(task)["escalated_from"] is None
        assert s.row(task)["answer_baseline"] is None
    if stage == "spec_approve":
        assert s.row(task)["zones"] == "app/core.py"
        assert s.row(task)["fixed_sha"]


def connection_pair(stage, source="spec"):
    # Независимые стенды исключают влияние уже записанного отказа на успех.
    for blocked in (False, True, False):
        with stand() as s:
            task, text = prepare(s, stage, source=source)
            allowed = decision(s, task, stage, text)
            assert allowed["refusal"] is None
            if blocked:
                refusal = dict(allowed, refusal='Контроль подключения: "нет"\nвторая строка',
                               reason_code="fixture_connection", owner="чинит Оператор")
                with mock.patch.object(plan_route, "spec_zone_decision", return_value=refusal):
                    check_refusal(s, task, stage, text, expected=refusal)
            else:
                check_success(s, task, stage, text, source)
