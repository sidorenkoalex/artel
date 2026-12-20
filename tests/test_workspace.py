"""Тесты рабочих копий задач.

Git worktree задачи в стандартном месте (SPEC T045; с этапа 2 ADR-0021 —
`.artel/projects/<имя>/
worktrees/<id>` клона проекта, SPEC 01M42PENCS26D0656X8FR7DFA7).

Git тут настоящий (по образцу tests/test_git_fixation.py RealPultGitTest):
сама суть модуля — операции `git worktree`, подменять их заглушками
нечем проверять. Приёмочные тесты (tasks/T045/acceptance_tests/) уже
покрывают AC-1..AC-9 сквозным путём через `artel.py`/`cmd_run`/`cmd_kill`/
`cmd_approve`; здесь — модуль в изоляции, без агентных шагов и FSM.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import catalog, config, gitcmd, store, workspace  # noqa: E402
from tests.sandbox import (_PROJECT_TARGET_ENTRY,  # noqa: E402
                           RealGitSandbox, capture, init_bare_origin,
                           link_artel_clone_to_root, resilient_tmp_cleanup,
                           strip_dash_c)

REPO_ROOT = Path(__file__).resolve().parent.parent


class RealGitWorkspaceTest(unittest.TestCase):
    """Задача T001 в свежем временном git-репозитории с веткой main;
    ветка задачи ещё НЕ заведена в git (как и в реальности до T045 —
    её заводит сама worktree-норма, не роль и не `cmd_new`)."""

    TASK = "T001"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(resilient_tmp_cleanup, tmp)
        # resolve(): на macOS /var — симлинк на /private/var.
        self.root = Path(tmp.name).resolve()

        self.git("init", "-q", "-b", config.MAIN_BRANCH)
        self.git("config", "user.email", "artel-tests@example.invalid")
        self.git("config", "user.name", "artel tests")
        shutil.copytree(REPO_ROOT / "templates", self.root / "templates")
        shutil.copy(REPO_ROOT / ".gitignore", self.root / ".gitignore")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "init")

        # `ensure()` заводит НОВУЮ ветку задачи от `origin/<MAIN_BRANCH>`
        # (SPEC 01M297HFSKV3GVZJ9YF20FZEZE, требование 1) — реальный
        # origin, синхронный с локальным main на старте каждого теста,
        # нужен, иначе `git fetch origin` внутри `ensure()` отказывает и
        # ни одна ветка не заводится вовсе.
        self.origin = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.origin, ignore_errors=True)
        init_bare_origin(self.origin, self.git)
        self.git("remote", "add", "origin", str(self.origin))
        self.git("push", "-q", "origin",
                f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")

        for attr, value in (
            ("ROOT", self.root),
            ("DB", self.root / ".artel" / "state.db"),
            ("TASKS", self.root / "tasks"),
            ("LOGS", self.root / ".artel" / "logs"),
            ("WORKTREES", self.root / ".artel" / "worktrees"),
            ("PROJECTS", self.root / ".artel" / "projects"),
            ("TARGETS", self.root / "targets.yaml"),
        ):
            patcher = mock.patch.object(config, attr, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        # Клон артели — сам этот репозиторий (ADR-0021 п.1, этап 2): ветки
        # и рабочие копии задач живут в клоне, сценарии класса сверяют их
        # git'ом `self.root`.
        self.clone = link_artel_clone_to_root(self.root)

        self.capture(catalog.cmd_init)
        # НЕ через `catalog.cmd_new`: с SPEC T048 он сам заводит ветку и
        # worktree (`workspace.ensure`) — это сломало бы предпосылку
        # класса «ветка ещё не заведена в git», которую тестируют модули
        # ниже. Прямая вставка строки задачи — тот же путь до `cmd_new`
        # (T025), тут он ещё пригождается для изолированного теста модуля.
        title = "Worktree-модуль"
        self.branch = f"task/{self.TASK.lower()}-{catalog.slugify(title)}"
        store.insert_task(store.db(), self.TASK, title, "spec_writing",
                          self.branch, config.DEFAULT_TARGET,
                          config.DEFAULT_BUDGET_USD)

    # ------------------------------------------------------------ утилиты

    def git(self, *args: str, cwd=None,
           check: bool = True) -> subprocess.CompletedProcess:
        res = subprocess.run(["git", *args], cwd=cwd or self.root,
                             capture_output=True, text=True)
        if check:
            self.assertEqual(res.returncode, 0,
                             f"git {' '.join(args)} упал: {res.stderr}")
        return res

    capture = staticmethod(capture)

    def task_row(self, task_id=None):
        return store.db().execute(
            "SELECT * FROM tasks WHERE id=?",
            (task_id or self.TASK,)).fetchone()

    def wt_path(self, task_id=None) -> Path:
        return (config.PROJECTS / config.DEFAULT_TARGET / "worktrees"
                / (task_id or self.TASK))

    def worktree_list(self) -> str:
        return self.git("worktree", "list", "--porcelain").stdout


class PathTest(RealGitWorkspaceTest):

    def test_path_is_the_standard_location(self):
        """Ловит мутацию: рабочая копия задачи артели остаётся в
        `config.WORKTREES` главной копии, а не в области проекта
        `.artel/projects/artel/worktrees/<id>` (ADR-0021 п.1, этап 2)."""
        self.assertEqual(workspace.path(self.TASK),
                         config.PROJECTS / config.DEFAULT_TARGET / "worktrees"
                         / self.TASK)


class RegisteredPathsTest(RealGitWorkspaceTest):

    def test_lists_the_main_checkout(self):
        """Ловит мутацию: `registered_paths` спрашивает не переданный клон
        проекта (ADR-0021 п.1), а другой репозиторий — список не тот."""
        paths = workspace.registered_paths(self.clone)

        self.assertEqual(paths, [str(self.root)])

    def test_includes_a_worktree_added_directly_by_git(self):
        """Ловит мутацию: рабочая копия, заведённая в клоне git'ом
        напрямую, не попадает в `registered_paths(клон)`."""
        path = self.wt_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.git("worktree", "add", "-b", self.branch, str(path))

        self.assertIn(str(path), workspace.registered_paths(self.clone))

    def test_empty_when_git_does_not_answer(self):
        """Ловит мутацию: молчание git (None) роняет `registered_paths`
        вместо пустого списка."""
        with mock.patch.object(gitcmd, "git", lambda *a: None):
            self.assertEqual(workspace.registered_paths(self.clone), [])


class EnsureTest(RealGitWorkspaceTest):

    def test_creates_worktree_on_a_fresh_branch_from_main(self):
        path, error = workspace.ensure(self.TASK, self.branch)

        self.assertIsNone(error)
        self.assertEqual(path, self.wt_path())
        self.assertTrue(path.is_dir())
        self.assertIn(str(path), self.worktree_list())
        branch_res = self.git("-C", str(path), "rev-parse",
                              "--abbrev-ref", "HEAD")
        self.assertEqual(branch_res.stdout.strip(), self.branch)

    def test_fresh_branch_forks_from_main_not_from_head_of_something_else(self):
        path, _error = workspace.ensure(self.TASK, self.branch)

        merge_base = self.git("merge-base", config.MAIN_BRANCH,
                              self.branch).stdout.strip()
        main_head = self.git("rev-parse", config.MAIN_BRANCH).stdout.strip()
        self.assertEqual(merge_base, main_head)
        self.assertTrue(path.is_dir())

    def test_repeated_call_is_idempotent(self):
        first, error1 = workspace.ensure(self.TASK, self.branch)

        second, error2 = workspace.ensure(self.TASK, self.branch)

        self.assertIsNone(error1)
        self.assertIsNone(error2)
        self.assertEqual(first, second)
        self.assertEqual(self.worktree_list().count(str(first)), 1,
                         "повторный ensure не должен плодить дублирующую "
                         "запись worktree")

    def test_reuses_an_already_existing_branch_without_reseeding(self):
        """Ветка уже существует (например, разработчик закоммитил
        предыдущим шагом) — worktree заводится НА неё, а не поверх main;
        перенос незакоммиченного `tasks/<id>` не нужен и не происходит,
        потому что нужное содержимое уже в самой ветке."""
        self.git("branch", self.branch, config.MAIN_BRANCH)
        (config.TASKS / self.TASK).mkdir(parents=True, exist_ok=True)
        (config.TASKS / self.TASK / "PLAN.md").write_text(
            "план в главной копии, не в ветке\n", encoding="utf-8")

        path, error = workspace.ensure(self.TASK, self.branch)

        self.assertIsNone(error)
        branch_res = self.git("-C", str(path), "rev-parse",
                              "--abbrev-ref", "HEAD")
        self.assertEqual(branch_res.stdout.strip(), self.branch)
        self.assertFalse((path / "tasks" / self.TASK / "PLAN.md").exists(),
                         "существующая ветка не переносит untracked главной "
                         "копии — там либо уже есть коммит, либо нечего")

    def test_failure_is_reported_without_raising(self):
        """Ловит мутацию: отказ `git -C <клон> worktree add` поднимает
        исключение вместо строки отчёта."""
        real_git = gitcmd.git

        def failing_git(*args: str) -> subprocess.CompletedProcess:
            if strip_dash_c(args)[:2] == ("worktree", "add"):
                return subprocess.CompletedProcess(
                    list(args), 128, "", "fatal: не удалось")
            return real_git(*args)

        with mock.patch.object(gitcmd, "git", failing_git):
            path, error = workspace.ensure(self.TASK, self.branch)

        self.assertEqual(path, self.wt_path())
        self.assertIn("не удалось", error)

    def test_failure_without_a_git_response_is_reported(self):
        """Ни один вызов `gitcmd.git` не отвечает — отказ виден уже на
        `git fetch origin <MAIN_BRANCH>` (первый git-вызов свежей ветки
        с этой задачи), не на последующем `worktree add`: сообщение
        меняется соответственно (SPEC 01M297HFSKV3GVZJ9YF20FZEZE)."""
        with mock.patch.object(gitcmd, "git", lambda *a: None):
            path, error = workspace.ensure(self.TASK, self.branch)

        self.assertEqual(path, self.wt_path())
        self.assertIn("база ветки недоступна: fetch origin не удался", error)

    def test_fresh_branch_forks_from_origin_main_not_from_stale_local_main(self):
        """SPEC 01M297HFSKV3GVZJ9YF20FZEZE, AC-1: локальный main отстал
        от origin (документный коммит ушёл в origin в обход локального
        пина, инцидент 11.09 из «Контекста» SPEC) — новая ветка задачи
        обязана стартовать от origin, не от устаревшего локального main.
        """
        clone_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, clone_dir, ignore_errors=True)
        self.git("clone", "-q", str(self.origin), str(clone_dir))
        self.git("config", "user.email", "artel-tests@example.invalid",
                 cwd=clone_dir)
        self.git("config", "user.name", "artel tests", cwd=clone_dir)
        (clone_dir / "origin-only.txt").write_text("y\n", encoding="utf-8")
        self.git("add", "-A", cwd=clone_dir)
        self.git("commit", "-q", "-m", "прямой коммит в origin", cwd=clone_dir)
        self.git("push", "-q", "origin", config.MAIN_BRANCH, cwd=clone_dir)
        origin_sha = self.git("rev-parse", "HEAD", cwd=clone_dir).stdout.strip()
        local_main_sha = self.git("rev-parse",
                                  config.MAIN_BRANCH).stdout.strip()
        self.assertNotEqual(origin_sha, local_main_sha,
                            "предпосылка теста: origin обязан уйти вперёд "
                            "локального main")

        path, error = workspace.ensure(self.TASK, self.branch)

        self.assertIsNone(error)
        branch_sha = self.git("-C", str(path), "rev-parse",
                              "HEAD").stdout.strip()
        self.assertEqual(branch_sha, origin_sha)

    def test_fetch_failure_is_a_named_reason_without_local_main_fallback(self):
        """SPEC 01M297HFSKV3GVZJ9YF20FZEZE, AC-3: origin недоступен —
        именованный отказ, БЕЗ отката на локальный `config.MAIN_BRANCH`
        (ни ветка, ни worktree не заводятся)."""
        self.git("remote", "set-url", "origin",
                str(self.root / "no-such-origin-here"))

        path, error = workspace.ensure(self.TASK, self.branch)

        self.assertIsNotNone(error)
        self.assertIn("база ветки недоступна: fetch origin не удался", error)
        self.assertNotIn(str(path), self.worktree_list())
        self.assertFalse(gitcmd.branch_exists(self.branch))


class OnTaskBranchTest(RealGitWorkspaceTest):

    def test_none_when_worktree_is_not_registered(self):
        self.assertIsNone(workspace.on_task_branch(self.TASK, self.branch))

    def test_true_when_worktree_stands_on_the_task_branch(self):
        path, _error = workspace.ensure(self.TASK, self.branch)
        self.assertTrue(path.is_dir())

        self.assertTrue(workspace.on_task_branch(self.TASK, self.branch))

    def test_false_when_worktree_was_switched_to_a_foreign_branch(self):
        path, _error = workspace.ensure(self.TASK, self.branch)
        self.git("checkout", "-b", "intruder", cwd=path)

        self.assertFalse(workspace.on_task_branch(self.TASK, self.branch))


    def test_ac2_parent_alias_preserves_ownership(self):
        """Родительский псевдоним ведёт к той же действительной копии.

        Группа: долгоживущий
        Ловит мутацию: буквальная регистрация пути отвергает псевдоним,
        хотя прямое имя той же копии по-прежнему принимается.
        """
        path, error = workspace.ensure(self.TASK, self.branch)
        self.assertFalse(error)
        alias = self.root / "parent-alias"  # симлинк только в предках.
        alias.symlink_to(path.parent, target_is_directory=True)
        for candidate in (path, alias / path.name):
            with self.subTest(candidate=candidate):
                with mock.patch.object(workspace, "path", return_value=candidate):
                    self.assertIs(workspace.on_task_branch(self.TASK, self.branch), True)

    def test_ac1_registration_and_object_preservation(self):
        """Настоящий Git не подтверждает подложный конечный объект.

        Группа: долгоживущий
        Ловит мутацию: отсутствие регистрации считается первым запуском,
        либо одна регистрация разрешает подменённый/исчезнувший объект.
        Проверяются сохранность данных, ссылки и соседней копии.
        """
        self.assertTrue(hasattr(workspace, "classify_copy"), "классификатора ещё нет")
        from tests.sandbox import stand_git
        path = self.wt_path()
        neighbor = self.root / "neighbor"
        stand_git(self.root, "worktree", "add", "-q", "-b", "neighbor", str(neighbor))
        (neighbor / "keep").write_text("сосед")
        neighbor_git = (neighbor / ".git").read_bytes()
        refs = stand_git(self.root, "show-ref")
        for case in ("directory", "independent", "unregistered", "missing",
                     "nested", "link", "dangling"):
            with self.subTest(case=case):
                path.parent.mkdir(parents=True, exist_ok=True)
                saved_admin = None
                if case == "directory":
                    path.mkdir()
                elif case == "independent":
                    path.mkdir()
                    stand_git(path, "init", "-q", "-b", self.branch)
                elif case in ("unregistered", "missing"):
                    stand_git(self.root, "worktree", "add", "-q", "-b", self.branch, str(path))
                    admin = Path((path / ".git").read_text().strip().split(": ", 1)[1])
                    if case == "unregistered":
                        saved_admin = self.root / "saved-admin"
                        admin.rename(saved_admin)
                    else:
                        shutil.rmtree(path)
                elif case == "nested":
                    # Ожидаемый путь находится внутри настоящей соседней копии.
                    path = neighbor / "inner"
                    path.mkdir()
                else:
                    destination = neighbor if case == "link" else self.root / "nonexistent"
                    path.symlink_to(destination, target_is_directory=True)
                if path.is_dir() and not path.is_symlink():
                    (path / "keep").write_text("контроль")
                before = {str(f.relative_to(path)): f.read_bytes()
                          for f in path.rglob("*") if f.is_file()} if path.is_dir() else {}
                link = path.readlink() if path.is_symlink() else None
                with mock.patch.object(workspace, "path", return_value=path):
                    self.assertIs(workspace.on_task_branch(self.TASK, self.branch), False)
                    result = workspace.classify_copy(self.TASK, self.branch, config.DEFAULT_TARGET)
                self.assertEqual(result["kind"], "untrusted")
                self.assertTrue(result["reason"].strip())
                self.assertEqual((neighbor / "keep").read_text(), "сосед")
                self.assertEqual((neighbor / ".git").read_bytes(), neighbor_git)
                if link is not None:
                    self.assertTrue(path.is_symlink())
                    self.assertEqual(path.readlink(), link)
                    path.unlink()
                    if case == "dangling":
                        self.assertFalse(destination.exists())
                elif path.exists():
                    self.assertEqual(before, {str(f.relative_to(path)): f.read_bytes()
                                             for f in path.rglob("*") if f.is_file()})
                    shutil.rmtree(path)
                if saved_admin is not None:
                    saved_admin.rename(admin)
                stand_git(self.root, "worktree", "prune", "--expire", "now")
                if case in ("unregistered", "missing"):
                    stand_git(self.root, "branch", "-D", self.branch)
                path = self.wt_path()
                self.assertEqual(stand_git(self.root, "show-ref"), refs)
        path, error = workspace.ensure(self.TASK, self.branch)
        self.assertFalse(error)
        self.assertIs(workspace.on_task_branch(self.TASK, self.branch), True)
        self.assertEqual(workspace.classify_copy(self.TASK, self.branch, config.DEFAULT_TARGET),
                         {"kind": "own", "reason": ""})

    def test_ac1_membership_and_exact_branch(self):
        """Связи Git и полное имя ветки отличают свою копию от подмены.

        Группа: долгоживущий
        Ловит мутацию: принимается чужой общий каталог, неверный корень,
        разорванная обратная регистрация, detached HEAD или префикс ветки.
        """
        self.assertTrue(hasattr(workspace, "classify_copy"), "классификатора ещё нет")
        from tests.sandbox import stand_git
        path, error = workspace.ensure(self.TASK, self.branch)
        self.assertFalse(error)
        neighbor = self.root / "neighbor"
        stand_git(self.root, "worktree", "add", "-q", "-b", "neighbor", str(neighbor))
        (neighbor / "keep").write_text("сосед")
        original = (path / ".git").read_bytes()
        admin = Path(original.decode().strip().split(": ", 1)[1])
        reverse = (admin / "gitdir").read_bytes()
        other = self.root / "independent"
        other.mkdir()
        stand_git(other, "init", "-q", "-b", self.branch)
        stand_git(other, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                  "commit", "--allow-empty", "-qm", "stand")
        for case in ("common", "root", "reverse", "detached", "detached-head",
                     "tag", "prefix", "reverse-prefix"):
            with self.subTest(case=case):
                expected = self.branch
                kind, ordinary = "untrusted", False
                if case == "common":
                    (path / ".git").write_text("gitdir: " + str(other / ".git") + "\n")
                elif case == "root":
                    stand_git(path, "config", "core.worktree", str(neighbor))
                elif case == "reverse":
                    # Соседняя административная запись: ветка точная, обратная связь чужая.
                    neighbor_admin = Path((neighbor / ".git").read_text().strip().split(": ", 1)[1])
                    neighbor_head = (neighbor_admin / "HEAD").read_bytes()
                    (neighbor_admin / "HEAD").write_text("ref: refs/heads/" + self.branch + "\n")
                    (path / ".git").write_bytes((neighbor / ".git").read_bytes())
                elif case.startswith("detached"):
                    stand_git(path, "checkout", "-q", "--detach")
                    if case == "detached-head":
                        expected = "HEAD"  # псевдоимя detached не ветка.
                elif case == "tag":
                    stand_git(path, "tag", self.branch)
                    kind, ordinary = "own", True
                elif case == "prefix":
                    stand_git(path, "checkout", "-q", "-b", "task/audit-extra")
                    expected, kind = "task/audit", "other"
                else:
                    stand_git(path, "checkout", "-q", "-b", "task/audit")
                    expected, kind = "task/audit-extra", "other"
                before = {str(f.relative_to(self.root)): f.read_bytes()
                          for f in self.root.rglob("*") if f.is_file() and not f.is_symlink()}
                self.assertIs(workspace.on_task_branch(self.TASK, expected), ordinary)
                result = workspace.classify_copy(self.TASK, expected, config.DEFAULT_TARGET)
                self.assertEqual(result["kind"], kind)
                self.assertEqual(bool(result["reason"].strip()), kind == "untrusted")
                self.assertEqual(before, {str(f.relative_to(self.root)): f.read_bytes()
                                         for f in self.root.rglob("*")
                                         if f.is_file() and not f.is_symlink()})
                (path / ".git").write_bytes(original)
                (admin / "gitdir").write_bytes(reverse)
                if case == "root":
                    stand_git(self.root, "config", "--unset", "core.worktree")
                if case == "reverse":
                    (neighbor_admin / "HEAD").write_bytes(neighbor_head)
                stand_git(path, "checkout", "-q", self.branch)
                self.assertEqual(workspace.classify_copy(self.TASK, self.branch, config.DEFAULT_TARGET),
                                 {"kind": "own", "reason": ""})

    def test_ac1_read_failures_and_strict_kinds(self):
        """Ошибка чтения остаётся недостоверностью до следующего запроса.

        Группа: долгоживущий
        Ловит мутацию: ошибка Git переименована в отсутствие либо скрыта
        повторным чтением; неполный ответ принят как достоверный.
        """
        self.assertTrue(hasattr(workspace, "classify_copy"), "классификатора ещё нет")
        from tests.sandbox import strip_dash_c
        for expected in ("absent", "own", "other"):
            if expected == "own":
                path, error = workspace.ensure(self.TASK, self.branch)
                self.assertFalse(error)
            elif expected == "other":
                self.git("checkout", "-q", "-b", "different", cwd=path)
            self.assertEqual(workspace.classify_copy(self.TASK, self.branch, config.DEFAULT_TARGET),
                             {"kind": expected, "reason": ""})
        self.git("checkout", "-q", self.branch, cwd=path)
        original_run = subprocess.run
        for stage, mode in (("registration", "error"), ("registration", "empty"),
                            ("root", "error"), ("common", "error"), ("head", "error"),
                            ("registration", "malformed"), ("root", "malformed"),
                            ("registration", "once")):
            for interface in (workspace.on_task_branch, workspace.classify_copy):
                with self.subTest(stage=stage, mode=mode, interface=interface.__name__):
                    used = []
                    def read(argv, *args, **kwargs):
                        command = strip_dash_c(argv[1:])
                        matches = ((stage == "registration" and command[:2] == ("worktree", "list"))
                                   or (stage == "root" and command[:1] == ("rev-parse",)
                                       and "--show-toplevel" in command)
                                   or (stage == "common" and command[:1] == ("rev-parse",)
                                       and "--git-common-dir" in command)
                                   or (stage == "head" and (command[:1] == ("symbolic-ref",)
                                       or "--abbrev-ref" in command)))
                        if matches and (mode != "once" or not used):
                            used.append(True)
                            if mode in ("error", "once"):
                                return subprocess.CompletedProcess(argv, 128, "", "контрольная ошибка чтения")
                            return subprocess.CompletedProcess(argv, 0,
                                                               "???\n" if mode == "malformed" else "", "")
                        return original_run(argv, *args, **kwargs)
                    before = {str(f.relative_to(self.root)): f.read_bytes()
                              for f in self.root.rglob("*") if f.is_file() and not f.is_symlink()}
                    with mock.patch.object(subprocess, "run", read):
                        result = interface(self.TASK, self.branch, config.DEFAULT_TARGET)
                    self.assertEqual(before, {str(f.relative_to(self.root)): f.read_bytes()
                                              for f in self.root.rglob("*")
                                              if f.is_file() and not f.is_symlink()})
                    self.assertTrue(used, "ошибка не попала в обязательное чтение")
                    if interface is workspace.on_task_branch:
                        self.assertIs(result, False)
                    else:
                        self.assertEqual(result["kind"], "untrusted")
                        self.assertTrue(result["reason"].strip())
                    self.assertEqual(workspace.classify_copy(self.TASK, self.branch, config.DEFAULT_TARGET),
                                     {"kind": "own", "reason": ""})


class RemoveTest(RealGitWorkspaceTest):

    def test_removes_a_registered_worktree(self):
        path, _error = workspace.ensure(self.TASK, self.branch)
        self.assertTrue(path.is_dir())

        note = workspace.remove(self.TASK)

        self.assertFalse(path.exists())
        self.assertNotIn(str(path), self.worktree_list())
        self.assertIn(str(path), note)

    def test_reports_nothing_to_remove_when_not_registered(self):
        note = workspace.remove(self.TASK)

        self.assertIn("не найден", note)
        self.assertIn(str(self.wt_path()), note)

    def test_repeated_remove_is_not_an_error(self):
        workspace.ensure(self.TASK, self.branch)
        workspace.remove(self.TASK)

        note = workspace.remove(self.TASK)

        self.assertIn("не найден", note)

    def test_failure_with_empty_stderr_still_reports_a_reason(self):
        """Review T045 итерация 1 замечание 2: `git worktree remove`
        отказал (returncode != 0), но ничего не написал в stderr — как
        `ensure()` на тот же вырожденный случай, отчёт не пустая строка.

        Ловит мутацию: отказ `worktree remove` в клоне с пустым stderr
        даёт пустой отчёт."""
        workspace.ensure(self.TASK, self.branch)
        real_git = gitcmd.git

        def failing_git(*args: str) -> subprocess.CompletedProcess:
            if strip_dash_c(args)[:2] == ("worktree", "remove"):
                return subprocess.CompletedProcess(list(args), 1, "", "")
            return real_git(*args)

        with mock.patch.object(gitcmd, "git", failing_git):
            note = workspace.remove(self.TASK)

        self.assertIn("не убран", note)
        self.assertIn("вернул", note)


class CmdWorkspaceTest(RealGitWorkspaceTest):

    def test_prints_the_worktree_path(self):
        out = self.capture(workspace.cmd_workspace, self.TASK)

        expected = self.wt_path()
        self.assertIn(str(expected), out)
        self.assertTrue(expected.is_dir())

    def test_repeated_call_returns_the_same_path(self):
        first = self.capture(workspace.cmd_workspace, self.TASK)

        second = self.capture(workspace.cmd_workspace, self.TASK)

        expected = self.wt_path()
        self.assertIn(str(expected), first)
        self.assertIn(str(expected), second)
        self.assertEqual(self.worktree_list().count(str(expected)), 1)

    def test_exits_with_a_reason_when_worktree_add_fails(self):
        """Ловит мутацию: `cmd_workspace` при отказе `git -C <клон>
        worktree add` выходит без причины."""
        real_git = gitcmd.git

        def failing_git(*args: str) -> subprocess.CompletedProcess:
            if strip_dash_c(args)[:2] == ("worktree", "add"):
                return subprocess.CompletedProcess(
                    list(args), 128, "", "fatal: не удалось")
            return real_git(*args)

        with mock.patch.object(gitcmd, "git", failing_git):
            with self.assertRaises(SystemExit) as ctx:
                self.capture(workspace.cmd_workspace, self.TASK)

        self.assertIn("не удалось", str(ctx.exception))


class CmdWorkspaceLeaseTest(RealGitWorkspaceTest):
    """SPEC T044 требование 2, review T045 итерация 1 замечание 1:
    `workspace <id>` — мутирующая команда задачи как и остальные, берёт
    lease перед `git worktree add` (по образцу
    `tests.test_auto_cycle.AutoLeaseTest`)."""

    def test_foreign_fresh_lease_refuses_without_creating_a_worktree(self):
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-holder", 999, "holder-host", store.now()))
        conn.commit()

        with self.assertRaises(SystemExit) as ctx:
            self.capture(workspace.cmd_workspace, self.TASK, "sess-caller")

        self.assertIn("sess-holder", str(ctx.exception))
        self.assertIn("holder-host", str(ctx.exception))
        self.assertNotIn(str(self.wt_path()), self.worktree_list())

    def test_own_fresh_lease_is_released_after_the_call(self):
        self.capture(workspace.cmd_workspace, self.TASK, "sess-a")

        self.assertIsNone(store.lease_row(store.db(), self.TASK),
                          "cmd_workspace не отпустила взятый ею с нуля lease")


class CloneIdentityTest(RealGitSandbox):
    """Клон, заведённый пультом (`workspace.ensure_clone`), несёт
    идентичность коммитера главной копии: `git clone` локальный конфиг не
    переносит, а коммиты задачи (подтяжка `main`, мерж, чекпоинты) с этапа 2
    ADR-0021 (п.1) идут в клоне и его рабочих копиях."""

    ARTEL_CLONE_IS_ROOT = False

    def test_clone_inherits_the_main_copy_identity(self):
        """Ловит мутацию: `ensure_clone` не переносит идентичность главной
        копии в локальный конфиг клона (или пишет её не под тем ключом) —
        там, где `user.name`/`user.email` заданы только в главной копии
        (песочницы CI), подтяжка `main` и мерж в клоне отказывали бы
        «Committer identity unknown»."""
        origin = self.root.parent / f"{self.root.name}-origin.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(self.root),
                        str(origin)], check=True, capture_output=True)
        self.addCleanup(shutil.rmtree, origin, True)
        config.TARGETS.write_text(
            "targets:\n" + _PROJECT_TARGET_ENTRY.format(
                name=config.DEFAULT_TARGET, base=config.MAIN_BRANCH).replace(
                f"file:///nonexistent/{config.DEFAULT_TARGET}", str(origin)),
            encoding="utf-8")

        clone, error = workspace.ensure_clone(config.DEFAULT_TARGET)

        self.assertIsNone(error)
        for key, value in (("user.name", "artel tests"),
                           ("user.email", "artel@example.invalid")):
            res = subprocess.run(["git", "-C", str(clone), "config",
                                  "--local", "--get", key],
                                 capture_output=True, text=True)
            self.assertEqual(res.stdout.strip(), value, key)


if __name__ == "__main__":
    unittest.main()
