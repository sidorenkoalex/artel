"""Разовая сверка прежних исходов и подключения отказа к run.

Группа: разовый
Зелёный с рождения: AC-3 и AC-4 прямо сохраняют существующие тексты, скрытие потоков и отказ предполёта.
"""
import subprocess
from unittest import mock

import pytest

from orchestrator import config, doctor, providers, runner, store
from orchestrator.doctor import preflight
from orchestrator.providers import codex
from tests.sandbox import FIXTURE_CODEX_MODEL


RECIPE = (
    "два однократных шага Оператора: (1) указать дому роли связку ключей "
    "— `security default-keychain -d user -s <путь связки>` с HOME "
    "курируемого дома роли, иначе вход не сохранится; (2) войти — "
    "`codex login` с тем же HOME/CODEX_HOME. Остаток лимита подписки эта "
    "строка не доказывает"
)


@pytest.fixture
def auth_process():
    """Окружение и argv не читают дом роли; процесс полностью подменён."""
    provider = providers.get("codex")
    with mock.patch.object(provider, "login_status_command",
                           return_value=["/stub/codex", "login", "status"]), \
            mock.patch.object(provider, "environment", return_value={
                "HOME": "/stub/role-home", "CODEX_HOME": "/stub/role-home/.codex",
            }), mock.patch.object(subprocess, "run") as run:
        yield run


@pytest.mark.parametrize("code,stdout,stderr,error,kind", [
    (0, "Logged in using ChatGPT\n", "", None, "ok"),
    (0, "", "Logged in using ChatGPT\n", None, "ok"),
    (0, "Not logged in\n", "", None, "unconfirmed"),
    (0, "", "Logged in using an API key\n", None, "unconfirmed"),
    (0, "", "", None, "unconfirmed"),
    (1, "", "Not logged in\n", None, "code"),
    (1, "Logged in using ChatGPT\n", "", None, "code"),
    (126, "", "env: node: No such file or directory\n", None, "code"),
    (126, "", "Logged in using ChatGPT\n", None, "code"),
    (0, "", "env: node: No such file or directory\n", None, "unconfirmed"),
    (0, "", "", "timeout", "timeout"),
    (0, "", "", "oserror", "oserror"),
])
def test_ac3_other_outcomes_preserve_exact_diagnostics(auth_process, code, stdout, stderr, error, kind):
    """Матрица вне 127 сохраняет тексты, рецепт и оговорку о лимите подписки.

    Ловит мутацию: новая ветка захватывает 126 или любое сообщение node;
    подтверждение читают из одного потока; исключения теряют старый рецепт.
    """
    assert hasattr(preflight, "check_codex_chatgpt_auth"), "нет публичной проверки"
    auth_process.return_value = subprocess.CompletedProcess([], code, stdout, stderr)
    if error == "timeout":
        auth_process.side_effect = subprocess.TimeoutExpired("stub", 1)
    elif error == "oserror":
        auth_process.side_effect = OSError("нет такого файла")
    result = preflight.check_codex_chatgpt_auth("developer")
    expected = {
        "ok": "роль developer: вход ChatGPT подтверждён для курируемого дома "
              "/stub/role-home/.codex (остаток лимита подписки не проверяется)",
        "unconfirmed": "роль developer: код выхода 0, но вход ChatGPT не подтверждён — "
                       "дом роли либо не вошёл, либо вошёл ключом API (вывод CLI не "
                       "печатается). " + RECIPE,
        "code": f"роль developer: `codex login status` ответил кодом {code} "
                "(вывод CLI не печатается) — " + RECIPE,
        "timeout": "роль developer: `codex login status` не ответил за "
                   f"{codex.LOGIN_STATUS_TIMEOUT_SEC} с — " + RECIPE,
        "oserror": "роль developer: `codex login status` не запустился "
                   "(нет такого файла) — " + RECIPE,
    }[kind]
    assert result == ("codex-chatgpt-auth", "ok" if kind == "ok" else "fail", expected)


