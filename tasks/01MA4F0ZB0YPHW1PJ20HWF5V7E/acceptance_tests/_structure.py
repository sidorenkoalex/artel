"""Разовая сверка составных эталонов: разрешены только четыре выражения строк.

AST сохраняет все утверждения, импорты, циклы и подслучаи. Ожидания
вычисляются ограниченным интерпретатором строк, без исполнения кода тестов.
"""
import ast
import hashlib

P = "tests/test_01m551w0tfct2xrq71xfxjdkb9_profile_mission.py"
H = "tests/test_01m5aa5ts90rdj2afxb882wtpd_template_hints.py"
A = "tests/test_01m5enwtdd8np9smpfx3jn08j9_author_mission.py"
R = "tests/test_01m8w0w7zgmhs3bre00mxv9yxb_role_missions.py"
L = "tests/test_long_lived_manifest.py"
PREFIX_NODE = L + "::RolePromptTest::test_test_author_and_developer_missions_name_own_prefix"


def method(tree, class_name, name):
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name]
    assert len(classes) == 1, f"изменён класс {class_name}"
    methods = [n for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name == name]
    assert len(methods) == 1, f"изменён метод {class_name}.{name}"
    return methods[0]


def expectation_nodes(tree, path):
    if path == P:
        fn = method(tree, "Ac1ArtelMissionsUnchangedTest",
                    "test_ac1_artel_missions_keep_long_lived_paragraphs")
        loops = [n for n in ast.walk(fn) if isinstance(n, ast.For)
                 and isinstance(n.target, ast.Name) and n.target.id == "fragment"]
        assert len(loops) == 1 and isinstance(loops[0].iter, ast.Tuple)
        assert len(loops[0].iter.elts) == 3, "утрачены полный пункт 2а или пункт 5"
        return loops[0].iter.elts[:2]
    if path == H:
        fn = method(tree, "Ac13OldMissionTextsTest",
                    "test_ac13_missions_unchanged_for_artel_sled_and_pair")
        nodes = [n.body[0].value for n in ast.walk(fn) if isinstance(n, ast.If)
                 and isinstance(n.body[0], ast.Assign)
                 and isinstance(n.body[0].targets[0], ast.Name)
                 and n.body[0].targets[0].id == "point"]
        assert len(nodes) == 1, "изменена ветка point Артели"
        return nodes
    fn = method(tree, "MissionSandbox", "point_2a")
    branches = [n for n in fn.body if isinstance(n, ast.If)
                and isinstance(n.test, ast.Name) and n.test.id == "artel"]
    assert len(branches) == 1 and isinstance(branches[0].body[0], ast.Return)
    return [branches[0].body[0].value]


def skeleton_digest(source, path):
    tree = ast.parse(source)
    selected = expectation_nodes(tree, path)
    class Mask(ast.NodeTransformer):
        def visit(self, node):
            for index, selected_node in enumerate(selected):
                if node is selected_node:
                    return ast.Constant(value=f"allowed-point-{index}")
            return super().visit(node)
    return hashlib.sha256(ast.dump(Mask().visit(tree)).encode()).hexdigest()


def string_value(node, values):
    """Только литералы и подстановки входных данных; вызов реализации запрещён."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        assert node.id in values, f"эталон зависит от постороннего имени {node.id}"
        return values[node.id]
    if isinstance(node, ast.JoinedStr):
        return "".join(string_value(part, values) for part in node.values)
    if isinstance(node, ast.FormattedValue):
        assert node.conversion == -1 and node.format_spec is None
        return string_value(node.value, values)
    if isinstance(node, ast.Call):
        # Прежняя H использует task_ref(task_id), остальные — строки входа.
        assert isinstance(node.func, ast.Name) and node.func.id == "task_ref"
        assert len(node.args) == 1 and not node.keywords
        return "tasks/" + string_value(node.args[0], values)
    raise AssertionError(f"эталон перестал быть независимой строкой: {ast.dump(node)}")


def other_prompt_digest(source):
    """Неизменность остальных ролей; само тело поверхности держат AC-1/3."""
    tree = ast.parse(source)
    tree.body = [n for n in tree.body if not (
        isinstance(n, ast.FunctionDef) and n.name == "long_lived_author_note")]
    return hashlib.sha256(ast.dump(tree).encode()).hexdigest()
