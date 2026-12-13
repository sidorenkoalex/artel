"""Разовая сверка прежних веток проверки входа и подключения предполёта.

Группа: разовый
Зелёный с рождения: AC-3 и AC-4 сохраняют исходы, сокрытие потоков, один вызов и остановку до агента.
Ожидания сообщений AC-3 сверены с preflight.py базы ветки; рецепт здесь
зафиксирован литералом, чтобы изменение константы реализации не меняло оракул.
"""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest import mock
import subprocess

import pytest

from orchestrator import doctor, runner
from orchestrator.doctor import preflight


RECIPE = (
    "два однократных шага Оператора: (1) указать дому роли связку ключей "
    "— `security default-keychain -d user -s <путь связки>` с HOME "
    "курируемого дома роли, иначе вход не сохранится; (2) войти — "
    "`codex login` с тем же HOME/CODEX_HOME. Остаток лимита подписки эта "
    "строка не доказывает"
)


@contextmanager
def cli_reply(code, stdout, stderr, error=None):
    """Подмена сборки команды, окружения и исполнения без живого CLI."""
    provider = mock.Mock()
    provider.login_status_command.return_value = ["codex", "login", "status"]
    provider.environment.return_value = {"CODEX_HOME": "/role-home/.codex", "HOME": "/role-home"}
    with mock.patch.object(doctor.providers, "get", return_value=provider), \
            mock.patch.object(doctor.subprocess, "run", side_effect=error,
                              return_value=SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)) as run:
        yield run


@pytest.mark.parametrize("code,stdout,stderr,error_kind", [
    (0, "Not logged in", "", None),
    (0, "Logged in using an API key", "", None),
    (0, "", "", None),
    (0, "Logged in using ChatGPT", "", None),
    (0, "", "Logged in using ChatGPT", None),
    (1, "Logged in using ChatGPT", "", None),
    (42, "", "other failure", None),
    (126, "", "env: node: No such file or directory", None),
    (None, "", "", "timeout"),
    (None, "", "", "oserror"),
])
def test_ac3_legacy_outcomes_and_diagnostics(code, stdout, stderr, error_kind):
    """Прежние ответы и исключения возвращают прежние кортежи Check.

    Ловит мутацию: новая ветка 127 захватывает 126/прочие коды;
    нулевой код без ChatGPT становится ok; подтверждение читают из одного
    потока; исключение выходит наружу вместо прежней диагностики.
    """
    role = "reviewer"
    error = None
    if error_kind == "timeout":
        error = subprocess.TimeoutExpired("codex", 1)
        expected = (f"роль {role}: `codex login status` не ответил за "
                    f"{doctor.codex_provider.LOGIN_STATUS_TIMEOUT_SEC} с — {RECIPE}")
    elif error_kind == "oserror":
        error = OSError("test execution failure")
        expected = f"роль {role}: `codex login status` не запустился ({error}) — {RECIPE}"
    elif code != 0:
        expected = (f"роль {role}: `codex login status` ответил кодом "
                    f"{code} (вывод CLI не печатается) — {RECIPE}")
    elif "Logged in using ChatGPT" in (stdout, stderr):
        expected = (f"роль {role}: вход ChatGPT подтверждён для курируемого дома "
                    "/role-home/.codex (остаток лимита подписки не проверяется)")
    else:
        expected = (f"роль {role}: код выхода 0, но вход ChatGPT не подтверждён — "
                    f"дом роли либо не вошёл, либо вошёл ключом API (вывод CLI не "
                    f"печатается). {RECIPE}")
    with cli_reply(code, stdout, stderr, error):
        check = preflight.check_codex_chatgpt_auth(role)
    expected_status = "ok" if code == 0 and "Logged in using ChatGPT" in (stdout, stderr) else "fail"
    assert tuple(check) == ("codex-chatgpt-auth", expected_status, expected)


@pytest.mark.parametrize("code,stdout,stderr,error_kind", [
    (127, "", "env: node: No such file or directory", None),
    (127, "", "", None),
    (0, "Not logged in", "", None),
    (0, "Logged in using an API key", "", None),
    (0, "Logged in using ChatGPT", "", None),
    (0, "", "Logged in using ChatGPT", None),
    (1, "Logged in using ChatGPT", "", None),
    (42, "", "other failure", None),
    (126, "", "env: node: No such file or directory", None),
    (None, "", "", "timeout"),
    (None, "", "", "oserror"),
])
def test_ac4_streams_are_hidden_and_cli_runs_once(code, stdout, stderr, error_kind):
    """Оба потока несут разные секретные маркеры, наружу уходит лишь диагноз.

    Ловит мутацию: сырой stdout/stderr добавлен к detail либо повторён
    login status после отказа; проверяется каждый вызов subprocess.run.
    """
    stdout_secret = "SECRET_STDOUT_7d2c"
    stderr_secret = "SECRET_STDERR_8e3b"
    stdout = stdout + "\n" + stdout_secret
    stderr = stderr + "\n" + stderr_secret
    error = None
    if error_kind == "timeout":
        error = subprocess.TimeoutExpired("codex", 1, output=stdout, stderr=stderr)
    elif error_kind == "oserror":
        error = OSError("test execution failure")
    with cli_reply(code, stdout, stderr, error) as run:
        check = preflight.check_codex_chatgpt_auth("analyst")
    assert stdout_secret not in check.detail
    assert stderr_secret not in check.detail
    assert stdout not in check.detail
    assert stderr not in check.detail
    assert run.call_count == 1
    assert run.call_args.args[0] == ["codex", "login", "status"]


def test_ac4_failed_analyst_preflight_stops_before_agent(tmp_path, capsys):
    """Отказ предполёта в spec_writing прерывает тело шага до агента.

    Ловит мутацию: fail перестал возвращать остановку; тогда вызывается
    следующая фаза (сверка целостности) либо попытка агента. БД, проект,
    workspace и провайдер заменены дублёрами; реальный репозиторий не нужен.
    """
    task = {"id": "T123", "state": "spec_writing", "branch": "task/test",
            "epic_id": None, "start_after": None, "paused": 0}
    failure = doctor.Check("codex-chatgpt-auth", "fail", "роль analyst: сбой исполнения 127")
    conn = mock.Mock()
    with mock.patch.object(runner.pause, "is_paused", return_value=False), \
            mock.patch.object(runner, "wave_breaker_alerts_open", return_value=[]), \
            mock.patch.object(runner, "_step_project", return_value=("demo", {})), \
            mock.patch.object(runner, "_step_provider", return_value=mock.Mock()), \
            mock.patch.object(runner, "_step_set_name", return_value=None), \
            mock.patch.object(runner.workspace, "on_task_branch", return_value=True), \
            mock.patch.object(runner.workspace, "path", return_value=tmp_path), \
            mock.patch.object(doctor, "preflight_checks", return_value=[failure]) as checks, \
            mock.patch.object(runner.store, "journal") as journal, \
            mock.patch.object(runner.fixation, "check_integrity", side_effect=AssertionError("после fail началась сверка целостности")) as integrity, \
            mock.patch.object(runner, "_run_attempts") as attempts, \
            mock.patch.object(runner, "spawn_agent") as spawn:
        outcome = runner._run_developer_step(conn, task["id"], task, "analyst")
    assert outcome is None
    checks.assert_called_once_with("analyst", "demo")
    integrity.assert_not_called()
    attempts.assert_not_called()
    spawn.assert_not_called()
    assert any(call.args[3] == "pre-flight FAILED" for call in journal.call_args_list)
    output = capsys.readouterr().out
    assert "шаг не начат" in output
    assert failure.detail in output
