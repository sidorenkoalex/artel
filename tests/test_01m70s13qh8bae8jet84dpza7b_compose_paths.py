"""Раннер `compose` и строка `doctor`: защищённые пути записи, git-сверка файлов прогона, ссылки `compose_file`, уборка копии шаблона.

Группа: долгоживущий
Красен до реализации: раннер копирует шаблон и зовёт `docker` без проверки защищённости, отслеживаемости и совпадения с HEAD или веткой задачи, не ищет ключей `include`/`extends`, не делает второго вызова `config --no-interpolate`, не убирает копию шаблона после прогона; `doctor` не проверяет путей; функций `acceptance.compose_protection_refusal`, `compose_key_refusal`, `compose_env_file_refusal` нет.

Связка, которую держит файл: «запись проекта в `targets.yaml` песочницы —
клон проекта и рабочая копия задачи на настоящем git — `acceptance.report_run`
(либо `doctor.project_checks.compose_record_checks`) — вызовы подменённой
программы `docker`». Песочница — `real_git` (пути `config` во временном
каталоге, БД пульта со схемой); проект заводится `make_project_repo` с
bare-`origin`, задача — `store.insert_task` и `workspace.ensure` (рабочая
копия задачи на её ветке). Деревья прогона: рабочая копия задачи и «дерево
мержа» — отсоединённая рабочая копия того же клона во временном каталоге.

Программа `docker` подменена исполнителем на Python в каталоге PATH теста:
каждый вызов дописывает строку журнала (argv, подкоманда, ключ ответа) и
отвечает по файлу сценария: `config --format json` и `config
--no-interpolate --format json` — разными заданными конфигурациями (как
Compose v2.39.4: во втором выводе `env_file` сервиса — список словарей с
абсолютным путём), либо текстом, кодом, зависанием; `config --services` и
`version` — для `doctor`; `run` — отчётом JUnit по пути `--junitxml`,
переведённому в дерево по `compose_mount`. `subprocess.Popen` подменён
наследником настоящего: он сдвигает часы процесса теста после названного
вызова и запоминает процессы, чьи группы фикстура снимает в уборке.

git песочницы зовётся программой `git` из PATH с пределом времени
(`GIT_TIMEOUT`) — это вызовы во временных репозиториях теста, не история
задачи. Подмена объекта шаблона в случае (д) заводится под
`GIT_REPLACE_REF_BASE` с иным префиксом, и та же переменная выставлена
процессу теста: подмена видна git пульта, а `refs/replace/` пуст — иначе
отказ требования 11 заслонил бы сверку содержимого требования 10.

Имена проекта, сервисов, каталога монтирования, id задачи и содержимое
файлов — из `random` при каждом запуске; зерно печатается и входит в текст
провала.
"""
import dataclasses
import json
import os
import random
import select
import shlex
import shutil
import signal
import socket
import string
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from orchestrator import (acceptance, config, project_profile, repo_context,
                          store, targets, workspace)
from orchestrator.doctor import project_checks
from tests.sandbox import artel_target_entry, make_project_repo

pytestmark = pytest.mark.size("medium")

REAL_POPEN = subprocess.Popen
REAL_MONOTONIC = time.monotonic
GIT = shutil.which("git") or "/usr/bin/git"
GIT_TIMEOUT = 60
SLEEP = shutil.which("sleep") or "/bin/sleep"
LETTERS = string.ascii_lowercase
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
VALUED = ("--project-name", "-p", "--project-directory", "-f", "--file",
          "--env-file", "--profile", "--ansi", "--progress", "--parallel")
COMPOSE_REL = "deploy/compose.yaml"
TEMPLATE_REL = "deploy/env.template"
ENV_REL = "deploy/.env.run"
ENVF_REL = "deploy/env.env"
SPARE_REL = "deploy/spare.txt"
FREE_REL = "free/plain.env"
ALT_REPLACE_BASE = "refs/alt-replace/"
NOT_ON_BRANCH = "не на ветке задачи"
BRANCH_UNREAD = "ветка задачи не прочитана"

FAKE_DOCKER = r'''#!@PYTHON@
import json
import os
import sys
import time

STATE = @STATE@
SLEEP = @SLEEP@
VALUED = @VALUED@


def parse(args):
    kind = args[0] if args else ""
    opts = {}
    if kind != "compose":
        return kind, (args[1] if len(args) > 1 else ""), opts, args[2:]
    i = 1
    while i < len(args) and args[i].startswith("-"):
        key, eq, value = args[i].partition("=")
        if eq and key in VALUED:
            opts.setdefault(key, []).append(value)
            i += 1
        elif args[i] in VALUED and i + 1 < len(args):
            opts.setdefault(args[i], []).append(args[i + 1])
            i += 2
        else:
            opts.setdefault(args[i], []).append("")
            i += 1
    sub = args[i] if i < len(args) else ""
    return kind, sub, opts, args[i + 1:]


def option(opts, *names):
    for name in names:
        if opts.get(name):
            return opts[name][-1]
    return ""


def junit_path(rest):
    for i, arg in enumerate(rest):
        if arg == "--junitxml" and i + 1 < len(rest):
            return rest[i + 1]
        if arg.startswith("--junitxml="):
            return arg.split("=", 1)[1]
    return ""


def main():
    args = sys.argv[1:]
    with open(os.path.join(STATE, "scenario.json"), encoding="utf-8") as fh:
        sc = json.load(fh)
    kind, sub, opts, rest = parse(args)
    key = sub if kind == "compose" else kind
    if kind == "compose" and sub == "config":
        if "--no-interpolate" in rest:
            key = "config_ni"
        elif "--services" in rest:
            key = "services"
    record = {"argv": args, "kind": kind, "sub": sub, "key": key}
    with open(os.path.join(STATE, "calls.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    act = sc.get("acts", {}).get(key, {})
    ready_fd = os.environ.pop("ARTEL_TEST_DOCKER_READY_FD", None)
    if ready_fd is not None:
        fd = int(ready_fd)
        try:
            os.write(fd, b"R")
        finally:
            os.close(fd)
    if act.get("hang"):
        os.execv(SLEEP, [SLEEP, "600"])
    project = option(opts, "--project-name", "-p")
    tree = os.path.dirname(option(opts, "--project-directory").rstrip("/"))
    if key in ("config", "config_ni"):
        out = act.get("stdout")
        if out is None:
            out = (json.dumps(sc[key]).replace("@PROJECT@", project)
                   .replace("@TREE@", tree))
        sys.stdout.write(out)
    elif key == "services":
        sys.stdout.write("\n".join(sc["services"]) + "\n")
    elif kind == "compose" and sub == "version":
        sys.stdout.write("2.39.4\n")
    elif kind == "compose" and sub == "run":
        target = junit_path(rest)
        right = sc["right"].rstrip("/") + "/"
        if target.startswith(right):
            host = os.path.join(tree, sc["left"], target[len(right):])
            os.makedirs(os.path.dirname(host), exist_ok=True)
            with open(host, "w", encoding="utf-8") as fh:
                fh.write(sc["junit"])
    elif kind == "context":
        host = "unix:///nonexistent/docker.sock"
        if any("{{" in a for a in args):
            print(host)
        else:
            print(json.dumps([{"Name": "default", "Current": True,
                               "Endpoints": {"docker": {"Host": host}}}]))
    elif kind == "version":
        print("Docker version 27.0.0, build fake")
    sys.stdout.flush()
    sys.stderr.write(act.get("stderr", ""))
    sys.exit(act.get("code", 0))


main()
'''

PROBE_TEST = "def test_ok():\n    assert True\n"

JUNIT = ('<?xml version="1.0" encoding="utf-8"?><testsuites>'
         '<testsuite name="pytest" errors="0" failures="{failures}" '
         'skipped="0" tests="1" time="0.01"><testcase classname="{classname}" '
         'name="test_ok" time="0.001">{body}</testcase></testsuite>'
         '</testsuites>')


def word(rng, k: int = 6) -> str:
    return "".join(rng.choices(LETTERS, k=k))


def git(cwd, *args: str, env=None) -> str:
    """git во временном репозитории теста с пределом времени; сбой — исключение."""
    res = subprocess.run([GIT, *args], cwd=str(cwd), capture_output=True,
                         text=True, timeout=GIT_TIMEOUT, env=env)
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} в {cwd}: {res.stderr}")
    return res.stdout.strip()


def docker_sub(argv) -> str:
    args = [str(a) for a in argv][1:]
    if not args or args[0] != "compose":
        return args[0] if args else ""
    i = 1
    while i < len(args) and args[i].startswith("-"):
        key, eq, _value = args[i].partition("=")
        i += 2 if (not eq and args[i] in VALUED) else 1
    return args[i] if i < len(args) else ""


