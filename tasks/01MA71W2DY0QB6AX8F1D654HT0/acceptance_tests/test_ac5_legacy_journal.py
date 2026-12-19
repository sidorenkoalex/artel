"""Разовая сверка прежних контрактов журнала и их владельцев.

Группа: разовый
Зелёный с рождения: AC-5 сохраняет прежние читатели, матрицу событий и существующие проверки без нового постоянного дубля.
"""
import importlib
import os
import signal
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from orchestrator import runner
from orchestrator import (agent_log, checkpoint, config, explore_metric, models,
                          providers, report, retro, roles, spend, store, watch)
from tests.sandbox import FakeProc

@pytest.fixture
def legacy_attempt(tmp_root, monkeypatch):
    """Изолирует эффекты попытки; запись событий и выбор провайдера runner действуют."""
    importlib.reload(agent_log)
    conn = store.db()
    store.create_schema(conn)
    task = "T801"  # синтетическая задача: живой каталог документов не читается
    store.insert_task(conn, task, "CLI journal", "in_dev", "task/fixture", config.DEFAULT_TARGET, 25.0)
    docs = tmp_root.root / ".artel" / "projects" / config.DEFAULT_TARGET / "tasks" / task
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "PLAN.md").write_text("маркер обязательного артефакта", encoding="utf-8")
    monkeypatch.setattr(runner, "role_cwd", Mock(return_value=tmp_root.root))
    monkeypatch.setattr(runner, "role_env", Mock(return_value={"PROMPT_MARKER": "environment-secret"}))
    monkeypatch.setattr(runner, "RoleRequestExecutor", Mock())
    monkeypatch.setattr(runner, "declared_tool_path", lambda name: "/fixture/" + name)
    for name in ("main_copy_watch_start", "watch_main_copy", "commit_success_checkpoint", "commit_step_artifacts"):
        monkeypatch.setattr(checkpoint, name, Mock())
    pump = Mock(friction=0.25, cost={"usd": 1.25, "tokens": 17, "tokens_by_type": {}}, error=None)
    pump.join.return_value = True
    pump.is_alive.return_value = False
    monkeypatch.setattr(agent_log, "OutputPump", Mock(return_value=pump))
    monkeypatch.setattr(spend, "charge_step", Mock(return_value=", стоимость $1.2500, токенов 17"))
    monkeypatch.setattr(providers, "DEFAULT_PROVIDER", "claude")
    selected = {"provider": "claude", "model": "claude-opus-5", "source": "role_models", "from_set": False}
    monkeypatch.setattr(roles, "provider", lambda role: selected["provider"])

    def resolve(role, task):
        return SimpleNamespace(resolution=SimpleNamespace(model=selected["model"], provider=selected["provider"]),
                               source=selected["source"], from_set=selected["from_set"])

    monkeypatch.setattr(models, "resolve_task_role", resolve)
    queries = []
    timeout_codex = []

    def query(cmd, **kwargs):
        command = tuple(cmd)
        queries.append((command, kwargs))
        if command == ("codex", "--version") and timeout_codex:
            raise subprocess.TimeoutExpired(cmd, 1, output="exception-secret", stderr="stderr-secret")
        output = {("codex", "--version"): "codex-cli 0.155.1", ("claude", "--version"): "2.1.283 (Claude Code)",
                  ("git", "--version"): "git version 2.49.0"}.get(command, "")
        return subprocess.CompletedProcess(cmd, 0, output, "stderr-secret")

    monkeypatch.setattr(subprocess, "run", query)
    launched = []

    def spawn(cmd, **kwargs):
        launched.append((list(cmd), [dict(row) for row in store.task_steps(conn, task)]))
        return FakeProc([])

    monkeypatch.setattr(runner, "spawn_agent", spawn)
    yield SimpleNamespace(conn=conn, task=task, selected=selected, queries=queries,
                          timeout_codex=timeout_codex, launched=launched, docs=docs)
    conn.close()
    importlib.reload(agent_log)



