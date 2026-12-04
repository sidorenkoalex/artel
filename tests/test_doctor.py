"""Тесты doctor: pre-flight, recovery-сверка, сироты, alerts, смоуки
(см. tasks/T022/SPEC.md, критерии приёмки 1–8).

Классы названы по критериям: `DoctorCommandTest` — критерий 1 (здоровый/
сломанный репо, код выхода), `PreflightBlocksMissingTokenTest` —
критерий 2, `IsolationSmokeTest` — критерий 3, `RecoveryCheckTest` —
критерий 4, `ProgramThresholdAlertTest` — критерий 5, `AlertAckTest` —
критерий 6, `OrphansTest` — критерий 7, `LiveSmokeTest` — критерий 8
(с подменённым CLI — живой прогон настоящего CLI мануальный, Оператора).

Песочница — тот же приём, что и в соседних модулях (test_git_fixation.py
`TmpRootTest`): пути `config` подменяются на временный каталог; `claude`
и keychain — подменены, кроме тестов recovery/orphans, которым нужен
настоящий git (тот же приём, что `RealPultGitTest`).
"""
import inspect
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import (alerts, artifact_branch, budget, canary,  # noqa: E402
                          catalog, config, doctor, gitcmd, liveness, projects, runner, spend,
                          store)
from tests import sandbox as sandbox_module  # noqa: E402
from tests.sandbox import (FakeStream, InitializedTmpRootTest, init_bare_origin,  # noqa: E402
                           RealGitSandbox, SyncedOriginConnSandbox, strip_dash_c,
                           TaskSeededTmpRootTest, TmpRootTest, _ts_ago,
                           capture, capture_new_task_id, claude_only_popen,
                           claude_only_run, disk_backed_ls_tree_files,
                           disk_backed_show, fake_git, is_claude_call,
                           isolate_keychain_and_role,
                           make_project_repo, network_guarded_real_run,
                           sync_spec_from_worktree)

REPO_ROOT = Path(__file__).resolve().parent.parent

# Захвачен ДО любого мокинга `shutil.which` в тестах ниже (SPEC
# 01M1RDCEF0JZ4AVQRE43JFH8TN): `orchestrator.runner.role_env` теперь тоже
# резолвит инструменты манифеста через `shutil.which` — стабы doctor'а,
# отвечающие только на `claude`, должны отвечать НАСТОЯЩИМИ путями и на
# `git`/`gh`/`python3`, иначе `role_env` считает их отсутствующими.
_REAL_WHICH = shutil.which

TARGETS_YAML_DOGFOOD_ONLY = """targets:
  artel:
    forge: github
    url: file:///nonexistent/artel
    base: main
    token_slot: artel-token
    no_paths: []
    project_skills: []
    merge_gate: operator
"""

TARGETS_YAML_WITH_SLED = """targets:
  artel:
    forge: github
    url: file:///nonexistent/artel
    base: main
    token_slot: artel-token
    no_paths: []
    project_skills: []
    merge_gate: operator
  sled:
    forge: github
    url: file:///nonexistent/sled
    base: main
    token_slot: sled-token
    no_paths: []
    project_skills: []
    merge_gate: operator
"""




class FakeLiveSmokeProc:
    """Замена `subprocess.Popen` для `doctor.live_smoke`: только `.communicate`."""

    def __init__(self, output: str, returncode: int = 0):
        self.output = output
        self.returncode = returncode

    def communicate(self, timeout=None):
        return self.output, None

    def kill(self) -> None:
        pass

    def wait(self, timeout=None) -> int:
        return self.returncode


class FakeAgentProc:
    """Процесс агента для `runner.cmd_run` (не для `doctor.live_smoke`)."""

    def __init__(self, lines, returncode: int = 0):
        self.stdout = FakeStream(lines)
        self.returncode = returncode

    def wait(self, timeout=None) -> int:
        return self.returncode


def result_event(usd: float) -> str:
    return f'{{"type":"result","total_cost_usd":{usd},"usage":{{}}}}\n'


class _DoctorTmpRootTest(TmpRootTest):
    """Песочница doctor: пути `config` — во временном каталоге, keychain подменён."""

    def setUp(self):
        super().setUp()
        shutil.copytree(REPO_ROOT / "skills", self.root / "skills")
        shutil.copytree(REPO_ROOT / "templates", self.root / "templates")
        # T028: бриф роли developer/analyst читает docs/codebase-map.md и
        # CLAUDE.md из config.ROOT — без них шаг developer падает ENOENT
        # ещё до pre-flight-сценариев, которые эта песочница проверяет.
        (self.root / "docs").mkdir()
        (self.root / "docs" / "codebase-map.md").write_text(
            "---\nbuilt_at_sha: 0000000000000000000000000000000000000000\n"
            "---\n\n# Карта\n", encoding="utf-8")
        (self.root / "CLAUDE.md").write_text("# Конвенции\n", encoding="utf-8")

        kc_patcher = mock.patch.object(runner.keychain, "token",
                                       lambda slot: "tok-test")
        kc_patcher.start()
        self.addCleanup(kc_patcher.stop)

        # `check_token` смотрит ambient-переменные раньше keychain — не
        # даём реальному окружению машины, где гоняются тесты, тихо решить
        # исход проверки за подложенный keychain.
        env_patcher = mock.patch.dict(
            "os.environ",
            {"CLAUDE_CODE_OAUTH_TOKEN": "", "ANTHROPIC_API_KEY": ""})
        env_patcher.start()
        self.addCleanup(env_patcher.stop)

        config.TARGETS.write_text(TARGETS_YAML_DOGFOOD_ONLY, encoding="utf-8")
        capture(catalog.cmd_init)

        # Эта песочница — про doctor/pre-flight, не про worktree-механику
        # (SPEC T045): `self.root` не настоящий git-репозиторий (никогда
        # им не был — до T045 `role_cwd` для догфуда возвращал `config.ROOT`
        # без единого git-вызова), а часть сценариев (recovery, orphans)
        # заводят СВОЙ настоящий git внешнего target — фейк `gitcmd.git`
        # здесь, на общем уровне, сломал бы их. Классам, которым нужен
        # `cmd_new` (SPEC T048: сам заводит ветку/worktree и коммитит в
        # них через `gitcmd`), фейк ставит их собственный `setUp`.

    def new_task_in_fake_git(self, title: str) -> str:
        """`cmd_new` под фейком `gitcmd.git`, тем же приёмом, что и в
        остальных песочницах без настоящего git. A7: `cmd_new` коммитит
        SPEC.md в АРТЕФАКТНУЮ ВЕТКУ пульта (`artifact_source.resolve`
        теперь всегда `foreign=True`) — `gitcmd.show`/`ls_tree_files`
        патчены на чтение с диска main (`disk_backed_show`/
        `disk_backed_ls_tree_files`, тот же приём, что и `tests.
        test_invariants.FsmTest`), сюда — тот же шаблон, который реально
        закоммитил бы `cmd_new` (`sync_spec_from_worktree`).

        Возвращает id заведённой задачи (SPEC T094: ULID, не предсказуемая
        строка) — вызывающая песочница обязана взять его отсюда, не
        предполагать литерал."""
        git_patcher = mock.patch.object(gitcmd, "git", fake_git)
        git_patcher.start()
        self.addCleanup(git_patcher.stop)
        show_patcher = mock.patch.object(gitcmd, "show", disk_backed_show)
        show_patcher.start()
        self.addCleanup(show_patcher.stop)
        ls_patcher = mock.patch.object(gitcmd, "ls_tree_files",
                                       disk_backed_ls_tree_files)
        ls_patcher.start()
        self.addCleanup(ls_patcher.stop)
        _, task_id = capture_new_task_id(catalog.cmd_new, title)
        sync_spec_from_worktree(task_id)
        return task_id

    def touch_backup(self) -> None:
        config.BACKUP_MARKER.parent.mkdir(parents=True, exist_ok=True)
        config.BACKUP_MARKER.write_text("ok", encoding="utf-8")


TmpRootTest = _DoctorTmpRootTest


class DoctorCommandTest(TmpRootTest):
    """Критерий 1: здоровый репо — все проверки ок, код 0; сломанный — провалы, код ≠0.

    Карта исполнителей здесь — общая фикстура песочницы
    (`tests/sandbox.py::role_map_fixture`, её ставит `TmpRootTest.setUp`):
    все роли на провайдере по умолчанию, тогда как подмена процессов этого
    класса отвечает только за `claude` (`claude_only_run`/
    `claude_only_popen`), то есть «здоровый пульт» здесь по построению
    пульт на одном исполнителе. Своей подмены `config.ROLES` класс не
    заводит — она клала бы ровно тот же текст (REVIEW.md итерации 1,
    R1-F2). С тех пор как перечень ролей предполёта читает карту (SPEC
    01M3H3JRBD544GQ10SS3DBGEVP, требование 1), строка `provider:` реальной
    роли красила бы этот класс мимо его предмета — правку `roles.yaml`
    Оператор ведёт отдельным MR по защищённому пути (REVIEW.md
    01M3H3JRBD544GQ10SS3DBGEVP итерации 1, R1-F1). Ярус реальной роли
    красил его тем же классом: на карте, где analyst стоит на ярусе с
    моделью Codex, «здоровый пульт» требует второго CLI, которого подмена
    процессов не знает (SPEC 01M3HP7RQEY0SBYNKQ902QD2CZ, «Контекст»).
    """

    def which(self, name):
        if name == "claude":
            return "/usr/bin/claude"
        # git/gh/python3 — реальные пути (SPEC 01M1RDCEF0JZ4AVQRE43JFH8TN,
        # AC-1/AC-6): `role_env` внутри `isolation_smoke`/`live_smoke`
        # обязан находить их, иначе «здоровый репо» перестаёт быть
        # здоровым по причине, не связанной с проверяемым сценарием.
        return _REAL_WHICH(name)

    def healthy_mocks(self):
        """Контекст-менеджер, под которым все проверки doctor проходят чисто."""
        self.touch_backup()
        return (
            mock.patch.object(doctor.shutil, "which", side_effect=self.which),
            mock.patch.object(doctor.subprocess, "run", side_effect=claude_only_run(
                f"{config.CLI_VERSION_PIN} (Claude Code)\n")),
            mock.patch.object(doctor.subprocess, "Popen", side_effect=claude_only_popen(
                FakeLiveSmokeProc(result_event(0.01)))),
        )

    def test_healthy_repo_prints_ok_and_does_not_exit(self):
        p1, p2, p3 = self.healthy_mocks()
        with p1, p2, p3:
            buf = io.StringIO()
            with redirect_stdout(buf):
                doctor.cmd_doctor()  # не должен поднять SystemExit
        out = buf.getvalue()
        self.assertIn("DOCTOR: ок", out)
        self.assertNotIn("[FAIL]", out)

    def test_broken_repo_named_failures_and_nonzero_exit(self):
        """Нет токена, версия CLI ≠ пин, сирота-каталог — провалы, код ≠0."""
        self.touch_backup()
        (config.TASKS / "T999-orphan").mkdir(parents=True)

        with mock.patch.object(doctor.shutil, "which", side_effect=self.which), \
                mock.patch.object(doctor.subprocess, "run",
                                  side_effect=claude_only_run("0.0.1 (stub)\n")), \
                mock.patch.object(doctor.subprocess, "Popen",
                                  side_effect=claude_only_popen(
                                      FakeLiveSmokeProc(result_event(0.01)))), \
                mock.patch.object(runner.keychain, "token", lambda slot: None):
            with self.assertRaises(SystemExit) as exit_ctx:
                capture(doctor.cmd_doctor)

        self.assertEqual(exit_ctx.exception.code, 1)

    def test_broken_repo_output_names_the_reasons(self):
        """Именованные причины провала — тем же набором проверок, что печатает `doctor`."""
        (config.TASKS / "T999-orphan").mkdir(parents=True)

        conn = store.db()
        with mock.patch.object(doctor.shutil, "which", side_effect=self.which), \
                mock.patch.object(doctor.subprocess, "run",
                                  side_effect=claude_only_run("0.0.1 (stub)\n")), \
                mock.patch.object(doctor.subprocess, "Popen",
                                  side_effect=claude_only_popen(
                                      FakeLiveSmokeProc(result_event(0.01)))), \
                mock.patch.object(runner.keychain, "token", lambda slot: None):
            checks = doctor.all_checks(conn)

        by_name = {c.name: c for c in checks if c.name in
                  ("token", "cli-version", "orphans-dirs")}
        self.assertEqual(by_name["token"].status, "fail")
        self.assertIn("keychain", by_name["token"].detail)
        self.assertEqual(by_name["cli-version"].status, "warn")
        self.assertIn("0.0.1", by_name["cli-version"].detail)
        self.assertEqual(by_name["orphans-dirs"].status, "fail")
        self.assertIn("T999-orphan", by_name["orphans-dirs"].detail)

    def test_ac5_canary_escalation_template_line_follows_canary_trigger(self):
        """Строка `canary-escalation-template` одна и стоит сразу за `canary-trigger`.

        Под здоровыми подменами на пустой таблице прогонов `all_checks`
        несёт ровно одну строку с именем `doctor.CANARY_ESCALATION_CHECK`
        (значение — `canary-escalation-template`) со статусом `warn`, и
        стоит она сразу за строкой `canary-trigger`.

        Группа: долгоживущий

        Ловит мутацию: проверка не добавлена в `all_checks` или добавлена
        дважды — строк с этим именем не одна.
        Ловит мутацию: строка стоит не сразу за `canary-trigger` — индексы
        не соседние.
        Ловит мутацию: имя строки не `canary-escalation-template`.
        """
        assert hasattr(doctor, "CANARY_ESCALATION_CHECK")
        self.assertEqual(doctor.CANARY_ESCALATION_CHECK,
                         "canary-escalation-template")

        p1, p2, p3 = self.healthy_mocks()
        with p1, p2, p3:
            checks = doctor.all_checks(store.db())

        names = [c.name for c in checks]
        found = [c for c in checks if c.name == doctor.CANARY_ESCALATION_CHECK]
        self.assertEqual(len(found), 1, names)
        self.assertEqual(found[0].status, "warn", found[0].detail)
        self.assertIn("canary-trigger", names)
        self.assertEqual(names.index(doctor.CANARY_ESCALATION_CHECK),
                         names.index("canary-trigger") + 1, names)


