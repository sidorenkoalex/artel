"""Механическая сверка поставки; исходники читаются, но не исполняются."""
import ast
import hashlib
import os
import re
import signal
import subprocess
import tempfile
from pathlib import Path
from scripts import guard
from _pult import CODE_ROOT, DIFF_BASE, artifact_text, branch_diff, apply_check

CONSUMERS = (
    "orchestrator/runner.py:599", "orchestrator/fsm.py:1761",
    "orchestrator/fsm_autogate.py:482", "orchestrator/advance_gates/acceptance.py:895",
    "orchestrator/advance_gates/tests_writing.py:434",
    "orchestrator/advance_gates/tests_writing.py:770",
)
CASES = (
    "tests/test_auto_cycle.py::AutoStopsWhereTheOperatorIsNeededTest::test_review_iterations_are_passed_without_the_operator",
    "tests/test_invariants.py::CountersNeverResetTest::test_no_transition_of_the_full_cycle_resets_a_counter",
    "tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_escalation_and_return_do_not_make_the_verdict_fresh",
    "tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_every_return_to_dev_requires_a_new_verdict",
    "tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest::test_stale_verdict_is_not_passed_by_any_command",
    "tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_fresh_verdict_passes_to_acceptance",
    "tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_reviewer_prompt_asks_for_next_iteration",
    "tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_approved_does_not_pass_after_acceptance_reject",
    "tests/test_review_freshness.py::ReviewFreshnessScenarioTest::test_stale_verdict_is_journaled",
    "tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package",
)
INVARIANTS = "tests/test_invariants.py"


def run(argv, cwd, data=None, allow_failure=False):
    proc = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE if data is not None else None,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True)
    try:
        out, err = proc.communicate(data, timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise
    if allow_failure and proc.returncode:
        return None
    assert proc.returncode == 0, err.decode(errors="replace")
    return out


def source(path, revision):
    return run(["git", "show", revision + ":" + path], CODE_ROOT).decode()


def plan():
    text = artifact_text("PLAN.md")
    assert text and text.strip(), "PLAN с доказательствами поставки ещё отсутствует"
    return text


def appendix(text):
    items, errors = guard.plan_appendices(text)
    assert not errors, errors
    assert len(items) == 1, "нужно одно приложение"
    patch = items[0]
    assert patch.paths == (INVARIANTS,), patch.paths
    assert hashlib.sha256(patch.diff.encode()).hexdigest() in text, "нет точного SHA256 приложения"
    return patch.diff


def overlaid(text):
    patch = appendix(text)
    # Свидетельство называет исходную ревизию: допускается полный SHA
    # или разрешимый сокращённый SHA, не название сегодняшней ветки.
    revisions = re.findall(r"(?<![0-9a-f])[0-9a-f]{7,40}(?![0-9a-f])", text)
    assert revisions, "нет версий исходного кода"
    original = source(INVARIANTS, DIFF_BASE)
    named_sources = []
    for revision in revisions:
        proc = subprocess.Popen(["git", "show", revision + ":" + INVARIANTS],
                                cwd=CODE_ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                start_new_session=True)
        try:
            out, _ = proc.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        if proc.returncode == 0:
            named_sources.append(out.decode())
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        target = root / INVARIANTS
        target.parent.mkdir()
        target.write_text(original)
        if run(["git", "apply", "--check", "-"], root, patch.encode(), allow_failure=True) is None:
            # Уже включённое приложение подтверждается обратной проверкой,
            # а исходные байты восстанавливаются только во временном дублёре.
            run(["git", "apply", "--reverse", "--check", "-"], root, patch.encode())
            run(["git", "apply", "--reverse", "-"], root, patch.encode())
            original = target.read_text()
        assert original in named_sources, "названная база не совпадает с исходными инвариантами"
        run(["git", "apply", "--check", "-"], root, patch.encode())
        run(["git", "apply", "-"], root, patch.encode())
        after = target.read_text()
        run(["git", "apply", "--reverse", "--check", "-"], root, patch.encode())
        run(["git", "apply", "--reverse", "-"], root, patch.encode())
        assert target.read_bytes() == original.encode(), "обратное применение не восстановило байты"
        assert sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()) == [INVARIANTS]
    return original, after


def methods(text):
    result = {}
    for node in ast.parse(text).body:
        if isinstance(node, ast.ClassDef):
            for fn in node.body:
                if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test_"):
                    result[node.name + "::" + fn.name] = fn
        elif isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            result[node.name] = node
    return result


def dump(node):
    return ast.dump(node, include_attributes=False)


def preserved(old, new):
    # Утверждения и управляющие выражения перечисляются в порядке исходника.
    def checks(node):
        found = []
        for part in ast.walk(node):
            if isinstance(part, ast.Assert):
                found.append((part.lineno, dump(part)))
            elif isinstance(part, ast.Call):
                name = ast.unparse(part.func)
                if (name.startswith("self.assert") or name.startswith("pytest.raises")
                        or name.endswith(".subTest")):
                    found.append((part.lineno, dump(part)))
            elif isinstance(part, (ast.For, ast.AsyncFor)):
                found.append((part.lineno, dump(part.iter)))
        return [v for _, v in sorted(found)]
    assert checks(old) == checks(new), old.name + ": изменены сторожа/подслучаи"
    # Прежние вызовы сохраняются даже при оборачивании в контекст подготовки.
    # Единственное разрешённое удаление — преждевременный mkdir developer.
    def calls(node):
        found = []
        for part in ast.walk(node):
            if isinstance(part, ast.Call):
                name = ast.unparse(part.func)
                if old.name == "test_developer_step_has_no_package" and (
                    name.endswith(".mkdir") or name == "workspace.path"):
                    continue
                found.append((part.lineno, part.col_offset, dump(part)))
        return [v for _, _, v in sorted(found)]
    remaining = iter(calls(new))
    for call in calls(old):
        assert any(candidate == call for candidate in remaining), old.name + ": потерян прежний вызов " + call


def assert_cases_preserved(before, after, path):
    old, new = methods(before), methods(after)
    assert set(old) == set(new), path + ": изменён состав прежних тестов"
    allowed = {ident.split("::", 1)[1] for ident in CASES if ident.startswith(path + "::")}
    for ident in old:
        if ident in allowed:
            preserved(old[ident], new[ident])
        else:
            assert dump(old[ident]) == dump(new[ident]), path + "::" + ident
