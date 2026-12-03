"""Тесты перехвата git в песочнице.

SPEC 01M1QHQ277PQQA894X97RVEX9Y, требования 1, 4. Постоянное покрытие
модуля
песочницы — приёмочные тесты задачи (`tasks/01M1QHQ277PQQA894X97RVEX9Y/
acceptance_tests/`) проверяют то же поведение сквозным путём через
`TmpRootTest`/`gitcmd.git`; здесь — сами модульные функции, отдельно от
конкретной песочницы, которая их использует.
"""
import configparser
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from shutil import copytree
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tests.sandbox import (_clone_stub_template, _is_local_git_address,  # noqa: E402
                           _network_git_command_denial, _real_git_template,
                           artel_target_entry, network_guarded_real_run)


class IsLocalGitAddressTest(unittest.TestCase):

    def test_file_url_is_local(self):
        self.assertTrue(_is_local_git_address("file:///tmp/origin.git"))

    def test_absolute_path_is_local(self):
        self.assertTrue(_is_local_git_address("/tmp/origin.git"))

    def test_bare_remote_name_is_local(self):
        """Голое имя remote'а (`origin`, `acme`) — не URL, git резолвит
        его сам из локального конфига репозитория (T048/T053)."""
        self.assertTrue(_is_local_git_address("origin"))

    def test_loopback_http_hosts_are_local(self):
        self.assertTrue(_is_local_git_address("http://localhost:8080/x"))
        self.assertTrue(_is_local_git_address("http://127.0.0.1:9/x"))

    def test_dns_hostname_https_is_not_local(self):
        self.assertFalse(
            _is_local_git_address("https://example.invalid/repo.git"))

    def test_host_merely_prefixed_by_loopback_ip_is_not_local(self):
        """`127.0.0.1.evil.example` — DNS-имя, лишь начинающееся с
        loopback-адреса, не сам loopback (точное сравнение хоста)."""
        self.assertFalse(
            _is_local_git_address("http://127.0.0.1.evil.example/x"))


class NetworkGitCommandDenialTest(unittest.TestCase):

    def test_fetch_with_dns_address_is_denied(self):
        denial = _network_git_command_denial(
            ["git", "fetch", "-q", "https://example.invalid/sled", "main"],
            want_text=True)
        self.assertIsNotNone(denial)
        self.assertNotEqual(0, denial.returncode)
        self.assertIn("сеть в тестах запрещена: fetch", denial.stderr)
        self.assertIn("https://example.invalid/sled", denial.stderr)

    def test_dash_c_prefix_is_skipped_when_locating_the_subcommand(self):
        """`git -C <repo> fetch ...` (`gitcmd.in_repo`) — адрес ищется
        после подкоманды, а не путается с `-C`."""
        denial = _network_git_command_denial(
            ["git", "-C", "/some/repo", "fetch", "https://example.invalid/x"],
            want_text=True)
        self.assertIsNotNone(denial)
        self.assertIn("сеть в тестах запрещена: fetch", denial.stderr)

    def test_local_address_is_not_denied(self):
        self.assertIsNone(_network_git_command_denial(
            ["git", "fetch", "-q", "/tmp/bare.git", "main"], want_text=True))

    def test_non_network_subcommand_is_not_denied(self):
        self.assertIsNone(_network_git_command_denial(
            ["git", "status", "--porcelain"], want_text=True))

    def test_bytes_mode_stderr_matches_text_flag(self):
        denial = _network_git_command_denial(
            ["git", "push", "https://example.invalid/x", "main"],
            want_text=False)
        self.assertIsInstance(denial.stderr, bytes)
        self.assertIn("сеть в тестах запрещена: push".encode(), denial.stderr)


class NetworkGuardedRealRunTest(unittest.TestCase):

    def test_dns_address_is_denied_without_touching_real_subprocess(self):
        with mock.patch("tests.sandbox._REAL_RUN") as real_run:
            res = network_guarded_real_run(
                ["git", "ls-remote", "https://example.invalid/x", "main"],
                capture_output=True, text=True)

        real_run.assert_not_called()
        self.assertNotEqual(0, res.returncode)
        self.assertIn("сеть в тестах запрещена: ls-remote", res.stderr)

    def test_non_network_command_passes_through_to_real_subprocess(self):
        fake_result = subprocess.CompletedProcess(["git", "status"], 0, "", "")
        with mock.patch("tests.sandbox._REAL_RUN",
                        return_value=fake_result) as real_run:
            res = network_guarded_real_run(["git", "status"], cwd="/tmp")

        real_run.assert_called_once_with(["git", "status"], cwd="/tmp")
        self.assertEqual(0, res.returncode)


