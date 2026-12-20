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
def test_ac10_real_source_rejects_independent_address_and_generation(tmp_root, attack, capfd):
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
    with capfd.disabled():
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


@pytest.mark.parametrize("case", ["window", "term_exit", "no_roles"])
def test_ac10_creation_window_and_finished_lifecycle(tmp_root, case, capfd):
    """Прерывание до lease не теряет созданную роль, штатный выход без роли успешен.

    Ловит мутацию: поздняя регистрация теряет группу в окне публикации;
    пустая после TERM группа получает лишний KILL, плановый kill объявлен обрывом.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "нового протокола ещё нет"
    from orchestrator import canary_interruption as subject
    tmp_root.use_role_map()
    with capfd.disabled():
        result = source_probe(tmp_root, case)
    assert result["neighbour_alive"] and result["role_stopped"]
    assert result["decision"] == {"remove": True, "reason": "confirmed"}
    if case == "window":
        assert any(event["event"] == "before_publication" and not event["lease_present"] for event in result["events"])
        assert not any(event["event"] == "publication_allowed" for event in result["events"])
    elif case == "term_exit":
        signals = [event["signum"] for event in result["events"] if event["event"] == "signal_attempt"]
        assert signal.SIGTERM in signals and signal.SIGKILL not in signals
    else:
        expected = subject.exit_decision("normal", None, True)
        assert expected["exit_code"] == 0 and expected["interrupted"] is False
        assert any(event["event"] == "driver_returned" and event["result"] == expected["exit_code"] for event in result["events"])


@pytest.mark.parametrize("case,amount", [("own_snapshot", 3.75), ("foreign_snapshot", None)])
def test_ac10_failed_final_read_uses_only_snapshot_of_this_attempt(real_git, monkeypatch, case, amount, capfd):
    """Финальный SQL-read запрещён после TERM; внешний итог сохраняет свой снимок или неизвестность.

    Ловит мутацию: исключение чтения обнуляет расходы, либо чужой attempt_id
    на входе рабочего правила проходит в итог. Подменяется вход снимка,
    возвращаемое решение и писатель остаются настоящими.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "нового протокола ещё нет"
    from orchestrator import canary_interruption as subject, store
    from tests.test_canary_interruption import CanaryScenario
    import _source_driver

    assert callable(getattr(store, "finalize_canary_run", None)), "операции записи ещё нет"
    scenario = CanaryScenario(real_git, monkeypatch)
    scenario.driver_script_path = Path(_source_driver.__file__)
    scenario.driver_settings = {"attack": case}
    try:
        outcome = scenario.run(signal.SIGTERM, True)
        assert outcome["code"] == subject.exit_decision("external_interrupt", signal.SIGTERM, False)["exit_code"]
        events = scenario.workers[0]["events"]
        assert any(event["event"] == "final_read_denied" for event in events), "нет отказа реального источника после остановки"
        samples = [event for event in events if event["event"] == "expense_result" and event["final"] and not event["final"]["read_ok"]]
        assert samples, "рабочий путь не передал ошибку финального чтения"
        sample = samples[-1]
        assert sample["incoming"]["spent_usd"] == 3.75 and sample["incoming"]["read_ok"] is True
        assert sample["incoming"]["identity"] == sample["identity"]
        if case == "foreign_snapshot":
            assert sample["selected"]["identity"]["attempt_id"] != sample["identity"]["attempt_id"]
        assert sample["result"]["known_usd"] == amount and sample["result"]["complete"] is False
        assert len(outcome["rows"]) == 1
        result = subject.history_view(outcome["rows"])
        assert (result["known_usd"], result["complete"]) == (amount, False)
        assert result["rows"][0]["task_id"] == "01HF7YAT000000000000000001"
        assert outcome["neighbour_alive"]
    finally:
        with capfd.disabled():
            scenario.close()


def test_ac10_old_driver_and_ordinary_spawn_keep_their_boundaries(tmp_root, monkeypatch, capsys):
    """Молчащий старый ведущий не разрешает уборку, обычный spawn не входит в новый протокол.

    Ловит мутацию: exit 0 старого ведущего превращается в never_started;
    глобальное подключение canary-контекста меняет обычный запуск/посылает сигнал.
    """
    assert importlib.util.find_spec("orchestrator.canary_interruption") is not None, "нового протокола ещё нет"
    from orchestrator import canary_interruption as subject, runner
    from unittest import mock
    for key in ("ARTEL_CANARY_RUN_ID", "ARTEL_CANARY_CLONE", "ARTEL_CANARY_ORIGIN", "ARTEL_CANARY_CLEANUP_FD"):
        monkeypatch.delenv(key, raising=False)
    clone, origin = tmp_root.root / "old-clone", tmp_root.root / "old-origin"
    clone.mkdir()
    origin.mkdir()
    run = canary._CleanupRun(clone, origin, tmp_root.root)
    processes = []
    try:
        env = dict(os.environ)
        with run.channel(env) as options:
            old = subprocess.Popen([sys.executable, "-c", "print('old-ready',flush=True)"], env=env,
                                   stdout=subprocess.PIPE, start_new_session=True, **options)
            processes.append(old)
            run.run["process_state"] = "started"
            output, _ = old.communicate(timeout=10)
            assert output == b"old-ready\n" and old.returncode == 0
        with mock.patch.object(subject, "send_group_signal", wraps=subject.send_group_signal) as sends:
            run.cleanup()
            assert not sends.mock_calls
        assert canary.cleanup_decision(run.run, run.confirmation) == {"remove": False, "reason": "unconfirmed"}
        assert clone.exists() and origin.exists()
        assert "unconfirmed" in capsys.readouterr().out
        with mock.patch.object(subject, "ownership_evidence", wraps=subject.ownership_evidence) as source:
            proc = runner.spawn_agent([sys.executable, "-c", "import os; print(os.getpid()==os.getpgrp(),flush=True); raise SystemExit(7)"], stdout=subprocess.PIPE)
            processes.append(proc)
            output, _ = proc.communicate(timeout=10)
            assert proc.returncode == 7 and output == b"True\n"
            assert not source.mock_calls
    finally:
        for proc in processes:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=10)
