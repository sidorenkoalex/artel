"""Сведения выбранного CLI в реальном журнале попытки.

Группа: долгоживущий
Красен до реализации: нет executor_journal_fields, cli_version_label и provider_cli_version; события не содержат сведения своего CLI.
"""
import importlib
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from orchestrator import runner
from orchestrator import agent_log, checkpoint, config, models, providers, roles, spend, store
from tests.sandbox import FakeProc


@pytest.mark.parametrize("provider,model,cli,version,expected", [
    ("codex", "gpt-6-astra", "codex", "0.155.1", "provider=codex, model=gpt-6-astra, cli=codex, cli_version=0.155.1"),
    ("codex", "gpt-6-other", "codex", "0.156.0", "provider=codex, model=gpt-6-other, cli=codex, cli_version=0.156.0"),
    ("claude", "claude-opus-5", "claude", "2.1.283", "provider=claude, model=claude-opus-5, cli=claude, cli_version=2.1.283"),
    ("claude", None, "claude", "недоступно: версия CLI", "provider=claude, model=дефолт CLI, cli=claude, cli_version=недоступно: версия CLI"),
])
def test_ac1_executor_fields_preserve_inputs(provider, model, cli, version, expected, monkeypatch):
    """Форматирование сохраняет выбор и не разрешает модель заново.

    Ловит мутацию: default вместо входного провайдера, чужая модель или выдуманная модель вместо None меняют точную строку.
    """
    assert hasattr(runner, "executor_journal_fields"), "поверхности AC-1 ещё нет"
    external = Mock(side_effect=AssertionError("форматирование вызвало внешнюю программу"))
    resolve = Mock(side_effect=AssertionError("форматирование заново выбирает модель"))
    monkeypatch.setattr(subprocess, "run", external)
    monkeypatch.setattr(subprocess, "Popen", external)
    monkeypatch.setattr(models, "resolve_task_role", resolve)
    assert runner.executor_journal_fields(provider, model, cli, version) == expected
    assert not external.called and not resolve.called


@pytest.mark.parametrize("rc,stdout,error,expected", [
    (0, "codex-cli 0.155.1\n", None, "0.155.1"),
    (0, "2.1.283 (Claude Code)\n", None, "2.1.283"),
    (0, " \t codex-cli 01.002.0003\n ", None, "01.002.0003"),
    (0, "004.05.006 (Claude Code)", None, "004.05.006"),
    (0, "", None, "недоступно: версия CLI"),
    (0, " \n\t", None, "недоступно: версия CLI"),
    (1, "codex-cli 0.155.1", None, "недоступно: версия CLI"),
    (None, "2.1.283 (Claude Code)", None, "недоступно: версия CLI"),
    (0, "codex-cli 0.155.1", "diagnostic-secret", "недоступно: версия CLI"),
    (0, "ошибка подключения к 127.0.0.1", None, "недоступно: версия CLI"),
    (0, "wrapper 1.2.3 + codex-cli 0.155.1", None, "недоступно: версия CLI"),
    (0, "warning: codex-cli 0.155.1", None, "недоступно: версия CLI"),
    (0, "codex-cli 0.155.1 diagnostic-secret", None, "недоступно: версия CLI"),
    (0, "codex-cli 0.155.1\ncodex-cli 0.156.0", None, "недоступно: версия CLI"),
    (0, "2.1.283 (Claude Code)\ndiagnostic-secret", None, "недоступно: версия CLI"),
    (0, "0.155.1", None, "недоступно: версия CLI"),
    (0, "other-cli 0.155.1", None, "недоступно: версия CLI"),
    (0, "codex-cli 0.155", None, "недоступно: версия CLI"),
    (0, "codex-cli 0.155.1.2", None, "недоступно: версия CLI"),
    (0, "codex-cli 0..1", None, "недоступно: версия CLI"),
    (0, "codex-cli ０.155.1", None, "недоступно: версия CLI"),
    (0, "codex-cli\t0.155.1", None, "недоступно: версия CLI"),
    (0, "codex-cli  0.155.1", None, "недоступно: версия CLI"),
    (0, "2.1.283 (Claude code)", None, "недоступно: версия CLI"),
])
def test_ac2_complete_cli_reply(rc, stdout, error, expected):
    """Полный ответ двух CLI отличим от фрагмента версии и диагностики.

    Ловит мутацию: поиск первой тройки принимает IP, wrapper или хвост; int-нормализация теряет ведущие нули; ошибка с хорошим stdout ошибочно становится успехом.
    """
    assert hasattr(agent_log, "cli_version_label"), "поверхности AC-2 ещё нет"
    assert agent_log.cli_version_label(rc, stdout, error) == expected


