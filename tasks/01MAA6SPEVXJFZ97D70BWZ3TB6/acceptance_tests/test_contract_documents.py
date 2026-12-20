"""Адресные обязанности документов и фактический сторож приложения.

Группа: разовый
Красен до реализации: PLAN с приложением и новый метод сторожа ещё не поставлены.
"""
import importlib.util
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import unittest
from unittest import mock

import pytest
from scripts import guard
from orchestrator import config

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import artifact_text, CODE_ROOT

DOCUMENTS = ("skills/spec-authoring.md", "templates/SPEC.md", "skills/spec-audit.md", "templates/SPEC-AUDIT.md")
KEYS = ("types", "input", "result", "examples", "independent")
EXTRA = ("reread", "positive_control", "fault_point")
ADDRESSES = [(path, key) for path in DOCUMENTS for key in KEYS + (EXTRA if path in DOCUMENTS[:2] else ())]
METHOD = "test_spec_contract_documents"
TEST_FILE = "tests/test_invariants.py"


def run_git(root, args, data=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
    proc = subprocess.Popen(["git", "-C", str(root), *args], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            env=env, start_new_session=True)
    try:
        out, err = proc.communicate(data, timeout=15)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise
    assert proc.returncode == 0, (args, out, err)


def installed_tree(tmp_path):
    plan = artifact_text("PLAN.md")
    assert plan, "PLAN с приложением ещё не поставлен"
    patches, errors = guard.plan_appendices(plan)
    assert not errors, errors
    assert patches, "Приложение PLAN ещё не поставлено"
    root = tmp_path / "installed"
    root.mkdir()
    # Отдельное дерево: защищённые файлы живой копии никогда не меняются.
    for name in DOCUMENTS + (TEST_FILE,):
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(CODE_ROOT) / name, dest)
    for patch in patches:
        for name in patch.paths:
            dest = root / name
            if not dest.exists() and (Path(CODE_ROOT) / name).is_file():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(Path(CODE_ROOT) / name, dest)
        run_git(root, ["apply", "--whitespace=nowarn", "-"], patch.diff)
    return root


def bounds(data, key):
    opening = ("<!-- artel-contract:" + key + " -->\n").encode()
    closing = ("<!-- /artel-contract:" + key + " -->").encode()
    lines = data.splitlines(keepends=True)
    opens = [i for i, line in enumerate(lines) if line == opening]
    closes = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == closing]
    assert len(opens) == len(closes) == 1, key
    assert opens[0] < closes[0], key
    start = sum(map(len, lines[:opens[0] + 1]))
    end = sum(map(len, lines[:closes[0]]))
    return start, end


def diagnostic_addresses(result):
    # Берём сообщения assertions, исключая исходные строки traceback,
    # где могут находиться адреса других случаев. unittest добавляет
    # «False is not true : » и другие служебные префиксы.
    messages = []
    for _, trace in result.failures:
        lines = trace.splitlines()
        positions = [i for i, line in enumerate(lines) if re.match(r"(?:[\w.]+\.)?AssertionError:", line)]
        assert positions, trace
        messages.append("\n".join(lines[positions[-1]:]))
    return set(re.findall(r"(?<![\w./-])([\w./-]+\.md#[\w.-]+)(?![\w.-])", "\n".join(messages)))


def invoke(module, root):
    reads = []
    def reader(branch, rel, *, repo=None):
        path = (root / rel).resolve()
        assert path.is_relative_to(root.resolve()), rel
        if not path.is_file():
            return None, "нет файла в дублёре"
        text = path.read_bytes().decode("utf-8")
        reads.append((rel, text))
        return text, ""
    result = unittest.TestResult()
    with mock.patch.object(module, "disk_backed_show", reader), mock.patch.object(config, "ROOT", root):
        module.ProtectedTestFilesFormTest(methodName=METHOD).run(result)
    assert result.testsRun == 1
    assert not result.errors, result.errors
    assert not result.skipped and not result.expectedFailures and not result.unexpectedSuccesses
    return result, reads


