"""Временный настоящий Git/FSM для вложенного channel-complete (ANSWER-9)."""
import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import re
from tests.sandbox import ARTEL_TEST_PROFILE
from orchestrator import config, fsm, runner
from tests.test_acceptance_tests_flow import LockTest


def channel(task):
    def sha(value):
        return hashlib.sha256(bytes(value)).hexdigest()
    command_obligation = {
        "id": "channel-command", "ac": 1, "kind": "command",
        "effect": {"adapter": "command-result",
                   "input": {"operation": "read-state", "task": "sample"},
                   "expected": {"rc": 0, "value": "ready"}},
        "allowed_evidence": ["pytest"],
    }
    channel_trace = {
        "id": "channel-trace", "ac": 1, "kind": "rule",
        "effect": {"adapter": "source-trace",
                   "input": {"path": "docs/acceptance_tests/test_channel.py",
                             "name": "test_ac1_state", "parameters": [], "ac": 1},
                   "expected": {"covered": [1], "markers": []}},
        "allowed_evidence": ["source"],
    }
    channel_items = [command_obligation, channel_trace]
    command_spec = ("---\ntask: " + task + "\ntype: spec\n"
                    "author_role: analyst\nstatus: ready\nschema_version: 5\n"
                    "budget_usd: 25\nzones: sample.txt\n---\n"
                    "# SPEC: channel-complete\n\n## Контекст\n"
                    "Ожидаемые зелёные AC: 1\n\n## Требования\n"
                    "1. Прочитать состояние sample и проверить точную трассировку носителя.\n"
                    "\n## Критерии приёмки\n"
                    "AC-1. read-state(sample) возвращает rc=0,value=ready; "
                    "носитель test_ac1_state точно покрывает AC-1.\n"
                    "\n## Зелёный с рождения\nAC-1 — учебная команда работает на базе.\n"
                    "\n## Не входит\nИзменение продуктовой команды.\n"
                    "\n## Обязательства проверок\n```json\n"
                    + json.dumps({"version": 1, "items": channel_items})
                    + "\n```\n").encode()
    command_path = "docs/acceptance_tests/test_channel.py"
    adapter_path = "docs/acceptance_tests/_channel.py"
    command_source = ('"""Группа: разовый\n'
                      'Зелёный с рождения: учебная команда читает готовый временный стенд.\n"""\n'
                      "from _channel import read_state\n"
                      "def test_ac1_state():\n"
                      "    result = read_state('sample')\n"
                      "    assert result == {'rc': 0, 'value': 'ready'}\n").encode()
    adapter_source = b"import os, signal, subprocess, sys\nfrom pathlib import Path\ndef read_state(task):\n    script = Path(__file__).with_name('_read_state.py')\n    proc = subprocess.Popen([sys.executable, str(script), task],\n                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,\n                            text=True, start_new_session=True)\n    try:\n        out, _ = proc.communicate(timeout=5)\n    except BaseException:\n        try:\n            os.killpg(proc.pid, signal.SIGKILL)\n        except ProcessLookupError:\n            pass\n        proc.communicate()\n        raise\n    return {'rc': proc.returncode, 'value': out}\n"
    read_state_source = ("import sys\nfrom pathlib import Path\n"
                         "print(Path(__file__).with_name(sys.argv[1] + '.txt').read_text(), end='')\n").encode()
    command_files = {command_path: list(command_source),
                     adapter_path: list(adapter_source),
                     "docs/acceptance_tests/_read_state.py": list(read_state_source),
                     "docs/acceptance_tests/sample.txt": list(b"ready")}
    command_hashes = {key: sha(value) for key, value in command_files.items()}
    node = f"tasks/{task}/acceptance_tests/test_channel.py::test_ac1_state"
    command_submission = {
        "task": task, "protocol": 1, "status": "ready",
        "spec_sha256": sha(command_spec), "files": command_hashes,
        "evidence": [{"obligation": "channel-command", "kind": "command",
                      "type": "pytest", "path": command_path, "nodeid": node},
                     {"obligation": "channel-trace", "kind": "rule", "type": "source",
                      "path": command_path,
                      "selector": {"name": "test_ac1_state", "parameters": []}}],
    }
    return command_spec, {k.removeprefix("docs/"): bytes(v) for k, v in command_files.items()}, command_submission