@pytest.mark.parametrize("sequence,legacy", [
    (["codex", "claude", "codex"], False),
    (["claude", "codex", "claude"], False),
    (["codex", "claude", "codex"], True),
])
def test_ac2_provider_command_and_separate_cache(sequence, legacy, monkeypatch):
    """Два CLI чередуются в одном процессе, включая заполненный legacy-кэш.

    Ловит мутацию: общий кэш отдаёт чужую версию, отсутствие кэша повторяет опрос, литерал команды игнорирует cli_tool, отсутствие timeout оставляет опрос без предела.
    """
    assert hasattr(agent_log, "provider_cli_version"), "получения версии ещё нет"
    importlib.reload(agent_log)
    calls = []
    commands = {"codex": ("fixture-codex", "version"), "claude": ("fixture-claude", "version")}
    for name in ("codex", "claude"):
        tool = providers.CliTool(name, (0, 0, 0), commands[name])
        monkeypatch.setattr(providers.get(name), "cli_tool", Mock(return_value=tool))

    def query(cmd, **kwargs):
        calls.append((tuple(cmd), kwargs))
        outputs = {commands["codex"]: "codex-cli 0.155.1\n", commands["claude"]: "2.1.283 (Claude Code)\n",
                   ("claude", "--version"): "2.1.283 (Claude Code)\n", ("git", "--version"): "git version 2.49.0"}
        return subprocess.CompletedProcess(cmd, 0, outputs.get(tuple(cmd), "unexpected command"), "stderr-secret")

    monkeypatch.setattr(subprocess, "run", query)
    if legacy:
        agent_log.environment_fingerprint()
    before = len(calls)
    expected = {"codex": "0.155.1", "claude": "2.1.283"}
    for name in sequence:
        assert agent_log.provider_cli_version(name) == expected[name]
    recent = calls[before:]
    assert all(cmd in commands.values() for cmd, _ in recent), recent
    assert sum(cmd == commands["codex"] for cmd, _ in recent) == 1
    assert sum(cmd == commands["claude"] for cmd, _ in recent) <= 1
    if not legacy:
        assert len(recent) == 2
    for _, kwargs in recent:
        assert 0 < kwargs.get("timeout", 0) <= 10
    importlib.reload(agent_log)


@pytest.mark.parametrize("provider,kind,stdout,stderr,rc,expected", [
    ("codex", "result", "2.1.283 (Claude Code)", "", 0, "недоступно: версия CLI"),
    ("claude", "result", "2.1.283 (Claude Code)", "", 0, "2.1.283"),
    ("codex", "result", "codex-cli 0.155.1", "", 0, "0.155.1"),
    ("codex", "result", "", "codex-cli 0.155.1", 0, "недоступно: версия CLI"),
    ("codex", "result", "codex-cli 0.155.1", "stderr-secret", 1, "недоступно: версия CLI"),
    ("codex", "result", "warning-secret codex-cli 0.155.1", "", 0, "недоступно: версия CLI"),
    ("codex", "oserror", "", "", 0, "недоступно: версия CLI"),
    ("claude", "missing", "", "", 0, "недоступно: версия CLI"),
    ("codex", "timeout", "", "", 0, "недоступно: версия CLI"),
])
def test_ac2_own_tool_and_safe_failure(provider, kind, stdout, stderr, rc, expected, monkeypatch, capsys):
    """Чужой штатный ответ, stderr и ошибки не становятся собственной версией.

    Ловит мутацию: ответ Claude принимается за Codex; stderr заменяет пустой stdout; исключение раскрывает секрет или пробрасывается; сбой не кэшируется.
    """
    assert hasattr(agent_log, "provider_cli_version"), "получения версии ещё нет"
    importlib.reload(agent_log)
    command = ("isolated-version-tool", "--inspect")  # отличается от обоих штатных CLI
    monkeypatch.setattr(providers.get(provider), "cli_tool", Mock(return_value=providers.CliTool(provider, (0, 0, 0), command)))
    errors = {"oserror": OSError("exception-secret"), "missing": FileNotFoundError("exception-secret"),
              "timeout": subprocess.TimeoutExpired(command, 1, output="exception-secret", stderr="stderr-secret")}
    probe = Mock(side_effect=errors.get(kind), return_value=subprocess.CompletedProcess(command, rc, stdout, stderr))
    monkeypatch.setattr(subprocess, "run", probe)
    assert agent_log.provider_cli_version(provider) == expected
    assert agent_log.provider_cli_version(provider) == expected
    assert probe.call_count == 1
    assert tuple(probe.call_args.args[0]) == command
    assert 0 < probe.call_args.kwargs.get("timeout", 0) <= 10
    captured = capsys.readouterr()
    assert "secret" not in captured.out + captured.err
    importlib.reload(agent_log)


@pytest.fixture
def journal_attempt(tmp_root, monkeypatch):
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
                          timeout_codex=timeout_codex, launched=launched)
    conn.close()
    importlib.reload(agent_log)