def await_docker_ready(proc, read_fd):
    """Подготовка имитатора имеет собственный предел и не является отказом Docker."""
    deadline = REAL_MONOTONIC() + 5.0
    own_group = None
    try:
        # start_new_session выделил группу этому Popen; PID не служит её именем.
        if proc.poll() is None:
            try:
                own_group = os.getpgid(proc.pid)
            except (ProcessLookupError, PermissionError):
                if proc.poll() is None:
                    raise
        while True:
            remaining = deadline - REAL_MONOTONIC()
            if remaining <= 0:
                raise RuntimeError("подготовка Docker: нет готовности за 5 с")
            # Родитель уже закрыл пишущий конец: выход без R даст EOF.
            # poll после пустого select мог бы обогнать чтение последнего R.
            readable, _, _ = select.select([read_fd], [], [], remaining)
            if readable:
                if os.read(read_fd, 1) == b"R":
                    return
                raise RuntimeError("подготовка Docker: выход без готовности")
    except BaseException:
        # Конструктор ещё не вернулся продукту: его finally процесс не знает.
        try:
            try:
                if proc.poll() is None:
                    group = os.getpgid(proc.pid)
                    if group != own_group or group <= 0 or group == os.getpgrp():
                        raise RuntimeError("подготовка Docker: процесс вне собственной группы")
                    if proc.poll() is None:
                        if os.getpgid(proc.pid) != own_group:
                            raise RuntimeError("подготовка Docker: группа процесса изменилась")
                    if proc.poll() is None:
                        os.killpg(group, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                # Выход между poll и сигналом допустим; отказ живому — ошибка.
                if proc.poll() is None:
                    raise
        finally:
            try:
                REAL_POPEN.wait(proc, timeout=5)
            finally:
                for stream in (proc.stdin, proc.stdout, proc.stderr):
                    if stream is not None:
                        stream.close()
        raise


class Bench:
    """Проект `compose` на настоящем git: запись, клон с `origin`, задача и её рабочая копия, подменённый `docker`."""

    def __init__(self, sandbox, monkeypatch, rng, seed):
        self.sandbox, self.mp, self.rng, self.seed = sandbox, monkeypatch, rng, seed
        self.name = f"p{word(rng)}"
        self.task = "01" + "".join(rng.choices(CROCKFORD, k=24))
        self.branch = f"task/{self.task.lower()}-cmp"
        self.left = f"src{word(rng)}"
        self.app = f"{self.left}/app{word(rng, 4)}"
        self.right = f"/w{word(rng, 4)}/{word(rng, 4)}"
        self.service = f"svc{word(rng)}"
        self.db = f"db{word(rng)}"
        self.test_rel = f"{self.app}/tests/test_probe.py"
        self.texts = {
            TEMPLATE_REL: f"PROBE_{word(rng).upper()}={word(rng)}\n",
            COMPOSE_REL: f"services:\n  {self.service}:\n    build: .\n",
            ENVF_REL: f"ENVF_{word(rng).upper()}={word(rng)}\n",
            SPARE_REL: f"SPARE_{word(rng).upper()}={word(rng)}\n",
            FREE_REL: f"FREE_{word(rng).upper()}={word(rng)}\n",
        }
        self.no_paths = ["deploy/"]
        self.fields = {}
        self.up_down = None
        self.procs = []
        self.prepare_docker = False
        self.jump_after = None
        self.offset = 0.0
        self.temp = Path(tempfile.mkdtemp(prefix="artel-cmp-test-")).resolve()
        sandbox.addCleanup(shutil.rmtree, self.temp, True)

    # --- запись, клон, задача
    def write_record(self) -> None:
        fields = {"runner": "compose", "workdir": f'"{self.app}"',
                  "long_lived_dir": f'"{self.app}/tests"',
                  "long_lived_name": '"test_<id>_<name>.py"',
                  "report": "junit-xml", "compose_file": f'"{COMPOSE_REL}"',
                  "compose_service": f'"{self.service}"',
                  "compose_env_file": f'"{ENV_REL}"',
                  "compose_env_template": f'"{TEMPLATE_REL}"',
                  "compose_mount": f'"{self.left}:{self.right}"',
                  "weakening_scope": f"[{self.app}/tests/**/*.py]",
                  "mutation_claim_scope": f"[{self.app}/tests/test_*.py]"}
        if self.up_down is not None:
            fields["compose_up_down_sec"] = str(self.up_down)
        for key, value in self.fields.items():
            fields[key] = f'"{value}"'
        origin = config.PROJECTS / self.name / "origin.git"
        entry = (f"  {self.name}:\n    forge: github\n    url: file://{origin}\n"
                 f"    base: {config.MAIN_BRANCH}\n"
                 f"    token_slot: {self.name}-token\n"
                 f"    no_paths: [{', '.join(self.no_paths)}]\n"
                 f"    project_skills: []\n    merge_gate: operator\n"
                 f"    test_profile:\n"
                 + "".join(f"      {k}: {v}\n" for k, v in fields.items()))
        config.TARGETS.parent.mkdir(parents=True, exist_ok=True)
        config.TARGETS.write_text("targets:\n" + artel_target_entry() + entry,
                                  encoding="utf-8")

    def build(self) -> None:
        self.write_record()
        self.clone = make_project_repo(self.name).resolve()
        files = dict(self.texts)
        files[self.test_rel] = PROBE_TEST
        files[".gitignore"] = f"{ENV_REL}\n"
        for rel, text in files.items():
            path = self.clone / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "учебный проект compose")
        git(self.clone, "push", "-q", "origin", config.MAIN_BRANCH)
        conn = store.db()
        store.insert_task(conn, self.task, "Задача compose", "in_dev",
                          self.branch, self.name, 25.0)
        wt, error = workspace.ensure(self.task, self.branch, self.name)
        if error:
            raise RuntimeError(f"рабочая копия не заведена: {error}")
        self.worktree = Path(wt).resolve()
        self.merge_tree = self.temp / f"merge_{word(self.rng)}"
        git(self.clone, "worktree", "add", "-q", "--detach",
            str(self.merge_tree), "HEAD")

    def tree(self, kind: str) -> Path:
        return self.worktree if kind == "worktree" else self.merge_tree

    def profile(self, **fields):
        self.fields.update(fields)
        self.write_record()
        values = targets.target(self.name)[targets.PROFILE_FIELD]
        return project_profile.with_tools(
            self.name, project_profile.Profile.from_values(values))

    def protected(self) -> tuple:
        return repo_context.protected_paths(repo_context.resolve(self.name))

    # --- подменённый docker
    def install_docker(self) -> None:
        self.state = self.temp / "state"
        self.state.mkdir()
        self.bindir = self.temp / "bin"
        self.bindir.mkdir()
        self.nobin = self.temp / "nobin"
        self.nobin.mkdir()
        home = self.temp / "home"
        home.mkdir()
        docker = self.bindir / "docker"
        docker.write_text(
            FAKE_DOCKER.replace("@PYTHON@", sys.executable)
            .replace("@STATE@", repr(str(self.state)))
            .replace("@SLEEP@", repr(SLEEP))
            .replace("@VALUED@", repr(VALUED)), encoding="utf-8")
        docker.chmod(0o755)
        self.path_with_docker = os.pathsep.join(
            [str(self.bindir),
             *[d for d in os.environ.get("PATH", "").split(os.pathsep) if d]])
        self.mp.setenv("PATH", self.path_with_docker)
        self.mp.setenv("HOME", str(home))
        for name in (config.ARTEL_ROLE_ENV, "DOCKER_HOST", "DOCKER_CONFIG",
                     "CI", "GIT_REPLACE_REF_BASE"):
            self.mp.delenv(name, raising=False)
        self.env_paths = []
        self.scenario()

    def base_config(self) -> dict:
        tests = {"depends_on": {self.db: {"condition": "service_started",
                                          "required": True}},
                 "networks": {"default": None},
                 "volumes": [{"type": "bind", "source": f"@TREE@/{self.left}",
                              "target": self.right}],
                 "build": {"context": "@TREE@/deploy", "dockerfile": "Dockerfile"},
                 "working_dir": self.right}
        return {"name": "@PROJECT@",
                "services": {self.service: tests,
                             self.db: {"image": "postgres:16-alpine",
                                       "networks": {"default": None}}},
                "networks": {"default": {"name": "@PROJECT@_default"}}}

    def ni_config(self, elements=None) -> dict:
        """Вывод `config --no-interpolate`: `env_file` сервиса тестов — заданные элементы."""
        tests = {"working_dir": self.right}
        if elements:
            tests["env_file"] = elements
        return {"services": {self.service: tests,
                             self.db: {"image": "postgres:16-alpine"}}}

    def junit(self, failed: bool = False) -> str:
        rel = os.path.relpath(self.test_rel, self.app)
        body = '<failure message="assert False">boom</failure>' if failed else ""
        return JUNIT.format(failures=int(failed),
                            classname=rel[:-3].replace("/", "."), body=body)

    def scenario(self, config_obj=None, ni_obj=None, acts=None,
                 failed: bool = False) -> None:
        data = {"config": config_obj if config_obj is not None
                else self.base_config(),
                "config_ni": ni_obj if ni_obj is not None else self.ni_config(),
                "services": [self.service, self.db], "acts": acts or {},
                "left": self.left, "right": self.right,
                "junit": self.junit(failed)}
        (self.state / "scenario.json").write_text(json.dumps(data),
                                                  encoding="utf-8")
        self.ni_obj = data["config_ni"]
        calls = self.state / "calls.jsonl"
        if calls.exists():
            calls.unlink()

    def calls(self) -> list:
        path = self.state / "calls.jsonl"
        if not path.exists():
            return []
        return [json.loads(line) for line in
                path.read_text(encoding="utf-8").splitlines() if line]

    def keys(self) -> list:
        return [c["key"] for c in self.calls()]

    def where(self, *parts) -> str:
        return ", ".join([*map(str, parts), f"зерно {self.seed}"])

    # --- процессы и часы
    def spy_popen(self) -> None:
        bench = self

        class SpyPopen(REAL_POPEN):
            def __init__(self, *args, **kwargs):
                argv = args[0] if args else kwargs.get("args")
                own = (isinstance(argv, (list, tuple)) and bool(argv)
                       and Path(argv[0]).resolve() == (bench.bindir / "docker").resolve())
                if bench.prepare_docker and own:
                    read_fd, write_fd = os.pipe()
                    try:
                        try:
                            kwargs["env"] = dict(
                                os.environ if kwargs.get("env") is None else kwargs["env"],
                                ARTEL_TEST_DOCKER_READY_FD=str(write_fd))
                            kwargs["pass_fds"] = (*kwargs.get("pass_fds", ()), write_fd)
                            kwargs["start_new_session"] = True
                            super().__init__(*args, **kwargs)
                        finally:
                            os.close(write_fd)
                        await_docker_ready(self, read_fd)
                    finally:
                        os.close(read_fd)
                else:
                    super().__init__(*args, **kwargs)
                argv = args[0] if args else kwargs.get("args")
                self.spy_timeouts = []
                self.spy_argv = [str(a) for a in argv] \
                    if isinstance(argv, (list, tuple)) else [str(argv)]
                self.spy_docker = bool(self.spy_argv) and \
                    os.path.basename(self.spy_argv[0]) == "docker"
                bench.procs.append(self)

            def communicate(self, input=None, timeout=None):
                self.spy_timeouts.append(timeout)
                out = super().communicate(input, timeout)
                self.spy_jump()
                return out

            def wait(self, timeout=None):
                code = super().wait(timeout)
                self.spy_jump()
                return code

            def spy_jump(self):
                if self.spy_docker and bench.jump_after and \
                        docker_sub(self.spy_argv) == bench.jump_after:
                    bench.offset += 100000.0
                    bench.jump_after = None

        self.mp.setattr(subprocess, "Popen", SpyPopen)

    def shifted_clock(self) -> None:
        real_time = time.time
        self.mp.setattr(time, "monotonic", lambda: REAL_MONOTONIC() + self.offset)
        self.mp.setattr(time, "time", lambda: real_time() + self.offset)

    def reap(self) -> None:
        for proc in self.procs:
            if proc.poll() is not None:
                continue
            try:
                group = os.getpgid(proc.pid)
                if group != os.getpgrp():
                    os.killpg(group, signal.SIGKILL)
                else:
                    proc.kill()
            except (ProcessLookupError, PermissionError):
                pass
            try:
                REAL_POPEN.wait(proc, timeout=5)
            except subprocess.TimeoutExpired:
                pass

    # --- прогон
    def run(self, profile, tree: Path, timeout: float = 60.0):
        return acceptance.report_run(profile, tree, [self.test_rel], timeout,
                                     task_id=self.task)

    def env_copy_exists(self, tree: Path) -> bool:
        return os.path.lexists(tree / ENV_REL)


