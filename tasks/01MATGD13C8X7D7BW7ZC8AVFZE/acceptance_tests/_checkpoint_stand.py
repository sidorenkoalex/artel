"""Локальный стенд команд; решения FSM исполняются настоящие."""
import contextlib
import io
import subprocess
from types import SimpleNamespace
from unittest import mock

from orchestrator import acceptance, ci, config, fsm, fsm_merge_gate, store
from tests.test_invariants import FsmTest, FAKE_SHA, GREEN_CI, _registered_task_fixture


@contextlib.contextmanager
def stand():
    case = FsmTest()
    try:
        case.setUp()
        _registered_task_fixture(case)
        with contextlib.ExitStack() as patches:
            patches.enter_context(mock.patch.object(ci, "gh", lambda *a, **kw:
                subprocess.CompletedProcess(a, 0, GREEN_CI, "")))
            patches.enter_context(mock.patch.object(ci, "head_sha", lambda *a, **kw: (FAKE_SHA, "")))
            patches.enter_context(mock.patch.object(acceptance, "acceptance_suite", lambda *a, **kw:
                SimpleNamespace(green=True, detail="стенд: внешний набор зелёный", digest="стенд", outcome="green")))
            patches.enter_context(mock.patch.object(fsm_merge_gate, "_task_docs_files", lambda *a, **kw:
                ("d" * 40, [f"tasks/{case.TASK}/SPEC.md"], "")))
            case.write_spec("ready")
            case.write_plan("ready")
            case.set_state("review")
            yield case
    finally:
        errors = []
        while case._cleanups:
            fn, args, kwargs = case._cleanups.pop()
            try:
                fn(*args, **kwargs)
            except Exception as exc:
                errors.append(exc)
        if errors:
            raise RuntimeError(f"Ошибка уборки: {errors}")


def command(fn, *args, **kwargs):
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        try:
            result = fn(*args, **kwargs)
        except SystemExit as exc:
            result = exc.code
    return result, output.getvalue()


def steps(case):
    return [dict(row) for row in store.task_steps(store.db(), case.TASK)]
