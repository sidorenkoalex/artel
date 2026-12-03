"""Общий код планки: построение стендов семейства `RealPultGitTest` и
снимок «Состояния стенда» SPEC (раздел «Состояние стенда»).

Стенд строится экземпляром класса песочницы (`setUp`), уборка — его
`doCleanups`. На время построения `orchestrator.idgen.new_task_id`
подменён одним литералом (SPEC, AC-1: `catalog.cmd_new` зовёт его через
атрибут модуля), вывод перехвачен — печать зерна сравнивается.
"""
import contextlib
import hashlib
import io
import os
import re
import subprocess
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT  # noqa: E402

sys.path.insert(0, str(CODE_ROOT))
from orchestrator import idgen, store  # noqa: E402
from tests import sandbox  # noqa: E402
from tests import test_git_fixation  # noqa: E402
from tests import test_long_lived_transitions  # noqa: E402
from tests import test_01m8q3y2vwrmr3qrsp3rkvebe4_amend_functions as amend_functions  # noqa: E402
from tests import test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries as manifest_boundaries  # noqa: E402
from tests import test_01m8rmm0e4vhef5cdce1nrey70_module_code_gate as module_code_gate  # noqa: E402
from tests import test_01m8rvd3atst7ns041nse3wmxf_amend_shared as amend_shared  # noqa: E402

# Литерал корректной формы ULID (26 знаков алфавита Crockford) — номер
# задачи обеих сравниваемых подготовок.
TASK_LITERAL = "01M8XS0STANDTESTSAMEXD0001"

# Класс песочницы по имени — модуль, в котором он объявлен.
CLASSES = {
    "RealPultGitTest": test_git_fixation,
    "_TransitionSandbox": test_long_lived_transitions,
    "FunctionsSandbox": manifest_boundaries,
    "ModuleCodeSandbox": module_code_gate,
    "AmendSharedSandbox": amend_shared,
    "AmendFunctionsSandbox": amend_functions,
}
TRANSITION_CLASSES = ("_TransitionSandbox", "FunctionsSandbox",
                      "ModuleCodeSandbox", "AmendSharedSandbox",
                      "AmendFunctionsSandbox")

# Поля строки задачи с временем — не сравниваются (SPEC, «Состояние стенда»).
TIME_FIELDS = ("created_at", "updated_at", "mr_sync_at")
SHA = re.compile(r"\b[0-9a-f]{40}\b")
GIT_IDENTITY = ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL",
                "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")

# Исходный класс процесса — до любых подмен сценариев.
POPEN = subprocess.Popen


def sandbox_class(name: str):
    return getattr(CLASSES[name], name)


def assert_presence() -> None:
    """Первая проверка каждого случая (SPEC, общее для критериев)."""
    assert hasattr(test_git_fixation, "_pult_stand_template"), (
        "помощника tests/test_git_fixation.py::_pult_stand_template ещё нет")
    assert hasattr(sandbox, "no_stand_templates"), (
        "переключателя tests/sandbox.py::no_stand_templates нет")


@contextlib.contextmanager
def built(cls, templates: bool = True):
    """Стенд `cls`, построенный копией шаблона (`templates=True`) либо
    внутри `no_stand_templates()`; отдаёт (песочница, перехваченный вывод
    подготовки). Песочница убирается на выходе из блока."""
    sb = cls()
    out = io.StringIO()
    with contextlib.ExitStack() as stack:
        stack.callback(sb.doCleanups)
        stack.enter_context(mock.patch.object(idgen, "new_task_id",
                                              lambda: TASK_LITERAL))
        with contextlib.redirect_stdout(out):
            if templates:
                sb.setUp()
            else:
                with sandbox.no_stand_templates():
                    sb.setUp()
        yield sb, out.getvalue()


def git(repo: Path, *args: str) -> str:
    return sandbox.stand_git(repo, "--no-optional-locks", *args)


def git_code(repo: Path, *args: str) -> int:
    return sandbox._REAL_RUN(["git", "--no-optional-locks", *args], cwd=repo,
                             capture_output=True).returncode


def stand_of(sb) -> dict:
    """Метки и пути репозиториев стенда: корень пульта, у песочниц
    переходов — ещё bare origin и рабочая копия задачи."""
    root = Path(sb.root)
    stand = {"root": root}
    if hasattr(sb, "wt"):
        stand["origin"] = Path(git(root, "remote", "get-url", "origin").strip())
        stand["wt"] = Path(sb.wt)
    return stand


def sha_numbers(stand: dict) -> dict:
    """sha -> номер тем же общим порядком первого появления, что
    `sandbox.stand_state` (метки, ссылки по имени, цепочка от вершины)."""
    numbers = {}

    def number(sha: str) -> int:
        return numbers.setdefault(sha, len(numbers))

    for label in sorted(stand):
        repo = Path(stand[label])
        for line in sorted(git(repo, "for-each-ref",
                               "--format=%(refname) %(objectname)").splitlines()):
            _name, sha = line.rsplit(" ", 1)
            number(sha)
            for commit in git(repo, "log", "--topo-order", "--format=%H",
                              sha, "--").split():
                number(commit)
    return numbers