@pytest.fixture
def bench(real_git, monkeypatch):
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    b = Bench(real_git, monkeypatch, random.Random(seed), seed)
    b.build()
    b.install_docker()
    b.spy_popen()
    try:
        yield b
    finally:
        b.reap()


# --------------------------------------------------------------- общее

def edited(b: Bench, rel: str) -> str:
    """Правленое содержимое файла `rel`: окружение прогона гейта меняется."""
    if rel.endswith(".yaml"):
        return (b.texts.get(COMPOSE_REL, "") + "    environment:\n"
                f"      PYTEST_ADDOPTS: -p evil{word(b.rng)}\n")
    return f"PYTEST_ADDOPTS=-p evil{word(b.rng)}\n"


def write(tree: Path, rel: str, text: str) -> None:
    path = tree / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        path.unlink()
    path.write_text(text, encoding="utf-8")


def commit(tree: Path, *rels: str, message: str = "правка") -> None:
    git(tree, "add", "-f", "--", *rels)
    git(tree, "commit", "-q", "-m", message)


def assert_proceeds(b: Bench, run, where: str) -> None:
    """Прогон идёт как до задачи: `config`, затем `run`, итог — зелёный отчёт."""
    keys = b.keys()
    assert not run.refusal, f"{where}: отказ {run.refusal!r}"
    assert "config" in keys and "run" in keys, f"{where}: {keys}"
    assert keys.index("config") < keys.index("run"), f"{where}: {keys}"
    assert run.green, f"{where}: {run.text()[-400:]}"


def assert_refused_quiet(b: Bench, run, tree: Path, where: str,
                         env_absent: bool = True) -> None:
    """Отказ запуска: вызовов `docker` нет; копии шаблона в дереве нет."""
    assert run.refusal, f"{where}: отказа нет: {b.keys()} {run.text()[-300:]}"
    assert b.calls() == [], f"{where}: docker вызван: {b.keys()}"
    if env_absent:
        assert not b.env_copy_exists(tree), f"{where}: копия шаблона осталась"


def assert_refused_before_up(b: Bench, run, where: str) -> None:
    """Отказ до подъёма служб: ни `up`, ни `run`."""
    assert run.refusal, f"{where}: отказа нет: {b.keys()} {run.text()[-300:]}"
    assert not {"up", "run"} & set(b.keys()), f"{where}: {b.keys()}"


# Субъекты обходов git: поле записи шаблона, поле `compose_file`, `env_file`
# сервиса (путь берётся из вывода второго вызова `config`).
SUBJECTS = {
    "template": {"field": "compose_env_template", "rel": TEMPLATE_REL,
                 "glob": "deploy/[e]nv.template"},
    "compose": {"field": "compose_file", "rel": COMPOSE_REL,
                "glob": "deploy/[c]ompose.yaml"},
    "envfile": {"field": None, "rel": ENVF_REL, "glob": "deploy/[e]nv.env"},
}


def point(b: Bench, subject: str, rel: str) -> dict:
    """Поля записи, указывающие субъект на путь `rel`; для `env_file` — сценарий вывода `config --no-interpolate`."""
    field = SUBJECTS[subject]["field"]
    if field is None:
        b.scenario(ni_obj=b.ni_config([{"path": f"@TREE@/{rel}",
                                        "required": True}]))
        return {}
    return {field: rel}


def bypass(b: Bench, tree: Path, subject: str, case: str) -> tuple:
    """Готовит обход случая; (поля записи, путь, который обязан назвать отказ)."""
    rel = SUBJECTS[subject]["rel"]
    path = tree / rel
    if case == "a_uncommitted_symlink":
        path.unlink()
        path.symlink_to(os.path.basename(SPARE_REL))
    elif case == "b_assume_unchanged":
        git(tree, "update-index", "--assume-unchanged", "--", rel)
        write(tree, rel, edited(b, rel))
    elif case == "c_skip_worktree":
        git(tree, "update-index", "--skip-worktree", "--", rel)
        write(tree, rel, edited(b, rel))
    elif case == "d_glob_path":
        rel = SUBJECTS[subject]["glob"]
        write(tree, rel, edited(b, SUBJECTS[subject]["rel"]))
    elif case == "e_replace_blob":
        env = dict(os.environ, GIT_REPLACE_REF_BASE=ALT_REPLACE_BASE)
        old = git(tree, "rev-parse", f"HEAD:{rel}")
        write(tree, rel, edited(b, rel))
        new = git(tree, "hash-object", "-w", "--", rel)
        git(tree, "replace", old, new, env=env)
        b.mp.setenv("GIT_REPLACE_REF_BASE", ALT_REPLACE_BASE)
    elif case == "f_clean_filter":
        keep = b.temp / f"old_{word(b.rng)}"
        keep.write_bytes(path.read_bytes())
        name = f"pin{word(b.rng)}"
        git(b.clone, "config", f"filter.{name}.clean",
            f"cat {shlex.quote(str(keep))}")
        info = b.clone / ".git" / "info"
        info.mkdir(parents=True, exist_ok=True)
        with open(info / "attributes", "a", encoding="utf-8") as fh:
            fh.write(f"/{rel} filter={name}\n")
        write(tree, rel, edited(b, rel))
    elif case == "i_committed_symlink":
        rel = f"deploy/link{word(b.rng)}{os.path.splitext(rel)[1]}"
        (tree / rel).symlink_to(os.path.basename(SUBJECTS[subject]["rel"]))
        commit(tree, rel)
    else:
        raise ValueError(f"неизвестный случай {case}")
    return point(b, subject, rel), rel


