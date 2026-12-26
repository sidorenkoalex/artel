"""Сверка разрешённой подготовки прежних тестов.

Группа: разовый
Зелёный с рождения: контрольные диффы исполняются до появления реализации.
"""
import ast
import difflib
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _adaptation_targets import TARGETS, EARLY, LATE
from _document_probe import DOCUMENTS
from _pult import CODE_ROOT, DIFF_BASE
from test_submission_documents import _process

INV = "tests/test_invariants.py"


def _functions(path, source):
    root = ast.parse(source)
    result = {}
    for top in root.body:
        prefix = path + "::"
        nodes = [top]
        if isinstance(top, ast.ClassDef):
            prefix += top.name + "::"
            nodes = top.body
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                addr = prefix + node.name
                assert addr not in result, addr
                result[addr] = node
    return result


def _check(path, old, new, permitted):
    """Старые данные, вызовы и утверждения остаются в порядке и с прежними байтами."""
    if old == new:
        return
    assert path not in {*DOCUMENTS, INV}, f"защищённый путь вне PLAN: {path}"
    before = _functions(path, old)
    after = _functions(path, new)
    assert before.keys() == after.keys(), path
    old_lines, new_lines = old.splitlines(True), new.splitlines(True)
    edits = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    for tag, start, end, first, last in edits.get_opcodes():
        if tag == "equal":
            continue
        owner = next((addr for addr, node in before.items()
                      if node.lineno <= start < node.end_lineno), None)
        assert owner in permitted, f"вне разрешённой подготовки: {owner or path}"
        assert tag == "insert", f"изменение прежних строк: {owner}"
        extra = b"".join(new_lines[first:last])
        assert extra.strip(), owner
        assert b"skipTest" not in extra and b"pytest.skip" not in extra, owner
        assert not any(x.lineno <= last and x.end_lineno > first for x in ast.walk(after[owner])
                       if isinstance(x, (ast.Return, ast.Raise, ast.Break, ast.Continue))), owner
        # Встроенный контроль ниже сверяет и смысл исходных операторов.
    for address, node in before.items():
        original = [ast.dump(s) for s in node.body]
        revised = iter(ast.dump(s) for s in after[address].body)
        assert all(any(x == step for x in revised) for step in original), address


def _sample(addr):
    path, *parts = addr.split("::")
    prefix = "class " + parts[0] + ":\n" if len(parts) == 2 else ""
    pad = "    " if prefix else ""
    text = ("STIMULUS = b'unchanged'\n" + prefix + pad + "def " + parts[-1] + "(self):\n"
            + pad + "    response = send(STIMULUS)\n" + pad + "    assert response == 'refuse'\n")
    return path, text.encode(), (pad + "    response").encode()


@pytest.mark.parametrize("case", ["prepare", "comparison", "stimulus", "constant",
                                  "number-four", "early", "outside-plan", "bypass"])
def test_ac9_adaptation_auditor_controls(case):
    """Ловит мутацию: запрещённая замена считается добавлением подготовки или отклоняется сама подготовка."""
    address = {"number-four": TARGETS[4], "early": EARLY[0].split("[")[0]}.get(case, TARGETS[1])
    path, orig, marker = _sample(address)
    permitted = set(TARGETS.values()) - {TARGETS[4]}
    changed = orig.replace(marker, marker.replace(b"response", b"prepare()") + b"\n" + marker)
    if case == "prepare":
        _check(path, orig, changed, permitted)
        return
    if case == "outside-plan":
        path = INV
    if case == "stimulus":
        changed = orig.replace(b"send(STIMULUS)", b"send(None)")
    if case == "comparison":
        changed = orig.replace(b"==", b"!=")
    if case == "constant":
        changed = orig.replace(b"unchanged", b"other")
    if case == "bypass":
        changed = changed.replace(b"prepare()", b"return")
    with pytest.raises(AssertionError) as failure:
        _check(path, orig, changed, permitted)
    assert (path if case in ("constant", "outside-plan") else address) in str(failure.value)


def test_ac9_known_callers_and_untouched_sources():
    """Ловит мутацию: пропущен косвенный вызывающий, потерян параметр или изменён ранний отказ."""
    assert len(TARGETS) == len(set(TARGETS.values())) == 63
    assert len(EARLY) == 50 and len(LATE) == 67
    assert len({addr.split("::")[0] for addr in TARGETS.values()}) == 14
    assert {x.split("[")[0] for x in LATE} == set(TARGETS.values())
    assert DIFF_BASE
    root = Path(CODE_ROOT)
    protected = {TARGETS[4]} | {a.split("[")[0] for a in EARLY}
    allowed = set(TARGETS.values()) - protected
    for path in sorted({a.split("::")[0] for a in protected | allowed} | {*DOCUMENTS, INV}):
        original = _process(["git", "show", f"{DIFF_BASE}:{path}"], root)
        # Прямое изменение защищённых файлов проверяем по коммиту.
        # Точное совпадение установленного дерева с PLAN проверяется AC-14.
        current = (_process(["git", "show", f"HEAD:{path}"], root)
                   if path in {*DOCUMENTS, INV} else (root / path).read_bytes())
        if path.endswith(".py") and path != INV:
            addresses = _functions(path, original)
            expected = {a for a in protected | allowed if a.startswith(path + "::")}
            assert expected <= addresses.keys(), expected - addresses.keys()
        _check(path, original, current, allowed)

