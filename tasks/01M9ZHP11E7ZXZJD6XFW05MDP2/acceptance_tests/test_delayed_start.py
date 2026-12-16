"""Разовый опыт старта fake Docker за 1,3 с в изолированной копии.

Группа: разовый
Красен до реализации: секундный предел для no_image и положительных контролей превращает задержку старта в неверную причину пропуска.
"""
import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _probe import SOURCE, EXPECTED_CALLS, isolated, run_case, require_success, test_node as subject_node


@pytest.mark.parametrize("condition, expected", [
    ("silent", "Docker не отвечает"), ("hang", "Docker не отвечает"),
    ("no_image", "alpine:3"), ("ci", "CI"),
])
def test_ac4_delayed_fake_docker_keeps_each_reason_and_control(tmp_path, condition, expected):
    """Задержка больше 1 с и меньше 10 с различает штатную пробу и hang.

    Ловит мутацию: общая секундная подмена даёт таймаут вместо отсутствия
    образа или успешного контроля. Задержка существует только в копии.
    """
    original = SOURCE.read_bytes()
    with isolated(tmp_path, delay=True) as (module, root):
        result = run_case(module, root, condition, expected)
        require_success(result)
        first = result["events"][0]
        assert expected in first["reason"]
        assert [event["limit"] for event in result["events"]] == (
            [1, 10] if condition == "hang" else [10, 10])
        if condition == "hang":
            assert "за 1 с" in first["reason"]
        elif condition == "no_image":
            assert "нет в локальном кэше" in first["reason"]
            assert [row["argv"] for row in first["calls"]] == EXPECTED_CALLS
        elif condition == "ci":
            assert first["calls"] == []
    assert SOURCE.read_bytes() == original
    node = subject_node()
    assert not any(isinstance(n, ast.Constant) and n.value == 1.3 for n in ast.walk(node)), "задержка осталась в постоянном тесте"
    assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                   and n.func.attr == "sleep" for n in ast.walk(node)), "постоянная пауза в тесте"