@pytest.mark.parametrize("case,expected,actions", [
    ("early", "skipped", ["agent run SKIPPED"]),
    ("spawn", "skipped", ["agent run started", "agent run SKIPPED"]),
    ("rc", "failed", ["agent run started", "agent run FAILED"]),
    ("artifact", "failed", ["agent run started", "agent run FAILED"]),
    ("timeout", "timeout", ["agent run started", "agent run TIMEOUT"]),
    ("default_model", "ok", ["agent run started", "agent run finished"]),
])
def test_ac5_previous_event_conditions(legacy_attempt, monkeypatch, case, expected, actions):
    """Ранний пропуск, сбои и успех сохраняют старые границы попытки.

    Зелёный с рождения: условия появления started/finished и дефолт CLI уже реализованы; нулеаргументный дублёр отпечатка остаётся допустимым.
    """
    s = legacy_attempt
    monkeypatch.setattr(agent_log, "environment_fingerprint", lambda: "python=fixture, git=fixture, окружение пульта")
    for name in ("commit_abnormal_checkpoint", "commit_timeout_checkpoint"):
        monkeypatch.setattr(checkpoint, name, Mock())
    if case == "early":
        monkeypatch.setattr(runner, "role_env", Mock(side_effect=OSError("fixture preparation")))
    elif case == "spawn":
        monkeypatch.setattr(runner, "spawn_agent", Mock(side_effect=FileNotFoundError("fixture binary")))
    elif case == "rc":
        monkeypatch.setattr(runner, "spawn_agent", Mock(return_value=FakeProc([], returncode=3)))
    elif case == "artifact":
        (s.docs / "PLAN.md").unlink()
    elif case == "timeout":
        proc = Mock(stdout=FakeProc([]).stdout, pid=None)
        proc.wait.side_effect = [subprocess.TimeoutExpired("fixture-agent", 1), -9]
        monkeypatch.setattr(runner, "spawn_agent", Mock(return_value=proc))
    else:
        monkeypatch.setattr(models, "resolve_task_role", Mock(side_effect=models.ModelsError("no explicit model")))
    outcome = runner.run_agent_once(s.conn, s.task, "developer", "fixture prompt", 1, project=config.DEFAULT_TARGET)
    assert outcome[0] == expected, outcome
    events = [r for r in store.task_steps(s.conn, s.task) if r["action"].startswith("agent run ") and r["action"] != agent_log.FRICTION_JOURNAL_ACTION]
    assert [r["action"] for r in events] == actions
    if case == "default_model":
        assert "model=дефолт CLI" in events[0]["detail"]
        assert "--model" not in s.launched[0][0]


@pytest.mark.parametrize("extended", [False, True])
def test_ac5_old_and_extended_rows_remain_readable(tmp_root, monkeypatch, extended):
    """Читатели получают одинаковые деньги, токены, модель и границы из обеих форм.

    Зелёный с рождения: новые поля — добавочные; старые потребители уже читают именованные значения и закрывают попытку терминальным событием.
    """
    conn = store.db()
    store.create_schema(conn)
    task = "T802"
    store.insert_task(conn, task, "readers", "in_dev", "task/readers", config.DEFAULT_TARGET, 25.0)
    log = tmp_root.root / "reader.log"
    log.write_text("", encoding="utf-8")
    now = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(report, "_in_window", lambda ts: True)
    extra = ", provider=claude, model=claude-opus-5, cli=claude, cli_version=2.1.283" if extended else ""
    start = f"попытка 1/3, model=claude-opus-5, лог: {log}, промпт: fixture.prompt, окружение: python=fixture" + extra
    end = "rc=0, попытка 1/3, стоимость $1.2500, токенов 17" + extra
    # Две попытки различают склеивание границ читателями, одинаковые суммы — влияние довеска.
    for attempt in (1, 2):
        store.journal(conn, task, "test_author", "agent run started", start)
        assert watch._live_step_row(conn, task)["detail"] == start
        store.journal(conn, task, "test_author", "agent run finished", end)
        assert watch._live_step_row(conn, task) is None
    rows = [dict(row, ts="2026-12-19 11:00:00Z") for row in store.task_steps(conn, task)]
    costs = retro.actor_costs(rows)
    assert len(costs) == 1
    assert costs[0].usd == 2.5 and costs[0].total == 34
    assert retro.task_token_total(rows[:2]) == 17
    assert retro.task_token_total(rows) == 34
    assert spend.journal_model(start) == "claude-opus-5"
    reported = report._test_author_steps(rows)
    assert len(reported) == 2
    for step in reported:
        assert step["log"] == str(log)
        assert step["cost"] == 1.25 and step["tokens"] == 17
    explored = explore_metric._journal_steps(rows)
    assert len(explored) == 2
    assert all(step["log"] == str(log) for step in explored)
    summary = explore_metric.summarize(rows, now, 1, ["test_author"])
    assert summary["test_author"]["steps"] == 1  # один файл лога не учитывается дважды
    conn.close()


