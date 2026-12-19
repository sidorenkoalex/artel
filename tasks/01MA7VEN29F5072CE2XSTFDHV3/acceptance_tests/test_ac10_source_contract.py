"""Живой источник принадлежности на производственном пути нового ведущего.

Группа: разовый
Красен до реализации: отсутствует canary_interruption с источниками ANSWER-1 и связкой остановки роли.
"""

import contextlib
import copy
import importlib.util
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys

import pytest

from orchestrator import canary, config
from tests.sandbox import ALL_CONFIG_ATTRS
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _source_driver import read_message, write_message


from _source_probe import source_probe


@pytest.mark.parametrize("attack", ["neighbour", "generation", "late_generation", "control"])
def test_ac10_real_source_rejects_independent_address_and_generation(tmp_root, attack):
    """Своя созданная A остаётся зарегистрированной при подаче адреса B или иной жизни.

    Ловит мутацию: производственный источник доверяет доступности PGID;
    наблюдатель видит запрещённую попытку TERM/KILL, либо пара удаляется
    при unconfirmed. Положительный контроль отвергает безусловный запрет.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "нового протокола ещё нет"
    from orchestrator import canary_interruption as subject

    for name in ("addressed_group_id", "observe_group", "send_group_signal"):
        assert callable(getattr(subject, name, None)), f"нет точки ANSWER-1: {name}"
    tmp_root.use_role_map()
    result = source_probe(tmp_root, attack)
    events = result["events"]
    addressed = [event for event in events if event["event"] == "addressed"
                 and event["created"]["group_id"] == result["role"]]
    assert addressed, "реальная регистрация A не прошла адресование"
    registration = copy.deepcopy(addressed[0]["created"])
    assert registration["identity"]["task_id"] == "01HF7YAT000000000000000001"
    assert registration["generation"]
    assert all(event["created"] == registration for event in addressed)
    observations = [event for event in events if event["event"] == "observed"]
    assert observations, "нижний наблюдатель не вызван"
    attempts = [event for event in events if event["event"] == "signal_attempt" and event["signum"] != 0]
    assert not any(event["group_id"] == result["neighbour"] for event in attempts)
    assert result["neighbour_alive"]
    assert any(event["event"] == "before_publication" and not event["lease_present"] for event in events)
    if attack == "neighbour":
        assert any(event["selected"] == result["neighbour"] for event in addressed)
        target = [event for event in observations if event["group_id"] == result["neighbour"]]
        assert target and all(event["actual"]["group_id"] == result["neighbour"]
                              and event["actual"]["group_state"] == "live"
                              and event["actual"] == event["selected"] for event in target)
        assert not attempts
    elif attack in ("generation", "late_generation"):
        phase = "late" if attack == "late_generation" else "initial"
        target = [event for event in observations if event["phase"] == phase
                  and event["group_id"] == result["role"]]
        assert target, "нет проверяемой фазы свежего наблюдения A"
        for event in target:
            assert event["actual"]["group_state"] == "live"
            assert event["actual"]["generation"] == registration["generation"]
            assert event["selected"]["generation"] and event["selected"]["generation"] != registration["generation"]
            assert {k: v for k, v in event["actual"].items() if k != "generation"} == {
                k: v for k, v in event["selected"].items() if k != "generation"}
        if attack == "late_generation":
            assert [(event["group_id"], event["signum"]) for event in attempts] == [(result["role"], signal.SIGTERM)]
            assert any(event["event"] == "descendant_term" for event in events)
        else:
            assert not attempts
    else:
        assert any(event["group_id"] == result["role"] and event["signum"] == signal.SIGTERM for event in attempts)
        assert result["decision"] == {"remove": True, "reason": "confirmed"}
        assert result["confirmation"]["role_state"] == "stopped"
        assert result["role_stopped"], "роль или её потомок ещё удерживают дескриптор жизни"
        assert result["after"] == {"clone": False, "origin": False}
    if attack != "control":
        assert result["decision"] == {"remove": False, "reason": "unconfirmed"}
        assert result["before"] == result["after"] == {"clone": True, "origin": True}
