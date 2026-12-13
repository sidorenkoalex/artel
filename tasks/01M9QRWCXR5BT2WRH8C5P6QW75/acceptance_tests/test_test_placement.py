"""Разовая сверка состава добавленных тестов и закреплённых функций.

Группа: разовый
Красен до реализации: в базе нет добавленных методов AC-1/AC-2; до чекпоинта автора их также нет в закоммиченном diff и перечне фиксации.
Проверяется результат test_author; отдельный коммит разработчика с тестами
не нужен. Артефакты читаются только через помощник пульта.
"""
import ast
import hashlib
from pathlib import Path
import sys
import textwrap

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import artifact_text, branch_diff, changed_paths, CODE_ROOT


MODULE = "tests/test_providers_codex.py"
METHODS = {
    "test_ac1_node_missing_127_diagnoses_execution_before_conditional_login",
    "test_ac2_unknown_127_does_not_infer_node_or_logout",
}


def test_ac5_only_existing_class_methods_are_added_and_locked():
    """Diff добавляет два метода существующего TestCase, лок держит их байты.

    Ловит мутацию: регрессии перенесены в новый файл/класс/сценарную базу,
    изменён старый метод или импорт, добавлена повторная проверка, перечень
    фиксирует другую функцию либо разработчик изменил закреплённое тело.
    """
    test_paths = {path for path in changed_paths() if path.startswith("tests/")}
    assert test_paths == {MODULE}, test_paths
    chunks = branch_diff().split("diff --git ")
    module_chunks = [chunk for chunk in chunks if chunk.startswith(f"a/{MODULE} b/{MODULE}\n")]
    assert len(module_chunks) == 1, "нет diff добавленных методов"
    lines = module_chunks[0].splitlines()
    removed = [line for line in lines if line.startswith("-") and not line.startswith("---")]
    assert not removed, "изменён существующий код файла тестов: " + repr(removed)
    added = "\n".join(line[1:] for line in lines if line.startswith("+") and not line.startswith("+++"))
    added_tree = ast.parse(textwrap.dedent(added))
    assert len(added_tree.body) == len(METHODS)
    assert all(isinstance(node, ast.FunctionDef) for node in added_tree.body)
    assert {node.name for node in added_tree.body} == METHODS

    source = (Path(CODE_ROOT) / MODULE).read_bytes()
    tree = ast.parse(source)
    holders = [node for node in tree.body if isinstance(node, ast.ClassDef)
               and any(isinstance(child, ast.FunctionDef) and child.name in METHODS for child in node.body)]
    assert len(holders) == 1
    holder = holders[0]
    assert holder.name == "CuratedHomeTest"
    assert [ast.unparse(base) for base in holder.bases] == ["unittest.TestCase"]
    methods = [node for node in holder.body if isinstance(node, ast.FunctionDef) and node.name in METHODS]
    assert {node.name for node in methods} == METHODS
    for node in methods:
        assert not node.decorator_list
        assert [arg.arg for arg in node.args.args] == ["self"]
        assert not node.args.defaults and not node.args.kwonlyargs
        assert "Группа: долгоживущий" in ast.get_docstring(node)
        calls = [ast.unparse(call.func) for call in ast.walk(node) if isinstance(call, ast.Call)]
        assert "mock.patch.object" in calls
        assert "doctor.check_codex_chatgpt_auth" in calls
        assert not any(name in calls for name in ("subprocess.run", "subprocess.Popen", "os.system"))

    # На приёмке перечень уже создан пультом; в tests_writing его отсутствие
    # объясняет красноту разового факта, а не требует создавать лок вручную.
    manifest = artifact_text("acceptance_tests/long_lived_functions.sha256.txt")
    assert manifest is not None, "пульт ещё не закрепил добавленные функции"
    locked = {}
    for line in manifest.splitlines():
        if line.strip():
            digest, ident = line.split("  ", 1)
            locked[ident] = digest
    expected = {f"{MODULE}::{holder.name}::{name}" for name in METHODS}
    assert set(locked) == expected
    source_lines = source.splitlines(keepends=True)
    for node in methods:
        body = b"".join(source_lines[node.lineno - 1:node.end_lineno])
        ident = f"{MODULE}::{holder.name}::{node.name}"
        assert hashlib.sha256(body).hexdigest() == locked[ident], ident
    file_manifest = artifact_text("acceptance_tests/long_lived.sha256.txt")
    assert not (file_manifest or "").strip(), "постоянные тесты должны быть закреплены методами, не файлами"