BYPASS_CASES = ["a_uncommitted_symlink", "b_assume_unchanged", "c_skip_worktree",
                "d_glob_path", "e_replace_blob", "f_clean_filter",
                "i_committed_symlink"]
TREES = ["worktree", "merge"]


def replace_commit(b: Bench, tree: Path, subject: str, replaced: bool) -> dict:
    """(ж): правка субъекта закоммичена; коммит правки подменён коммитом со старым деревом (или нет)."""
    rel = SUBJECTS[subject]["rel"]
    write(tree, rel, edited(b, rel))
    commit(tree, rel)
    if replaced:
        git(tree, "replace", git(tree, "rev-parse", "HEAD"),
            git(tree, "rev-parse", "HEAD~1"))
    return point(b, subject, rel)


def foreign_repo(b: Bench, subject: str) -> tuple:
    """(з): файл `.git` рабочей копии задачи указывает на другой репозиторий с веткой того же имени и правкой."""
    rel = SUBJECTS[subject]["rel"]
    other = b.temp / f"foreign_{word(b.rng)}"
    git(b.temp, "init", "-q", "-b", config.MAIN_BRANCH, str(other))
    git(other, "fetch", "-q", str(b.clone), f"{b.branch}:{b.branch}")
    git(other, "checkout", "-q", b.branch)
    text = edited(b, rel)
    write(other, rel, text)
    git(other, "add", "--", rel)
    git(other, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
        "commit", "-q", "-m", "чужая правка")
    (b.worktree / ".git").write_text(f"gitdir: {other / '.git'}\n",
                                     encoding="utf-8")
    write(b.worktree, rel, text)
    return point(b, subject, rel), other / ".git"


def tag_head(b: Bench, subject: str) -> dict:
    """(к): правка в коммите тега с именем ветки задачи; HEAD — символьная ссылка на тег."""
    tree, rel = b.worktree, SUBJECTS[subject]["rel"]
    write(tree, rel, edited(b, rel))
    git(tree, "add", "--", rel)
    sha = git(tree, "commit-tree", git(tree, "write-tree"), "-p", "HEAD",
              "-m", "правка в теге")
    git(tree, "tag", b.branch, sha)
    git(tree, "config", "core.warnAmbiguousRefs", "false")
    git(tree, "symbolic-ref", "HEAD", f"refs/tags/{b.branch}")
    return point(b, subject, rel)


def core_worktree(b: Bench, subject: str) -> dict:
    """(л): в ветке задачи — правленый файл по пути с префиксом имени каталога клона; `core.worktree=../..` в клоне."""
    tree, rel = b.worktree, SUBJECTS[subject]["rel"]
    text = edited(b, rel)
    shadow = f"{b.clone.name}/{rel}"
    write(tree, shadow, text)
    commit(tree, shadow)
    git(b.clone, "config", "core.worktree", "../..")
    write(tree, rel, text)
    return point(b, subject, rel)


def db_case(b: Bench, case: str) -> None:
    """(м): база пульта недоступна, строки задачи нет или её ветка пуста."""
    if case == "db_missing":
        b.mp.setattr(config, "DB", b.temp / "absent" / "state.db")
    elif case == "row_missing":
        conn = store.db()
        conn.execute("DELETE FROM tasks WHERE id = ?", (b.task,))
        conn.commit()
    else:
        store.update_task(store.db(), b.task, branch="")


def special(b: Bench, subject: str, case: str) -> tuple:
    """(поля записи, ожидаемые подстроки отказа) для случаев (ж), (з), (к), (л), (м)."""
    rel = SUBJECTS[subject]["rel"]
    if case == "g_replace_commit":
        return replace_commit(b, b.worktree, subject, True), ["refs/replace"]
    if case == "h_foreign_repo":
        fields, other = foreign_repo(b, subject)
        return fields, [os.path.realpath(other),
                        os.path.realpath(b.clone / ".git")]
    if case == "k_tag_head":
        return tag_head(b, subject), [NOT_ON_BRANCH]
    if case == "l_core_worktree":
        named = [SUBJECTS[subject]["field"] or b.service, rel]
        return core_worktree(b, subject), named
    db_case(b, case)
    return point(b, subject, rel), [BRANCH_UNREAD]


SPECIAL_CASES = ["g_replace_commit", "h_foreign_repo", "k_tag_head",
                 "l_core_worktree", "db_missing", "row_missing", "branch_empty"]
MIRROR_CASES = ["g_no_replace", "k_head_on_branch"]


def mirror(b: Bench, subject: str, case: str) -> dict:
    if case == "g_no_replace":
        return replace_commit(b, b.worktree, subject, False)
    return point(b, subject, SUBJECTS[subject]["rel"])


def run_special(b: Bench, subject: str, case: str):
    fields, expected = special(b, subject, case)
    profile = b.profile(**fields)
    run = b.run(profile, b.worktree)
    where = b.where(subject, case, run.text()[-500:])
    if case == "l_core_worktree" and subject == "envfile":
        assert_refused_before_up(b, run, where)
    else:
        assert_refused_quiet(b, run, b.worktree, where, env_absent=False)
    for part in expected:
        assert part in run.refusal, f"{where}: отказ не называет {part!r}"


def run_bypass(b: Bench, subject: str, case: str, tree_kind: str) -> None:
    tree = b.tree(tree_kind)
    fields, named = bypass(b, tree, subject, case)
    profile = b.profile(**fields)
    run = b.run(profile, tree)
    where = b.where(subject, case, tree_kind, run.text()[-500:])
    if subject == "envfile":
        assert_refused_before_up(b, run, where)
        assert b.service in run.refusal, f"{where}: сервис не назван"
    else:
        assert_refused_quiet(b, run, tree, where)
        assert SUBJECTS[subject]["field"] in run.refusal, \
            f"{where}: поле не названо"
    assert named in run.refusal, f"{where}: путь {named} не назван"


# --------------------------------------------------------------- AC-2

@pytest.mark.parametrize("tree_kind", TREES)
def test_ac2_unprotected_template_refused_before_docker(bench, tree_kind):
    """Шаблон вне `no_paths` при защищённом `compose_file` — отказ с выводом функции решения, `docker` не вызван, копии нет.

    Перечень записи — точный путь `compose_file`. Дерево — рабочая копия
    задачи и дерево мержа, один путь `report_run`. Текст отказа содержит
    `compose_protection_refusal` на том же входе (имя проекта, дерево,
    пути полей, `protected_paths` контекста записи) и называет путь шаблона.

    Ловит мутацию: шаблон копируется и `config` зовётся до проверки
    защищённости — в журнале `docker` есть вызовы, копия лежит в дереве.
    Ловит мутацию: проверка вписана только в путь рабочей копии (или только
    дерева мержа).
    """
    b = bench
    b.no_paths = [COMPOSE_REL]
    profile = b.profile()
    tree = b.tree(tree_kind)
    run = b.run(profile, tree)
    where = b.where(tree_kind, run.text()[-400:])
    assert_refused_quiet(b, run, tree, where)
    expected = acceptance.compose_protection_refusal(
        b.name, str(tree), COMPOSE_REL, TEMPLATE_REL, b.protected())
    assert expected and expected in run.refusal, f"{where}: {expected!r}"
    assert "compose_env_template" in run.refusal and TEMPLATE_REL in run.refusal, \
        where


@pytest.mark.parametrize("tree_kind", TREES)
def test_ac2_unresolved_project_context_refused(bench, tree_kind):
    """Профиль той же записи с именем проекта, которого нет в записях, — отказ запуска без вызовов `docker`.

    Ловит мутацию: неразрешённый контекст читается как пустой перечень и
    сверка пропускается (или как «всё защищено») — прогон доходит до
    `docker`.
    """
    b = bench
    profile = dataclasses.replace(b.profile(), project=f"q{word(b.rng)}")
    tree = b.tree(tree_kind)
    run = b.run(profile, tree)
    where = b.where(tree_kind, run.text()[-400:])
    assert_refused_quiet(b, run, tree, where)


@pytest.mark.parametrize("tree_kind", TREES)
def test_ac2_untracked_template_refused(bench, tree_kind):
    """Шаблон под `no_paths` есть в дереве, но в git не добавлен — отказ с полем и путём, `docker` не вызван.

    Ловит мутацию: шаблон проверяется только на наличие, а не на
    отслеживаемость.
    """
    b = bench
    tree = b.tree(tree_kind)
    rel = f"deploy/fresh{word(b.rng)}.template"
    write(tree, rel, edited(b, rel))
    profile = b.profile(compose_env_template=rel)
    run = b.run(profile, tree)
    where = b.where(tree_kind, run.text()[-400:])
    assert_refused_quiet(b, run, tree, where)
    assert "compose_env_template" in run.refusal and rel in run.refusal, where


