"""AC-3: шаблоны стендов живут в служебном каталоге процесса тестов.

Группа: разовый

Красен до реализации: помощника `count_git_launches` в `tests/sandbox.py` ещё нет — первая строка теста `assert hasattr(sandbox, "count_git_launches")` падает провалом проверки.

Настоящий корень репозитория (`sandbox._REPO_ROOT`) только читается:
обход файловой системы, `git for-each-ref` и
`git --no-optional-locks status --porcelain` — без записи в него.
"""
import contextlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT  # noqa: E402

sys.path.insert(0, str(CODE_ROOT))
from tests import sandbox  # noqa: E402


def _repo_dirs(top: Path) -> set:
    """Каталоги-репозитории под `top` (подкаталог `.git` либо файл `HEAD`
    и `objects` рядом) относительными путями; в найденные репозитории и в
    каталоги `.git` обход не заходит, символьные ссылки не раскрываются."""
    found = set()
    for dirpath, dirnames, filenames in os.walk(top):
        current = Path(dirpath)
        is_repo = ("HEAD" in filenames and "objects" in dirnames) or (
            ".git" in dirnames and current != top)
        if is_repo and current != top:
            found.add(str(current.relative_to(top)))
            dirnames[:] = []
            continue
        dirnames[:] = [name for name in dirnames if name != ".git"]
    return found


def _root_git(*args: str) -> str:
    res = sandbox._REAL_RUN(
        ["git", "--no-optional-locks", "-C", str(sandbox._REPO_ROOT), *args],
        capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, f"git {' '.join(args)}: {res.stderr}"
    return res.stdout


def _root_snapshot() -> dict:
    return {
        "repos": _repo_dirs(sandbox._REPO_ROOT),
        "refs": _root_git("for-each-ref", "--format=%(refname) %(objectname)",
                          "refs/heads", "refs/artifacts"),
        "status": _root_git("status", "--porcelain"),
    }


def _open_sandbox(stack, cls):
    sb = cls()
    stack.callback(sb.doCleanups)
    sb.setUp()
    return sb


def test_ac3_templates_only_in_sandbox_config_dir():
    """Шаблоны стендов — в `_SANDBOX_CONFIG_DIR`, корень не тронут.

    Сценарий: снимок настоящего корня (каталоги-репозитории под ним,
    ветки и ссылки документов, `status --porcelain`), затем четыре стенда
    AC-2 копией шаблона (клон с origin, клон без origin,
    `add_synced_origin` на `RealGitSandbox` и на
    `GitignoreCommittedRealGitSandbox`). После построения в
    `_SANDBOX_CONFIG_DIR` на любой глубине больше двух каталогов-
    репозиториев, снимок корня прежний. Затем песочницы построения
    убираются (первая — тоже), и клон с origin в новой песочнице
    строится без запусков git.

    Ловит мутацию: шаблон построен под корнем `ROOT` (в том числе под
    игнорируемым `.artel/`) — в снимке корня новый каталог-репозиторий.
    Ловит мутацию: шаблон построен в каталоге песочницы первого теста —
    после её уборки копия снова строит стенд git, запусков больше нуля.
    Ловит мутацию: шаблонов нет — в `_SANDBOX_CONFIG_DIR` не больше двух
    репозиториев, а клон в новой песочнице строится 7 запусками.
    """
    assert hasattr(sandbox, "count_git_launches")
    before = _root_snapshot()

    with contextlib.ExitStack() as stack:
        first = _open_sandbox(stack, sandbox.RealGitSandbox)
        sandbox.make_project_repo("demo")
        _open_sandbox(stack, sandbox.RealGitSandbox)
        sandbox.make_project_repo("demo", origin=False)
        _open_sandbox(stack, sandbox.RealGitSandbox).add_synced_origin()
        _open_sandbox(stack,
                      sandbox.GitignoreCommittedRealGitSandbox).add_synced_origin()

        templates = _repo_dirs(sandbox._SANDBOX_CONFIG_DIR)
        assert len(templates) > 2, (
            f"в {sandbox._SANDBOX_CONFIG_DIR} только {sorted(templates)}")
        after = _root_snapshot()
        assert before["repos"] == after["repos"], (
            sorted(after["repos"] ^ before["repos"]))
        assert before["refs"] == after["refs"]
        assert before["status"] == after["status"]
    assert not first.root.exists(), "песочница первого построения не убрана"

    with contextlib.ExitStack() as stack:
        _open_sandbox(stack, sandbox.RealGitSandbox)
        with sandbox.count_git_launches() as calls:
            sandbox.make_project_repo("demo")
        assert list(calls) == [], f"запуски git: {calls}"