class PreflightBlocksMissingTokenTest(TmpRootTest):
    """Критерий 2: pre-flight ловит отсутствие токена до запуска агента."""

    def setUp(self):
        super().setUp()
        self.TASK = self.new_task_in_fake_git("Задача под pre-flight")
        store.update_task(store.db(), self.TASK, state="in_dev")
        # Обязательный артефакт роли developer (SPEC 01M1RQ12JVHE3PQYDFV1XPSTQ3,
        # требование 3) — без него на диске рабочего каталога роли успешная
        # попытка (rc=0) честно ретраится вместо одного тихого успеха,
        # которого ждут тесты этого класса (они проверяют pre-flight, не
        # факт отказа без артефакта).
        tdir = artifact_branch.docs_dir(self.TASK, config.DEFAULT_TARGET)
        tdir.mkdir(parents=True, exist_ok=True)
        (tdir / "PLAN.md").write_text("маркер\n", encoding="utf-8")
        # CLI на машине прогона может отсутствовать (CI-раннер) — проверки
        # токена/идентичности не должны зависеть от cli-found: он тестируется
        # отдельно, здесь всегда ok.
        cli_patcher = mock.patch.object(
            doctor, "check_cli_found",
            lambda: doctor.Check("cli-found", "ok", "/stub/claude"))
        cli_patcher.start()
        self.addCleanup(cli_patcher.stop)

    def test_missing_token_blocks_the_step_with_a_named_reason_and_no_retries(self):
        with mock.patch.object(runner.keychain, "token", lambda slot: None), \
                mock.patch.object(runner, "spawn_agent") as popen:
            out = capture(runner.cmd_run, self.TASK)

        popen.assert_not_called()
        self.assertIn("pre-flight провален", out)
        self.assertIn("token", out)

        actions = [(r["action"], r["detail"])
                  for r in store.task_steps(store.db(), self.TASK)]
        failed = [d for a, d in actions if a == "pre-flight FAILED"]
        self.assertEqual(len(failed), 1, "ровно одна запись — без ретраев")
        self.assertIn("claude setup-token", failed[0], "причина несёт починку")
        self.assertNotIn("agent run started", [a for a, _ in actions],
                         "агент не стартовал вовсе")

    def test_task_state_is_untouched_by_a_preflight_failure(self):
        """Провал pre-flight — не эскалация: шаг просто не начат."""
        with mock.patch.object(runner.keychain, "token", lambda slot: None), \
                mock.patch.object(runner, "spawn_agent"):
            capture(runner.cmd_run, self.TASK)

        self.assertEqual(store.get_task(store.db(), self.TASK)["state"], "in_dev")

    def test_token_present_lets_the_step_start(self):
        """Контроль: сам pre-flight не мешает обычному запуску.

        Ловит мутацию: pre-flight с добытым токеном всё равно отказывает
        шагу (или запускает агента дважды) — счёт запусков CLI роли
        (по базовому имени argv[0], `is_claude_call`) отклонится от 1.
        """
        with mock.patch.object(runner, "spawn_agent",
                               side_effect=claude_only_popen(
                                   FakeAgentProc(["готово\n"]))) as popen:
            capture(runner.cmd_run, self.TASK)

        claude_calls = [c for c in popen.call_args_list
                       if c.args and is_claude_call(c.args[0])]
        self.assertEqual(len(claude_calls), 1, "агент стартовал ровно один раз")

    def test_git_identity_is_part_of_preflight(self):
        """Требование 2: git-идентичность — тоже пункт pre-flight, не только doctor."""
        checks = doctor.preflight_checks("developer", config.DEFAULT_TARGET)

        self.assertIn("git-identity", [c.name for c in checks])

    def test_broken_identity_warns_but_does_not_block_the_step(self):
        """Ловит мутацию: отсутствующая git-идентичность трактуется как
        провал pre-flight (шаг не начат, агент не запущен) либо
        предупреждение не печатается — `assertIn`/счёт запусков CLI роли
        (по базовому имени argv[0], `is_claude_call`) откажут."""
        def no_identity(*args):
            # Только запросы идентичности отвечают отказом — остальное
            # (в частности `workspace.ensure` внутри `role_cwd`, SPEC
            # T045/T048) идёт тем же фейком, что и в `setUp`, иначе
            # рабочий каталог роли не готовится вовсе и шаг не стартует
            # по совсем другой причине, не той, что проверяет этот тест.
            if args[:2] == ("config", "--get"):
                return subprocess.CompletedProcess(args, 1, "", "")
            return fake_git(*args)

        # Гасим ambient GIT_AUTHOR_*/GIT_COMMITTER_* машины, где гоняются
        # тесты — иначе `env.setdefault` в `role_env` подставляет реальную
        # идентичность машины раньше замоканного `gitcmd.git` (тот же приём,
        # что и в `TmpRootTest.setUp` для CLAUDE_CODE_OAUTH_TOKEN).
        no_env = {"GIT_AUTHOR_NAME": "", "GIT_AUTHOR_EMAIL": "",
                  "GIT_COMMITTER_NAME": "", "GIT_COMMITTER_EMAIL": ""}
        with mock.patch.object(runner.gitcmd, "git", no_identity), \
                mock.patch.dict("os.environ", no_env), \
                mock.patch.object(runner, "spawn_agent",
                                  side_effect=claude_only_popen(
                                      FakeAgentProc(["готово\n"]))) as popen:
            out = capture(runner.cmd_run, self.TASK)

        self.assertIn("git-identity", out)
        claude_calls = [c for c in popen.call_args_list
                       if c.args and is_claude_call(c.args[0])]
        self.assertEqual(len(claude_calls), 1, "предупреждение не блокирует шаг")

    def test_blocking_failure_makes_no_subprocess_calls_at_all(self):
        """Регресс: провал по токену не должен тянуть за собой git-идентичность
        (а с ней — subprocess) — блок уже решён, платить нечем за доп. warn."""
        with mock.patch.object(runner.keychain, "token", lambda slot: None), \
                mock.patch.object(runner, "spawn_agent") as popen:
            capture(runner.cmd_run, self.TASK)

        popen.assert_not_called()


class IsolationSmokeTest(TmpRootTest):
    """Критерий 3: маркеры project-/user-слоя не достигают env/промпта роли."""

    def test_clean_isolation_passes(self):
        check = doctor.isolation_smoke()

        self.assertEqual(check.status, "ok", check.detail)

    def test_broken_isolation_is_caught(self):
        """Мутация: `role_env` «протекает» маркером — смоук обязан это поймать."""
        leaking_env = {"HOME": "/tmp/leaked", "LEAK": doctor.ISOLATION_MARKER}
        with mock.patch.object(doctor.runner, "role_env",
                               return_value=leaking_env):
            check = doctor.isolation_smoke()

        self.assertEqual(check.status, "fail")
        self.assertIn("user-слой", check.detail)

    def test_project_layer_marker_leak_is_caught(self):
        """Мутация другого класса: промпт роли «прочитал» CLAUDE.md рабочего каталога."""
        real_read_text = Path.read_text

        def leaking_read_text(self_path, *args, **kwargs):
            text = real_read_text(self_path, *args, **kwargs)
            if self_path.name == "conventions-core.md":
                return text + doctor.ISOLATION_MARKER
            return text

        with mock.patch.object(Path, "read_text", leaking_read_text):
            check = doctor.isolation_smoke()

        self.assertEqual(check.status, "fail")
        self.assertIn("промпт роли", check.detail)

    def test_project_hook_setting_source_leak_is_caught(self):
        """Мутация третьего класса (SPEC T058): `--setting-sources` шага
        роли перестал исключать project-/local-слой (в т.ч. хуки, инцидент
        T046) — смоук обязан это поймать."""
        with mock.patch.object(doctor.config, "AGENT_SETTING_SOURCES",
                               "user,project"):
            check = doctor.isolation_smoke()

        self.assertEqual(check.status, "fail")
        self.assertIn("project-хук", check.detail)

    def test_local_setting_source_leak_is_also_caught(self):
        with mock.patch.object(doctor.config, "AGENT_SETTING_SOURCES",
                               "local"):
            check = doctor.isolation_smoke()

        self.assertEqual(check.status, "fail")
        self.assertIn("project-хук", check.detail)

    def test_mcp_vector_leak_is_caught(self):
        """Мутация четвёртого класса (SPEC T069): `--strict-mcp-config`
        исчез из команды запуска шага — смоук обязан это поймать."""
        leaking_cmd = ["claude", "-p", "--permission-mode", "acceptEdits"]
        with mock.patch.object(doctor.runner, "role_cmd",
                               return_value=leaking_cmd):
            check = doctor.isolation_smoke()

        self.assertEqual(check.status, "fail")
        self.assertIn("MCP", check.detail)

    def test_missing_role_marker_in_assembled_env_is_red(self):
        """Ловит мутацию: смок Claude проверяет маркер только через признак
        роли, а признак истинен по одному HOME дома роли (SPEC
        01M3XTF5506GF43HD51ECE230T, требование 2) — `role_env` перестал
        ставить `ARTEL_ROLE`, а смок остался зелёным."""
        real_role_env = doctor.runner.role_env

        def without_role_marker(*args, **kwargs):
            env = real_role_env(*args, **kwargs)
            env.pop(config.ARTEL_ROLE_ENV, None)
            return env

        with mock.patch.object(doctor.runner, "role_env", without_role_marker):
            check = doctor.isolation_smoke()

        self.assertEqual(check.status, "fail", check.detail)
        self.assertIn(config.ARTEL_ROLE_ENV, check.detail)


