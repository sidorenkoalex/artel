"""Состав поставки относительно зафиксированной базы.

Группа: разовый
Зелёный с рождения: AC-5 сохраняет исходные утверждения и границы двух стендов; отсутствие исправления различают AC-1–AC-3.
"""
import ast
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _baseline import BASELINE
from _pult import CODE_ROOT, changed_paths


def test_ac5_delivery_preserves_existing_assertions_and_limits():
    """Поставка сохраняет прежние проверки и не добавляет постоянное воспроизведение.

    Ловит мутацию: удаление elapsed < 30, уборки или argv, новый постоянный
    тест, задержка 1.25 и правка боевого таймаута дают провал.
    """
    paths = changed_paths()
    allowed = {*BASELINE, "docs/codebase-map.md"}
    assert not set(paths) - allowed, f"правки вне поставки: {set(paths) - allowed}"
    for path, before in BASELINE.items():
        source = (Path(CODE_ROOT) / path).read_text()
        tree = ast.parse(source)
        tests = [n.name for n in ast.walk(tree)
                 if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
        assert Counter(tests) == Counter(before["tests"]), (path, "состав тестов изменён")
        # Нормальная форма AST не зависит от пробелов/кавычек/номеров строк.
        # Усиление через conjunction сохраняет прежний предикат поддеревом.
        current = Counter()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                current[ast.dump(node.test, include_attributes=False)] += 1
                if isinstance(node.test, ast.BoolOp) and isinstance(node.test.op, ast.And):
                    current.update(ast.dump(n, include_attributes=False) for n in node.test.values)
        assert not Counter(before["asserts"]) - current, (path, "утверждения утрачены/изменены", Counter(before["asserts"]) - current)
        code_trees = [tree]
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "FAKE_DOCKER" for t in node.targets):
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    fake = node.value.value
                    for name in ("STATE", "SLEEP", "VALUED"):
                        fake = fake.replace("@" + name + "@", "placeholder_" + name)
                    code_trees.append(ast.parse(fake))
        for parsed in code_trees:
            assert not any(isinstance(n, ast.Constant) and n.value == 1.25
                           for n in ast.walk(parsed)), (path, "задержка воспроизведения в постоянном коде")
