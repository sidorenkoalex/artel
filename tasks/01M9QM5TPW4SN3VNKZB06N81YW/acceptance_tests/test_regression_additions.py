"""Разовая проверка добавленных регрессий в файле модуля.

Группа: разовый
Красен до реализации: в diff ещё нет новых проверок двух вариантов 127 в tests/test_providers_codex.py.

Исполняются только добавленные методы. Процессы и доступ к настоящему
окружению изолированы; результат процесса подменяют сами добавленные тесты.
Два диагностических мутанта отличают проверку результата от простого вызова.
"""
import ast
from contextlib import ExitStack
from pathlib import Path
import re
import subprocess
import sys
import types
import unittest
from unittest import mock

from orchestrator import doctor, providers
from orchestrator.doctor import preflight
from tests.sandbox import TmpRootTest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, branch_diff


def added_lines(diff, filename):
    """Номера добавленных строк целевого файла и удалённые строки."""
    active = False
    line = None
    added, removed = set(), []
    for raw in diff.splitlines():
        if raw.startswith("diff --git "):
            active = raw == f"diff --git a/{filename} b/{filename}"
            line = None
        elif active and raw.startswith("@@ "):
            line = int(re.search(r"\+(\d+)", raw).group(1))
        elif active and line is not None:
            if raw.startswith("+"):
                added.add(line)
                line += 1
            elif raw.startswith("-"):
                removed.append(raw[1:])
            elif raw.startswith(" "):
                line += 1
    return added, removed


def previous_source(source, diff, filename):
    """Восстанавливает прежний текст в памяти из обратных хунков diff пульта."""
    current = source.splitlines()
    result, cursor, active = [], 0, False
    for raw in diff.splitlines():
        if raw.startswith("diff --git "):
            active = raw == f"diff --git a/{filename} b/{filename}"
        elif active and raw.startswith("@@ "):
            match = re.search(r"\+(\d+)(?:,(\d+))?", raw)
            start = int(match.group(1)) - 1
            count = int(match.group(2)) if match.group(2) is not None else 1
            result.extend(current[cursor:start])
            cursor = start + count
        elif active and raw[:1] in (" ", "-") and not raw.startswith("--- "):
            result.append(raw[1:])
    result.extend(current[cursor:])
    return "\n".join(result)


def definitions(tree, prefix=""):
    """Существующие функции и базы классов: добавление импорта их не меняет."""
    result = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            result[prefix + node.name] = ast.dump(node, include_attributes=False)
        elif isinstance(node, ast.ClassDef):
            result[prefix + node.name] = [ast.dump(b) for b in node.bases]
            result.update(definitions(node, prefix + node.name + "."))
    return result


def exercise(source, filename, methods, mutation=None):
    """Загружает модуль из исходника и исполняет только выбранные новые методы."""
    observed = []
    original = preflight.check_codex_chatgpt_auth

    def traced(role):
        run = doctor.subprocess.run
        responses = []

        def capture(*args, **kwargs):
            result = run(*args, **kwargs)
            responses.append(result)
            return result

        with mock.patch.object(doctor.subprocess, "run", side_effect=capture):
            check = original(role)
        for result in responses:
            if result.returncode == 127:
                missing = any(line.strip() == "env: node: No such file or directory"
                              for line in (result.stderr or "").splitlines())
                observed.append((role, missing))
                if mutation == "missing" and missing:
                    check = doctor.Check(check.name, "fail", "общий рецепт: codex login")
                if mutation == "unknown" and not missing:
                    check = doctor.Check(check.name, check.status, check.detail + "; Node.js отсутствует")
        return check

    provider = providers.get("codex")
    saved_path = sys.path[:]
    try:
        with ExitStack() as stack:
            for name in ("run", "Popen", "call", "check_call", "check_output"):
                stack.enter_context(mock.patch.object(
                    subprocess, name, side_effect=AssertionError("настоящий процесс запрещён")))
            stack.enter_context(mock.patch.object(provider, "environment", return_value={
                "HOME": "/stub/role-home", "CODEX_HOME": "/stub/role-home/.codex",
            }))
            stack.enter_context(mock.patch.object(provider, "login_status_command",
                                                 return_value=["/stub/codex", "login", "status"]))
            stack.enter_context(mock.patch.object(preflight, "check_codex_chatgpt_auth", traced))
            stack.enter_context(mock.patch.object(doctor, "check_codex_chatgpt_auth", traced))
            module = types.ModuleType("acceptance_codex_regression_probe")
            module.__file__ = str(filename)
            exec(compile(source, str(filename), "exec"), module.__dict__)
            suite = unittest.TestSuite()
            for owner, method in methods:
                cls = getattr(module, owner)
                assert not issubclass(cls, TmpRootTest), f"{owner}.{method}: добавлен сценарий"
                suite.addTest(cls(method))
            result = unittest.TestResult()
            suite.run(result)
        return result, observed
    finally:
        sys.path[:] = saved_path


def test_ac5_added_unit_regressions_cover_both_127_diagnostics():
    """Diff сохраняет старые проверки, новые методы реально различают две причины 127.

    Ловит мутацию: добавлен лишь вариант node, вызывается реальный процесс,
    добавлен наследник PreflightTest либо новые проверки не замечают неверный диагноз.
    """
    relative = "tests/test_providers_codex.py"
    diff = branch_diff()
    added, _ = added_lines(diff, relative)
    assert added, "в файле модуля ещё не добавлены регрессионные проверки"
    filename = Path(CODE_ROOT) / relative
    source = filename.read_text(encoding="utf-8")
    tree = ast.parse(source)
    before = definitions(ast.parse(previous_source(source, diff, relative)))
    after = definitions(tree)
    for name, old in before.items():
        assert after.get(name) == old, f"существующая проверка/помощник изменены: {name}"
    methods = []
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef):
            for method in cls.body:
                if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"):
                    if set(range(method.lineno, method.end_lineno + 1)) <= added:
                        methods.append((cls.name, method.name))
    assert methods, "нужны новые методы тестов, а не только комментарии или данные"
    result, observed = exercise(source, filename, methods)
    assert result.wasSuccessful(), result.errors + result.failures
    assert any(missing for _, missing in observed), "нет проверки отсутствующего node"
    assert any(not missing for _, missing in observed), "нет проверки неизвестной причины 127"
    for mutation in ("missing", "unknown"):
        broken, _ = exercise(source, filename, methods, mutation)
        assert broken.failures, f"новые проверки пропустили неверную диагностику: {mutation}"