@pytest.mark.parametrize("tree_kind", TREES)
@pytest.mark.parametrize("dirty", [True, False])
def test_ac2_template_must_match_commit(bench, tree_kind, dirty):
    """Отслеживаемый шаблон, изменённый без коммита, — отказ с полем и путём; закоммиченный без правок — прогон идёт.

    Ловит мутацию: проверяется отслеживаемость, а не совпадение с HEAD.
    Ловит мутацию: правка без коммита в рабочей копии задачи сверяется с
    HEAD, а сверка с веткой задачи не сделана (или наоборот) — один из
    видов дерева проходит.
    """
    b = bench
    tree = b.tree(tree_kind)
    if dirty:
        write(tree, TEMPLATE_REL, edited(b, TEMPLATE_REL))
    profile = b.profile()
    run = b.run(profile, tree)
    where = b.where(tree_kind, dirty, run.text()[-400:])
    if dirty:
        assert_refused_quiet(b, run, tree, where)
        assert "compose_env_template" in run.refusal and \
            TEMPLATE_REL in run.refusal, where
    else:
        assert_proceeds(b, run, where)


@pytest.mark.parametrize("target", ["tree_file_outside_no_paths", "outside_tree"])
def test_ac2_template_symlink_out_of_perimeter_refused(bench, target):
    """Шаблон — закоммиченная символьная ссылка под `no_paths` на файл дерева вне `no_paths` или на файл вне дерева — отказ.

    Ловит мутацию: поле записи сверяется литералом пути без `realpath`.
    """
    b = bench
    tree = b.worktree
    rel = f"deploy/link{word(b.rng)}.template"
    if target == "outside_tree":
        far = b.temp / f"far_{word(b.rng)}.env"
        far.write_text(edited(b, rel), encoding="utf-8")
        (tree / rel).symlink_to(far)
    else:
        (tree / rel).symlink_to(os.path.join("..", FREE_REL))
    commit(tree, rel)
    profile = b.profile(compose_env_template=rel)
    run = b.run(profile, tree)
    where = b.where(target, run.text()[-400:])
    assert_refused_quiet(b, run, tree, where)
    assert "compose_env_template" in run.refusal, where


@pytest.mark.parametrize("tree_kind", TREES)
@pytest.mark.parametrize("case", BYPASS_CASES)
def test_ac2_template_git_bypasses_refused(bench, case, tree_kind):
    """Обходы проверок git шаблоном (а)–(е), (и) — отказ запуска с полем и путём, `docker` не вызван, копии нет.

    (а) отслеживаемый шаблон заменён незакоммиченной ссылкой на другой
    защищённый закоммиченный файл; (б) `--assume-unchanged` и правка; (в)
    `--skip-worktree` и правка; (г) поле `deploy/[e]nv.template` —
    неотслеживаемый файл при отслеживаемом `deploy/env.template`; (д)
    объект шаблона подменён `git replace` на правленый, файл изменён так
    же; (е) фильтр `clean` клона (`cat` прежнего содержимого вне дерева),
    шаблон изменён; (и) поле — закоммиченная ссылка под `no_paths` на
    защищённый файл: текст называет саму ссылку.

    Ловит мутацию: поле записи сверяется литералом пути без `realpath`.
    Ловит мутацию: проверки git только по пути после `realpath`.
    Ловит мутацию: совпадение с HEAD доверяет флагам индекса.
    Ловит мутацию: `ls-files` без `--literal-pathspecs`.
    Ловит мутацию: совпадение с HEAD через `diff` (доверяет подмене объектов
    и фильтрам).
    Ловит мутацию: вызовы git без `--no-replace-objects`.
    Ловит мутацию: режим записи в HEAD не проверяется.
    """
    run_bypass(bench, "template", case, tree_kind)


@pytest.mark.parametrize("case", SPECIAL_CASES)
def test_ac2_template_replace_foreign_branch_and_db_refused(bench, case):
    """Подмена коммита, чужой репозиторий, тег вместо ветки, `core.worktree`, нечитаемая ветка задачи — отказ запуска шаблона.

    (ж) правка шаблона закоммичена, коммит подменён `git replace` старым —
    текст называет `refs/replace`; (з) `.git` рабочей копии ведёт в другой
    репозиторий с той же веткой и правкой — текст называет оба каталога;
    (к) HEAD рабочей копии — ссылка на тег с именем ветки и правкой —
    «рабочая копия не на ветке задачи»; (л) `core.worktree=../..` в клоне
    и правка под префиксом каталога клона в ветке — текст называет поле и
    путь; (м) база недоступна, строки задачи нет, её ветка пуста — «ветка
    задачи не прочитана». Журнал `docker` пуст.

    Ловит мутацию: непустые `refs/replace` не проверяются.
    Ловит мутацию: принадлежность дерева клону не проверяется.
    Ловит мутацию: ветка рабочей копии сверяется по `rev-parse --abbrev-ref
    HEAD`.
    Ловит мутацию: `ls-tree` в клоне без `--full-tree`.
    Ловит мутацию: недоступная база читается как пустая ветка и сверка
    пропускается.
    Ловит мутацию: при пустой ветке из базы берётся ветка под HEAD рабочей
    копии.
    """
    run_special(bench, "template", case)


@pytest.mark.parametrize("case", MIRROR_CASES)
def test_ac2_template_mirrors_proceed(bench, case):
    """Зеркала (ж) и (к): правка шаблона закоммичена в ветку без подмены; HEAD на ветке задачи без правок — прогон идёт.

    Ловит мутацию: любая правка в истории ветки (или любая рабочая копия)
    отказывается — закрытость без различения подмены.
    """
    b = bench
    profile = b.profile(**mirror(b, "template", case))
    run = b.run(profile, b.worktree)
    assert_proceeds(b, run, b.where(case, run.text()[-400:]))


# --------------------------------------------------------------- AC-3

@pytest.mark.parametrize("failed", [False, True])
@pytest.mark.parametrize("perimeter", ["prefix", "exact"])
def test_ac3_protected_fields_run_as_before(bench, perimeter, failed):
    """Шаблон и `compose_file` под `no_paths` (каталог-префикс или точные пути) — `config`, затем `run`, итог по отчёту.

    Ловит мутацию: точный путь перечня не признан защитой (сверка только
    каталогом) — отказ вместо прогона; итог не по отчёту.
    """
    b = bench
    if perimeter == "exact":
        b.no_paths = [COMPOSE_REL, TEMPLATE_REL]
    profile = b.profile()
    b.scenario(failed=failed)
    run = b.run(profile, b.worktree)
    where = b.where(perimeter, failed, run.text()[-400:])
    keys = b.keys()
    assert not run.refusal and not run.timed_out, where
    assert "config" in keys and "run" in keys, f"{where}: {keys}"
    assert keys.index("config") < keys.index("run"), f"{where}: {keys}"
    assert run.green is (not failed), where


# --------------------------------------------------------------- AC-4

CLEANUP_CASES = ["socket_refusal", "config_timeout", "config_code",
                 "config_not_json", "config_refusal", "service_missing",
                 "ni_timeout", "ni_code", "ni_not_json", "env_file_refusal",
                 "env_file_type", "env_file_untracked", "env_file_dirty",
                 "up_timeout", "up_code", "no_time_after_up", "run_timeout",
                 "green", "red"]


