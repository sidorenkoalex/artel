"""AC-4: случаи прежнего пути помощников стенда дают прежние запуски git.

Группа: разовый

Зелёный с рождения: на базе `make_project_repo` и `add_synced_origin` всегда идут настоящим git (7 и 3 запуска), отказ git — `AssertionError` проверки кода возврата `RealGitSandbox.git`; критерий из раздела SPEC «Зелёный с рождения» держит это поведение в случаях, где шаблон неприменим.

Запуски git считает своя подмена конструктора исходного класса `Popen`
(`sandbox._REAL_POPEN.__init__`) — помощника `count_git_launches` на базе
нет. Подготовка случая — git самого файла планки, до подсчёта. Каждый
случай — свежая песочница `RealGitSandbox` (фикстура `real_git`).
Случаи reftable и «файл не прочитан» тестом не закрепляются (SPEC,
AC-4) — их сверяет ревьюер чтением кода.
"""
import contextlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT  # noqa: E402

sys.path.insert(0, str(CODE_ROOT))
from orchestrator import config  # noqa: E402
from tests import sandbox  # noqa: E402

FAILING_HOOK = "#!/bin/sh\nexit 1\n"


@contextlib.contextmanager
def _git_launches():
    """Список argv каждого запуска процесса с исполняемым файлом `git` на
    время блока — подменой конструктора исходного класса `Popen`."""
    calls = []
    original = sandbox._REAL_POPEN.__init__

    def init(self, args, *rest, **kwargs):
        argv = args.split() if isinstance(args, str) else [
            os.fspath(arg) if not isinstance(arg, bytes) else arg.decode()
            for arg in (args if isinstance(args, (list, tuple)) else [args])]
        if argv and os.path.basename(str(argv[0])) == "git":
            calls.append(argv)
        original(self, args, *rest, **kwargs)

    with mock.patch.object(sandbox._REAL_POPEN, "__init__", init):
        yield calls


def _git(repo, *args: str) -> str:
    res = sandbox._REAL_RUN(["git", *args], cwd=str(repo), capture_output=True,
                            text=True, timeout=60)
    assert res.returncode == 0, f"git {' '.join(args)}: {res.stderr}"
    return res.stdout


def _hooks_dir(sb, name: str) -> Path:
    hooks = sb.root / ".artel" / name
    hooks.mkdir(parents=True, exist_ok=True)
    _write_hook(hooks / "pre-push")
    return hooks


