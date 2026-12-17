"""Разовая проверка границ приложения D3.

Группа: разовый
Красен до реализации: PLAN с единственным приложением ещё отсутствует; первая проверка требует его наличие.

AC-6 проверяется по приложению ссылки документов и дереву кодовой ветки.
Смысловую приёмку документов и чувствительность сторожа описывает test_manual_review.py.
"""

import ast
import copy
import io
import os
import signal
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, apply_check, artifact_text, changed_paths
from orchestrator import config
from scripts import guard


AUTHOR = "skills/spec-authoring.md"
AUDITOR = "skills/spec-audit.md"
TEMPLATE = "templates/SPEC.md"
INVARIANTS = "tests/test_invariants.py"
METHOD = "test_spec_counterexample_contract"
PATHS = (AUTHOR, AUDITOR, TEMPLATE, INVARIANTS)


def run_command(args, cwd):
    """Ограниченный дочерний процесс; по таймауту снимается вся группа."""
    env = {key: value for key, value in os.environ.items()
           if key not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                          "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY",
                          "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE",
                          "GIT_PREFIX"}}
    env["GIT_CEILING_DIRECTORIES"] = str(Path(cwd).parent)
    process = subprocess.Popen(args, cwd=cwd, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               start_new_session=True)
    try:
        stdout, stderr = process.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        pytest.fail(f"Таймаут дочерней команды: {args}")
    assert process.returncode == 0, (
        f"{args}: {process.returncode}\n{stderr.decode(errors='replace')}")
    return stdout


def python_tree(text):
    """Синтаксическая ошибка приложения — явный провал проверки поставки."""
    try:
        return ast.parse(text)
    except SyntaxError as exc:
        pytest.fail(f"Приложение делает файл инвариантов неисполняемым: {exc}")


def test_ac6_single_appendix_preserves_existing_code(tmp_path):
    """Одно приложение добавляет метод в прежний класс, не правя исходный код.

    Чистые файлы HEAD извлекаются в изолированный каталог, где выполняются
    git apply --check и наложение. После удаления единственного нового
    метода AST должен совпасть с исходным, а исходные методы сохраняют
    свой текст. Ветка без приложения сохраняет исходную инструкцию и
    существующие проверки: новых постоянных тестов в ней нет.

    Ловит мутацию: два приложения, лишний путь, дополнительный импорт,
    класс или метод, переписанное существующее утверждение, прямое
    изменение защищённого файла либо постоянный дубль в ветке дают отказ.
    """
    plan = artifact_text("PLAN.md")
    assert plan, "Нет PLAN.md с приложением D3"
    appendices, errors = guard.plan_appendices(plan)
    assert not errors, errors
    assert len(appendices) == 1, "Разрешено ровно одно приложение D3"
    appendix = appendices[0]
    assert set(appendix.paths) == set(PATHS), appendix.paths

    paths = changed_paths()
    assert not [path for path in paths if config.is_protected_path(path)], (
        "Прямая правка защищённых файлов вместо приложения", paths)
    assert not [path for path in paths if path.startswith("tests/")], (
        "Оператор не разрешил дополнительных постоянных тестов в ветке", paths)
    # changed_paths не учитывает незакоммиченные правки отслеживаемых файлов.
    dirty = run_command(["git", "diff", "--name-only", "HEAD", "--", *PATHS], CODE_ROOT)
    staged = run_command(["git", "diff", "--cached", "--name-only", "HEAD", "--", *PATHS], CODE_ROOT)
    assert not staged.strip(), "В индексе изменены защищённые файлы"
    if dirty.strip():
        branch = run_command(["git", "branch", "--show-current"], CODE_ROOT)
        assert not branch.strip(), "В рабочей ветке запрещены прямые правки"
    assert apply_check(appendix.diff) == "", "Приложение не применимо к HEAD"

    archive = run_command(["git", "archive", "--format=tar", "HEAD", "--", *PATHS], CODE_ROOT)
    originals = {}
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        for name in PATHS:
            member = source.getmember(name)
            assert member.isfile(), f"Ожидался обычный файл {name}"
            content = source.extractfile(member).read()
            originals[name] = content.decode("utf-8")
            target = tmp_path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
    patch = tmp_path / "delivery.diff"
    patch.write_text(appendix.diff, encoding="utf-8")
    # Эта копия состоит только из точных файлов HEAD, без локальных правок.
    run_command(["git", "apply", "--check", str(patch)], tmp_path)
    run_command(["git", "apply", str(patch)], tmp_path)
    # Пульт накладывает приложение без индекса в отделённом дереве.
    # Четыре файла должны вместе совпадать с HEAD либо с точным результатом PLAN.
    for name in PATHS:
        actual = Path(CODE_ROOT) / name
        assert actual.is_file() and not actual.is_symlink(), name
        expected = ((tmp_path / name).read_bytes() if dirty.strip()
                    else originals[name].encode("utf-8"))
        assert actual.read_bytes() == expected, f"Посторонняя правка в {name}"
        mode = run_command(["git", "ls-tree", "HEAD", "--", name], CODE_ROOT).split()[0]
        assert mode in (b"100644", b"100755"), name
        assert actual.stat().st_mode & 0o111 == int(mode, 8) & 0o111, name
    for name in (AUTHOR, AUDITOR, TEMPLATE):
        assert (tmp_path / name).read_text(encoding="utf-8") != originals[name], (
            f"В приложении нет изменения документа {name}")
    original = python_tree(originals[INVARIANTS])
    updated_text = (tmp_path / INVARIANTS).read_text(encoding="utf-8")
    updated = python_tree(updated_text)
    candidates = [(cls, method) for cls in updated.body
                  if isinstance(cls, ast.ClassDef)
                  for method in cls.body
                  if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
                  and method.name == METHOD]
    assert len(candidates) == 1, "Нужен ровно один новый метод с именем из AC-6"
    owner, method = candidates[0]
    assert isinstance(method, ast.FunctionDef), "Сторож должен исполняться как тест"
    assert not any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and node.name == METHOD for node in ast.walk(original)), (
        "Метод должен быть новым")
    stripped = copy.deepcopy(updated)
    stripped_owner = next(cls for cls in stripped.body
                          if isinstance(cls, ast.ClassDef) and cls.name == owner.name)
    stripped_owner.body = [node for node in stripped_owner.body
                           if not (isinstance(node, ast.FunctionDef)
                                   and node.name == METHOD)]
    unchanged_ast = (ast.dump(stripped, include_attributes=False) ==
                     ast.dump(original, include_attributes=False))
    # Не поручать pytest дорогое построение диффа двух AST всего модуля.
    assert unchanged_ast, "Приложение меняет код кроме единственного нового метода"
    # AST-сравнение не замечает переписывание эквивалентного выражения.
    for before, after in zip(ast.walk(original), ast.walk(stripped)):
        if isinstance(before, (ast.FunctionDef, ast.AsyncFunctionDef)):
            assert ast.get_source_segment(originals[INVARIANTS], before) == (
                ast.get_source_segment(updated_text, after)), (
                    f"Переписана существующая функция {before.name}")

