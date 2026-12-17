"""Разовый контроль сохранности трёх методов и исполнения их гарантий."""
import ast
import contextlib
import importlib
import inspect
import textwrap
import unittest
from pathlib import Path
from unittest import mock

from orchestrator import artifact_branch, artifact_source, config, fsm, plan_route, store, yamlmini
from orchestrator.advance_gates import spec_audit

from _pult import CODE_ROOT, DIFF_BASE, branch_diff
from _process import run

FLOW = "tests/test_01m4mqagrwmwr0gfdm9086p3td_spec_audit_flow.py"
GATE = "tests/test_spec_audit_gate.py"
PROTECTED = "test_ac9_protected_path_switches_to_full_review"
CATEGORY = "test_ac9_path_category_share0_switches_to_full_review"
RETURN = "test_return_from_escalation_into_audit_records_a_new_entry"


def unchanged_neighbors(path, cls, name):
    old = run(["git", "show", f"{DIFF_BASE}:{path}"], CODE_ROOT).decode()
    new = (Path(CODE_ROOT) / path).read_text(encoding="utf-8")
    a, b = ast.parse(old), ast.parse(new)
    def methods(tree):
        return {(c.name, f.name): f for c in tree.body if isinstance(c, ast.ClassDef)
                for f in c.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
    ma, mb = methods(a), methods(b)
    assert (cls, name) in mb, "прежний метод должен сохраниться"
    assert ast.dump(ma[cls, name]) != ast.dump(mb[cls, name]), "адаптация метода ещё не выполнена"
    permitted = {("SignalDepthTest", PROTECTED), ("SignalDepthTest", CATEGORY)} if path == FLOW else {("EscalationReturnEntryTest", RETURN)}
    for key, node in ma.items():
        if key not in permitted:
            assert key in mb and ast.dump(node) == ast.dump(mb[key]), f"изменён сосед {key}"
    # За границами трёх методов не меняется даже общая подготовка.
    for tree in (a, b):
        for c in tree.body:
            if isinstance(c, ast.ClassDef):
                for index, f in enumerate(c.body):
                    if isinstance(f, ast.FunctionDef) and (c.name, f.name) in permitted:
                        c.body[index] = ast.Pass()
    assert ast.dump(a) == ast.dump(b), "адаптация вышла за границы методов"
    assert path in branch_diff(), "адаптация должна быть в диффе поставки"
    return mb[cls, name]


def execute(path, cls, name, *, mutation=None):
    module = importlib.import_module(path[:-3].replace("/", "."))
    case = getattr(module, cls)(name)
    evidence = {"advance": [], "approve": [], "depth": []}
    actual_advance, actual_approve = fsm.cmd_advance, fsm.cmd_approve

    def command(fn, label, task, *args, **kwargs):
        conn = store.db()
        branch, foreign = artifact_source.resolve(conn, task)
        if foreign:
            text, _ = artifact_branch.show(task, branch, f"tasks/{task}/SPEC.md")
        else:
            path = case.root / "tasks" / task / "SPEC.md"
            text = path.read_text(encoding="utf-8") if path.is_file() else None
        before = dict(store.get_task(conn, task))
        count = sum(r["action"] == spec_audit.ENTRY_ACTION for r in store.task_steps(conn, task))
        prompts = len(getattr(case, "prompts", []))
        value = fn(task, *args, **kwargs)
        after = dict(store.get_task(conn, task))
        evidence[label].append(dict(text=text, before=before, after=after,
                                    entries=sum(r["action"] == spec_audit.ENTRY_ACTION for r in store.task_steps(conn, task)) - count,
                                    prompts=len(getattr(case, "prompts", [])) - prompts))
        return value

    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(fsm, "cmd_advance", side_effect=lambda task, *a, **k: command(actual_advance, "advance", task, *a, **k)))
        stack.enter_context(mock.patch.object(fsm, "cmd_approve", side_effect=lambda task, *a, **k: command(actual_approve, "approve", task, *a, **k)))
        if hasattr(case, "assert_depth"):
            depth = case.assert_depth
            def observe_depth(task, full, names, label):
                result = depth(task, full, names, label)
                evidence["depth"].append((task, full, names, label, result, case.prompts[-1]))
                return result
            stack.enter_context(mock.patch.object(case, "assert_depth", side_effect=observe_depth))
        if mutation is not None:
            stack.enter_context(mutation())
        result = unittest.TestResult()
        case.run(result)
    assert not result.errors, result.errors
    assert not result.skipped, result.skipped
    return result, evidence


@contextlib.contextmanager
def bypass_zone_refusal():
    original = plan_route.spec_zone_decision
    def allowed(text, profile, context):
        result = original(text, profile, context)
        return dict(result, refusal=None, owner=None, reason_code=None)
    with mock.patch.object(plan_route, "spec_zone_decision", side_effect=allowed):
        yield


def hide_signal(fragment):
    @contextlib.contextmanager
    def mutation():
        original = spec_audit.signals
        def masked(*args, **kwargs):
            return [line.replace(fragment, "скрытый признак") for line in original(*args, **kwargs)]
        with mock.patch.object(spec_audit, "signals", side_effect=masked):
            yield
    return mutation