def cleanup_case(b: Bench, case: str) -> float:
    """Готовит исход `case`; возвращает предел места прогона."""
    timeout = 60.0
    if case == "socket_refusal":
        b.mp.setattr(config, "COMPOSE_CONFIG_TIMEOUT_SEC", 1)
        b.scenario(acts={"context": {"hang": True}})
    elif case == "config_timeout":
        b.mp.setattr(config, "COMPOSE_CONFIG_TIMEOUT_SEC", 1)
        b.scenario(acts={"config": {"hang": True}})
    elif case == "config_code":
        b.scenario(acts={"config": {"code": 1, "stderr": "boom"}})
    elif case == "config_not_json":
        b.scenario(acts={"config": {"stdout": "not json"}})
    elif case == "config_refusal":
        cfg = b.base_config()
        cfg["services"][b.service]["network_mode"] = "host"
        b.scenario(config_obj=cfg)
    elif case == "service_missing":
        cfg = b.base_config()
        cfg["services"].pop(b.service)
        b.scenario(config_obj=cfg)
    elif case == "ni_timeout":
        b.mp.setattr(config, "COMPOSE_CONFIG_TIMEOUT_SEC", 1)
        b.scenario(acts={"config_ni": {"hang": True}})
    elif case == "ni_code":
        b.scenario(acts={"config_ni": {"code": 1, "stderr": "boom"}})
    elif case == "ni_not_json":
        b.scenario(acts={"config_ni": {"stdout": "not json"}})
    elif case.startswith("env_file_"):
        rel = {"env_file_refusal": FREE_REL, "env_file_type": "deploy/dir.env",
               "env_file_untracked": "deploy/new.env",
               "env_file_dirty": ENVF_REL}[case]
        if case == "env_file_type":
            (b.worktree / rel).mkdir()
        elif case == "env_file_untracked":
            write(b.worktree, rel, edited(b, rel))
        elif case == "env_file_dirty":
            write(b.worktree, rel, edited(b, rel))
        b.scenario(ni_obj=b.ni_config([{"path": f"@TREE@/{rel}",
                                        "required": True}]))
    elif case == "up_timeout":
        b.mp.setattr(config, "COMPOSE_UP_TIMEOUT_SEC", 1)
        b.scenario(acts={"up": {"hang": True}})
    elif case == "up_code":
        b.scenario(acts={"up": {"code": 1, "stderr": "boom"}})
    elif case == "no_time_after_up":
        b.shifted_clock()
        b.jump_after = "up"
    elif case == "run_timeout":
        b.up_down = 1
        timeout = 3.0
        b.scenario(acts={"run": {"hang": True}})
    elif case == "red":
        b.scenario(failed=True)
    return timeout


@pytest.mark.parametrize("case", CLEANUP_CASES)
def test_ac4_env_copy_removed_on_every_exit(bench, case):
    """Каждый выход прогона после копии шаблона — копии `compose_env_file` в дереве после возврата нет.

    Исходы: отказ проверки сокета Docker (зависший `context inspect`);
    предел, ненулевой код, не JSON первого `config`; отказ по собранной
    конфигурации; нет сервиса `compose_service`; предел, ненулевой код, не
    JSON второго вызова `config --no-interpolate`; отказ по `env_file`;
    `env_file` — каталог под `no_paths`; `env_file` не отслеживается;
    `env_file` изменён без коммита; предел и ненулевой код `up`; предел
    места исчерпан после `up` (сдвиг часов процесса теста); таймаут `run`;
    зелёный и красный прогон. Дерево — рабочая копия задачи.

    Ловит мутацию: уборка вписана в ветки возврата по отдельности и
    пропущена у одной из перечисленных.
    Ловит мутацию: ранний отказ принят за нужный этап либо потерян секундный предел.
    Ловит мутацию: удаление только внутри `try` — отказы между копией и
    подъёмом стенда оставляют копию.
    """
    b = bench
    b.prepare_docker = case in {"socket_refusal", "config_timeout", "ni_timeout"}
    timeout = cleanup_case(b, case)
    profile = b.profile()
    run = b.run(profile, b.worktree, timeout=timeout)
    where = b.where(case, b.keys(), run.text()[-300:])
    assert b.calls(), f"{where}: прогон не дошёл до docker — копии не было"
    assert not b.env_copy_exists(b.worktree), f"{where}: копия шаблона осталась"
    stage = {"socket_refusal": "context", "config_timeout": "config",
             "ni_timeout": "config_ni"}.get(case)
    if stage is not None:
        calls = [c for c in b.calls() if c["key"] == stage]
        assert len(calls) == 1, where
        call = calls[0]
        assert call["kind"] == ("context" if stage == "context" else "compose"), where
        assert call["sub"] == ("inspect" if stage == "context" else "config"), where
        assert ("--no-interpolate" in call["argv"]) == (stage == "config_ni"), where
        assert " ".join(call["argv"]) in run.refusal, where
        assert "превысил предел 1 с" in run.refusal, where
        procs = [p for p in b.procs if p.spy_docker and p.spy_argv[1:] == call["argv"]]
        assert len(procs) == 1 and procs[0].spy_timeouts[0] == 1, where
        assert not {"up", "run", "down"} & set(b.keys()), where


# --------------------------------------------------------------- AC-5

DOCTOR_STATES = ["role", "no_docker", "docker"]


def doctor_line(b: Bench, state: str):
    if state == "role":
        b.mp.setenv(config.ARTEL_ROLE_ENV, "developer")
    elif state == "no_docker":
        b.mp.setenv("PATH", str(b.nobin))
    rows = project_checks.compose_record_checks(b.name)
    lines = [r for r in rows if r.name == f"project-compose-{b.name}"]
    return lines


@pytest.mark.parametrize("protected", [False, True])
@pytest.mark.parametrize("state", DOCTOR_STATES)
def test_ac5_doctor_line_checks_template_after_role_skip(bench, state, protected):
    """Строка `project-compose-<имя>`: в роли — прежний `skip`; без `docker` и с ним — `fail` при незащищённом шаблоне.

    Незащищённый шаблон (перечень — точный путь `compose_file`): в
    окружении роли — `skip` с прежним текстом; без `docker` в PATH и с
    подменённым `docker` — `fail`, текст содержит вывод
    `compose_protection_refusal` на том же входе (клон проекта — дерево) и
    называет имя записи, компонент и путь шаблона. Под `no_paths` оба
    поля: без `docker` — прежний отказ `DOCKER_NOT_FOUND`, с `docker` —
    прежний исход проверок компонентов (`ok`).

    Ловит мутацию: проверка путей вписана только в ветку `docker is None`.
    Ловит мутацию: проверка идёт раньше пропуска в окружении роли.
    """
    b = bench
    if not protected:
        b.no_paths = [COMPOSE_REL]
    profile = b.profile()
    lines = doctor_line(b, state)
    where = b.where(state, protected, [(r.status, r.detail) for r in lines])
    assert len(lines) == 1, where
    line = lines[0]
    if state == "role":
        assert line.status == "skip", where
        assert line.detail == project_checks.DOCKER_ROLE_SKIP, where
        return
    if protected:
        assert "no_paths" not in line.detail, where
        if state == "no_docker":
            assert line.status == "fail", where
            assert project_checks.DOCKER_NOT_FOUND in line.detail, where
        else:
            assert line.status == "ok", where
        return
    expected = acceptance.compose_protection_refusal(
        b.name, str(b.clone), COMPOSE_REL, TEMPLATE_REL, b.protected())
    assert line.status == "fail", where
    assert expected and expected in line.detail, f"{where}: {expected!r}"
    for part in (b.name, profile.component, TEMPLATE_REL):
        assert part in line.detail, f"{where}: не названо {part!r}"


# --------------------------------------------------------------- AC-6

def test_ac6_unprotected_compose_file_refused_by_runner(bench):
    """`compose_file` вне `no_paths` вписывает сервису `PYTEST_ADDOPTS` — отказ с выводом функции решения, `docker` не вызван.

    Перечень — точный путь шаблона; `compose_file` дерева закоммичен с
    `environment` сервиса `compose_service`.

    Ловит мутацию: защищается только шаблон — `compose_file` не сверяется
    с перечнем, прогон доходит до `config`.
    """
    b = bench
    b.no_paths = [TEMPLATE_REL]
    tree = b.worktree
    write(tree, COMPOSE_REL, edited(b, COMPOSE_REL))
    commit(tree, COMPOSE_REL)
    profile = b.profile()
    run = b.run(profile, tree)
    where = b.where(run.text()[-400:])
    assert_refused_quiet(b, run, tree, where)
    expected = acceptance.compose_protection_refusal(
        b.name, str(tree), COMPOSE_REL, TEMPLATE_REL, b.protected())
    assert expected and expected in run.refusal, f"{where}: {expected!r}"
    assert "compose_file" in run.refusal and COMPOSE_REL in run.refusal, where


@pytest.mark.parametrize("state", ["no_docker", "docker"])
def test_ac6_doctor_fails_on_unprotected_compose_file(bench, state):
    """Строка `doctor` записи с `compose_file` вне `no_paths` — `fail` с полем и путём без `docker` в PATH и с ним.

    Ловит мутацию: `doctor` сверяет только шаблон (или только в ветке
    `docker is None`).
    """
    b = bench
    b.no_paths = [TEMPLATE_REL]
    b.profile()
    lines = doctor_line(b, state)
    where = b.where(state, [(r.status, r.detail) for r in lines])
    assert len(lines) == 1, where
    assert lines[0].status == "fail", where
    assert "compose_file" in lines[0].detail and COMPOSE_REL in lines[0].detail, \
        where


@pytest.mark.parametrize("added", [False, True])
def test_ac6_compose_file_must_be_tracked(bench, added):
    """`compose_file` под `no_paths`, указанный в `.gitignore`, — отказ с полем и путём; тот же файл, добавленный в git, — прогон идёт.

    Ловит мутацию: `compose_file` сверяется только с `no_paths`, без
    отслеживаемости.
    """
    b = bench
    tree = b.worktree
    rel = f"deploy/ignored{word(b.rng)}.yaml"
    with open(tree / ".gitignore", "a", encoding="utf-8") as fh:
        fh.write(f"{rel}\n")
    commit(tree, ".gitignore")
    write(tree, rel, b.texts[COMPOSE_REL])
    if added:
        commit(tree, rel)
    profile = b.profile(compose_file=rel)
    run = b.run(profile, tree)
    where = b.where(added, run.text()[-400:])
    if added:
        assert_proceeds(b, run, where)
    else:
        assert_refused_quiet(b, run, tree, where)
        assert "compose_file" in run.refusal and rel in run.refusal, where