def positive(module, root):
    result, reads = invoke(module, root)
    assert result.wasSuccessful(), result.failures
    assert not result.failures
    assert set(DOCUMENTS) <= {rel for rel, _ in reads}
    return result, reads


def test_ac10_real_guard_each_local_omission(tmp_path):
    """Настоящий метод приложения видит каждое из 26 удалений и восстановлений.

    Ловит мутацию: сторож берёт обязанность из соседнего файла и пропускает локально пустой input.
    """
    root = installed_tree(tmp_path)
    spec = importlib.util.spec_from_file_location("contract_invariants_copy", root / TEST_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert hasattr(module, "ProtectedTestFilesFormTest"), "нет класса сторожа"
    assert hasattr(module.ProtectedTestFilesFormTest, METHOD), "нет метода сторожа"
    originals = {name: (root / name).read_bytes() for name in DOCUMENTS + (TEST_FILE,)}
    positive(module, root)
    for name, key in ADDRESSES:
        original = originals[name]
        start, end = bounds(original, key)
        assert original[start:end].strip(), (name, key)
        altered = original[:start] + original[end:]
        assert altered != original
        path = root / name
        path.write_bytes(altered)
        try:
            assert path.read_bytes() == altered
            a, b = bounds(altered, key)
            assert altered[a:b] == b""
            assert altered[:a] == original[:start] and altered[b:] == original[end:]
            for other, data in originals.items():
                if other != name:
                    assert (root / other).read_bytes() == data
            result, reads = invoke(module, root)
            assert not result.wasSuccessful() and result.failures, (name, key)
            assert (name, altered.decode()) in reads, (name, key, reads)
            assert diagnostic_addresses(result) == {name + "#" + key}, result.failures
        finally:
            path.write_bytes(original)
        positive(module, root)
        assert all((root / other).read_bytes() == data for other, data in originals.items())
        print(f"{name}#{key}: изменено только тело; прочитано; адресованный failure; восстановлено; success")


def test_ac10_diagnostic_parser_rejects_extra_and_suffix():
    """Служебный префикс unittest не скрывает лишний адрес или неправильный ключ.

    Ловит мутацию: поиск подстроки input принимает input_wrong и дополнительный адрес.
    """
    for text, expected in [
        ("False is not true : templates/SPEC.md#input", {"templates/SPEC.md#input"}),
        ("False is not true : templates/SPEC.md#input_wrong", {"templates/SPEC.md#input_wrong"}),
        ("templates/SPEC.md#input skills/spec-authoring.md#input", {"templates/SPEC.md#input", "skills/spec-authoring.md#input"}),
    ]:
        result = unittest.TestResult()
        result.failures.append((None, "AssertionError: " + text))
        assert diagnostic_addresses(result) == expected
        assert (diagnostic_addresses(result) == {"templates/SPEC.md#input"}) == (len(expected) == 1 and "templates/SPEC.md#input" in expected)


def test_ac1_author_documents_have_local_contract_fields(tmp_path):
    """Оба авторских документа содержат самостоятельные непустые поля контракта.

    Ловит мутацию: шаблон оставляет только метки input без тела.
    """
    root = installed_tree(tmp_path)
    for name in DOCUMENTS[:2]:
        data = (root / name).read_bytes()
        for key in KEYS:
            start, end = bounds(data, key)
            assert data[start:end].strip(), (name, key)


def test_ac2_observation_obligations_are_local(tmp_path):
    """Повторное чтение, контроль наблюдателя и точка сбоя присутствуют в обоих документах.

    Ловит мутацию: шаблон SPEC оставляет обязанность reread только в инструкции.
    """
    root = installed_tree(tmp_path)
    for name in DOCUMENTS[:2]:
        data = (root / name).read_bytes()
        for key in EXTRA:
            start, end = bounds(data, key)
            assert data[start:end].strip(), (name, key)


# AC-3: manual — независимость и смысл произвольного бумажного вызова оценивает Оператор по AC-3; синтаксис не доказывает самостоятельный вывод.
