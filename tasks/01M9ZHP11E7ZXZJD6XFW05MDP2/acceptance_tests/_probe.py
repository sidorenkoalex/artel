"""Разовое исполнение копии настоящего теста с его подменённым Docker."""
import ast
import importlib.util
import os
import sys
import uuid
from contextlib import contextmanager
from pathlib import Path

import pytest

from _pult import CODE_ROOT

SOURCE = Path(CODE_ROOT) / "tests/test_01m6paj61d4pyap79adrpa6mwv_compose_docker.py"
NAME = "test_ac17_skip_reason_named_for_each_condition"
PAIRS = [("silent", "Docker не отвечает"), ("hang", "Docker не отвечает"),
         ("no_image", "alpine:3"), ("ci", "CI")]
EXPECTED_CALLS = [["version", "--format", "{{.Server.Version}}"],
                  ["image", "inspect", "alpine:3"]]


def test_node():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    matches = [node for node in tree.body
               if isinstance(node, ast.FunctionDef) and node.name == NAME]
    assert len(matches) == 1, "исходное имя теста должно сохраниться"
    return matches[0]


@contextmanager
def isolated(tmp_path, delay=False):
    """Копия модуля; CI до импорта исключает настоящую пробу Docker."""
    root = tmp_path / uuid.uuid4().hex
    root.mkdir()
    copy = root / "subject.py"
    copy.write_text(SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    name = "isolated_docker_" + uuid.uuid4().hex
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("CI", "true")
        spec = importlib.util.spec_from_file_location(name, copy)
        module = importlib.util.module_from_spec(spec)
        mp.setitem(sys.modules, name, module)
        spec.loader.exec_module(module)
        if delay:
            # Именно разовый опыт AC-4: задержка запуска 1,3 с в копии.
            module.FAKE_DOCKER = module.FAKE_DOCKER.replace(
                "import json", "import time\ntime.sleep(1.3)\nimport json", 1)
        yield module, root


def run_case(module, root, condition, expected, *, mutation=None, initial=10):
    """Выполнить исходную фикстуру и тест; наблюдать реальные вызовы копии."""
    case = root / uuid.uuid4().hex
    case.mkdir()
    events = []
    processes = []
    injected = []
    error = None
    real_probe = module.docker_skip_reason
    real_calls = module.calls
    real_run = module.subprocess.run
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(module, "PROBE_TIMEOUT_SEC", initial)
        fixture = module.fake_docker.__wrapped__(case, mp)
        state = next(fixture)

        def safe_run(argv, *args, **kwargs):
            assert Path(argv[0]) == case / "bin" / "docker", "вызван не fake_docker"
            assert kwargs.get("start_new_session") is True
            assert kwargs.get("timeout") is not None
            processes.append({"argv": argv[1:], "timeout": kwargs["timeout"]})
            return real_run(argv, *args, **kwargs)

        def observed_probe():
            before = len(real_calls(state))
            limit = module.PROBE_TIMEOUT_SEC
            result = real_probe()
            rows = real_calls(state)[before:]
            events.append({"limit": limit, "reason": result, "calls": rows})
            if len(events) == 1 and mutation in ("short_reason", "empty_reason", "wrong_reason"):
                injected.append(mutation)
                return {"short_reason": "Docker не отвечает",
                        "empty_reason": "", "wrong_reason": "неверная причина"}[mutation]
            if len(events) == 2 and mutation == "false_control":
                injected.append(mutation)
                return ""
            return result

        def observed_calls(path):
            rows = real_calls(path)
            if len(events) != 1 or mutation is None:
                return rows
            # Копии строк: отрицательный контроль не меняет журнал процесса.
            rows = [{"argv": list(r["argv"]), "env": dict(r["env"])} for r in rows]
            if mutation == "ci_called":
                rows.append({"argv": ["version"], "env": {"DOCKER_CONFIG": "/sandbox"}})
            elif mutation == "empty_config":
                for row in rows:
                    row["env"].pop("DOCKER_CONFIG", None)
            elif mutation == "home_config":
                for row in rows:
                    row["env"]["DOCKER_CONFIG"] = os.environ.get("HOME", "") + "/.docker"
            elif mutation == "version_arg":
                rows[0]["argv"][2] = "{{.Client.Version}}"
            elif mutation == "image_arg":
                rows[1]["argv"][2] = "alpine:wrong"
            elif mutation == "command_arg":
                rows[1]["argv"][1] = "ls"
            elif mutation == "reverse":
                rows.reverse()
            elif mutation == "extra":
                rows.append(rows[0])
            elif mutation == "missing_version":
                rows = rows[1:]
            elif mutation == "missing_image":
                rows = rows[:1]
            else:
                return rows
            injected.append(mutation)
            return rows

        mp.setattr(module.subprocess, "run", safe_run)
        mp.setattr(module, "docker_skip_reason", observed_probe)
        mp.setattr(module, "calls", observed_calls)
        try:
            getattr(module, NAME)(state, mp, condition, expected)
        except AssertionError as exc:
            error = exc
        finally:
            fixture.close()
    return {"error": error, "events": events, "processes": processes,
            "injected": injected}


def require_success(result):
    assert result["error"] is None, str(result["error"])
    assert len(result["events"]) == 2, "ровно причина и положительный контроль, без повторов"
    assert result["events"][1]["reason"] is None
    assert [row["argv"] for row in result["events"][1]["calls"]] == EXPECTED_CALLS


def require_rejected(result, mutation):
    assert mutation in result["injected"], "отрицательный контроль не достиг проверяемого места"
    assert result["error"] is not None, f"тест принял отрицательный контроль: {mutation}"