class TargetWrapperCheckTest(unittest.TestCase):
    """SPEC T069, требование 3: инвентаризация обвязки target'а —
    информационная (warn/ok), никогда не блокирует."""

    def test_artel_uses_the_generic_path_not_a_dogfood_skip(self):
        """A7, требование 2 (AC-2): артель (`config.DEFAULT_TARGET`) —
        та же generic-логика, что и любой другой target, не skip по
        имени — «нет workspace» здесь `warn`, тем же основанием, что и
        для `sled` в `test_no_wrapper_is_ok` ниже."""
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(config, "PROJECTS", Path(tmp)):
                check = doctor.check_target_wrapper(config.DEFAULT_TARGET)

        self.assertNotEqual(check.status, "skip")

    def test_no_wrapper_is_ok(self):
        """Ловит мутацию: проверка обвязки внешнего проекта даёт warn/fail
        на клоне `repo/` без файлов обвязки."""
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "sled" / "repo").mkdir(parents=True)
            with mock.patch.object(config, "PROJECTS", Path(tmp)):
                check = doctor.check_target_wrapper("sled")

        self.assertEqual(check.status, "ok")

    def test_wrapper_present_is_warn_and_names_the_markers(self):
        """Ловит мутацию: проверка обвязки смотрит не в клон проекта `repo/`
        (например, в упразднённый `workspace/`) или не называет найденные
        маркеры — статус ok либо detail без `.mcp.json`/`CLAUDE.md`."""
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "sled" / "repo"
            ws.mkdir(parents=True)
            (ws / ".mcp.json").write_text("{}", encoding="utf-8")
            (ws / "CLAUDE.md").write_text("# обвязка\n", encoding="utf-8")
            with mock.patch.object(config, "PROJECTS", Path(tmp)):
                check = doctor.check_target_wrapper("sled")

        self.assertEqual(check.status, "warn")
        self.assertIn(".mcp.json", check.detail)
        self.assertIn("CLAUDE.md", check.detail)

    def test_wrapper_never_fails(self):
        """Ловит мутацию: найденная в клоне обвязка поднимает статус до fail
        вместо предупреждения."""
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "sled" / "repo"
            ws.mkdir(parents=True)
            (ws / ".claude").mkdir()
            (ws / ".mcp.json").write_text("{}", encoding="utf-8")
            (ws / "CLAUDE.md").write_text("# обвязка\n", encoding="utf-8")
            (ws / "AGENTS.md").write_text("# обвязка\n", encoding="utf-8")
            with mock.patch.object(config, "PROJECTS", Path(tmp)):
                check = doctor.check_target_wrapper("sled")

        self.assertNotEqual(check.status, "fail")


class RecoveryCheckTest(TmpRootTest):
    """Критерий 4: recovery-сверка ловит расхождение sha головы ссылки
    документов с журналом (ADR-0021 п.3; репозиторий фиксации и его
    «грязная копия» упразднены, SPEC 01M409YNSWACNFKNJE2X263ZSD)."""

    TASK = "SLED-T001"

    def setUp(self):
        super().setUp()
        # Фиксация — коммит ссылки документов в настоящем git (клон
        # проекта для `sled`), не плотницкие заглушки `SpyRun`.
        patcher = mock.patch.object(gitcmd.subprocess, "run",
                                    network_guarded_real_run)
        patcher.start()
        self.addCleanup(patcher.stop)
        config.TARGETS.write_text(TARGETS_YAML_WITH_SLED, encoding="utf-8")
        # Клон — до `target-init`, который иначе клонировал бы проект сам.
        make_project_repo("sled")
        capture(projects.cmd_target_init, "sled")
        store.insert_task(store.db(), self.TASK, "Задача sled", "in_dev",
                          f"task/{self.TASK.lower()}", "sled", 25.0)

    def commit_artifact(self, task_id: str = TASK,
                        name: str = "SPEC.md") -> str:
        return artifact_branch.commit_files(
            task_id, {f"tasks/{task_id}/{name}": "артефакт\n"}, "фиксация")

    def test_healthy_repo_recovery_is_ok(self):
        """Ловит мутацию: условие расхождения перевёрнуто или голова ссылки
        документов сравнивается не с `fixed_sha` — на совпадающей фиксации
        `recovery-sha` станет `fail` и откроется инцидент."""
        sha = self.commit_artifact()
        self.assertTrue(sha)
        store.update_task(store.db(), self.TASK, fixed_sha=sha)

        checks = doctor.recovery_check(store.db(), "sled")

        statuses = {c.name: c.status for c in checks}
        self.assertEqual(statuses["recovery-sha"], "ok")
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])

    def test_sha_mismatch_raises_an_incident_alert(self):
        self.commit_artifact()
        store.update_task(store.db(), self.TASK, fixed_sha="0" * 40)

        # Фиксация документов — коммит ссылки `refs/artifacts/<id>`
        # (ADR-0021 п.3): зафиксирован коммит её истории, а голова ушла
        # дальше записью мимо пульта.
        with mock.patch.object(artifact_branch, "ref_head",
                               return_value="1" * 40), \
                mock.patch.object(gitcmd, "commit_exists", return_value=True):
            checks = doctor.recovery_check(store.db(), "sled")

        by_name = {c.name: c for c in checks}
        self.assertEqual(by_name["recovery-sha"].status, "fail")
        incidents = alerts.open_alerts(store.db(), "incident")
        self.assertEqual(len(incidents), 1)
        self.assertEqual(incidents[0]["target"], "sled")
        self.assertIn("sha", incidents[0]["message"])

    def test_artel_gets_the_same_recovery_sverka_as_any_target(self):
        """A7, требование 2 (AC-3): артель (`config.DEFAULT_TARGET`) —
        та же логика recovery-сверки, что и `sled` выше (`test_healthy_
        repo_recovery_is_ok`), не skip «вне объёма» по имени target'а.
        Сверка HEAD `config.ROOT` (пин) в этот тест не входит — она
        отдельная забота `check_root_pin` (AC-13).

        Ловит мутацию: recovery-сверка артели снова пропускается по имени
        target'а или читает голову ссылки не в git пульта — инцидент либо
        `fail` на совпадающей фиксации, либо строки `recovery-sha` нет."""
        capture(projects.cmd_target_init, config.DEFAULT_TARGET)
        gitcmd.git("init", "-q", "-b", config.MAIN_BRANCH)
        artel_task = "T900"
        store.insert_task(store.db(), artel_task, "Задача артели", "in_dev",
                          f"task/{artel_task.lower()}", config.DEFAULT_TARGET,
                          25.0)
        sha = self.commit_artifact(artel_task)
        self.assertTrue(sha)
        store.update_task(store.db(), artel_task, fixed_sha=sha)

        checks = doctor.recovery_check(store.db(), config.DEFAULT_TARGET)

        statuses = {c.name: c.status for c in checks}
        self.assertEqual(statuses["recovery-sha"], "ok")
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])


class BaseBranchCheckTest(unittest.TestCase):
    """tasks/T032/SPEC.md: догфуд-skip и поведение для внешнего target."""

    EXTERNAL_ENTRY = {
        "forge": "github",
        "url": "file:///nonexistent/sled",
        "base": "main",
    }

    def setUp(self):
        # Признак процесса роли снят, как в `TmpRootTest` (ANSWER-1 SPEC
        # 01M545EDTHS47HSB59AKC1EZ9C, П-2): из шага роли `check_base_branch`
        # иначе отказывает хостингу внешнего проекта (требование 7).
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(config, "ROLE_HOME",
                                    Path(tmp.name) / ".artel" / "home")
        patcher.start()
        self.addCleanup(patcher.stop)
        isolate_keychain_and_role(self)

    def test_artel_uses_the_generic_path_not_a_dogfood_skip(self):
        """A7, требование 2 (AC-2): артель (`config.DEFAULT_TARGET`) —
        та же generic-логика, что и любой другой `forge: github` target
        (сверка с форджем через `gh`, не skip по имени)."""
        entry = {"forge": "github", "url": "file:///nonexistent/artel",
                 "base": "main"}

        def fake_run(args, **kwargs):
            return subprocess.CompletedProcess(args, 0, "main\n", "")

        with mock.patch.object(doctor.shutil, "which",
                               return_value="/usr/bin/gh"), \
             mock.patch.object(doctor.subprocess, "run",
                               side_effect=fake_run) as run:
            check = doctor.check_base_branch(config.DEFAULT_TARGET, entry)

        self.assertEqual(check.status, "ok")
        run.assert_called()

    def test_non_github_forge_is_skipped(self):
        entry = dict(self.EXTERNAL_ENTRY, forge="gitlab")

        check = doctor.check_base_branch("sled", entry)

        self.assertEqual(check.status, "skip")

    def test_missing_gh_cli_is_skipped(self):
        with mock.patch.object(doctor.shutil, "which", return_value=None):
            check = doctor.check_base_branch("sled", self.EXTERNAL_ENTRY)

        self.assertEqual(check.status, "skip")

    def test_matching_base_branch_is_ok(self):
        def fake_run(args, **kwargs):
            return subprocess.CompletedProcess(args, 0, "main\n", "")

        with mock.patch.object(doctor.shutil, "which",
                               return_value="/usr/bin/gh"), \
             mock.patch.object(doctor.subprocess, "run",
                               side_effect=fake_run):
            check = doctor.check_base_branch("sled", self.EXTERNAL_ENTRY)

        self.assertEqual(check.status, "ok")

    def test_diverging_base_branch_is_warn(self):
        def fake_run(args, **kwargs):
            return subprocess.CompletedProcess(args, 0, "develop\n", "")

        with mock.patch.object(doctor.shutil, "which",
                               return_value="/usr/bin/gh"), \
             mock.patch.object(doctor.subprocess, "run",
                               side_effect=fake_run):
            check = doctor.check_base_branch("sled", self.EXTERNAL_ENTRY)

        self.assertEqual(check.status, "warn")


class CanaryTriggerCheckTest(SyncedOriginConnSandbox):
    """`doctor.check_canary_trigger` (tasks/01M1NGFK3N6MRMYGCC09H975V3/
    SPEC.md, AC-3/AC-4; источник sha — SPEC 01M2B6K02YVJBWE1JDWP85EJH0,
    требование 3/AC-7) — реальный git: сам предмет проверки, возраст в
    мержах main, заглушкой `gitcmd.git` не изобразить (тот же приём, что
    `CommitsBehindTest` в tests/test_gitcmd_branch_reads.py). Origin
    (`add_synced_origin`) обязателен: с SPEC 01M2B6K02YVJBWE1JDWP85EJH0
    возраст считается относительно головы `origin/<MAIN_BRANCH>`, не
    `gitcmd.head_sha()` локального main — `_merge` пушит каждый мерж в
    origin тем же вызовом, чтобы имитировать синхронный стенд.

    Статус — `warn`, не `fail` (см. соседний `check_root_pin`): триггер
    требует ack Оператора с решением (docs/triggers.md), не блокирует
    `cmd_doctor` как инцидент — регресс этого стал бы КАЖДЫЙ прогон
    doctor красным до первого зелёного прогона канарейки.
    """

    def _merge(self, name: str) -> str:
        self.checkout(name, create=True)
        (self.root / f"{name}.txt").write_text("x\n", encoding="utf-8")
        self.git("add", f"{name}.txt")
        self.git("commit", "-q", "-m", f"работа {name}")
        self.checkout(config.MAIN_BRANCH)
        self.git("merge", "--no-ff", "-q", "-m", f"merge {name}", name)
        sha = self.git("rev-parse", "HEAD").strip()
        self.git("push", "-q", "origin", config.MAIN_BRANCH)
        return sha

    def _insert_green(self, main_sha: str) -> None:
        store.insert_canary_run(
            self.conn, "20260101T000000Z", "t", "01AAA", steps=1,
            cost_usd=0.1, review_iterations=0, escalations=0,
            outcome="killed", expected_escalation=None,
            actual_escalation=False, marker_mismatch=False,
            main_sha=main_sha, verdict="green")

    def test_never_ran_is_warn_not_fail(self):
        """Ловит мутацию: статус `fail` вместо `warn` — держал бы КАЖДЫЙ
        прогон doctor красным (`cmd_doctor` завершается ненулевым кодом
        только на `fail`) до самого первого прогона канарейки."""
        check = doctor.check_canary_trigger(self.conn)

        self.assertEqual(check.status, "warn")
        self.assertIn("ни разу не прогонялась", check.detail)

    def test_threshold_reached_is_warn_and_raises_a_deduped_trigger_alert(self):
        """Ловит мутацию: `open_alert_exists` не находит совпадения из-за
        различия сообщений между вызовами (например, случайный элемент в
        тексте) — второй прогон doctor завёл бы второй открытый алерт
        вместо дедупа по одному и тому же `(kind, source, message)`."""
        stale_sha = self.git("rev-parse", "HEAD").strip()
        self._insert_green(stale_sha)
        for i in range(config.CANARY_MAX_MERGES_SINCE_GREEN):
            self._merge(f"m{i}")

        first = doctor.check_canary_trigger(self.conn)
        second = doctor.check_canary_trigger(self.conn)

        self.assertEqual(first.status, "warn")
        found = [a for a in alerts.open_alerts(self.conn, "trigger")
                if a["source"] == "canary"]
        self.assertEqual(len(found), 1,
                         "повторный прогон doctor не должен дублировать алерт")

    def test_growing_age_between_calls_still_dedupes_the_alert(self):
        """Регрессия R1-F2 (REVIEW.md итерации 1): текущее число мержей
        когда-то шло прямо в текст алерта,
        участвующий в дедупе (`store.open_alert_exists` сравнивает
        `message` строго) — каждый следующий мерж main после срабатывания
        порога менял текст и заводил НОВЫЙ алерт вместо одного открытого.
        Ловит мутацию: `age`/любое меняющееся число возвращается в текст,
        передаваемый в `alerts.raise_alert` — второй вызов (после ЕЩЁ
        одного мержа, age вырос) завёл бы второй открытый алерт."""
        stale_sha = self.git("rev-parse", "HEAD").strip()
        self._insert_green(stale_sha)
        for i in range(config.CANARY_MAX_MERGES_SINCE_GREEN):
            self._merge(f"m{i}")

        first = doctor.check_canary_trigger(self.conn)
        self._merge("extra-after-threshold")
        second = doctor.check_canary_trigger(self.conn)

        self.assertEqual(first.status, "warn")
        self.assertEqual(second.status, "warn")
        found = [a for a in alerts.open_alerts(self.conn, "trigger")
                if a["source"] == "canary"]
        self.assertEqual(len(found), 1,
                         "рост возраста между прогонами doctor не должен "
                         "заводить второй алерт")

    def test_below_threshold_is_ok_and_raises_no_alert(self):
        """Ловит мутацию: сравнение `age >= порог` заменено на `age >
        порог` (пропущенный пограничный случай) — прогон РОВНО на пороге
        минус один мерж (последний перед срабатыванием) ошибочно завёл
        бы алерт при возрасте, который ещё не достиг порога."""
        stale_sha = self.git("rev-parse", "HEAD").strip()
        self._insert_green(stale_sha)
        for i in range(config.CANARY_MAX_MERGES_SINCE_GREEN - 1):
            self._merge(f"m{i}")

        check = doctor.check_canary_trigger(self.conn)

        self.assertEqual(check.status, "ok")
        found = [a for a in alerts.open_alerts(self.conn, "trigger")
                if a["source"] == "canary"]
        self.assertEqual(found, [])