class SandboxFixtureBuildersTest(unittest.TestCase):

    def test_git_templates_and_copies_disable_background_maintenance(self):
        """Шаблоны и их копии сохраняют настройки в локальном .git/config.

        Ловит мутацию: снятие gc.auto=0 или maintenance.auto=false
        разрешает фоновое обслуживание git при копировании шаблона.
        """
        for template in (_clone_stub_template(), _real_git_template()):
            with self.subTest(template=template.name):
                with tempfile.TemporaryDirectory() as tmp:
                    copied = copytree(template, Path(tmp) / "copied")
                    for repo in (template, copied):
                        config_file = repo / ".git" / "config"
                        git_config = configparser.ConfigParser()
                        self.assertEqual([str(config_file)],
                                         git_config.read(config_file))
                        self.assertEqual("0", git_config["gc"]["auto"])
                        self.assertEqual("false",
                                         git_config["maintenance"]["auto"])

    def test_artel_entry_keeps_profile_when_url_is_replaced(self):
        """Подстановка URL сохраняет тестовый профиль записи артели.

        Ловит мутацию: подстановка URL выбрасывает test_profile из записи артели.
        """
        entry = artel_target_entry(url="file:///tmp/artel-origin.git")
        self.assertIn("url: file:///tmp/artel-origin.git\n", entry)
        self.assertIn("    test_profile:\n", entry)
        self.assertIn("      long_lived_dir: tests\n", entry)

    def test_ac1_warm_stand_templates_copy_without_git(self):
        """Прогретый шаблон стенда копируется без единого запуска git.

        Группа: долгоживущий

        Сначала проверяется сам счётчик: один `stand_git` внутри
        `count_git_launches()` — ровно одна запись. Затем для каждого из
        четырёх видов стенда (клон с origin, клон без origin, origin
        `add_synced_origin`, корень `GitignoreCommittedRealGitSandbox`) —
        свой подтест: прогревающее построение того же вида в одной
        песочнице, затем построение в новой песочнице под счётчиком — ноль
        запусков git. В конце, вне подтестов, контроль: после нового коммита
        в репозитории песочницы `add_synced_origin()` идёт прежним путём —
        ровно `init`, `remote`, `push`, и ветка базы в bare указывает на
        новый HEAD.

        Ловит мутацию: шаблона нет (помощники строят стенд настоящим git
        как прежде) — в подтестах 7, 4, 3 и 2 запуска вместо 0.
        Ловит мутацию: ключ шаблона никогда не совпадает (в ключ попал путь
        дома или временного каталога песочницы) — второе построение снова
        строит шаблон, запусков больше нуля.
        Ловит мутацию: копия готового origin при сдвинутом HEAD — в
        контроле 0 запусков вместо трёх, ветка bare на старом коммите.
        Ловит мутацию: счётчик не видит запусков через `_REAL_RUN` —
        запуск `stand_git` не записан, записей 0 вместо 1.
        """
        from tests import sandbox
        assert hasattr(sandbox, "count_git_launches")
        import contextlib

        from orchestrator import config

        def subcommands(calls):
            names = []
            for argv in calls:
                tokens = argv.split() if isinstance(argv, str) else [
                    str(token) for token in argv]
                tokens = tokens[1:]
                while tokens[:1] in (["-C"], ["-c"]):
                    tokens = tokens[2:]
                names.append(tokens[0] if tokens else "")
            return names

        def open_sandbox(stack, cls):
            sb = cls()
            stack.callback(sb.doCleanups)
            sb.setUp()
            return sb

        with contextlib.ExitStack() as stack:
            sb = open_sandbox(stack, sandbox.RealGitSandbox)
            with sandbox.count_git_launches() as calls:
                sandbox.stand_git(sb.root, "rev-parse", "HEAD")
            self.assertEqual(1, len(calls), calls)

        def warm_project_repo(origin):
            def build(stack):
                open_sandbox(stack, sandbox.RealGitSandbox)
                sandbox.make_project_repo("demo", origin=origin)
            return build

        def warm_synced_origin(stack):
            open_sandbox(stack, sandbox.RealGitSandbox).add_synced_origin()

        def warm_gitignore(stack):
            open_sandbox(stack, sandbox.GitignoreCommittedRealGitSandbox)

        def measure_project_repo(origin):
            def build(stack):
                open_sandbox(stack, sandbox.RealGitSandbox)
                with sandbox.count_git_launches() as calls:
                    sandbox.make_project_repo("demo", origin=origin)
                return calls
            return build

        def measure_synced_origin(stack):
            sb = open_sandbox(stack, sandbox.RealGitSandbox)
            with sandbox.count_git_launches() as calls:
                sb.add_synced_origin()
            return calls

        def measure_gitignore(stack):
            sb = sandbox.GitignoreCommittedRealGitSandbox()
            stack.callback(sb.doCleanups)
            with sandbox.count_git_launches() as calls:
                sb.setUp()
            return calls

        cases = (
            ("make_project_repo с origin", warm_project_repo(True),
             measure_project_repo(True)),
            ("make_project_repo без origin", warm_project_repo(False),
             measure_project_repo(False)),
            ("add_synced_origin", warm_synced_origin, measure_synced_origin),
            ("GitignoreCommittedRealGitSandbox.setUp", warm_gitignore,
             measure_gitignore),
        )
        for label, warm, measure in cases:
            with self.subTest(стенд=label):
                with contextlib.ExitStack() as stack:
                    warm(stack)
                    calls = measure(stack)
                    self.assertEqual([], calls, f"{label}: запуски git {calls}")

        with contextlib.ExitStack() as stack:
            sb = open_sandbox(stack, sandbox.RealGitSandbox)
            sb.git("commit", "-q", "--allow-empty", "-m", "сдвиг HEAD")
            head = sb.git("rev-parse", "HEAD").strip()
            with sandbox.count_git_launches() as calls:
                origin = sb.add_synced_origin()
            self.assertEqual(["init", "remote", "push"], subcommands(calls),
                             calls)
            self.assertEqual(head, sandbox.stand_git(
                origin, "rev-parse",
                f"refs/heads/{config.MAIN_BRANCH}").strip())

    def test_ac2_template_stand_equals_fallback_stand(self):
        """Стенд копией шаблона неотличим от стенда прежнего пути.

        Группа: долгоживущий

        Окружение — без `GIT_AUTHOR_*` и `GIT_COMMITTER_*`. Для каждого из
        четырёх стендов (клон с origin, клон без origin, `add_synced_origin`
        на `RealGitSandbox` и на `GitignoreCommittedRealGitSandbox`) —
        подтест: первый стенд копией получает коммит, `push` в свой origin
        (если он есть) и правку `.git/config`; следующий стенд копией в
        новой песочнице от этого не меняется — его `stand_state` не равно
        состоянию изменённого и равно `stand_state` того же стенда,
        построенного внутри `no_stand_templates()`, где запусков git ровно
        7, 4, 3 и 2 + 3 (`setUp()` целиком после прогрева
        `RealGitSandbox`, затем `add_synced_origin`). Клон с origin
        отличается от клона без origin, `remote.origin.url` клона — путь
        bare-копии в песочнице теста. Отдельный подтест: при
        фиксированных `GIT_AUTHOR_*`/`GIT_COMMITTER_*` первый коммит клонов
        `make_project_repo` и коммит `gitignore` несут автора и коммитера
        окружения; клон, построенный после этого без переменных, — с
        прежним автором `artel tests`.

        Ловит мутацию: `no_stand_templates()` не переключает путь — внутри
        блока 0 запусков вместо 7.
        Ловит мутацию: `stand_state` не видит ссылок и коммитов — состояние
        изменённого стенда равно состоянию свежей копии.
        Ловит мутацию: клон и bare скопированы из шаблонов разных построений
        — `refs/remotes/origin/<база>` клона и `<база>` bare на разных
        коммитах, состояние копии не равно прежнему пути.
        Ловит мутацию: адрес origin в копии не переписан — url указывает на
        шаблон, а не на bare-копию песочницы.
        Ловит мутацию: ключ шаблона без окружения — первый коммит под
        переменными окружения с автором `artel tests`.
        Ловит мутацию: нет `refs/remotes/origin/<база>` или настройки
        `fetch` — состояние копии не равно прежнему пути.
        Ловит мутацию: шаблон `.gitignore` без коммита или с другим текстом
        — состояние корня `GitignoreCommittedRealGitSandbox` не равно.
        Ловит мутацию: в копию попали файлы, которых прежний путь не
        создаёт, — список файлов и `status` копии не равны прежнему пути.
        """
        from tests import sandbox
        assert hasattr(sandbox, "no_stand_templates")
        import contextlib
        import os

        from orchestrator import config

        main = config.MAIN_BRANCH
        identity_keys = ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL",
                         "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")
        identity = {"GIT_AUTHOR_NAME": "Автор Окружения",
                    "GIT_AUTHOR_EMAIL": "author@env.invalid",
                    "GIT_COMMITTER_NAME": "Коммитер Окружения",
                    "GIT_COMMITTER_EMAIL": "committer@env.invalid"}
        people = "--format=%an|%ae|%cn|%ce"

        def open_sandbox(stack, cls):
            sb = cls()
            stack.callback(sb.doCleanups)
            sb.setUp()
            return sb

        def project_stand(stack, origin):
            sb = open_sandbox(stack, sandbox.RealGitSandbox)
            clone = sandbox.make_project_repo("demo", origin=origin)
            stand = {"clone": clone}
            if origin:
                stand["bare"] = clone.parent / "origin.git"
            return sb, stand

        def project_fallback(origin, launches):
            def build(stack):
                sb = open_sandbox(stack, sandbox.RealGitSandbox)
                with sandbox.no_stand_templates():
                    with sandbox.count_git_launches() as calls:
                        clone = sandbox.make_project_repo("demo", origin=origin)
                self.assertEqual(launches, len(calls), calls)
                stand = {"clone": clone}
                if origin:
                    stand["bare"] = clone.parent / "origin.git"
                return sb, stand
            return build

        def project_copy(origin):
            def build(stack):
                return project_stand(stack, origin)
            return build

        def synced_copy(cls):
            def build(stack):
                sb = open_sandbox(stack, cls)
                return sb, {"clone": sb.root, "bare": sb.add_synced_origin()}
            return build

        def synced_fallback(stack):
            sb = open_sandbox(stack, sandbox.RealGitSandbox)
            with sandbox.no_stand_templates():
                with sandbox.count_git_launches() as calls:
                    bare = sb.add_synced_origin()
            self.assertEqual(3, len(calls), calls)
            return sb, {"clone": sb.root, "bare": bare}

        def gitignore_fallback(stack):
            open_sandbox(stack, sandbox.RealGitSandbox)
            sb = sandbox.GitignoreCommittedRealGitSandbox()
            stack.callback(sb.doCleanups)
            with sandbox.no_stand_templates():
                with sandbox.count_git_launches() as calls:
                    sb.setUp()
            self.assertEqual(2, len(calls), calls)
            with sandbox.no_stand_templates():
                with sandbox.count_git_launches() as calls:
                    bare = sb.add_synced_origin()
            self.assertEqual(3, len(calls), calls)
            return sb, {"clone": sb.root, "bare": bare}

        cases = (
            ("make_project_repo с origin", project_copy(True),
             project_fallback(True, 7)),
            ("make_project_repo без origin", project_copy(False),
             project_fallback(False, 4)),
            ("add_synced_origin на RealGitSandbox",
             synced_copy(sandbox.RealGitSandbox), synced_fallback),
            ("add_synced_origin на GitignoreCommittedRealGitSandbox",
             synced_copy(sandbox.GitignoreCommittedRealGitSandbox),
             gitignore_fallback),
        )
        with mock.patch.dict(os.environ):
            for name in [name for name in os.environ
                         if name.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))]:
                os.environ.pop(name)
            states = {}
            for label, copy, fallback in cases:
                with self.subTest(стенд=label), contextlib.ExitStack() as stack:
                    _prev_sb, prev = copy(stack)
                    sandbox.stand_git(prev["clone"], "commit", "-q",
                                      "--allow-empty", "-m", "после копии")
                    if "bare" in prev:
                        sandbox.stand_git(prev["clone"], "push", "-q",
                                          "origin", main)
                    sandbox.stand_git(prev["clone"], "config",
                                      "artel.edited", "yes")
                    next_sb, nxt = copy(stack)
                    _ref_sb, ref = fallback(stack)
                    state = sandbox.stand_state(nxt)
                    states[label] = state
                    self.assertEqual(sandbox.stand_state(ref), state)
                    self.assertNotEqual(sandbox.stand_state(prev), state)
                    if label == "make_project_repo с origin":
                        url = Path(sandbox.stand_git(
                            nxt["clone"], "config", "--get",
                            "remote.origin.url").strip())
                        self.assertEqual(nxt["bare"].resolve(), url.resolve())
                        self.assertTrue(url.resolve().is_relative_to(
                            next_sb.root.resolve()), url)
            self.assertNotEqual(states.get("make_project_repo с origin"),
                                states.get("make_project_repo без origin"))

            with self.subTest(стенд="автор и коммитер из окружения"):
                expected = "|".join(identity[key] for key in identity_keys)
                with mock.patch.dict(os.environ, identity), \
                        contextlib.ExitStack() as stack:
                    for origin in (True, False):
                        _sb, stand = project_stand(stack, origin)
                        self.assertEqual(expected, sandbox.stand_git(
                            stand["clone"], "log", "-1", people,
                            main).strip(), f"origin={origin}")
                    sb = open_sandbox(stack,
                                      sandbox.GitignoreCommittedRealGitSandbox)
                    self.assertEqual(expected + "|gitignore", sandbox.stand_git(
                        sb.root, "log", "-1", people + "|%s",
                        "HEAD").strip())
                with contextlib.ExitStack() as stack:
                    _sb, stand = project_stand(stack, True)
                    self.assertEqual(
                        "artel tests|artel@example.invalid|"
                        "artel tests|artel@example.invalid",
                        sandbox.stand_git(stand["clone"], "log", "-1", people,
                                          main).strip())


if __name__ == "__main__":
    unittest.main()