def test_ac5_existing_compatibility_owners(tmp_path):
    """Адресный прогон владельцев прежней регрессии без чтения их исходников.

    Зелёный с рождения: сохраняются legacy-API, приёмка, изоляция Claude, учёт и ретро; это разовое исполнение существующих проверок.
    """
    nodes = [
        "tests/test_agent_log.py::EnvironmentFingerprintTest",
        "tests/test_agent_log.py::CmdRunLoggingTest::test_environment_fingerprint_is_journaled_on_start_and_finish",
        "tests/test_agent_log.py::CmdRunLoggingTest::test_missing_git_during_fingerprint_does_not_change_the_step_outcome",
        "tests/test_agent_log.py::CmdRunLoggingTest::test_timeout_kills_process_and_journals",
        "tests/test_agent_failure_cli_isolation.py::CliIsolationTest",
        "tests/test_runner_role_model.py::ModelFlagJournalTest::test_run_started_journal_carries_the_model",
        "tests/test_runner_role_model.py::ModelFlagJournalTest::test_cost_line_names_the_provider_next_to_the_model",
        "tests/test_retro.py::ActorTokensTest::test_role_line_names_the_provider_and_model_of_its_own_steps",
        "tests/test_retro.py::ActorTokensTest::test_role_line_shows_total_tokens_and_every_price_kind",
        "tests/test_retro.py::ActorTokensTest::test_two_carriers_of_one_step_are_not_counted_twice",
        "tests/test_acceptance_tests_flow.py::AcceptanceRunTest::test_environment_fingerprint_lands_in_the_red_journal_entry",
        "tests/test_acceptance_tests_flow.py::AcceptanceRunTest::test_environment_fingerprint_lands_in_the_green_journal_entry",
    ]
    cmd = [sys.executable, "-m", "pytest", *nodes, "-p", "no:cacheprovider", "-p", "timeout", "-o", "timeout=120", "-q"]
    # Исторические проверки запускают опрос версии через PATH дочернего pytest.
    for name, version in (("claude", "2.1.283 (Claude Code)"), ("codex", "codex-cli 0.155.1")):
        tool = tmp_path / name
        tool.write_text(
            '#!/bin/sh\n[ "$#" = 1 ] && [ "$1" = --version ] || exit 2\n'
            f"echo '{version}'\n", encoding="utf-8")
        tool.chmod(0o700)
    env = os.environ.copy()
    env["PATH"] = os.pathsep.join((str(tmp_path), env.get("PATH", os.defpath)))
    proc = subprocess.Popen(cmd, cwd=config.ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, start_new_session=True)
    try:
        output, _ = proc.communicate(timeout=100)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        output, _ = proc.communicate(timeout=5)
        pytest.fail("адресный прогон превысил 100 секунд: " + output)
    assert proc.returncode == 0, output