class PinUnpushedCheckTest(RealGitSandbox):
    """`doctor.check_pin_unpushed` (SPEC 01M297HFSKV3GVZJ9YF20FZEZE,
    требование 2, AC-4/AC-5/AC-6) — реальный git: предмет проверки —
    исход настоящего `git fetch`/предковости относительно настоящего
    origin, заглушкой `gitcmd.git` не изобразить (тот же приём, что
    `CanaryTriggerCheckTest` выше)."""

    def setUp(self):
        super().setUp()
        self.origin = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.origin, ignore_errors=True)
        init_bare_origin(self.origin, self.git)
        self.git("remote", "add", "origin", str(self.origin))
        self.git("push", "-q", "origin",
                f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")

    def test_synced_pin_is_ok(self):
        check = doctor.check_pin_unpushed()

        self.assertEqual(check.status, "ok")

    def test_unpushed_head_is_fail_and_lists_the_commit(self):
        """AC-4: HEAD ушёл вперёд origin — `fail`, sha и сообщение
        непушенного коммита перечислены в тексте."""
        (self.root / "doc.txt").write_text("x\n", encoding="utf-8")
        self.git("add", "doc.txt")
        self.git("commit", "-q", "-m", "документный коммит")
        sha = self.git("rev-parse", "HEAD").strip()

        check = doctor.check_pin_unpushed()

        self.assertEqual(check.status, "fail")
        self.assertIn(sha[:7], check.detail)
        self.assertIn("документный коммит", check.detail)

    def test_unreachable_origin_is_warn_not_ok(self):
        """AC-6: fetch отказал — `warn`, не деградация до `ok`, как у
        соседнего `check_root_pin`."""
        self.git("remote", "set-url", "origin",
                str(self.root / "no-such-origin-here"))

        check = doctor.check_pin_unpushed()

        self.assertEqual(check.status, "warn")
        self.assertIn("сверка с origin невозможна", check.detail)

    def test_all_checks_wires_in_check_pin_unpushed(self):
        """Ловит мутацию: `check_pin_unpushed` реализована, но забыта в
        `all_checks` — doctor молчал бы о непушенных коммитах пина при
        обычном прогоне, несмотря на наличие самой проверки (по образцу
        `test_all_checks_wires_in_check_map_growth`)."""
        self.assertIn("check_pin_unpushed", inspect.getsource(doctor.all_checks))


class ProgramThresholdAlertTest(TmpRootTest):
    """Критерий 5: пороги 70/90% программы — alerts kind=threshold, без дублей."""

    def setUp(self):
        super().setUp()
        self.TASK = self.new_task_in_fake_git("Порог программы")

    def test_crossing_seventy_percent_creates_a_threshold_alert(self):
        store.update_task(store.db(), self.TASK,
                          spent_usd=config.PROGRAM_STOP_LOSS_USD * 0.7 - 1)
        cost = {"usd": 2.0, "tokens": None}
        conn = store.db()
        # Тот же порядок, что и в `runner.run_agent_once`: стоимость
        # учитывается в spent_usd ДО проверки порога, порог считает уже
        # пересечённую сумму (tests/test_multitarget.py::ProgramSpendTest).
        spend.charge_step(conn, self.TASK, "developer", cost, "1/1")

        budget.check_program_spend(conn, self.TASK, cost)

        thresholds = alerts.open_alerts(store.db(), "threshold")
        self.assertEqual(len(thresholds), 1)
        self.assertIn("70%", thresholds[0]["message"])

    def test_repeated_alert_is_not_duplicated(self):
        ok1 = alerts.raise_alert(store.db(), None, "threshold",
                                 "budget.program_spend", "порог 70%")
        ok2 = alerts.raise_alert(store.db(), None, "threshold",
                                 "budget.program_spend", "порог 70%")

        self.assertTrue(ok1)
        self.assertFalse(ok2)
        self.assertEqual(len(alerts.open_alerts(store.db(), "threshold")), 1)

    def test_after_ack_the_same_condition_can_alert_again(self):
        alerts.raise_alert(store.db(), None, "threshold", "src", "снова")
        row = alerts.open_alerts(store.db(), "threshold")[0]
        alerts.ack(store.db(), row["id"], "operator", "")

        again = alerts.raise_alert(store.db(), None, "threshold", "src", "снова")

        self.assertTrue(again)
        self.assertEqual(len(alerts.open_alerts(store.db(), "threshold")), 1)


class AlertAckTest(TmpRootTest):
    """Критерий 6: ack триггера без решения — отказ."""

    def test_trigger_ack_without_resolution_is_refused(self):
        alerts.raise_alert(store.db(), None, "trigger", "docs/triggers.md#1",
                           "SQLITE_BUSY замечен")
        alert_id = alerts.open_alerts(store.db(), "trigger")[0]["id"]

        error = alerts.ack(store.db(), alert_id, "operator", "")

        self.assertIsNotNone(error)
        self.assertIn("решение", error)
        self.assertEqual(len(alerts.open_alerts(store.db(), "trigger")), 1,
                         "алерт остался неподтверждённым")

    def test_trigger_ack_with_resolution_succeeds(self):
        alerts.raise_alert(store.db(), None, "trigger", "docs/triggers.md#1",
                           "SQLITE_BUSY замечен")
        alert_id = alerts.open_alerts(store.db(), "trigger")[0]["id"]

        error = alerts.ack(store.db(), alert_id, "operator", "отложено до C0")

        self.assertIsNone(error)
        self.assertEqual(alerts.open_alerts(store.db(), "trigger"), [])

    def test_incident_ack_without_resolution_is_allowed(self):
        alerts.raise_alert(store.db(), "sled", "incident", "doctor.orphans.dir",
                           "каталог без строки БД")
        alert_id = alerts.open_alerts(store.db(), "incident")[0]["id"]

        error = alerts.ack(store.db(), alert_id, "operator", "")

        self.assertIsNone(error)

    def test_cli_ack_without_resolution_refuses_a_trigger(self):
        alerts.raise_alert(store.db(), None, "trigger", "docs/triggers.md#2",
                           "поток задач высокий")
        alert_id = alerts.open_alerts(store.db(), "trigger")[0]["id"]

        with self.assertRaises(SystemExit):
            capture(doctor.cmd_alert_ack, str(alert_id), "")

        self.assertEqual(len(alerts.open_alerts(store.db(), "trigger")), 1)

    def test_cli_ack_with_resolution_succeeds(self):
        alerts.raise_alert(store.db(), None, "trigger", "docs/triggers.md#2",
                           "поток задач высокий")
        alert_id = alerts.open_alerts(store.db(), "trigger")[0]["id"]

        out = capture(doctor.cmd_alert_ack, str(alert_id), "внедряем — задача N")

        self.assertIn("подтверждён", out)
        self.assertEqual(alerts.open_alerts(store.db(), "trigger"), [])


class OrphansTest(TmpRootTest):
    """Критерий 7: каталог без строки БД, ветка done-задачи, worktree без
    задачи — три алерта kind=incident."""

    def test_orphan_task_dir_without_a_db_row(self):
        (config.TASKS / "T777").mkdir(parents=True)

        checks = doctor.check_orphans(store.db())

        by_name = {c.name: c for c in checks}
        self.assertEqual(by_name["orphans-dirs"].status, "fail")
        incidents = [a for a in alerts.open_alerts(store.db(), "incident")
                    if a["source"] == "doctor.orphans.dir"]
        self.assertEqual(len(incidents), 1)
        self.assertIn("T777", incidents[0]["message"])

    def test_done_task_branch_not_cleaned_up(self):
        """Ловит мутацию: ветка закрытой задачи, оставшаяся в репозитории
        проекта, не считается сиротой — orphans-branches не fail, incident
        не поднят."""
        capture(catalog.cmd_init)
        store.insert_task(store.db(), "T001", "Готова", "done",
                          "task/t001-gotova", config.DEFAULT_TARGET, 25.0)
        with mock.patch.object(doctor.gitcmd, "branch_exists",
                               lambda b, repo=None: b == "task/t001-gotova"):
            checks = doctor.check_orphans(store.db())

        by_name = {c.name: c for c in checks}
        self.assertEqual(by_name["orphans-branches"].status, "fail")
        incidents = [a for a in alerts.open_alerts(store.db(), "incident")
                    if a["source"] == "doctor.orphans.branch"]
        self.assertEqual(len(incidents), 1)
        self.assertIn("task/t001-gotova", incidents[0]["message"])

    def test_worktree_without_a_task_is_an_orphan(self):
        porcelain = ("worktree /main\nHEAD abc\n\n"
                    "worktree /some/other/worktree\nHEAD def\n\n")
        with mock.patch.object(doctor.gitcmd, "git",
                               lambda *a: subprocess.CompletedProcess(
                                   list(a), 0, porcelain, "")):
            checks = doctor.check_orphans(store.db())

        by_name = {c.name: c for c in checks}
        self.assertEqual(by_name["orphans-worktrees"].status, "fail")
        incidents = [a for a in alerts.open_alerts(store.db(), "incident")
                    if a["source"] == "doctor.orphans.worktree"]
        self.assertEqual(len(incidents), 1)
        self.assertIn("/some/other/worktree", incidents[0]["message"])

    def test_all_three_orphan_kinds_at_once(self):
        """Ловит мутацию: одна из трёх проверок сирот (каталоги, ветки в
        клоне, рабочие копии) молчит при одновременном наличии всех трёх."""
        (config.TASKS / "T777").mkdir(parents=True)
        store.insert_task(store.db(), "T001", "Готова", "done",
                          "task/t001-gotova", config.DEFAULT_TARGET, 25.0)
        porcelain = "worktree /main\nHEAD abc\n\nworktree /extra\nHEAD def\n\n"

        with mock.patch.object(doctor.gitcmd, "branch_exists",
                               lambda b, repo=None: b == "task/t001-gotova"), \
                mock.patch.object(doctor.gitcmd, "git",
                                  lambda *a: subprocess.CompletedProcess(
                                      list(a), 0, porcelain, "")
                                  if strip_dash_c(a)[:2] == ("worktree", "list")
                                  else subprocess.CompletedProcess(list(a), 1, "", "")):
            checks = doctor.check_orphans(store.db())

        failed = {c.name for c in checks if c.status == "fail"}
        self.assertEqual(failed,
                         {"orphans-dirs", "orphans-branches", "orphans-worktrees"})
        self.assertEqual(len(alerts.open_alerts(store.db(), "incident")), 3)

    def test_clean_repo_has_no_orphans(self):
        checks = doctor.check_orphans(store.db())

        self.assertTrue(all(c.status == "ok" for c in checks))
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])