def masker(stand: dict):
    masks = []
    for label, repo in stand.items():
        masks += [(str(repo), f"<{label}>"),
                  (str(Path(repo).resolve()), f"<{label}>")]
    masks.sort(key=lambda mask: len(mask[0]), reverse=True)

    def masked(text: str) -> str:
        for path, label in masks:
            text = text.replace(path, label)
        return text
    return masked


def numbered(text: str, numbers: dict) -> str:
    return SHA.sub(lambda m: f"#{numbers.get(m.group(0), '?')}", text)


def pult_state(sb, out: str = "") -> dict:
    """«Состояние стенда» SPEC для построенной песочницы `sb` (жива)."""
    stand = stand_of(sb)
    root = stand["root"]
    numbers = sha_numbers(stand)
    masked = masker(stand)
    state = {"stand": sandbox.stand_state(stand)}
    hooks = root / ".git" / "hooks"
    state["hooks"] = {p.name: p.read_bytes()
                      for p in sorted(hooks.iterdir()) if p.is_file()}
    venv = root / ".artel" / "venv" / "bin"
    state["venv"] = {name: masked((venv / name).read_text(encoding="utf-8"))
                     if (venv / name).is_file() else None
                     for name in ("python", "python3")}
    state["diff-files"] = git_code(root, "diff-files", "--quiet")
    state["diff-index"] = git_code(root, "diff-index", "--quiet", "HEAD")
    state["worktrees"] = numbered(masked(git(root, "worktree", "list",
                                             "--porcelain")), numbers)
    row = dict(store.get_task(store.db(), sb.TASK))
    state["task"] = {key: numbered(value, numbers) if isinstance(value, str)
                     else value
                     for key, value in row.items() if key not in TIME_FIELDS}
    if "wt" in stand:
        state["base_sha"] = numbers.get(sb.base_sha, "?")
        state["seed"] = [line for line in out.splitlines()
                         if line.startswith("зерно:")]
    return state


def init_commit(state: dict) -> tuple:
    """Корневой коммит `main` корня пульта в снимке: (номер, дерево, имя и
    почта автора, имя и почта коммитера, тема, число родителей)."""
    return state["stand"]["root"]["refs"]["refs/heads/main"][1][-1]


def files_digest(top: Path) -> dict:
    """{относительный путь: sha256 содержимого} всех файлов под `top`;
    символьная ссылка — её цель, без перехода по ней."""
    found = {}
    for dirpath, dirnames, filenames in os.walk(top):
        for name in sorted(filenames + [d for d in dirnames
                                        if os.path.islink(os.path.join(dirpath, d))]):
            path = Path(dirpath) / name
            rel = str(path.relative_to(top))
            if path.is_symlink():
                found[rel] = ("symlink", os.readlink(path))
            else:
                found[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def isolation_findings(copy_root: Path, template: Path) -> list:
    """Нарушения изоляции копии `copy_root` от шаблона `template`:
    alternates, жёсткие ссылки (`st_nlink` файлов `.git/objects`, общие
    узлы с файлами шаблона), символьные ссылки внутрь шаблона."""
    findings = []
    template_real = os.path.realpath(template)
    template_nodes = set()
    for dirpath, _dirnames, filenames in os.walk(template):
        for name in filenames:
            st = os.lstat(os.path.join(dirpath, name))
            template_nodes.add((st.st_dev, st.st_ino))
    if os.path.lexists(copy_root / ".git" / "objects" / "info" / "alternates"):
        findings.append("есть .git/objects/info/alternates")
    objects = copy_root / ".git" / "objects"
    for dirpath, dirnames, filenames in os.walk(copy_root):
        for name in filenames + dirnames:
            path = os.path.join(dirpath, name)
            st = os.lstat(path)
            if os.path.islink(path):
                target = os.path.realpath(path)
                if target == template_real or target.startswith(
                        template_real + os.sep):
                    findings.append(f"символьная ссылка в шаблон: {path}")
                continue
            if name in dirnames:
                continue
            if (st.st_dev, st.st_ino) in template_nodes:
                findings.append(f"общий узел с шаблоном: {path}")
            if path.startswith(str(objects) + os.sep) and st.st_nlink != 1:
                findings.append(f"st_nlink={st.st_nlink}: {path}")
    return findings


def subcommand(argv: list) -> str | None:
    """Подкоманда git-вызова: первый позиционный аргумент после опций
    (`-C <путь>`, `-c <настройка>` и прочих `-…`)."""
    args = list(argv[1:])
    while args:
        head = args.pop(0)
        if head in ("-C", "-c", "--git-dir", "--work-tree", "--namespace"):
            if args:
                args.pop(0)
            continue
        if head.startswith("-"):
            continue
        return head
    return None


@contextlib.contextmanager
def count_launches():
    """argv каждого запуска процесса на время блока — подменой
    `subprocess.Popen._execute_child` (SPEC, общее для критериев)."""
    launches = []
    original = POPEN._execute_child

    def spy(self, args, executable, *rest, **kwargs):
        if isinstance(args, (str, bytes, os.PathLike)):
            argv = [os.fsdecode(args)]
        else:
            argv = [os.fsdecode(arg) for arg in args]
        if executable is not None:
            argv = [os.fsdecode(executable)] + argv[1:]
        launches.append(argv)
        return original(self, args, executable, *rest, **kwargs)

    with mock.patch.object(POPEN, "_execute_child", spy):
        yield launches


def is_git(argv: list) -> bool:
    return bool(argv) and os.path.basename(argv[0]) == "git"