@pytest.mark.parametrize("from_set,provider,model,source,version", [
    (True, "codex", "gpt-6-astra", "набор задачи fixture-set", "0.155.1"),
    (False, "claude", "claude-opus-5", "role_models", "2.1.283"),
])
def test_ac3_real_attempt_records_selected_executor(journal_attempt, monkeypatch, from_set, provider, model, source, version):
    """Связка run_agent_once — запуск — БД сохраняет поля обоих событий.

    Ловит мутацию: сведения берутся от роли вместо набора или добавляются только в started; пропадают источник, попытка, rc, стоимость либо токены.
    """
    assert hasattr(runner, "executor_journal_fields"), "поверхности AC-1 ещё нет"
    s = journal_attempt
    s.selected.update(provider=provider, model=model, source=source, from_set=from_set)
    monkeypatch.setattr(roles, "provider", lambda role: "claude")
    if from_set:
        store.update_task(s.conn, s.task, model_set="fixture-set", model_set_members='{"developer": "gpt-6-astra"}')
    outcome = runner.run_agent_once(s.conn, s.task, "developer", "prompt-secret", 1, project=config.DEFAULT_TARGET)
    assert outcome[0] == "ok", outcome
    assert len(s.launched) == 1
    argv, at_spawn = s.launched[0]
    assert Path(argv[0]).name == provider
    assert any(flag in ("-m", "--model") and value == model for flag, value in zip(argv, argv[1:]))
    assert len([r for r in at_spawn if r["action"] == "agent run started"]) == 1
    assert not any(r["action"] == "agent run finished" for r in at_spawn)
    rows = store.task_steps(s.conn, s.task)
    starts = [r for r in rows if r["action"] == "agent run started"]
    finishes = [r for r in rows if r["action"] == "agent run finished"]
    assert len(starts) == len(finishes) == 1
    expected = runner.executor_journal_fields(provider, model, provider, version)
    for row in starts + finishes:
        assert expected in row["detail"]
        assert f"попытка 1/{config.AGENT_ATTEMPTS}" in row["detail"]
        assert "python=" in row["detail"] and "git=" in row["detail"]
        assert "пульта" in row["detail"]
    assert f"источник модели: {source}" in starts[0]["detail"]
    assert "лог: " in starts[0]["detail"] and ", промпт: " in starts[0]["detail"]
    assert "rc=0" in finishes[0]["detail"]
    assert "стоимость $1.2500" in finishes[0]["detail"]
    assert "токенов 17" in finishes[0]["detail"]


def test_ac4_role_provider_sequence_with_unavailable_codex(journal_attempt):
    """Связка выбор роли — запуск — БД переживает таймаут версии Codex.

    Ловит мутацию: default вместо роли меняет provider/cli в любом событии; legacy-версия Claude заменяет недоступность Codex; повтор finish/попытки заново опрашивает CLI или пишет секрет.
    """
    assert hasattr(runner, "executor_journal_fields"), "поверхности AC-1 ещё нет"
    s = journal_attempt
    s.timeout_codex.append(True)
    agent_log.environment_fingerprint()  # разрешённый заполненный legacy-кэш Claude
    s.queries.clear()
    # Различные модели и возвращение к первому инструменту обнаруживают смешение.
    for number, provider, model, version in [(1, "codex", "gpt-6-astra", "недоступно: версия CLI"),
                                            (2, "claude", "claude-opus-5", "2.1.283"),
                                            (3, "codex", "gpt-6-other", "недоступно: версия CLI")]:
        s.selected.update(provider=provider, model=model, from_set=False)
        before = len(s.queries)
        rows_before = len(store.task_steps(s.conn, s.task))
        outcome = runner.run_agent_once(s.conn, s.task, "developer", "prompt-secret", 1, project=config.DEFAULT_TARGET)
        assert outcome[0] == "ok", outcome
        argv, at_spawn = s.launched[-1]
        assert Path(argv[0]).name == provider
        assert any(flag in ("-m", "--model") and value == model for flag, value in zip(argv, argv[1:]))
        assert providers.default().name == "claude"
        assert providers.for_role("developer").name == provider
        rows = store.task_steps(s.conn, s.task)[rows_before:]
        expected = runner.executor_journal_fields(provider, model, provider, version)
        for action in ("agent run started", "agent run finished"):
            matched = [r for r in rows if r["action"] == action]
            assert len(matched) == 1
            assert expected in matched[0]["detail"]
        assert "secret" not in "\n".join(r["detail"] for r in rows)
        assert all(cmd in [(provider, "--version"), ("git", "--version")] for cmd, _ in s.queries[before:])
    assert len(s.launched) == 3
    assert sum(cmd == ("codex", "--version") for cmd, _ in s.queries) == 1
    assert sum(cmd == ("claude", "--version") for cmd, _ in s.queries) <= 1