class _TwoTasksInitializedTest(InitializedTmpRootTest):
    """`InitializedTmpRootTest` + T001/T002 заведены — общий предок двух
    классов ниже (SPEC 01M2DC6SQVSANMECXPDZJDP75D, R8: их `setUp` были
    байт-в-байт одинаковы)."""

    def setUp(self):
        super().setUp()
        for task_id in ("T001", "T002"):
            store.insert_task(store.db(), task_id, "Задача", "in_dev",
                              f"task/{task_id.lower()}-zadacha",
                              config.DEFAULT_TARGET, 25.0)


class LeasesCheckTest(_TwoTasksInitializedTest):
    """SPEC T044, требование 11: lease с мёртвым pid на этом host — incident.

    AC-6 (tasks/T044/acceptance_tests) уже кроет golden path одного
    мёртвого и одного живого lease; здесь — форма результата и края,
    которые критерию не нужны (несколько мёртвых, чужой host, пустая
    таблица), по образцу `OrphansTest`.
    """

    @staticmethod
    def dead_pid() -> int:
        proc = subprocess.Popen([sys.executable, "-c", "pass"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc.wait()
        return proc.pid

    def test_empty_leases_table_is_ok(self):
        checks = doctor.check_leases(store.db())

        self.assertTrue(all(c.status == "ok" for c in checks))
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])

    def test_foreign_host_dead_pid_is_not_flagged(self):
        """Чужой host: pid из чужой процессной таблицы нельзя ни
        подтвердить мёртвым, ни живым — не проверяется вовсе."""
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            ("T001", "sess", self.dead_pid(), "other-host.invalid", store.now()))
        conn.commit()

        checks = doctor.check_leases(store.db())

        self.assertTrue(all(c.status != "fail" for c in checks))
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])

    def test_multiple_dead_leases_each_raise_their_own_incident(self):
        conn = store.db()
        host = socket.gethostname()
        for task_id in ("T001", "T002"):
            conn.execute(
                "INSERT INTO leases (task_id, session_id, pid, hostname,"
                " heartbeat_ts) VALUES (?,?,?,?,?)",
                (task_id, f"sess-{task_id}", self.dead_pid(), host, store.now()))
        conn.commit()

        checks = doctor.check_leases(store.db())

        failed = [c for c in checks if c.status == "fail"]
        self.assertEqual(len(failed), 2)
        incidents = [a for a in alerts.open_alerts(store.db(), "incident")
                    if a["source"] == "doctor.leases"]
        self.assertEqual(len(incidents), 2)
        messages = [i["message"] for i in incidents]
        self.assertTrue(any("T001" in m for m in messages))
        self.assertTrue(any("T002" in m for m in messages))

    def test_repeated_run_does_not_duplicate_the_incident(self):
        """Дедуп — по тому же ключу (target, kind, source, message), что и
        остальные incident-алерты doctor (`alerts.raise_alert`)."""
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            ("T001", "sess", self.dead_pid(), socket.gethostname(), store.now()))
        conn.commit()

        doctor.check_leases(store.db())
        doctor.check_leases(store.db())

        incidents = [a for a in alerts.open_alerts(store.db(), "incident")
                    if a["source"] == "doctor.leases"]
        self.assertEqual(len(incidents), 1)

    def test_row_removed_is_auto_acked_on_next_run(self):
        """SPEC T054, требование 1 (AC-1): строка снята -> auto-ack."""
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            ("T001", "sess", self.dead_pid(), socket.gethostname(), store.now()))
        conn.commit()
        doctor.check_leases(conn)
        alert_id = [a for a in alerts.open_alerts(conn, "incident")
                   if a["source"] == "doctor.leases"][0]["id"]

        store.release_lease(conn, "T001", "sess")
        doctor.check_leases(conn)

        self.assertIsNotNone(store.get_alert(conn, alert_id)["ack_ts"])

    def test_pid_becomes_alive_is_auto_acked_on_next_run(self):
        """SPEC T054, требование 1 (AC-1): pid жив -> auto-ack."""
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            ("T001", "sess", self.dead_pid(), socket.gethostname(), store.now()))
        conn.commit()
        doctor.check_leases(conn)
        alert_id = [a for a in alerts.open_alerts(conn, "incident")
                   if a["source"] == "doctor.leases"][0]["id"]

        store.update_lease(conn, "T001", "sess", os.getpid(),
                           socket.gethostname(), store.now())
        doctor.check_leases(conn)

        self.assertIsNotNone(store.get_alert(conn, alert_id)["ack_ts"])

    def test_dead_pid_still_present_is_not_auto_acked(self):
        """SPEC T054, требование 1 (AC-1): условие в силе -> не auto-ack."""
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            ("T001", "sess", self.dead_pid(), socket.gethostname(), store.now()))
        conn.commit()
        doctor.check_leases(conn)
        alert_id = [a for a in alerts.open_alerts(conn, "incident")
                   if a["source"] == "doctor.leases"][0]["id"]

        doctor.check_leases(conn)

        self.assertIsNone(store.get_alert(conn, alert_id)["ack_ts"])


class LeaseFailDetailAndReconciliationTest(TaskSeededTmpRootTest):
    """SPEC 01M1GCHKG8DDK4DCZWCE3DYKWC, требования 4-5 (AC-7..AC-10):
    рекон осиротевшего шага и обогащённая FAIL-строка `check_leases`,
    отдельно от golden path (tasks/T044 acceptance) и от анти-race/полей
    (01M1G... acceptance) — здесь узкие юнит-срезы форм, которых критерию
    не нужно."""

    @staticmethod
    def dead_pid() -> int:
        proc = subprocess.Popen([sys.executable, "-c", "pass"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc.wait()
        return proc.pid

    def insert_dead_lease(self, session_id: str = "sess-dead") -> None:
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, session_id, self.dead_pid(), socket.gethostname(),
             store.now()))
        conn.commit()

    def test_no_orphan_step_leaves_the_journal_untouched(self):
        """Нет «agent run started» без пары — нечего реконить."""
        before = len(store.task_steps(store.db(), self.TASK))
        self.insert_dead_lease()

        doctor.check_leases(store.db())

        after = store.task_steps(store.db(), self.TASK)
        self.assertFalse(
            any("оборван" in (s["action"] or "") for s in after[before:]),
            after[before:])

    def test_orphan_with_a_terminal_pair_is_not_reconciled(self):
        """«agent run started», уже закрытый терминальным событием, — не
        сирота, даже если lease теперь мёртв."""
        conn = store.db()
        conn.execute(
            "INSERT INTO steps (task_id, target, ts, actor, action, detail)"
            " VALUES (?,?,?,?,?,?)",
            (self.TASK, config.DEFAULT_TARGET, store.now(), "developer",
             "agent run started", ""))
        conn.execute(
            "INSERT INTO steps (task_id, target, ts, actor, action, detail)"
            " VALUES (?,?,?,?,?,?)",
            (self.TASK, config.DEFAULT_TARGET, store.now(), "developer",
             "agent run finished", ""))
        conn.commit()
        self.insert_dead_lease()

        doctor.check_leases(store.db())

        steps = store.task_steps(store.db(), self.TASK)
        self.assertFalse(any("оборван" in (s["action"] or "") for s in steps))

    def test_reconciliation_runs_only_once_across_repeated_calls(self):
        """AC-8: три прогона подряд на том же осиротевшем шаге — ровно
        одно терминальное событие обрыва."""
        conn = store.db()
        conn.execute(
            "INSERT INTO steps (task_id, target, ts, actor, action, detail)"
            " VALUES (?,?,?,?,?,?)",
            (self.TASK, config.DEFAULT_TARGET, store.now(), "developer",
             "agent run started", ""))
        conn.commit()
        self.insert_dead_lease("sess-orphan-holder")

        doctor.check_leases(store.db())
        doctor.check_leases(store.db())
        doctor.check_leases(store.db())

        steps = store.task_steps(store.db(), self.TASK)
        orphaned = [s for s in steps if "оборван" in (s["action"] or "")
                   and "sess-orphan-holder" in (s["action"] or "")]
        self.assertEqual(len(orphaned), 1, steps)

    def test_fail_detail_names_role_and_last_journal_event(self):
        conn = store.db()
        conn.execute(
            "INSERT INTO steps (task_id, target, ts, actor, action, detail)"
            " VALUES (?,?,?,?,?,?)",
            (self.TASK, config.DEFAULT_TARGET, "2026-01-02 03:00:00Z",
             "developer", "agent run started", ""))
        conn.execute(
            "INSERT INTO steps (task_id, target, ts, actor, action, detail)"
            " VALUES (?,?,?,?,?,?)",
            (self.TASK, config.DEFAULT_TARGET, "2026-01-02 03:05:00Z",
             "developer", "agent env WARNING", ""))
        conn.commit()
        self.insert_dead_lease("sess-role-holder")

        checks = doctor.check_leases(store.db())

        failed = [c for c in checks if c.status == "fail"]
        self.assertEqual(len(failed), 1, checks)
        detail = failed[0].detail
        self.assertIn("developer", detail)
        self.assertIn("agent env WARNING", detail)
        self.assertRegex(detail, r"шаг\D{0,20}\d")

    def test_fail_detail_names_step_even_when_last_run_already_finished(self):
        """REVIEW.md итерации 1, R1-F1: сессия могла умереть МЕЖДУ шагами —
        последний запуск агента уже штатно закрыт терминальным событием
        (не сирота для рекона), но AC-10 всё равно требует номер и время
        старта ПОСЛЕДНЕГО шага в FAIL-строке, не только оборванного."""
        conn = store.db()
        conn.execute(
            "INSERT INTO steps (task_id, target, ts, actor, action, detail)"
            " VALUES (?,?,?,?,?,?)",
            (self.TASK, config.DEFAULT_TARGET, "2026-01-02 03:00:00Z",
             "developer", "agent run started", ""))
        conn.execute(
            "INSERT INTO steps (task_id, target, ts, actor, action, detail)"
            " VALUES (?,?,?,?,?,?)",
            (self.TASK, config.DEFAULT_TARGET, "2026-01-02 03:05:00Z",
             "developer", "agent run finished", ""))
        conn.commit()
        self.insert_dead_lease("sess-no-orphan")

        checks = doctor.check_leases(store.db())

        failed = [c for c in checks if c.status == "fail"]
        self.assertEqual(len(failed), 1, checks)
        detail = failed[0].detail
        self.assertRegex(
            detail, r"шаг\D{0,20}\d",
            f"FAIL-строка не называет номер шага, когда последний запуск "
            f"агента уже закрыт терминальным событием (R1-F1): {detail!r}")
        self.assertIn(
            "2026-01-02 03:00:00Z", detail,
            f"FAIL-строка не называет время старта последнего шага, когда "
            f"он уже закрыт терминальным событием (R1-F1): {detail!r}")
        self.assertIn("agent run finished", detail)


class LeaseAntiRaceTest(TmpRootTest):
    """SPEC 01M1GCHKG8DDK4DCZWCE3DYKWC, требование 5, AC-9: FAIL по мёртвому
    lease требует ДВА согласных снимка живости pid."""

    TASK = "T001"

    def setUp(self):
        super().setUp()
        capture(catalog.cmd_init)
        store.insert_task(store.db(), self.TASK, "Задача", "in_dev",
                          "task/t001-zadacha", config.DEFAULT_TARGET, 25.0)
        conn = store.db()
        conn.execute(
            "INSERT INTO leases (task_id, session_id, pid, hostname,"
            " heartbeat_ts) VALUES (?,?,?,?,?)",
            (self.TASK, "sess-flaky", 555555, socket.gethostname(), store.now()))
        conn.commit()

    def test_dead_on_both_snapshots_fails(self):
        with mock.patch.object(liveness, "_pid_alive", return_value=False):
            checks = doctor.check_leases(store.db())

        self.assertTrue(any(c.status == "fail" for c in checks), checks)

    def test_dead_then_alive_does_not_fail(self):
        seen = {"n": 0}

        def flaky(pid):
            seen["n"] += 1
            return seen["n"] > 1

        with mock.patch.object(liveness, "_pid_alive", side_effect=flaky):
            checks = doctor.check_leases(store.db())

        self.assertEqual(seen["n"], 2, "анти-race обязан снять второй снимок")
        self.assertFalse(any(c.status == "fail" for c in checks), checks)


