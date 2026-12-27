"""Композиция существующей песочницы реального Git, без нового решения FSM."""
import contextlib
import subprocess
from types import SimpleNamespace
from unittest import mock

from orchestrator import acceptance, artifact_branch, ci, config, fsm, gitcmd, store, workspace
from tests.test_git_fixation import RealPultGitTest
from tests.sandbox import init_bare_origin, stand_git
from tests.test_invariants import REVIEW_MD, GREEN_CI
from _checkpoint_stand import command


class GitCase:
    def __init__(self, base):
        self.base = base
        self.TASK = base.TASK
        self.tdir = artifact_branch.docs_dir(self.TASK, config.DEFAULT_TARGET)
        self.tdir.mkdir(parents=True, exist_ok=True)

    def task_row(self):
        return store.get_task(store.db(), self.TASK)

    def state(self):
        return self.task_row()["state"]

    def write_review(self, status, iteration):
        self.publish("REVIEW.md", REVIEW_MD.format(task=self.TASK, status=status, iteration=iteration))

    def write_answer(self, n):
        self.publish(f"ANSWER-{n}.md", f"---\ntask: {self.TASK}\ntype: answer\nauthor_role: operator\nstatus: ready\nschema_version: 2\n---\n\n# Ответ\n\n## Ответы\n\nОбсудить исправление.\n")

    def publish(self, name, text):
        self.tdir.mkdir(parents=True, exist_ok=True)
        (self.tdir / name).write_text(text)
        sha = artifact_branch.commit_files(self.TASK, {f"tasks/{self.TASK}/{name}": text}, f"{self.TASK}: тестовый {name}")
        assert sha, "Публикация тестового документа не состоялась"
        store.record_fixation(store.db(), self.TASK)
        return sha

    def code_commit(self, content):
        root, error = workspace.ensure(self.TASK, self.task_row()["branch"])
        assert error is None, error
        path = root / "checkpoint_sample.py"
        path.write_text(content)
        for args in [("add", "checkpoint_sample.py"), ("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "fixture change")]:
            result = gitcmd.in_repo(root, *args)
            assert result.returncode == 0, result.stderr
        return gitcmd.head_sha(root)


@contextlib.contextmanager
def git_stand():
    import importlib.util
    if importlib.util.find_spec("orchestrator.review_checkpoint") is not None:
        __import__("orchestrator.review_checkpoint")
    base = RealPultGitTest()
    try:
        base.setUp()
        origin = base.root / ".artel" / "origin.git"
        init_bare_origin(origin)
        stand_git(base.root, "remote", "add", "origin", str(origin))
        stand_git(base.root, "push", "-q", "origin", config.MAIN_BRANCH)
        base.enter_in_dev()
        case = GitCase(base)
        with contextlib.ExitStack() as patches:
            patches.enter_context(mock.patch.object(ci, "gh", lambda *a, **kw: subprocess.CompletedProcess(a, 0, GREEN_CI, "")))
            patches.enter_context(mock.patch.object(ci, "head_sha", lambda *a, **kw: (gitcmd.branch_head_sha(case.task_row()["branch"], repo=config.ROOT), "")))
            patches.enter_context(mock.patch.object(acceptance, "acceptance_suite", lambda *a, **kw: SimpleNamespace(green=True, detail="внешний набор стенда", digest="stand", outcome="green")))
            yield case
    finally:
        base.doCleanups()
