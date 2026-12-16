"""Сохранность четырёх вариантов и существующих утверждений.

Группа: разовый
Зелёный с рождения: AC-3 сохраняет имеющиеся параметры, причину, изоляцию и положительный контроль.
"""
import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _probe import NAME, PAIRS, isolated, run_case, require_success, require_rejected, test_node as subject_node


@pytest.mark.parametrize("condition, expected", [
    ("silent", "Docker не отвечает"), ("hang", "Docker не отвечает"),
    ("no_image", "alpine:3"), ("ci", "CI"),
])
def test_ac3_preserves_parameters_and_checks(tmp_path, condition, expected):
    """Все исходные случаи исполняют причину и успешный контроль без повторов.

    Ловит мутацию: удалённая проверка принимает пустую/неверную причину,
    ложный контроль, чужой DOCKER_CONFIG или вызов Docker при CI.
    """
    with isolated(tmp_path) as (module, root):
        fn = getattr(module, NAME)
        marks = getattr(fn, "pytestmark", [])
        params = [mark for mark in marks if mark.name == "parametrize"]
        assert len(params) == 1
        assert params[0].args[0].replace(" ", "") == "condition,expected"
        assert list(params[0].args[1]) == PAIRS
        assert not any(mark.name in {"skip", "skipif", "xfail", "flaky", "repeat"} for mark in marks)
        result = run_case(module, root, condition, expected)
        require_success(result)
        reason = result["events"][0]["reason"]
        assert reason and expected in reason
        rows = result["events"][0]["calls"]
        if condition == "ci":
            assert rows == []
        for row in rows:
            assert row["env"].get("DOCKER_CONFIG")
            assert not row["env"]["DOCKER_CONFIG"].startswith(row["env"].get("HOME", "\0"))
        bad_initial = run_case(module, root, condition, expected, initial=11)
        assert bad_initial["error"] is not None and not bad_initial["events"], "исходная проверка 10 с потеряна"
        for mutation in ["empty_reason", "wrong_reason", "false_control"]:
            require_rejected(run_case(module, root, condition, expected, mutation=mutation), mutation)
        log_mutations = ["ci_called"] if condition == "ci" else ["empty_config", "home_config"]
        for mutation in log_mutations:
            require_rejected(run_case(module, root, condition, expected, mutation=mutation), mutation)
    node = subject_node()
    assert not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                   and n.func.attr in {"skip", "xfail"} for n in ast.walk(node))
