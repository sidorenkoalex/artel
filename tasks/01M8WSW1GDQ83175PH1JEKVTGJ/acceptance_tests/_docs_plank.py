"""Общие помощники планки задачи: задача песочницы, построение ссылки
документов плумбингом git и шпион запусков git.

Ссылку документов тесты строят настоящим git песочницы (`hash-object`,
`update-index --cacheinfo` во временном индексе, `write-tree`,
`commit-tree`, `update-ref`), а не проверяемой функцией записи (SPEC,
требование 9). Запуск git для построения — через `subprocess.Popen`: в
песочнице `TmpRootTest` глобальный `subprocess.run` подменён `SpyRun`,
который подделывает плотницкие примитивы; `Popen` им не подменён.
"""
import os
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

from orchestrator import artifact_branch, store

# Задача песочницы; каталог документов — `tasks/<id>`.
TASK = "01T0FEWERGITCALLSFIXTURE00"
TASK_DIR = f"tasks/{TASK}"
PLANK_DIR = f"{TASK_DIR}/acceptance_tests"


def doc(name: str) -> str:
    return f"{TASK_DIR}/{name}"


def blob(path: str, data: bytes, mode: str = "100644") -> tuple:
    return (mode, path, data)


def gitlink(path: str, sha: str) -> tuple:
    return ("160000", path, sha)


def run_git(repo: Path, *args: str, data: bytes | None = None,
            env: dict | None = None) -> bytes:
    """Настоящий git в `repo` мимо подмен `subprocess.run`; ненулевой код —
    `AssertionError` с текстом git (построение стенда, не предмет теста)."""
    proc = subprocess.Popen(["git", *args], cwd=repo, env=env,
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, start_new_session=True)
    try:
        out, err = proc.communicate(data, timeout=60)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        raise
    assert proc.returncode == 0, f"git {' '.join(args)}: {err.decode(errors='replace')}"
    return out


def build_commit(repo: Path, entries, parent: str | None = None) -> str:
    """Коммит с деревом ровно из `entries` (режим, путь, байты или sha
    подмодуля) — временным индексом; рабочая копия и индекс `repo` не
    меняются."""
    with tempfile.TemporaryDirectory() as holder:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(holder) / "index"),
               "GIT_AUTHOR_NAME": "plank", "GIT_AUTHOR_EMAIL": "plank@example.invalid",
               "GIT_COMMITTER_NAME": "plank",
               "GIT_COMMITTER_EMAIL": "plank@example.invalid"}
        for mode, path, data in entries:
            if mode == "160000":
                sha = data
            else:
                sha = run_git(repo, "hash-object", "-w", "--stdin",
                              data=data, env=env).decode().strip()
            run_git(repo, "update-index", "--add", "--cacheinfo",
                    f"{mode},{sha},{path}", env=env)
        tree = run_git(repo, "write-tree", env=env).decode().strip()
        args = ["commit-tree", tree, "-m", "дерево планки"]
        if parent:
            args += ["-p", parent]
        return run_git(repo, *args, env=env).decode().strip()


def point_ref(repo: Path, sha: str) -> None:
    run_git(repo, "update-ref", artifact_branch.branch_name(TASK), sha)


def ref_sha(repo: Path) -> str:
    return run_git(repo, "rev-parse", "--verify", "--quiet",
                   artifact_branch.branch_name(TASK)).decode().strip()


def tree_files(repo: Path, commit: str) -> dict:
    """{путь: (режим, байты или sha подмодуля)} дерева коммита `commit`."""
    listing = run_git(repo, "ls-tree", "-r", "-z", commit)
    files = {}
    for record in listing.split(b"\0"):
        if not record:
            continue
        meta, _, path = record.partition(b"\t")
        mode, kind, oid = meta.decode().split()
        name = os.fsdecode(path)
        files[name] = (mode, run_git(repo, "cat-file", "-p", oid)
                       if kind == "blob" else oid)
    return files


def disk_files(root: Path) -> dict:
    """{путь от `root`: байты} всех файлов под `root`."""
    if not root.is_dir():
        return {}
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}


def git_argv_spy():
    """Подмена `gitcmd.subprocess.run`, пишущая argv каждого запуска git
    (как `git_argv_spy` tests/test_01m5r45m0fqb2wvrhybrf81jm6_batched_reads.py).

    До подмены БД песочницы открывается: посев схемы и счётчиков —
    не предмет счёта."""
    store.db()
    real = subprocess.run
    calls = []

    def spy(args, *rest, **kwargs):
        argv = [str(a) for a in args] if not isinstance(args, (str, bytes)) else [args]
        if argv and os.path.basename(argv[0]) == "git":
            calls.append(argv)
        return real(args, *rest, **kwargs)
    return calls, mock.patch("orchestrator.gitcmd.subprocess.run", spy)


def subcommand(argv: list) -> str:
    """Подкоманда git сквозь ведущие пары `-C <путь>` и `-c <ключ>`."""
    i = 1
    while i + 1 < len(argv) and argv[i] in ("-C", "-c"):
        i += 2
    return argv[i] if i < len(argv) else ""


def count(calls: list, name: str) -> int:
    return sum(1 for argv in calls if subcommand(argv) == name)