def _write_hook(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(FAILING_HOOK, encoding="utf-8")
    path.chmod(0o755)


def _global_config(sb, text: str) -> Path:
    path = sb.root / ".artel" / "global.gitconfig"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _prepare(case: str, sb, stack):
    """Готовит случай в песочнице `sb` и отдаёт действие помощника."""
    if case == "make_project_repo: непустой каталог клона":
        clone = config.PROJECTS / "demo" / "repo"
        clone.mkdir(parents=True)
        (clone / "stray.txt").write_text("до стенда\n", encoding="utf-8")
        return lambda: sandbox.make_project_repo("demo")
    if case == "make_project_repo: ; и # в пути PROJECTS":
        projects = sb.root / ".artel" / "pro;j#ects"
        projects.mkdir(parents=True)
        stack.enter_context(mock.patch.object(config, "PROJECTS", projects))
        return lambda: sandbox.make_project_repo("demo")
    if case == "make_project_repo: [include] в GIT_CONFIG_GLOBAL":
        path = _global_config(sb, "[include]\n\tpath = /nonexistent/x.gitconfig\n")
        stack.enter_context(mock.patch.dict(os.environ,
                                            {"GIT_CONFIG_GLOBAL": str(path)}))
        return lambda: sandbox.make_project_repo("demo")
    if case == "add_synced_origin: pack-refs --all":
        _git(sb.root, "pack-refs", "--all")
    elif case == "add_synced_origin: локальный include.path":
        _git(sb.root, "config", "include.path", "/nonexistent/x.gitconfig")
    elif case == "add_synced_origin: локальный core.hooksPath":
        _git(sb.root, "config", "core.hooksPath", str(_hooks_dir(sb, "hooks")))
    elif case == "add_synced_origin: .git/hooks/pre-push":
        _write_hook(sb.root / ".git" / "hooks" / "pre-push")
    elif case == "add_synced_origin: remote origin уже есть":
        _git(sb.root, "remote", "add", "origin", "/nonexistent/origin.git")
    elif case == "add_synced_origin: ; и # в tempfile.tempdir":
        tmp = sb.root / ".artel" / "tmp;dir#x"
        tmp.mkdir(parents=True)
        stack.enter_context(mock.patch.object(tempfile, "tempdir", str(tmp)))
    elif case == "add_synced_origin: .git/hooks/reference-transaction":
        _write_hook(sb.root / ".git" / "hooks" / "reference-transaction")
    elif case == "add_synced_origin: GIT_CONFIG_COUNT с core.hooksPath":
        stack.enter_context(mock.patch.dict(os.environ, {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "core.hooksPath",
            "GIT_CONFIG_VALUE_0": str(_hooks_dir(sb, "env-hooks"))}))
    elif case == "add_synced_origin: [remote \"origin\"] в GIT_CONFIG_GLOBAL":
        path = _global_config(
            sb, "[remote \"origin\"]\n\turl = /nonexistent/global-origin.git\n")
        stack.enter_context(mock.patch.dict(os.environ,
                                            {"GIT_CONFIG_GLOBAL": str(path)}))
    else:
        raise ValueError(case)
    return sb.add_synced_origin


@pytest.mark.parametrize("case, launches, outcome", [
    ("make_project_repo: непустой каталог клона", 7, "стенд"),
    ("make_project_repo: ; и # в пути PROJECTS", 7, "стенд"),
    ("make_project_repo: [include] в GIT_CONFIG_GLOBAL", 7, "стенд"),
    ("add_synced_origin: pack-refs --all", 3, "стенд"),
    ("add_synced_origin: локальный include.path", 3, "стенд"),
    ("add_synced_origin: локальный core.hooksPath", 3, "AssertionError"),
    ("add_synced_origin: .git/hooks/pre-push", 3, "AssertionError"),
    ("add_synced_origin: remote origin уже есть", 2, "AssertionError"),
    ("add_synced_origin: ; и # в tempfile.tempdir", 3, "стенд"),
    ("add_synced_origin: .git/hooks/reference-transaction", 3,
     "AssertionError"),
    ("add_synced_origin: GIT_CONFIG_COUNT с core.hooksPath", 3,
     "AssertionError"),
    ("add_synced_origin: [remote \"origin\"] в GIT_CONFIG_GLOBAL", 3,
     "AssertionError"),
])
def test_ac4_fallback_cases_keep_prior_launches(real_git, case, launches,
                                                 outcome):
    """Случай прежнего пути даёт прежнее число запусков git и прежний исход.

    Сценарий: свежая песочница `RealGitSandbox` подготовлена под случай
    (непустой каталог клона, особые знаки пути, настройки и хуки git,
    упакованные ссылки, готовый `remote origin`), затем помощник
    вызывается под подсчётом запусков. Исход — готовый стенд либо
    `AssertionError` прежней проверки кода возврата; у стенда сверяются
    ветка bare на HEAD и адрес `remote.origin.url`. У непустого каталога
    клона файл остаётся неотслеживаемым, повторный вызов на ту же цель
    отказывает `CalledProcessError` на `remote add`, как на базе.

    Ловит мутацию: копия шаблона вместо прежнего пути — 0 запусков вместо
    7/3 или молчаливый успех вместо `AssertionError`.
    Ловит мутацию: копия шаблона поверх непустого каталога клона —
    0 запусков, файл `stray.txt` закоммичен или удалён.
    Ловит мутацию: повторный вызов на ту же цель молча проходит — нет
    `CalledProcessError`.
    """
    sb = real_git
    head = _git(sb.root, "rev-parse", "HEAD").strip()
    with contextlib.ExitStack() as stack:
        action = _prepare(case, sb, stack)
        result = None
        with _git_launches() as calls:
            if outcome == "AssertionError":
                with pytest.raises(AssertionError):
                    action()
            else:
                result = action()
        assert len(calls) == launches, calls

        if case.startswith("make_project_repo"):
            bare = config.PROJECTS / "demo" / "origin.git"
            assert _git(result, "config", "--get",
                        "remote.origin.url").strip() == str(bare)
        elif outcome == "стенд":
            assert _git(result, "rev-parse",
                        f"refs/heads/{config.MAIN_BRANCH}").strip() == head
            assert _git(sb.root, "config", "--get",
                        "remote.origin.url").strip() == str(result)

        if case == "make_project_repo: непустой каталог клона":
            assert "?? stray.txt" in _git(result, "status", "--porcelain")
            with pytest.raises(subprocess.CalledProcessError) as refused:
                sandbox.make_project_repo("demo")
            assert "remote" in refused.value.cmd