@contextmanager
def command_sandbox(delivery="channel-complete", basis="mixed"):
    # Карта компонентов берётся до подмены ROOT песочницей; старый
    # test_profile из LockTest не включает FAIL_TO_PASS.
    components = re.search(r"(?m)^    components:\n(?:^      .*\n|^ *#.*\n)+", config.TARGETS.read_text())[0]
    case = LockTest("runTest")
    try:
        case.setUp()
        config.TARGETS.write_text(config.TARGETS.read_text().replace(ARTEL_TEST_PROFILE, components))
        spec, files, submission = channel(case.TASK)
        if basis == "trace":
            text = spec.decode()
            text = text.replace("1. Прочитать состояние sample и проверить точную трассировку носителя.",
                                "1. Выбранный test_ac1_state точно покрывает AC-1.")
            text = text.replace("AC-1. read-state(sample) возвращает rc=0,value=ready; носитель test_ac1_state точно покрывает AC-1.",
                                "AC-1. Выбранный test_ac1_state точно покрывает AC-1.")
            prefix, encoded = text.split("```json\n")
            model = json.loads(encoded.split("\n```", 1)[0])
            model["items"] = [item for item in model["items"] if item["id"] == "channel-trace"]
            spec = (prefix + "```json\n" + json.dumps(model) + "\n```\n").encode()
            submission["spec_sha256"] = hashlib.sha256(spec).hexdigest()
            submission["evidence"] = submission["evidence"][1:]
        if basis in ("empty", "unclear"):
            prefix, encoded = spec.decode().split("```json\n")
            model = json.loads(encoded.split("\n```", 1)[0])
            if basis == "empty":
                model["items"] = []
            else:
                model["items"][0]["allowed_evidence"] = ["promise"]
            spec = (prefix + "```json\n" + json.dumps(model) + "\n```\n").encode()
            submission["spec_sha256"] = hashlib.sha256(spec).hexdigest()
        case.on_artifact_branch()
        (case.tdir / "SPEC.md").write_bytes(spec)
        case.commit_task_dir("исходный согласуемый SPEC")
        assert runner.step_role(case.row()) is None, "для входа Оператора без ТЗ аудит неприменим"
        first = case.capture(fsm.cmd_advance, case.TASK)
        assert case.state() == "spec_gate", first
        second = case.capture(fsm.cmd_approve, case.TASK, case.head())
        assert case.state() == "tests_writing", second
        if delivery == "ready-missing-command":
            submission["evidence"] = submission["evidence"][1:]
        elif delivery == "draft-complete":
            submission["status"] = "draft"
        case.on_artifact_branch()
        for rel, content in files.items():
            destination = case.tdir / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        (case.tdir / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
        case.commit_task_dir("сдача вложенной планки")
        yield case, spec, files, submission
    finally:
        case.doCleanups()


@contextmanager
def role_environment(case):
    """Карта роли и модели принадлежат временному стенду, не машине Оператора."""
    from contextlib import ExitStack
    from orchestrator import doctor, keychain, stack
    from tests.sandbox import TmpRootTest
    assert case.git("branch", "--show-current").strip() == config.MAIN_BRANCH
    text = "# Конвенции\n"
    (case.root / "CLAUDE.md").write_text(text, encoding="utf-8")
    case.git("add", "--", "CLAUDE.md")
    case.git("commit", "-qm", "конвенции стенда", "--", "CLAUDE.md")
    assert case.git("show", config.MAIN_BRANCH + ":CLAUDE.md") == text
    with ExitStack() as patches:
        patches.enter_context(patch.object(config, "MODELS_LOCAL", case.root / ".artel" / "models.yaml"))
        map_path = case.root / "docs" / "codebase-map.md"
        map_path.parent.mkdir(parents=True, exist_ok=True)
        map_path.write_text("built_at_sha: " + case.git("rev-parse", "HEAD").strip() + "\n")
        TmpRootTest.use_catalog_fixture(case)
        TmpRootTest.use_role_map(case)
        patches.enter_context(patch.object(keychain, "token", return_value="test-token"))
        patches.enter_context(patch.object(doctor, "preflight_checks", return_value=[]))
        patches.enter_context(patch.object(stack, "check_stack", return_value=[
            stack.StackCheck(name, "ok", "временный дублёр")
            for name in ("python", "git", "gh", "claude", "codex", "venv")]))
        yield