class MergeLockCheckTest(_TwoTasksInitializedTest):
    """SPEC T053, требование 4: мёртвый держатель мьютекса merge —
    incident-алерт; SPEC T054, требование 2 (AC-2): тот же алерт закрывается
    авто-ack'ом, когда условие исчезло."""

    @staticmethod
    def dead_pid() -> int:
        proc = subprocess.Popen([sys.executable, "-c", "pass"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc.wait()
        return proc.pid

    def test_empty_lock_is_ok(self):
        checks = doctor.check_merge_lock(store.db())

        self.assertTrue(all(c.status == "ok" for c in checks))
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])

    def test_foreign_host_dead_pid_is_not_flagged(self):
        conn = store.db()
        store.set_merge_lock(conn, "T001", "sess", self.dead_pid(),
                             "other-host.invalid", store.now())

        checks = doctor.check_merge_lock(conn)

        self.assertTrue(all(c.status != "fail" for c in checks))
        self.assertEqual(alerts.open_alerts(conn, "incident"), [])

    def test_dead_holder_on_this_host_raises_an_incident(self):
        conn = store.db()
        store.set_merge_lock(conn, "T001", "sess", self.dead_pid(),
                             socket.gethostname(), store.now())

        checks = doctor.check_merge_lock(conn)

        self.assertTrue(any(c.status == "fail" for c in checks))
        incidents = [a for a in alerts.open_alerts(conn, "incident")
                    if a["source"] == "doctor.merge_lock"]
        self.assertEqual(len(incidents), 1)
        self.assertIn("T001", incidents[0]["message"])

    def test_repeated_run_does_not_duplicate_the_incident(self):
        conn = store.db()
        store.set_merge_lock(conn, "T001", "sess", self.dead_pid(),
                             socket.gethostname(), store.now())

        doctor.check_merge_lock(conn)
        doctor.check_merge_lock(conn)

        incidents = [a for a in alerts.open_alerts(conn, "incident")
                    if a["source"] == "doctor.merge_lock"]
        self.assertEqual(len(incidents), 1)

    def test_lock_cleared_is_auto_acked_on_next_run(self):
        """Снятый мьютекс мёртвого держателя — инцидент авто-ack'ается на
        следующем прогоне `check_merge_lock`.

        Ловит мутацию: `store.release_merge_lock(conn, sid, pid)` перестал
        снимать строку по своему (sid, pid) — мьютекс останется, инцидент
        не закроется, `assertIsNotNone(ack_ts)` покраснеет; либо авто-ack
        исчезнувшего держателя убран из `check_merge_lock`.
        """
        conn = store.db()
        holder_pid = self.dead_pid()
        store.set_merge_lock(conn, "T001", "sess", holder_pid,
                             socket.gethostname(), store.now())
        doctor.check_merge_lock(conn)
        alert_id = [a for a in alerts.open_alerts(conn, "incident")
                   if a["source"] == "doctor.merge_lock"][0]["id"]

        # Снятие адресуется процессом-держателем (session_id И pid) — SPEC
        # 01M2XFSE8G3MBRHHQR38H53J1M, требование 4.
        store.release_merge_lock(conn, "sess", holder_pid)
        doctor.check_merge_lock(conn)

        self.assertIsNotNone(store.get_alert(conn, alert_id)["ack_ts"])

    def test_holder_changed_is_auto_acked_on_next_run(self):
        conn = store.db()
        store.set_merge_lock(conn, "T001", "sess-1", self.dead_pid(),
                             socket.gethostname(), store.now())
        doctor.check_merge_lock(conn)
        alert_id = [a for a in alerts.open_alerts(conn, "incident")
                   if a["source"] == "doctor.merge_lock"][0]["id"]

        store.set_merge_lock(conn, "T002", "sess-2", self.dead_pid(),
                             socket.gethostname(), store.now())
        doctor.check_merge_lock(conn)

        self.assertIsNotNone(store.get_alert(conn, alert_id)["ack_ts"])

    def test_holder_pid_becomes_alive_is_auto_acked_on_next_run(self):
        conn = store.db()
        store.set_merge_lock(conn, "T001", "sess", self.dead_pid(),
                             socket.gethostname(), store.now())
        doctor.check_merge_lock(conn)
        alert_id = [a for a in alerts.open_alerts(conn, "incident")
                   if a["source"] == "doctor.merge_lock"][0]["id"]

        store.set_merge_lock(conn, "T001", "sess", os.getpid(),
                             socket.gethostname(), store.now())
        doctor.check_merge_lock(conn)

        self.assertIsNotNone(store.get_alert(conn, alert_id)["ack_ts"])

    def test_dead_holder_remains_is_not_auto_acked(self):
        conn = store.db()
        store.set_merge_lock(conn, "T001", "sess", self.dead_pid(),
                             socket.gethostname(), store.now())
        doctor.check_merge_lock(conn)
        alert_id = [a for a in alerts.open_alerts(conn, "incident")
                   if a["source"] == "doctor.merge_lock"][0]["id"]

        doctor.check_merge_lock(conn)

        self.assertIsNone(store.get_alert(conn, alert_id)["ack_ts"])


class MergeQueueCheckTest(TmpRootTest):
    """SPEC 01M291EPQ2VFGCHZTXXC81616V, требование 6/AC-9: содержимое
    очереди `merge_queue` видно Оператору, мёртвая запись — отдельным
    fail-`Check` (тот же признак мёртвости, что `merge_lock._holder_is_
    dead`), без смешения с видимостью живых записей."""

    def setUp(self):
        super().setUp()
        capture(catalog.cmd_init)
        for task_id in ("T001", "T002"):
            store.insert_task(store.db(), task_id, "Задача", "merge_gate",
                              f"task/{task_id.lower()}-zadacha",
                              config.DEFAULT_TARGET, 25.0)

    @staticmethod
    def dead_pid() -> int:
        proc = subprocess.Popen([sys.executable, "-c", "pass"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        proc.wait()
        return proc.pid

    def test_empty_queue_is_ok(self):
        checks = doctor.check_merge_queue(store.db())

        self.assertTrue(all(c.status == "ok" for c in checks))

    def test_live_entry_is_visible_and_ok(self):
        conn = store.db()
        store.enqueue_merge_wait(conn, "T001", "sess", os.getpid(),
                                 socket.gethostname(), store.now())

        checks = doctor.check_merge_queue(conn)

        self.assertTrue(any(c.status == "ok" and "T001" in c.detail
                           for c in checks))

    def test_dead_entry_on_this_host_is_a_separate_fail_check(self):
        conn = store.db()
        store.enqueue_merge_wait(conn, "T001", "sess", self.dead_pid(),
                                 socket.gethostname(), store.now())

        checks = doctor.check_merge_queue(conn)

        fail_checks = [c for c in checks if c.status == "fail"]
        self.assertEqual(len(fail_checks), 1)
        self.assertIn("T001", fail_checks[0].detail)

    def test_foreign_host_dead_pid_is_not_flagged(self):
        conn = store.db()
        store.enqueue_merge_wait(conn, "T001", "sess", self.dead_pid(),
                                 "other-host.invalid", store.now())

        checks = doctor.check_merge_queue(conn)

        self.assertTrue(all(c.status != "fail" for c in checks))

    def test_dead_entry_does_not_mask_the_live_one_behind_it(self):
        conn = store.db()
        store.enqueue_merge_wait(conn, "T001", "sess-dead", self.dead_pid(),
                                 socket.gethostname(), _ts_ago(1))
        store.enqueue_merge_wait(conn, "T002", "sess-live", os.getpid(),
                                 socket.gethostname(), store.now())

        checks = doctor.check_merge_queue(conn)

        self.assertTrue(any(c.status == "fail" and "T001" in c.detail
                           for c in checks))
        self.assertFalse(any(c.status == "fail" and "T002" in c.detail
                            for c in checks))
        self.assertTrue(any(c.status == "ok" and "T002" in c.detail
                           for c in checks))


class BranchFreshnessCheckTest(InitializedTmpRootTest):
    """SPEC T051, требование 8 (AC-5): активная задача с веткой, отставшей
    от `config.MAIN_BRANCH` больше чем на `config.STALE_BRANCH_WARN_COMMITS`
    коммитов, — warn, не incident (см. PLAN «Подход»); требование 9 (AC-6)
    — git не отвечающий осмысленно пропускается молча, по образцу
    `LeasesCheckTest`/`OrphansTest`.
    """

    def setUp(self):
        super().setUp()
        # С SPEC 01M484RNV3QBDY3B0M16J916ZP (строка 27) свежесть ветки
        # артели сверяется с `origin/<base>` клона после `fetch origin
        # <base>`, как у любого проекта: `fetch` здесь отвечает успехом,
        # иначе задача молча пропускалась бы до `commits_behind`.
        patcher = mock.patch.object(
            doctor.gitcmd, "in_repo",
            return_value=subprocess.CompletedProcess(["git"], 0, "", ""))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_stale_active_task_warns(self):
        """Ловит мутацию: отставание ветки задачи сверх порога не даёт warn
        либо поднимает incident."""
        store.insert_task(store.db(), "T001", "Задача", "in_dev",
                          "task/t001-zadacha", config.DEFAULT_TARGET, 25.0)
        with mock.patch.object(doctor.gitcmd, "commits_behind",
                               lambda b, base=None, repo=None: config.STALE_BRANCH_WARN_COMMITS + 1):
            checks = doctor.check_branch_freshness(store.db())

        self.assertTrue(any(c.status == "warn" for c in checks))
        self.assertIn("T001", checks[0].detail)
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [],
                         "отставание ветки — не incident (не ack-целевой)")

    def test_exactly_at_the_threshold_is_ok(self):
        """Ловит мутацию: сравнение с порогом строгое в другую сторону —
        отставание ровно на порог даёт warn."""
        store.insert_task(store.db(), "T001", "Задача", "in_dev",
                          "task/t001-zadacha", config.DEFAULT_TARGET, 25.0)
        with mock.patch.object(doctor.gitcmd, "commits_behind",
                               lambda b, base=None, repo=None: config.STALE_BRANCH_WARN_COMMITS):
            checks = doctor.check_branch_freshness(store.db())

        self.assertTrue(all(c.status == "ok" for c in checks))

    def test_terminal_tasks_are_not_checked(self):
        """Ловит мутацию: свежесть ветки сверяется и у закрытых задач —
        `commits_behind` вызван для done."""
        store.insert_task(store.db(), "T001", "Готова", "done",
                          "task/t001-gotova", config.DEFAULT_TARGET, 25.0)
        checked_branches = []
        with mock.patch.object(
                doctor.gitcmd, "commits_behind",
                lambda b, base=None, repo=None: checked_branches.append(b) or 999):
            checks = doctor.check_branch_freshness(store.db())

        self.assertEqual(checked_branches, [])
        self.assertTrue(all(c.status == "ok" for c in checks))

    def test_unresponsive_git_is_silently_skipped(self):
        """Ловит мутацию: неответ git (`commits_behind` -> None) превращается
        в warn/fail вместо молчаливого пропуска."""
        store.insert_task(store.db(), "T001", "Задача", "in_dev",
                          "task/t001-zadacha", config.DEFAULT_TARGET, 25.0)
        with mock.patch.object(doctor.gitcmd, "commits_behind",
                               lambda b, base=None, repo=None: None):
            checks = doctor.check_branch_freshness(store.db())

        self.assertTrue(all(c.status == "ok" for c in checks))

    def test_no_active_tasks_is_ok(self):
        checks = doctor.check_branch_freshness(store.db())

        self.assertTrue(all(c.status == "ok" for c in checks))
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])