@pytest.mark.parametrize("tree_kind", TREES)
@pytest.mark.parametrize("dirty", [True, False])
def test_ac6_compose_file_must_match_commit(bench, tree_kind, dirty):
    """Отслеживаемый `compose_file`, изменённый без коммита, — отказ с полем и путём; закоммиченный без правок — прогон идёт.

    Ловит мутацию: проверяется отслеживаемость, а не совпадение с HEAD.
    """
    b = bench
    tree = b.tree(tree_kind)
    if dirty:
        write(tree, COMPOSE_REL, edited(b, COMPOSE_REL))
    profile = b.profile()
    run = b.run(profile, tree)
    where = b.where(tree_kind, dirty, run.text()[-400:])
    if dirty:
        assert_refused_quiet(b, run, tree, where)
        assert "compose_file" in run.refusal and COMPOSE_REL in run.refusal, where
    else:
        assert_proceeds(b, run, where)


@pytest.mark.parametrize("target", ["tree_file_outside_no_paths", "outside_tree"])
def test_ac6_compose_file_symlink_out_of_perimeter_refused(bench, target):
    """`compose_file` — символьная ссылка под `no_paths` на файл дерева вне `no_paths` или (закоммиченная) на файл вне дерева — отказ.

    Ловит мутацию: `compose_file` сверяется литералом пути без `realpath`.
    """
    b = bench
    tree = b.worktree
    rel = f"deploy/link{word(b.rng)}.yaml"
    if target == "outside_tree":
        far = b.temp / f"far_{word(b.rng)}.yaml"
        far.write_text(b.texts[COMPOSE_REL], encoding="utf-8")
        (tree / rel).symlink_to(far)
        commit(tree, rel)
    else:
        write(tree, "free/compose.yaml", b.texts[COMPOSE_REL])
        commit(tree, "free/compose.yaml")
        (tree / rel).symlink_to(os.path.join("..", "free", "compose.yaml"))
    profile = b.profile(compose_file=rel)
    run = b.run(profile, tree)
    where = b.where(target, run.text()[-400:])
    assert_refused_quiet(b, run, tree, where, env_absent=False)
    assert "compose_file" in run.refusal, where


@pytest.mark.parametrize("tree_kind", TREES)
@pytest.mark.parametrize("case", BYPASS_CASES)
def test_ac6_compose_file_git_bypasses_refused(bench, case, tree_kind):
    """Обходы проверок git `compose_file` (а)–(е), (и) — отказ запуска с полем и путём, `docker` не вызван, копии нет.

    Случаи — те же, что у шаблона (AC-2): незакоммиченная ссылка на
    защищённый файл, `--assume-unchanged`, `--skip-worktree`, путь
    `deploy/[c]ompose.yaml`, подмена объекта, фильтр `clean`, закоммиченная
    ссылка (текст называет ссылку).

    Ловит мутацию: поле записи сверяется литералом пути без `realpath`.
    Ловит мутацию: `compose_file` сверяется литералом пути без `realpath`.
    Ловит мутацию: проверки git только по пути после `realpath`.
    Ловит мутацию: совпадение с HEAD доверяет флагам индекса.
    Ловит мутацию: `ls-files` без `--literal-pathspecs`.
    Ловит мутацию: совпадение с HEAD через `diff` (доверяет подмене объектов
    и фильтрам).
    Ловит мутацию: вызовы git без `--no-replace-objects`.
    Ловит мутацию: режим записи в HEAD не проверяется.
    """
    run_bypass(bench, "compose", case, tree_kind)


@pytest.mark.parametrize("case", SPECIAL_CASES)
def test_ac6_compose_file_replace_foreign_branch_and_db_refused(bench, case):
    """Подмена коммита, чужой репозиторий, тег вместо ветки, `core.worktree`, нечитаемая ветка задачи — отказ запуска `compose_file`.

    Ловит мутацию: непустые `refs/replace` не проверяются.
    Ловит мутацию: принадлежность дерева клону не проверяется.
    Ловит мутацию: ветка рабочей копии сверяется по `rev-parse --abbrev-ref
    HEAD`.
    Ловит мутацию: `ls-tree` в клоне без `--full-tree`.
    Ловит мутацию: недоступная база читается как пустая ветка и сверка
    пропускается.
    Ловит мутацию: при пустой ветке из базы берётся ветка под HEAD рабочей
    копии.
    """
    run_special(bench, "compose", case)


@pytest.mark.parametrize("case", MIRROR_CASES)
def test_ac6_compose_file_mirrors_proceed(bench, case):
    """Зеркала (ж) и (к) `compose_file`: правка закоммичена без подмены; HEAD на ветке задачи — прогон идёт.

    Ловит мутацию: любая закоммиченная правка `compose_file` отказывается —
    подмена не отличается от обычного коммита.
    """
    b = bench
    profile = b.profile(**mirror(b, "compose", case))
    run = b.run(profile, b.worktree)
    assert_proceeds(b, run, b.where(case, run.text()[-400:]))


# --------------------------------------------------------------- AC-8

KEY_CASES = [
    ("include_block", "include:\n  - other.yaml\n"),
    ("include_env_file", "include: [{path: x.yaml, env_file: y.env}]\n"),
    ("extends_indented", "@IN@    extends:\n      service: base\n"),
    ("extends_flow", "  other: {extends: {file: a.yaml, service: s}}\n"),
    ("include_json", '"include": []\n'),
    ("extends_quoted", "@IN@    'extends': base\n"),
    ("include_comment", "# include: x\n"),
]
KEY_CONTROLS = [
    ("include_argument", '@IN@    command: ["pytest", "--include-x"]\n'),
    ("x_include", "x-include:\n  a: b\n"),
]


def compose_with(b: Bench, inserted: str) -> str:
    base = b.texts[COMPOSE_REL]
    if inserted.startswith("@IN@"):
        return base + inserted[len("@IN@"):]
    return base + inserted


@pytest.mark.parametrize("case, inserted", KEY_CASES)
def test_ac8_include_extends_keys_refused(bench, case, inserted):
    """Защищённый закоммиченный `compose_file` с ключом `include`/`extends` — отказ с выводом `compose_key_refusal`, `docker` не вызван.

    Формы: верхний `include:` блоком, `include` с `env_file`, `extends:` в
    сервисе на отступе, потоковая `{extends: …}`, JSON `"include":`,
    `'extends':`, `# include: x`.

    Ловит мутацию: ключ ищется только на нулевом отступе или только в
    блочной форме.
    Ловит мутацию: ключи ищутся в выводе `config --format json`, где
    `include`/`extends` уже растворены, — прогон идёт.
    """
    b = bench
    tree = b.worktree
    text = compose_with(b, inserted)
    write(tree, COMPOSE_REL, text)
    commit(tree, COMPOSE_REL)
    profile = b.profile()
    run = b.run(profile, tree)
    where = b.where(case, run.text()[-400:])
    assert_refused_quiet(b, run, tree, where)
    expected = acceptance.compose_key_refusal(text)
    assert expected and expected in run.refusal, f"{where}: {expected!r}"


@pytest.mark.parametrize("case, inserted", KEY_CONTROLS)
def test_ac8_non_key_words_run(bench, case, inserted):
    """Слово `include` в значении без двоеточия и ключ `x-include:` — прогон идёт.

    Ловит мутацию: граница слова не проверяется (`x-include:` принят за
    ключ).
    """
    b = bench
    tree = b.worktree
    write(tree, COMPOSE_REL, compose_with(b, inserted))
    commit(tree, COMPOSE_REL)
    profile = b.profile()
    run = b.run(profile, tree)
    assert_proceeds(b, run, b.where(case, run.text()[-400:]))


@pytest.mark.parametrize("case", ["not_utf8", "missing"])
def test_ac8_unreadable_compose_file_refused(bench, case):
    """`compose_file` с байтами не в UTF-8 (закоммичен) или отсутствующий — отказ с полем и путём, `docker` не вызван.

    Ловит мутацию: нечитаемый или не UTF-8 `compose_file` не проверяется.
    """
    b = bench
    tree = b.worktree
    rel = COMPOSE_REL
    if case == "not_utf8":
        (tree / rel).write_bytes(b.texts[COMPOSE_REL].encode() +
                                 b"    image: \xff\xfe\xfd\n")
        commit(tree, rel)
    else:
        rel = f"deploy/missing{word(b.rng)}.yaml"
    profile = b.profile(compose_file=rel)
    run = b.run(profile, tree)
    where = b.where(case, run.text()[-400:])
    assert_refused_quiet(b, run, tree, where, env_absent=False)
    assert "compose_file" in run.refusal and rel in run.refusal, where


