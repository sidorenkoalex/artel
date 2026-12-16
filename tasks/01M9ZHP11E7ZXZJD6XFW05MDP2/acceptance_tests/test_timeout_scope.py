"""Разовая проверка области секундной подмены и утверждений о пределе.

Группа: разовый
Красен до реализации: общая подмена даёт 1 с в silent и положительных контролях; нет проверки восстановления и «за 1 с».
"""
import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _probe import isolated, run_case, require_success, require_rejected, test_node as subject_node


@pytest.mark.parametrize("condition, expected", [
    ("silent", "Docker не отвечает"), ("hang", "Docker не отвечает"),
    ("no_image", "alpine:3"), ("ci", "CI"),
])
def test_ac1_timeout_scope_and_required_assertions(tmp_path, condition, expected):
    """Причина и контроль наблюдаются при разных пределах только для hang.

    Ловит мутацию: общий предел 1 с или контекст до конца контроля меняет
    наблюдаемые пределы; удалённое утверждение восстановления видно в AST,
    причина без «за 1 с» обязана отвергаться исходным тестом.
    """
    with isolated(tmp_path) as (module, root):
        result = run_case(module, root, condition, expected)
        require_success(result)
        assert [event["limit"] for event in result["events"]] == (
            [1, 10] if condition == "hang" else [10, 10])
        if condition == "hang":
            assert "за 1 с" in result["events"][0]["reason"]
            require_rejected(run_case(module, root, condition, expected,
                                      mutation="short_reason"), "short_reason")
    node = subject_node()
    probes = sorted(n.lineno for n in ast.walk(node) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name) and n.func.id == "docker_skip_reason")
    checks = []
    for item in ast.walk(node):
        if isinstance(item, ast.Assert):
            for comparison in ast.walk(item.test):
                if isinstance(comparison, ast.Compare) and len(comparison.ops) == 1:
                    operands = [comparison.left, *comparison.comparators]
                    if (isinstance(comparison.ops[0], ast.Eq)
                            and any(isinstance(v, ast.Name) and v.id == "PROBE_TIMEOUT_SEC" for v in operands)
                            and any(isinstance(v, ast.Constant) and v.value == 10 for v in operands)):
                        checks.append(item.lineno)
    assert any(line < min(probes) for line in checks), "нет исходной проверки 10 с"
    assert any(min(probes) < line < max(probes) for line in checks), "нет проверки восстановления до контроля"
    contexts = [n for n in ast.walk(node) if isinstance(n, ast.With)
                and any(isinstance(i.context_expr, ast.Call)
                        and isinstance(i.context_expr.func, ast.Attribute)
                        and i.context_expr.func.attr == "context" for i in n.items)]
    assert any(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                   and n.func.id == "docker_skip_reason" for n in ast.walk(ctx))
               and any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                       and n.func.attr == "setattr"
                       and any(isinstance(a, ast.Constant) and a.value == "PROBE_TIMEOUT_SEC" for a in n.args)
                       and any(isinstance(a, ast.Constant) and a.value == 1 for a in n.args)
                       for n in ast.walk(ctx)) for ctx in contexts), "нет подмены и пробы внутри monkeypatch.context()"