@pytest.mark.parametrize("code,stdout,stderr,error", [
    (127, "", "env: node: No such file or directory\n", None),
    (127, "", "", None),
    (127, "", "env: python: No such file or directory\n", None),
    (127, "", "node: warning\nenv: python: No such file or directory\n", None),
    (0, "Logged in using ChatGPT\n", "", None),
    (0, "", "Logged in using ChatGPT\n", None),
    (0, "Not logged in\n", "", None),
    (0, "", "Logged in using an API key\n", None),
    (0, "", "", None),
    (1, "", "Not logged in\n", None),
    (1, "Logged in using ChatGPT\n", "", None),
    (126, "", "env: node: No such file or directory\n", None),
    (126, "", "Logged in using ChatGPT\n", None),
    (0, "", "env: node: No such file or directory\n", None),
    (0, "", "", "timeout"),
    (0, "", "", "oserror"),
])
def test_ac4_streams_stay_private_and_login_status_runs_once(auth_process, code, stdout, stderr, error):
    """Секретные метки в обоих потоках не попадают в detail ни при одном исходе.

    Ловит мутацию: эхо потока раскрывает контрольную метку, повтор или
    дополнительная диагностика увеличивает число вызовов процесса.
    """
    assert hasattr(preflight, "check_codex_chatgpt_auth"), "нет публичной проверки"
    stdout = "SECRET-STDOUT-742\n" + stdout
    stderr = "SECRET-STDERR-953\n" + stderr
    auth_process.return_value = subprocess.CompletedProcess([], code, stdout, stderr)
    if error == "timeout":
        auth_process.side_effect = subprocess.TimeoutExpired(
            "stub", 1, output=stdout, stderr=stderr)
    elif error == "oserror":
        auth_process.side_effect = OSError("нет такого файла")
    result = preflight.check_codex_chatgpt_auth("developer")
    assert "SECRET-STDOUT-742" not in result.detail
    assert "SECRET-STDERR-953" not in result.detail
    if "env: node:" in stderr:
        assert "env: node: No such file or directory" not in result.detail
    assert auth_process.call_count == 1
    assert auth_process.call_args.args[0][-2:] == ["login", "status"]


@pytest.mark.parametrize("stderr", ["env: node: No such file or directory\n", ""])
def test_ac4_run_blocks_developer_on_the_same_auth_detail(tmp_root, monkeypatch, capsys, stderr):
    """Связка run → предполёт Codex → проверка входа отказывает временному in_dev.

    Ловит мутацию: run игнорирует fail предполёта или теряет detail при
    печати причины; агент получает вызов либо причина исчезает из вывода.
    БД и карта ролей принадлежат песочнице, процесс и внешние проверки подменены.
    """
    tmp_root.use_catalog_fixture()
    tmp_root.use_role_map(roles={"developer": {"provider": "codex"}},
                          tiers={"strong": FIXTURE_CODEX_MODEL})
    task = "01M00000000000000000000AUTH"
    conn = store.db()
    store.create_schema(conn)
    store.insert_task(conn, task, "Отказ предполёта", "in_dev", "task/auth-fixture",
                      config.DEFAULT_TARGET, config.DEFAULT_BUDGET_USD)
    conn.commit()
    # Зоны и рабочее дерево не предмет критерия; настоящих git-вызовов нет.
    monkeypatch.setattr(runner.zone_lock, "claim", lambda *a: (None, False))
    monkeypatch.setattr(runner.workspace, "on_task_branch", lambda *a: True)
    provider = providers.get("codex")
    monkeypatch.setattr(provider, "login_status_command", lambda: ["/stub/codex", "login", "status"])
    monkeypatch.setattr(provider, "environment", lambda role: {"HOME": "/stub/role-home"})
    monkeypatch.setattr(provider, "check_cli_found", lambda: doctor.Check("cli", "ok", "stub"))
    monkeypatch.setattr(doctor, "check_model_provider_cli", lambda *a, **k: doctor.Check("model", "ok", "stub"))
    monkeypatch.setattr(doctor, "check_disk_space", lambda: doctor.Check("disk", "ok", "stub"))
    monkeypatch.setattr(doctor, "check_target_layout", lambda *a: doctor.Check("layout", "ok", "stub"))
    with mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess(
            [], 127, "", stderr)), mock.patch.object(runner, "spawn_agent") as spawn, \
            mock.patch.object(runner, "run_agent_once") as agent:
        expected = preflight.check_codex_chatgpt_auth("developer")
        result = runner.cmd_run(task)
    assert expected.status == "fail"
    assert result is not True
    assert expected.detail in capsys.readouterr().out
    assert agent.call_count == 0 and spawn.call_count == 0
    assert store.get_task(conn, task)["state"] == "in_dev"
