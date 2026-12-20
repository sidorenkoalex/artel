"""Новый ведущий получает окончательное подтверждение по собственному каналу.

Группа: разовый
Красен до реализации: новый ведущий ещё не формирует подтверждение остановки и доказанного отсутствия ролей.
"""
import importlib.util
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _source_probe import source_probe


@pytest.mark.parametrize("case", ["control", "no_roles", "foreign_source", "foreign_run", "foreign_clone", "foreign_origin"])
def test_ac7_real_driver_confirms_closed_role_lifecycle(tmp_root, case, capfd):
    """Роль остановлена либо реально не создавалась; одного кода выхода недостаточно.

    Ловит мутацию: ведущий не передаёт окончательное подтверждение, либо
    пустой lease принимается за отсутствие запуска живой роли.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "нового протокола ещё нет"
    tmp_root.use_role_map()
    with capfd.disabled():
        result = source_probe(tmp_root, case)
    if case.startswith("foreign_"):
        assert result["role_stopped"] and result["neighbour_alive"]
        assert result["relayed_message"]["role_state"] == "stopped"
        for key in ("run_id", "clone", "origin"):
            assert result["relayed_message"][key] == result["run"][key]
        assert result["decision"] == {"remove": False, "reason": "unconfirmed"}
        assert result["before"] == result["after"] == {"clone": True, "origin": True}
        return
    assert result["decision"] == {"remove": True, "reason": "confirmed"}
    confirmation = result["confirmation"]
    assert confirmation["final"] is True
    assert confirmation["role_state"] == ("never_started" if case == "no_roles" else "stopped")
    for key in ("run_id", "clone", "origin"):
        assert confirmation[key] == result["run"][key]
    assert confirmation["source_run_id"] == result["run"]["run_id"]
    assert result["role_stopped"] and result["neighbour_alive"]
    assert result["after"] == {"clone": False, "origin": False}
    if case == "no_roles":
        assert not any(item["event"] == "role_ready" for item in result["events"])
        assert any(item["event"] == "driver_returned" and item["result"] == 0 for item in result["events"])