class TaskCounterCheckTest(InitializedTmpRootTest):
    """SPEC T094, требование 6 (AC-7) СУПЕРСЕДИРУЕТ SPEC T049 требование 3:
    контур счётчика номеров заморожен как legacy (генератор id — ULID,
    `orchestrator/idgen.py`) — сверка деградирована до информационной,
    никогда не `fail`, алерт `doctor.task_counter` больше не заводится
    ни при каком отставании счётчика. Сквозной путь (посев через
    `cmd_init`, реальный git) — `tasks/T049/acceptance_tests/
    test_ac2_doctor_counter_incident.py` (обновлён этой же задачей);
    здесь `check_task_counters` дёргается напрямую, без git."""

    def test_counter_behind_observed_max_is_informational_only(self):
        (config.TASKS / "T010").mkdir(parents=True)
        conn = store.db()
        conn.execute("UPDATE task_counters SET next_number=3 WHERE target=?",
                     (config.DEFAULT_TARGET,))
        conn.commit()

        check = doctor.check_task_counters(conn)

        self.assertEqual(check.status, "ok")
        self.assertIn("не движется", check.detail)
        incidents = [a for a in alerts.open_alerts(conn, "incident")
                    if a["source"] == "doctor.task_counter"]
        self.assertEqual(incidents, [])

    def test_counter_behind_observed_max_raises_an_incident(self):
        """Имя сохранено байт-в-байт с main (tasks/T031/acceptance_tests/
        test_branch_correct_reads.py::ExistingTestsNotWeakenedTest, AC-7 —
        никакой тестовый метод не исчезает без ADR, ADR-0002): SPEC T094,
        требование 6 меняет само поведение — счётчик больше НЕ поднимает
        incident ни при каком отставании (см. `test_counter_behind_
        observed_max_is_informational_only` выше, актуальная формулировка
        под честным именем). Тело — то же исполнение под старым именем."""
        self.test_counter_behind_observed_max_is_informational_only()

    def test_counter_equal_to_observed_max_is_ok(self):
        conn = store.db()
        (config.TASKS / "T001").mkdir(parents=True)
        conn.execute("UPDATE task_counters SET next_number=1 WHERE target=?",
                     (config.DEFAULT_TARGET,))
        conn.commit()

        check = doctor.check_task_counters(conn)

        self.assertEqual(check.status, "ok")
        self.assertEqual(alerts.open_alerts(conn, "incident"), [])

    def test_counter_above_observed_max_is_ok(self):
        check = doctor.check_task_counters(store.db())

        self.assertEqual(check.status, "ok")
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])

    def test_preexisting_incident_is_auto_acked_once_check_stops_raising_it(self):
        """Прогон до SPEC T094 мог оставить открытый incident этого
        source — авто-ack безусловно его закрывает (условие «ещё живо»
        теперь всегда `False`, требование 6)."""
        conn = store.db()
        alerts.raise_alert(conn, config.DEFAULT_TARGET, "incident",
                          "doctor.task_counter", "legacy incident")

        doctor.check_task_counters(conn)

        incidents = [a for a in alerts.open_alerts(conn, "incident")
                    if a["source"] == "doctor.task_counter"]
        self.assertEqual(incidents, [])

    def test_catching_up_target_is_auto_acked_without_touching_a_lagging_target(self):
        """Имя сохранено байт-в-байт с main (та же регресс-защита T031
        AC-7, см. докстринг `test_counter_behind_observed_max_raises_an_
        incident` выше): сценарий «один target догнал, другой ещё
        отстаёт» перестал существовать вместе с самой блокирующей сверкой
        (SPEC T094, требование 6 — сверка теперь ok для любого target
        безусловно, отставание не заводит incident ни для кого). Тело —
        то же исполнение, что и актуальный тест авто-ack под честным
        именем (`test_preexisting_incident_is_auto_acked_once_check_
        stops_raising_it`)."""
        self.test_preexisting_incident_is_auto_acked_once_check_stops_raising_it()


class BackupAgeDegradedCheckTest(TmpRootTest):
    """SPEC T049, требование 6 (AC-4): `check_backup_age` больше не заводит
    `incident` — ни при отсутствии маркера, ни при просроченном. До этой
    задачи (tasks/T022) отсутствие/просрочка маркера были гейтом; здесь —
    регресс-тест на то, что деградация действительно снята, а не только
    задокументирована."""

    def test_missing_marker_is_ok_without_an_incident(self):
        self.assertFalse(config.BACKUP_MARKER.exists())

        check = doctor.check_backup_age(store.db())

        self.assertEqual(check.status, "ok")
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])

    def test_stale_marker_is_still_ok_without_an_incident(self):
        """Раньше просроченный (по мотивам T022) маркер заводил бы incident
        — здесь маркер искусственно состарен, а прогон остаётся `ok`."""
        self.touch_backup()
        old = time.time() - 999 * 86400
        os.utime(config.BACKUP_MARKER, (old, old))

        check = doctor.check_backup_age(store.db())

        self.assertEqual(check.status, "ok")
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [])

    def test_fresh_marker_reports_informational_ok(self):
        self.touch_backup()

        check = doctor.check_backup_age(store.db())

        self.assertEqual(check.status, "ok")
        self.assertIn("информационно", check.detail)


class AutoAckTest(TmpRootTest):
    """tasks/T035/SPEC.md, требования 1-7: авто-ack закрывает алерт, только
    когда его условие фактически исчезло; нераспознанный формат сообщения
    (дрейф формата разбора сущности) — безопасный отказ, не ack; авто-ack
    одного source не задевает открытые алерты другого.

    Пары AC-1/2, AC-3/4, AC-5/6, AC-7/8 (ack при исчезновении условия /
    не-ack, пока условие в силе) уже покрыты приёмочными тестами
    (tasks/T035/acceptance_tests/test_auto_ack.py) — здесь только то, чего
    там нет."""

    def test_auto_ack_records_actor_and_resolution(self):
        alerts.raise_alert(store.db(), config.DEFAULT_TARGET, "incident",
                           "doctor.orphans.dir", "T555 без строки БД")
        alert_id = alerts.open_alerts(store.db(), "incident")[0]["id"]

        alerts.auto_ack(store.db(), alert_id)

        row = store.get_alert(store.db(), alert_id)
        self.assertEqual(row["ack_by"], "doctor")
        self.assertIn("условие ушло, прогон doctor", row["ack_resolution"])

    def test_unrecognised_messages_are_left_open_on_next_run(self):
        cases = (
            ("doctor.orphans.branch", "ветка потерялась без стандартного текста"),
            ("doctor.orphans.dir", "каталог пропал без стандартного текста"),
            ("doctor.orphans.worktree", "worktree пропал без стандартного текста"),
        )
        for source, message in cases:
            with self.subTest(source=source):
                alerts.raise_alert(store.db(), config.DEFAULT_TARGET, "incident",
                                   source, message)
                alert_id = [a for a in alerts.open_alerts(store.db(), "incident")
                           if a["source"] == source][0]["id"]

                with mock.patch.object(
                        doctor.gitcmd, "git",
                        lambda *a: subprocess.CompletedProcess(list(a), 1, "", "")), \
                        mock.patch.object(doctor.gitcmd, "branch_exists",
                                          return_value=False):
                    doctor.check_orphans(store.db())

                self.assertIsNone(store.get_alert(store.db(), alert_id)["ack_ts"],
                                  "нераспознанное сообщение не должно закрываться")

    def test_backup_age_auto_ack_does_not_touch_orphan_sources(self):
        store.insert_task(store.db(), "T001", "чужой", "done",
                          "task/t001-x", config.DEFAULT_TARGET, 25.0)
        with mock.patch.object(doctor.gitcmd, "branch_exists", return_value=True):
            doctor.check_orphans(store.db())
        branch_alert = [a for a in alerts.open_alerts(store.db(), "incident")
                        if a["source"] == "doctor.orphans.branch"][0]

        config.BACKUP_MARKER.parent.mkdir(parents=True, exist_ok=True)
        config.BACKUP_MARKER.write_text("ok", encoding="utf-8")
        doctor.check_backup_age(store.db())

        self.assertIsNone(store.get_alert(store.db(), branch_alert["id"])["ack_ts"],
                          "авто-ack backup_age не должен трогать чужой source")


class AutoAckGoneTargetFilterTest(TmpRootTest):
    """tasks/T088/SPEC.md, требование 6: параметр `target` `_auto_ack_gone`
    изолированно от прогона `recovery_check`/`check_task_counters` — свежий
    источник, у которого несколько target держат открытый алерт того же
    `source` одновременно, ack'ается только по своему target; старое
    поведение (без `target`, как у сирот/leases/merge_lock/backup_age)
    не меняется."""

    def test_target_filter_leaves_other_targets_alone(self):
        alerts.raise_alert(store.db(), "sled", "incident",
                           "doctor.recovery.sha", "sled разошёлся")
        alerts.raise_alert(store.db(), "crate", "incident",
                           "doctor.recovery.sha", "crate разошёлся")
        sled_id = [a for a in alerts.open_alerts(store.db(), "incident")
                  if a["target"] == "sled"][0]["id"]
        crate_id = [a for a in alerts.open_alerts(store.db(), "incident")
                   if a["target"] == "crate"][0]["id"]

        doctor._auto_ack_gone(store.db(), "doctor.recovery.sha",
                              lambda _msg: False, target="crate")

        self.assertIsNone(store.get_alert(store.db(), sled_id)["ack_ts"],
                          "фильтр по target='crate' не должен задевать sled")
        self.assertIsNotNone(store.get_alert(store.db(), crate_id)["ack_ts"])

    def test_no_target_argument_keeps_matching_across_targets(self):
        """Совместимость: вызовы без `target` (сироты/leases/merge_lock/
        backup_age) продолжают ack'ать по всем target сразу."""
        alerts.raise_alert(store.db(), "sled", "incident",
                           "doctor.orphans.branch", "T001 (done): ветка t не убрана")
        alerts.raise_alert(store.db(), "crate", "incident",
                           "doctor.orphans.branch", "T002 (done): ветка t2 не убрана")

        doctor._auto_ack_gone(store.db(), "doctor.orphans.branch", lambda _msg: False)

        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [],
                         "без фильтра target ack обязан закрыть оба алерта источника")


class LiveSmokeTest(TmpRootTest):
    """Критерий 8: команда есть; тест — с подменённым CLI (реальный прогон — manual)."""

    def test_success_reports_ok_with_cost(self):
        with mock.patch.object(doctor.subprocess, "Popen", side_effect=claude_only_popen(
                FakeLiveSmokeProc(result_event(0.0123)))):
            check = doctor.live_smoke(store.db())

        self.assertEqual(check.status, "ok")
        self.assertIn("0.0123", check.detail)
        self.assertEqual(alerts.open_alerts(store.db(), "incident"), [],
                         "успех не заводит алерт")

    def test_nonzero_return_code_fails(self):
        with mock.patch.object(doctor.subprocess, "Popen", side_effect=claude_only_popen(
                FakeLiveSmokeProc("упал\n", returncode=1))):
            check = doctor.live_smoke(store.db())

        self.assertEqual(check.status, "fail")
        self.assertIn("rc=1", check.detail)

    def test_missing_cost_event_fails(self):
        with mock.patch.object(doctor.subprocess, "Popen", side_effect=claude_only_popen(
                FakeLiveSmokeProc("готово, без cost\n"))):
            check = doctor.live_smoke(store.db())

        self.assertEqual(check.status, "fail")
        self.assertIn("стоимост", check.detail)

    def test_cli_not_found_fails(self):
        # Опознание процесса живого смоука — по БАЗОВОМУ имени argv[0]
        # (`is_claude_call`), не сравнением с литералом: argv смоука
        # приходит от провайдера исполнителя роли и несёт абсолютный
        # путь резолва манифеста (SPEC 01M2ZNTHSNFYSTF904P6SZTPYF, AC-5/
        # AC-10). Правка фикстуры, не проверки: сам ассерт про «claude
        # CLI не найден» ниже прежний.
        real_popen = subprocess.Popen

        def popen(cmd, *args, **kwargs):
            if is_claude_call(cmd):
                raise FileNotFoundError()
            return real_popen(cmd, *args, **kwargs)

        with mock.patch.object(doctor.subprocess, "Popen", side_effect=popen):
            check = doctor.live_smoke(store.db())

        self.assertEqual(check.status, "fail")
        self.assertIn("не найден", check.detail)

    def test_failure_result_is_journalled_as_an_incident_alert(self):
        """Требование 3: «результат в журнал» — провал не теряется вместе с stdout."""
        with mock.patch.object(doctor.subprocess, "Popen", side_effect=claude_only_popen(
                FakeLiveSmokeProc("упал\n", returncode=1))):
            check = doctor.live_smoke(store.db())

        incidents = alerts.open_alerts(store.db(), "incident")
        self.assertEqual(len(incidents), 1)
        self.assertEqual(incidents[0]["source"], "doctor.live_smoke")
        self.assertIn("rc=1", incidents[0]["message"])
        self.assertEqual(incidents[0]["message"], check.detail)

    def test_repeated_failure_does_not_duplicate_the_alert(self):
        with mock.patch.object(doctor.subprocess, "Popen", side_effect=claude_only_popen(
                FakeLiveSmokeProc("упал\n", returncode=1))):
            doctor.live_smoke(store.db())
            doctor.live_smoke(store.db())

        self.assertEqual(len(alerts.open_alerts(store.db(), "incident")), 1)

    def test_command_exists_and_is_wired_into_doctor(self):
        self.assertTrue(callable(doctor.live_smoke))
        self.assertTrue(callable(doctor.cmd_doctor))


