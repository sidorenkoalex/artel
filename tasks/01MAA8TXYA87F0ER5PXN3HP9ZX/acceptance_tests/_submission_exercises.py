"""Изолированные входы перехода. Все публикации происходят в Git песочницы."""
import copy
import hashlib
import importlib.util
import io
import json
from contextlib import contextmanager, redirect_stdout, redirect_stderr
from unittest.mock import patch

import _submission_commands as fixtures
from orchestrator import fsm, github_adapter, runner, store

TEST = "acceptance_tests/test_channel.py"
HELPER = "acceptance_tests/_channel.py"
DELIVERY = "TEST-SUBMISSION.json"


def product():
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission
    assert callable(getattr(test_submission, "evaluate", None)), "нет evaluate"
    return test_submission


def digest(data):
    return hashlib.sha256(data).hexdigest()


def refresh(spec, files, submission):
    submission["spec_sha256"] = digest(spec)
    submission["files"] = {"docs/" + name: digest(data) for name, data in files.items()}


def prepare(original, task, variant, crlf):
    spec, files, submission = original(task)
    text = spec.decode()
    if variant.startswith("two-"):
        prefix, tail = text.split("```json\n")
        prefix = prefix.replace("Прочитать состояние sample и проверить точную трассировку носителя.",
                                "Прочитать sample и sample_second.").replace(
            "read-state(sample) возвращает rc=0,value=ready; носитель test_ac1_state точно покрывает AC-1.",
            "Прочитать sample и sample_second с кодом 0, результат ready и ready_second соответственно.").replace(
            "учебная команда работает на базе.", "оба входа sample.txt и sample_second.txt готовы на базе.")
        fence = "```"
        model = json.loads(tail.split("\n" + fence)[0])
        prototype = model["items"][0]
        evidence = submission["evidence"][0]
        model["items"] = []
        submission["evidence"] = []
        body = files[TEST].decode().split("def test_ac1_state")[0] + "def test_ac1_two_results():\n"
        for name, suffix in (("first", ""), ("second", "_second")):
            key = name + "-command"
            item = copy.deepcopy(prototype)
            item["id"] = key
            item["effect"]["input"]["task"] += suffix
            item["effect"]["expected"]["value"] += suffix
            model["items"].append(item)
            files["acceptance_tests/sample" + suffix + ".txt"] = ("ready" + suffix).encode()
            body += f"    {name} = read_state('sample{suffix}')\n"
            if variant == "two-wrong-" + name:
                body += f"    assert {name}['rc'] == 0\n"
            else:
                body += f"    assert {name} == {item['effect']['expected']!r}\n"
            if variant != "two-missing-" + name:
                submission["evidence"].append(dict(evidence, obligation=key,
                    nodeid=evidence["nodeid"].replace("test_ac1_state", "test_ac1_two_results")))
        files[TEST] = body.encode()
        text = prefix + fence + "json\n" + json.dumps(model) + "\n" + fence + "\n"
    elif variant == "comment":
        text = text.replace("# SPEC: channel-complete\n", "# SPEC: channel-complete\n<!-- A -->\n")
        for rel in (TEST, HELPER):
            files[rel] += b"# A\n"
    elif variant == "red":
        text = text.replace("Ожидаемые зелёные AC: 1", "Ожидаемые зелёные AC: нет").replace(
            "## Зелёный с рождения\nAC-1 — учебная команда работает на базе.\n", "")
        lines = files[TEST].splitlines(keepends=True)
        lines[1] = "Красен до реализации: ожидается провал проверки\n".encode()
        files[TEST] = b"".join(lines)
    elif variant == "collect":
        files[TEST] += b"\nraise RuntimeError('submission-collection-fault')\n"
    elif variant == "question":
        files["acceptance_tests/markers.py"] = "# AC-1: escalate — вопрос автора перед сдачей\n".encode()
    spec = text.encode()
    if crlf:
        spec = spec.replace(b"\n", b"\r\n")
        files = {name: data.replace(b"\n", b"\r\n") for name, data in files.items()}
    refresh(spec, files, submission)
    return spec, files, submission


@contextmanager
def sandbox(variant="comment", crlf=False, delivery="channel-complete", basis="mixed"):
    original = fixtures.channel
    def seed(task):
        return prepare(original, task, variant, crlf)
    with patch.object(fixtures, "channel", side_effect=seed):
        with fixtures.command_sandbox(delivery, basis) as data:
            yield data


def publish(case, changes, message="пересдача"):
    case.on_artifact_branch()
    for name, data in changes.items():
        path = case.tdir / name
        if data is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    case.commit_task_dir(message)


def encoded(submission):
    return json.dumps(submission, ensure_ascii=False).encode()


def advance(case, session=None):
    output = io.StringIO()
    with redirect_stdout(output), redirect_stderr(output):
        try:
            fsm.cmd_advance(case.TASK, session_id=session)
        except SystemExit as exc:
            print(exc.code)
    return output.getvalue()


class Effects:
    def __init__(self, case):
        self.case = case
        self.prs = []
        self.checked = []
        self.after_ready = None

    def observe(self, context):
        snapshot = copy.deepcopy(context)
        verdict = self.evaluate(context)
        if snapshot["mode"] == "transition":
            self.checked.append((snapshot, copy.deepcopy(verdict)))
            if verdict["outcome"] == "ready" and self.after_ready:
                callback, self.after_ready = self.after_ready, None
                callback()
        return verdict

    def host(self, conn, task_id, row):
        self.prs.append((task_id, dict(row), copy.deepcopy(self.checked)))

    def transitions(self):
        return [r for r in store.task_steps(store.db(), self.case.TASK)
                if r["action"] == "state -> in_dev"]

    def blocked(self, output, state="tests_writing"):
        assert self.case.state() == state, output
        assert self.case.row()["tests_locked_sha"] is None, output
        assert not self.prs and not self.transitions(), output

    def accepted(self, output):
        assert self.case.state() == "in_dev", output
        assert len(self.prs) == len(self.transitions()) == 1, output
        task, row, calls = self.prs[0]
        assert task == self.case.TASK and row["tests_locked_sha"]
        assert row["tests_locked_sha"] == self.case.row()["tests_locked_sha"]
        assert calls[-1][1] == {"outcome": "ready", "issues": []}, calls[-1][1]
        return row["tests_locked_sha"]


@contextmanager
def observed(case):
    module = product()
    effects = Effects(case)
    effects.evaluate = module.evaluate
    with patch.object(module, "evaluate", side_effect=effects.observe), \
            patch.object(github_adapter, "ensure_draft_mr", side_effect=effects.host), \
            patch.object(runner, "spawn_agent", side_effect=AssertionError("выдача роли запрещена")):
        yield effects