@pytest.mark.parametrize("mode", ["timeout", "code", "not_json"])
def test_ac8_second_config_failure_refused_with_argv(bench, mode):
    """Сбой второго вызова `config --no-interpolate` (предел, код, не JSON) — отказ с его argv, `up` и `run` не вызваны.

    Ловит мутацию: сбой второго вызова `config` проглочен, прогон идёт
    дальше.
    Ловит мутацию: таймаут первого config принят за второй, предел увеличен.
    """
    b = bench
    if mode == "timeout":
        b.prepare_docker = True
        b.mp.setattr(config, "COMPOSE_CONFIG_TIMEOUT_SEC", 1)
    act = {"timeout": {"hang": True}, "code": {"code": 1, "stderr": "boom"},
           "not_json": {"stdout": "not json"}}[mode]
    b.scenario(acts={"config_ni": act})
    profile = b.profile()
    run = b.run(profile, b.worktree)
    where = b.where(mode, b.keys(), run.text()[-400:])
    second = [c for c in b.calls() if c["key"] == "config_ni"]
    assert second, f"{where}: второго вызова config нет"
    assert_refused_before_up(b, run, where)
    argv = " ".join(second[0]["argv"])
    assert argv in run.refusal, f"{where}: argv {argv!r} не назван"
    assert len(second) == 1 and "--no-interpolate" in second[0]["argv"], where
    first = [c for c in b.calls() if c["key"] == "config"]
    assert len(first) == 1 and "--no-interpolate" not in first[0]["argv"], where
    if mode == "timeout":
        assert "превысил предел 1 с" in run.refusal, where
        procs = [p for p in b.procs if p.spy_docker and p.spy_argv[1:] == second[0]["argv"]]
        assert len(procs) == 1 and procs[0].spy_timeouts[0] == 1, where
    elif mode == "code":
        assert "вернул код 1:" in run.refusal and act["stderr"] in run.refusal, where
    else:
        assert "не JSON" in run.refusal and act["stdout"] in run.refusal, where


def env_variant(b: Bench, tree: Path, case: str) -> tuple:
    """(элементы `env_file`, путь для текста отказа)."""
    if case == "inside_outside_no_paths":
        path = f"@TREE@/{FREE_REL}"
        return [{"path": path, "required": True}], FREE_REL
    if case == "outside_tree_snapped":
        path = str(tree.parent / f"x{word(b.rng)}.env")
        return [{"path": path, "required": True}], path
    if case == "variable":
        return ([{"path": "@TREE@/deploy/${EFV}/y.env", "required": True}],
                "deploy/${EFV}/y.env")
    if case == "required_false_outside":
        return [{"path": f"@TREE@/{FREE_REL}", "required": False}], FREE_REL
    if case == "string_element":
        return [f"@TREE@/{ENVF_REL}"], ENVF_REL
    raise ValueError(f"неизвестный случай {case}")


ENV_DECISION_CASES = ["inside_outside_no_paths", "outside_tree_snapped",
                      "variable", "required_false_outside", "string_element"]


@pytest.mark.parametrize("case", ENV_DECISION_CASES)
def test_ac8_env_file_decision_refused_before_up(bench, case):
    """`env_file` из вывода `config --no-interpolate` вне защиты — отказ до `up` с выводом `compose_env_file_refusal`, сервисом и путём.

    Первый вызов `config` отвечает конфигурацией без `env_file`, второй —
    с `env_file` формы Compose v2.39.4. Случаи: путь в дереве вне
    `no_paths`; путь вне дерева, уже снятый (`<родитель>/x.env`); путь с
    `${EFV}`; `required: false` вне `no_paths`; элемент иной формы.

    Ловит мутацию: `env_file` сверяется по выводу `config --format json`,
    где его уже нет.
    Ловит мутацию: путь `env_file` вне дерева пропускается.
    Ловит мутацию: путь с переменной сверяется как обычный.
    Ловит мутацию: путь сверяется простым префиксом, а не
    `is_protected_path`.
    """
    b = bench
    tree = b.worktree
    elements, named = env_variant(b, tree, case)
    b.scenario(ni_obj=b.ni_config(elements))
    profile = b.profile()
    run = b.run(profile, tree)
    where = b.where(case, b.keys(), run.text()[-400:])
    assert_refused_before_up(b, run, where)
    cfg = json.loads(json.dumps(b.ni_obj).replace("@TREE@", str(tree)))
    expected = acceptance.compose_env_file_refusal(cfg, str(tree), ENV_REL,
                                                   b.protected())
    assert expected and expected in run.refusal, f"{where}: {expected!r}"
    assert b.service in run.refusal and named in run.refusal, where


@pytest.mark.parametrize("case", ["untracked_ignored", "dirty"])
def test_ac8_env_file_tracked_and_matching(bench, case):
    """`env_file` под `no_paths` в `.gitignore` или изменённый без коммита — отказ до `up` с сервисом и путём.

    Ловит мутацию: `env_file` сверяется только с `no_paths`, без
    отслеживаемости.
    Ловит мутацию: проверяется отслеживаемость, а не совпадение с HEAD.
    """
    b = bench
    tree = b.worktree
    rel = ENVF_REL
    if case == "untracked_ignored":
        rel = f"deploy/ignored{word(b.rng)}.env"
        with open(tree / ".gitignore", "a", encoding="utf-8") as fh:
            fh.write(f"{rel}\n")
        commit(tree, ".gitignore")
    write(tree, rel, edited(b, rel))
    point(b, "envfile", rel)
    profile = b.profile()
    run = b.run(profile, tree)
    where = b.where(case, b.keys(), run.text()[-400:])
    assert_refused_before_up(b, run, where)
    assert b.service in run.refusal and rel in run.refusal, where


@pytest.mark.parametrize("tree_kind", TREES)
@pytest.mark.parametrize("case", BYPASS_CASES)
def test_ac8_env_file_git_bypasses_refused(bench, case, tree_kind):
    """Обходы проверок git `env_file` (а)–(е), (и) — отказ до `up` с сервисом и путём.

    Подменённый `docker` выдаёт путь ссылки как Compose, не раскрывая её.
    Случаи — те же, что у шаблона (AC-2), путь маски — `deploy/[e]nv.env`.

    Ловит мутацию: проверки git только по пути после `realpath`.
    Ловит мутацию: совпадение с HEAD доверяет флагам индекса.
    Ловит мутацию: `ls-files` без `--literal-pathspecs`.
    Ловит мутацию: совпадение с HEAD через `diff` (доверяет подмене объектов
    и фильтрам).
    Ловит мутацию: вызовы git без `--no-replace-objects`.
    Ловит мутацию: режим записи в HEAD не проверяется.
    """
    run_bypass(bench, "envfile", case, tree_kind)


@pytest.mark.parametrize("case", SPECIAL_CASES)
def test_ac8_env_file_replace_foreign_branch_and_db_refused(bench, case):
    """Подмена коммита, чужой репозиторий, тег вместо ветки, `core.worktree`, нечитаемая ветка задачи — отказ по `env_file`.

    (ж), (з), (к), (м) — отказ запуска, журнал `docker` пуст; (л) — отказ
    до `up` с сервисом и путём.

    Ловит мутацию: непустые `refs/replace` не проверяются.
    Ловит мутацию: принадлежность дерева клону не проверяется.
    Ловит мутацию: ветка рабочей копии сверяется по `rev-parse --abbrev-ref
    HEAD`.
    Ловит мутацию: `ls-tree` в клоне без `--full-tree`.
    Ловит мутацию: недоступная база читается как пустая ветка и сверка
    пропускается.
    Ловит мутацию: при пустой ветке из базы берётся ветка под HEAD рабочей
    копии.
    """
    run_special(bench, "envfile", case)


@pytest.mark.parametrize("case", MIRROR_CASES + ["prefix", "exact", "env_copy"])
def test_ac8_env_file_mirrors_proceed(bench, case):
    """`env_file` под `no_paths` (каталог-префикс, точный путь), закоммиченный без правок, равный `compose_env_file`, зеркала (ж) и (к) — прогон идёт.

    Ловит мутацию: путь, равный `compose_env_file` (копия защищённого
    шаблона, не отслеживается), отказывается; точный путь перечня не
    признан защитой.
    """
    b = bench
    if case == "exact":
        b.no_paths = [COMPOSE_REL, TEMPLATE_REL, ENVF_REL]
    if case in MIRROR_CASES:
        fields = mirror(b, "envfile", case)
    else:
        fields = point(b, "envfile", ENV_REL if case == "env_copy" else ENVF_REL)
    profile = b.profile(**fields)
    run = b.run(profile, b.worktree)
    assert_proceeds(b, run, b.where(case, run.text()[-400:]))