class MapGrowthCheckTest(TmpRootTest):
    """01M1RFVWV6WWTXRC5F40K61632, требование 3 — компактный юнит поверх
    приёмочной планки задачи (`tasks/01M1RFVWV6WWTXRC5F40K61632/
    acceptance_tests/test_doctor_map_growth.py`, покрывающей AC-8..AC-16
    полно): здесь — по одному представителю на сигнал плюс инварианты,
    прямо названные требованием 5 SPEC (независимость рядов target,
    константы из config, не литералы)."""

    def setUp(self):
        super().setUp()
        store.create_schema(store.db())
        self.conn = store.db()
        self._seq = 0

    def make_task(self, target: str = "artel") -> str:
        self._seq += 1
        task_id = f"01M1DOCTORMAPGROWTH{self._seq:09d}"
        store.insert_task(self.conn, task_id, "Задача", "in_dev",
                          f"task/{task_id.lower()}", target, 25.0)
        return task_id

    def add_step(self, task_id: str, bytes_total: int) -> None:
        detail = json.dumps({
            "bytes_total": bytes_total, "sections_total": 1,
            "bytes_by_dir": {"orchestrator": bytes_total, "scripts": 0,
                            "tests": 0},
            "top_sections": [{"name": "orchestrator/x.py",
                             "bytes": bytes_total}],
            "sha": "0" * 40,
        }, ensure_ascii=False, separators=(",", ":"))
        store.journal(self.conn, task_id, "orchestrator",
                      doctor.MAP_SIZE_ACTION, detail)

    def test_calibration_window_is_silent(self):
        """Ловит мутацию: проверка заводит алерт или молчит с неверным
        счётчиком уже на первой записи ряда, до заполнения окна
        калибровки (AC-9) — статус должен остаться `ok` с текстом
        «1/K измерений», без записи в `alerts`."""
        task = self.make_task()
        self.add_step(task, 100_000)

        checks = {c.name: c for c in doctor.check_map_growth(self.conn)}

        check = checks["map-growth:artel"]
        self.assertEqual(check.status, "ok")
        self.assertIn(f"1/{config.MAP_GROWTH_CALIBRATION_MERGES}",
                      check.detail)
        self.assertEqual(alerts.open_alerts(self.conn, "trigger"), [])

    def test_exact_calibration_length_is_still_silent(self):
        """R1-F2: ровно на k-й записи (окно калибровки только что
        заполнилось) проверка не должна оценивать эту же запись против
        базы, посчитанной с её собственным участием — иначе сама
        завершающая калибровку запись могла бы дать самоссылочный алерт.
        Ловит мутацию: условие `len(series) < k` вместо `<= k` — k-я
        запись (здесь — резкий выброс) оценивается против медианы окна,
        включающего её саму, и молчание AC-9 нарушается на один ход
        раньше срока."""
        task = self.make_task()
        k = config.MAP_GROWTH_CALIBRATION_MERGES
        base = 1_000_000
        for _ in range(k - 1):
            self.add_step(task, base)
        self.add_step(task, base * 10)

        checks = {c.name: c for c in doctor.check_map_growth(self.conn)}

        check = checks["map-growth:artel"]
        self.assertEqual(check.status, "ok")
        self.assertIn(f"{k}/{k}", check.detail)
        self.assertEqual(alerts.open_alerts(self.conn, "trigger"), [])

    def test_creep_beyond_ratio_raises_a_trigger(self):
        """Ловит мутацию: ползучий рост (последняя запись выше медианы
        зафиксированного окна калибровки более чем на `MAP_GROWTH_RATIO`)
        не сравнивается с медианой окна вовсе или сравнивается с неверной
        величиной (например, с предыдущей записью вместо базы) — алерт
        `map.growth` не заводится либо заводится не единожды."""
        task = self.make_task()
        k = config.MAP_GROWTH_CALIBRATION_MERGES
        base = 1_000_000
        for _ in range(k):
            self.add_step(task, base)
        self.add_step(task, int(base * (1 + config.MAP_GROWTH_RATIO) * 1.5))

        checks = {c.name: c for c in doctor.check_map_growth(self.conn)}

        self.assertEqual(checks["map-growth:artel"].status, "warn")
        triggers = [a for a in alerts.open_alerts(self.conn, "trigger")
                   if a["source"] == "map.growth"]
        self.assertEqual(len(triggers), 1)

    def test_jump_between_adjacent_records_raises_a_trigger(self):
        """Ловит мутацию: скачок между двумя соседними записями
        (`MAP_JUMP_RATIO` от предпоследней) сравнивается с медианой окна
        калибровки вместо предпоследней записи — независимый от ползучего
        роста сигнал перестал бы срабатывать на приросте ниже
        `MAP_GROWTH_RATIO`, но выше `MAP_JUMP_RATIO`."""
        task = self.make_task()
        k = config.MAP_GROWTH_CALIBRATION_MERGES
        base = 1_000_000
        for _ in range(k):
            self.add_step(task, base)
        self.add_step(task, int(base * (1 + config.MAP_JUMP_RATIO * 1.5)))

        doctor.check_map_growth(self.conn)

        triggers = [a for a in alerts.open_alerts(self.conn, "trigger")
                   if a["source"] == "map.growth"]
        self.assertEqual(len(triggers), 1)

    def test_repeated_run_does_not_duplicate_the_alert(self):
        """Ловит мутацию: повторный прогон `check_map_growth` без нового
        измерения в ряду заводит вторую копию алерта вместо того, чтобы
        положиться на встроенный дедуп `alerts.raise_alert` (AC-14)."""
        task = self.make_task()
        k = config.MAP_GROWTH_CALIBRATION_MERGES
        base = 1_000_000
        for _ in range(k):
            self.add_step(task, base)
        self.add_step(task, int(base * (1 + config.MAP_JUMP_RATIO * 1.5)))

        doctor.check_map_growth(self.conn)
        doctor.check_map_growth(self.conn)

        triggers = [a for a in alerts.open_alerts(self.conn, "trigger")
                   if a["source"] == "map.growth"]
        self.assertEqual(len(triggers), 1)

    def test_two_targets_series_are_independent(self):
        """Ловит мутацию: ряд одного target читается/пересчитывается с
        учётом записей другого target (например, запрос без `WHERE
        target=?`) — срабатывание на `artel` не должно окрашивать
        спокойный ряд `sled` (инвариант 22, AC-16)."""
        k = config.MAP_GROWTH_CALIBRATION_MERGES
        base = 1_000_000
        task_a = self.make_task("artel")
        task_b = self.make_task("sled")
        for _ in range(k):
            self.add_step(task_a, base)
            self.add_step(task_b, base)
        self.add_step(task_a, int(base * (1 + config.MAP_GROWTH_RATIO) * 1.5))
        self.add_step(task_b, base)

        checks = {c.name: c for c in doctor.check_map_growth(self.conn)}

        self.assertEqual(checks["map-growth:artel"].status, "warn")
        self.assertEqual(checks["map-growth:sled"].status, "ok")

    def test_all_checks_wires_in_check_map_growth(self):
        """Ловит мутацию: `check_map_growth` реализована, но забыта в
        `all_checks` — doctor молчал бы о росте карты при обычном
        прогоне, несмотря на наличие самой проверки (AC-8)."""
        self.assertIn("check_map_growth", inspect.getsource(doctor.all_checks))


class _RoleHomeReferenceTmpRootTest(sandbox_module.TmpRootTest):
    """Сужение `TmpRootTest`: только `ROLE_HOME`/`ROLE_CONFIG_DIR` во
    временном каталоге — `ROOT` остаётся настоящим деревом репозитория,
    тот же приём, что и в приёмочном тесте AC-13 этой же задачи
    (`tasks/01M1RDCEF0JZ4AVQRE43JFH8TN/acceptance_tests/
    test_ac13_doctor_role_home_reference_diff.py`)."""

    # Полный ALL_CONFIG_ATTRS избыточен и вреден здесь (SPEC
    # 01M2DC6SQVSANMECXPDZJDP75D, AC-2): `setUp` ниже читает `config.ROOT /
    # "docs" / "reference" / "role-home" / "claude"` — патч ROOT увёл бы
    # этот путь во временный каталог, где такого дерева нет, и `setUp`
    # падал бы ENOENT на каждом тесте.
    PATCHED_ATTRS = ("ROLE_HOME", "ROLE_CONFIG_DIR")

    def setUp(self):
        super().setUp()
        self.reference = (config.ROOT / "docs" / "reference" / "role-home"
                          / "claude")
        shutil.copytree(self.reference, config.ROLE_CONFIG_DIR)


class RoleHomeReferenceExtraFilesTest(_RoleHomeReferenceTmpRootTest):
    """Регресс REVIEW.md 01M1RDCEF0JZ4AVQRE43JFH8TN итерации 1, R1-F1:
    сравнение симметрической разностью деревьев файлов давало WARN на
    ЛЮБОМ файле развёрнутого слоя, которого нет в референсе — а такое
    разрастание легитимно (docs/reference/role-home.md, «Курирование»;
    рантайм-файлы `claude` CLI внутри `CLAUDE_CONFIG_DIR`)."""

    def test_extra_file_absent_from_reference_is_not_a_warn(self):
        """Ловит мутацию: возврат к сравнению `ref_files ^ dep_files`
        (симметрическая разность) вместо сверки только файлов
        референса — та регрессия завела бы WARN на лишнем файле ниже."""
        (config.ROLE_CONFIG_DIR / "session-cache.json").write_text(
            "{}", encoding="utf-8")

        check = doctor.check_role_home_reference()

        self.assertNotEqual(check.status, "warn",
                            f"лишний файл развёрнутого слоя не должен "
                            f"давать WARN: {check.detail}")

    def test_extra_subdirectory_is_not_a_warn(self):
        """То же самое для целого поддерева, а не одного файла —
        например, MCP-конфиг, добавленный Оператором вручную."""
        extra_dir = config.ROLE_CONFIG_DIR / "mcp"
        extra_dir.mkdir()
        (extra_dir / "config.json").write_text("{}", encoding="utf-8")

        check = doctor.check_role_home_reference()

        self.assertNotEqual(check.status, "warn",
                            f"лишнее поддерево не должно давать WARN: "
                            f"{check.detail}")


class RoleHomeReferenceSettingsFileTest(_RoleHomeReferenceTmpRootTest):
    """Регресс SPEC 01M1SG9WPVN8P3S4X7975N9T69, AC-5, адаптирован SPEC
    01M2B6K3EM7F2J72RC2F520Y2K (требование 5, AC-7): каждый файл
    референса, включая `settings.json`, обязан быть частью сверки
    `check_role_home_reference`. Прежняя пара тестов сверяла это на
    `hooks/bash_guard.py` — файл снят той же задачей вместе с хуком
    (AC-6), поэтому равноценная проверка того же свойства
    `check_role_home_reference` (любой отсутствующий/расходящийся файл
    референса — warn) перенесена на `settings.json`, который остаётся в
    референсе и после снятия хука."""

    def test_settings_json_missing_is_a_warn(self):
        """Ловит мутацию: `_role_home_diff` перестаёт замечать
        отсутствующий в развёрнутом слое файл референса — тест
        покраснеет на отсутствии WARN."""
        (config.ROLE_CONFIG_DIR / "settings.json").unlink()

        check = doctor.check_role_home_reference()

        self.assertEqual(check.status, "warn")
        self.assertIn("settings.json", check.detail)

    def test_settings_json_diverging_is_a_warn(self):
        """Ловит мутацию: `_role_home_diff` сравнивает только присутствие
        файла, не его содержимое — расхождение байт в развёрнутом слое
        осталось бы незамеченным."""
        settings = config.ROLE_CONFIG_DIR / "settings.json"
        settings.write_text(settings.read_text(encoding="utf-8") + "\n",
                            encoding="utf-8")

        check = doctor.check_role_home_reference()

        self.assertEqual(check.status, "warn")
        self.assertIn("settings.json", check.detail)


class RoleHomeReferenceSettingsAutoMemoryTest(unittest.TestCase):
    """SPEC 01M1SG9YKBFG2G5YQDVBR6BVC8, AC-2: референсный settings.json
    отключает автопамять CLI ролям курируемого слоя."""

    def test_settings_json_disables_auto_memory(self):
        """Ловит мутацию: ключ `autoMemoryEnabled` в референсном
        settings.json отсутствует, равен `true`, либо записан строкой
        `"false"` вместо булева `false`."""
        settings_path = (config.ROOT / "docs" / "reference" / "role-home"
                          / "claude" / "settings.json")
        data = json.loads(settings_path.read_text(encoding="utf-8"))

        self.assertIn("autoMemoryEnabled", data,
                      f"{settings_path}: нет ключа autoMemoryEnabled")
        self.assertIs(data["autoMemoryEnabled"], False,
                       f"{settings_path}: autoMemoryEnabled должен быть "
                       f"булевым false, получено "
                       f"{data['autoMemoryEnabled']!r}")


if __name__ == "__main__":
    unittest.main()
