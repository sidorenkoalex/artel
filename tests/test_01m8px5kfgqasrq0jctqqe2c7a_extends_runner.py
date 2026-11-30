"""Раннер `compose`: `extends` на файл под `no_paths` — проверка подключённого файла и цепочки до копии шаблона и до `docker`.

Группа: долгоживущий
Красен до реализации: на базе ветки до подтяжки main раннер не проверяет путей `compose_file` и функций SPEC 01M70S13 нет (AttributeError), после подтяжки раннер отказывает на любом ключе `extends` в `compose_file` («ссылки include и extends запрещены») — прогон с разрешённым блоком не доходит до `docker`; функций `acceptance.compose_extends_path`, `compose_field_protection`, `compose_regular_file_problem`, `compose_git_file_refusal` нет (AttributeError); подключённые файлы не читаются и не сверяются.

Связка, которую держит файл: «запись проекта в `targets.yaml` песочницы —
клон проекта и рабочая копия задачи на настоящем git — `acceptance.report_run`
— вызовы подменённой программы `docker` и процессов `git`». Песочница —
`real_git` (пути `config` во временном каталоге, БД пульта со схемой);
проект заводится `make_project_repo` с bare-`origin`, задача —
`store.insert_task` и `workspace.ensure` (рабочая копия задачи на её ветке).
Дерево прогона — рабочая копия задачи: файлы случаев коммитятся в ветку
задачи, сверка с git идёт по ней. Перечень `no_paths` записи — `deploy/`.

Программа `docker` подменена исполнителем на Python в каталоге PATH теста
(тот же приём, что `tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py`):
каждый вызов дописывает строку журнала и отвечает по файлу сценария;
`run` пишет отчёт JUnit под монтированием. `subprocess.Popen` подменён
наследником настоящего: он запоминает argv каждого процесса (счёт вызовов
`git` с путём `base.yml` — «ромб») и процессы, которые фикстура снимает в
уборке. Настоящий Docker не вызывается; записи проектов главной копии не
читаются.

git песочницы зовётся программой `git` из PATH с пределом времени
(`GIT_TIMEOUT`) — это вызовы во временных репозиториях теста.

Имена проекта, сервисов, каталога монтирования, id задачи, файлов цепочек
и число служебных строк — из `random` при каждом запуске; зерно печатается
и входит в текст провала.
"""
import json
import os
import random
import re
import shutil
import signal
import string
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from orchestrator import (acceptance, config, project_profile, repo_context,
                          store, targets, workspace)
from tests.sandbox import artel_target_entry, make_project_repo

pytestmark = pytest.mark.size("medium")

REAL_POPEN = subprocess.Popen
GIT = shutil.which("git") or "/usr/bin/git"
GIT_TIMEOUT = 60
LETTERS = string.ascii_lowercase
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
VALUED = ("--project-name", "-p", "--project-directory", "-f", "--file",
          "--env-file", "--profile", "--ansi", "--progress", "--parallel")
COMPOSE_REL = "deploy/compose.yaml"
TEMPLATE_REL = "deploy/env.template"
ENV_REL = "deploy/.env.run"
HEAD = "отказ запуска compose:"
TAIL = "; docker не вызывался"

FAKE_DOCKER = r'''#!@PYTHON@
import json
import os
import sys

STATE = @STATE@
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
    project = option(opts, "--project-name", "-p")
    tree = os.path.dirname(option(opts, "--project-directory").rstrip("/"))
    if key in ("config", "config_ni"):
        sys.stdout.write(json.dumps(sc[key]).replace("@PROJECT@", project)
                         .replace("@TREE@", tree))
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
    sys.exit(0)


main()
'''

PROBE_TEST = "def test_ok():\n    assert True\n"

JUNIT = ('<?xml version="1.0" encoding="utf-8"?><testsuites>'
         '<testsuite name="pytest" errors="0" failures="0" '
         'skipped="0" tests="1" time="0.01"><testcase classname="{classname}" '
         'name="test_ok" time="0.001"></testcase></testsuite>'
         '</testsuites>')


def word(rng, k: int = 6) -> str:
    return "".join(rng.choices(LETTERS, k=k))


def git(cwd, *args: str) -> str:
    """git во временном репозитории теста с пределом времени; сбой — исключение."""
    res = subprocess.run([GIT, *args], cwd=str(cwd), capture_output=True,
                         text=True, timeout=GIT_TIMEOUT)
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} в {cwd}: {res.stderr}")
    return res.stdout.strip()


class Bench:
    """Проект `compose` на настоящем git: запись, клон с `origin`, задача и её рабочая копия, подменённый `docker`."""

    def __init__(self, sandbox, monkeypatch, rng, seed):
        self.sandbox, self.mp, self.rng, self.seed = sandbox, monkeypatch, rng, seed
        self.name = f"p{word(rng)}"
        self.task = "01" + "".join(rng.choices(CROCKFORD, k=24))
        self.branch = f"task/{self.task.lower()}-ext"
        self.left = f"src{word(rng)}"
        self.app = f"{self.left}/app{word(rng, 4)}"
        self.right = f"/w{word(rng, 4)}/{word(rng, 4)}"
        self.service = f"svc{word(rng)}"
        self.db = f"db{word(rng)}"
        self.test_rel = f"{self.app}/tests/test_probe.py"
        self.no_paths = ["deploy/"]
        self.procs = []
        self.temp = Path(tempfile.mkdtemp(prefix="artel-ext-test-")).resolve()
        sandbox.addCleanup(shutil.rmtree, self.temp, True)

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
        files = {TEMPLATE_REL: f"PROBE_{word(self.rng).upper()}={word(self.rng)}\n",
                 COMPOSE_REL: f"services:\n  {self.service}:\n    build: .\n",
                 self.test_rel: PROBE_TEST, ".gitignore": f"{ENV_REL}\n"}
        for rel, text in files.items():
            path = self.clone / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        git(self.clone, "add", "-A")
        git(self.clone, "commit", "-q", "-m", "учебный проект compose")
        git(self.clone, "push", "-q", "origin", config.MAIN_BRANCH)
        store.insert_task(store.db(), self.task, "Задача compose", "in_dev",
                          self.branch, self.name, 25.0)
        wt, error = workspace.ensure(self.task, self.branch, self.name)
        if error:
            raise RuntimeError(f"рабочая копия не заведена: {error}")
        self.tree = Path(wt).resolve()

    def profile(self):
        values = targets.target(self.name)[targets.PROFILE_FIELD]
        return project_profile.with_tools(
            self.name, project_profile.Profile.from_values(values))

    def protected(self) -> tuple:
        return repo_context.protected_paths(repo_context.resolve(self.name))

    def install_docker(self) -> None:
        self.state = self.temp / "state"
        self.state.mkdir()
        bindir = self.temp / "bin"
        bindir.mkdir()
        home = self.temp / "home"
        home.mkdir()
        docker = bindir / "docker"
        docker.write_text(
            FAKE_DOCKER.replace("@PYTHON@", sys.executable)
            .replace("@STATE@", repr(str(self.state)))
            .replace("@VALUED@", repr(VALUED)), encoding="utf-8")
        docker.chmod(0o755)
        self.mp.setenv("PATH", os.pathsep.join(
            [str(bindir),
             *[d for d in os.environ.get("PATH", "").split(os.pathsep) if d]]))
        self.mp.setenv("HOME", str(home))
        for name in (config.ARTEL_ROLE_ENV, "DOCKER_HOST", "DOCKER_CONFIG",
                     "CI", "GIT_REPLACE_REF_BASE"):
            self.mp.delenv(name, raising=False)
        self.scenario()

    def scenario(self) -> None:
        tests = {"networks": {"default": None},
                 "volumes": [{"type": "bind", "source": f"@TREE@/{self.left}",
                              "target": self.right}],
                 "build": {"context": "@TREE@/deploy", "dockerfile": "Dockerfile"},
                 "working_dir": self.right}
        cfg = {"name": "@PROJECT@",
               "services": {self.service: tests,
                            self.db: {"image": "postgres:16-alpine",
                                      "networks": {"default": None}}},
               "networks": {"default": {"name": "@PROJECT@_default"}}}
        ni = {"services": {self.service: {"working_dir": self.right},
                           self.db: {"image": "postgres:16-alpine"}}}
        rel = os.path.relpath(self.test_rel, self.app)
        data = {"config": cfg, "config_ni": ni,
                "services": [self.service, self.db],
                "left": self.left, "right": self.right,
                "junit": JUNIT.format(classname=rel[:-3].replace("/", "."))}
        (self.state / "scenario.json").write_text(json.dumps(data),
                                                  encoding="utf-8")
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

    def spy_popen(self) -> None:
        bench = self
        self.argvs: list[list[str]] = []

        class SpyPopen(REAL_POPEN):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                argv = args[0] if args else kwargs.get("args")
                bench.argvs.append([str(a) for a in argv]
                                   if isinstance(argv, (list, tuple))
                                   else [str(argv)])
                bench.procs.append(self)

        self.mp.setattr(subprocess, "Popen", SpyPopen)

    def git_calls_with(self, basename: str) -> int:
        """Число процессов `git` с аргументом, чьё последнее звено — `basename`."""
        return sum(1 for argv in self.argvs
                   if argv and os.path.basename(argv[0]) == "git"
                   and any(os.path.basename(a) == basename for a in argv[1:]))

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

    # --- файлы и прогон
    def write(self, rel: str, text: str | bytes) -> None:
        path = self.tree / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            path.unlink()
        if isinstance(text, bytes):
            path.write_bytes(text)
        else:
            path.write_text(text, encoding="utf-8")

    def commit(self, *rels: str) -> None:
        git(self.tree, "add", "-f", "--", *rels)
        git(self.tree, "commit", "-q", "-m", "правка")

    def put(self, files: dict) -> None:
        """Пишет и коммитит в ветку задачи файлы `files` (путь от корня дерева → текст)."""
        for rel, text in files.items():
            self.write(rel, text)
        self.commit(*files)

    def run(self):
        self.scenario()
        self.argvs.clear()
        return acceptance.report_run(self.profile(), self.tree, [self.test_rel],
                                     60.0, task_id=self.task)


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

def compose_text(b: Bench, refs: list, order: str = "fs") -> tuple:
    """(текст файла с сервисом на каждую ссылку `refs`, номера строк `extends:`); поля блока — в порядке `order`."""
    lines = ["services:"]
    numbers = []
    for value in refs:
        lines.append(f"  s{word(b.rng)}:")
        lines += [f"    working_dir: /w{word(b.rng)}"
                  for _ in range(b.rng.randrange(0, 4))]
        lines.append("    extends:")
        numbers.append(len(lines))
        fields = {"f": f"      file: {value}",
                  "s": f"      service: base{word(b.rng)}"}
        lines += [fields[k] for k in order]
    if not refs:
        lines += [f"  web{word(b.rng)}:", "    image: busybox"]
    return "\n".join(lines) + "\n", numbers


def leaf(b: Bench) -> str:
    return compose_text(b, [])[0]


def has_line(refusal: str, line: int) -> bool:
    return re.search(rf"(?<!\d){line}(?!\d)", refusal) is not None


def assert_proceeds(b: Bench, run, where: str) -> None:
    """Прогон идёт: отказа нет, `config` и `run` вызваны, итог — зелёный отчёт."""
    keys = b.keys()
    assert not run.refusal, f"{where}: отказ {run.refusal!r}"
    assert "config" in keys and "run" in keys, f"{where}: {keys}"
    assert run.green, f"{where}: {run.text()[-400:]}"


def assert_refused_quiet(b: Bench, run, where: str) -> None:
    """Отказ запуска до `docker`: текст начинается и кончается как у прочих отказов путей, вызовов `docker` нет."""
    assert run.refusal, f"{where}: отказа нет: {b.keys()} {run.text()[-300:]}"
    assert b.calls() == [], f"{where}: docker вызван: {b.keys()}"
    assert run.refusal.startswith(HEAD), f"{where}: {run.refusal!r}"
    assert run.refusal.endswith(TAIL), f"{where}: {run.refusal!r}"


# --------------------------------------------------------------- AC-4

REF_PLACES = [
    # (значение `file:` в compose_file, путь подключённого файла от корня дерева)
    ("@F@.yml", "deploy/@F@.yml"),
    ("@S@/@F@.yml", "deploy/@S@/@F@.yml"),
    ("../deploy/@S@/@F@.yml", "deploy/@S@/@F@.yml"),
]


@pytest.mark.parametrize("order", ["fs", "sf"])
@pytest.mark.parametrize("value, rel", REF_PLACES)
def test_ac4_block_extends_to_committed_file_under_no_paths_runs(bench, value,
                                                                 rel, order):
    """`compose_file` с блоком `extends` на закоммиченный обычный файл под `no_paths` — прогон идёт, `docker` вызван.

    Подключённый файл — в том же каталоге, в подкаталоге и по пути с `..`,
    приводимому `normpath` внутрь дерева; оба порядка полей блока.

    Ловит мутацию: правило ключей раннера по-прежнему отказывает на любом
    `extends` — `docker` не вызван, отказ.
    Ловит мутацию: путь `file:` разрешается от корня дерева, а не от
    каталога `compose_file` — файла `<значение>` нет, отказ.
    """
    b = bench
    names = {"@F@": f"base{word(b.rng)}", "@S@": f"sub{word(b.rng)}"}
    for key, sub in names.items():
        value, rel = value.replace(key, sub), rel.replace(key, sub)
    text, _lines = compose_text(b, [value], order)
    b.put({rel: leaf(b), COMPOSE_REL: text})
    run = b.run()
    assert_proceeds(b, run, b.where(value, order, run.text()[-400:]))


# --------------------------------------------------------------- AC-5

FUNCTION_CASES = ["outside_no_paths", "symlink_out_of_perimeter",
                  "symlink_out_of_tree", "missing", "not_committed",
                  "modified_on_disk", "not_utf8"]


def prepare_case(b: Bench, case: str) -> tuple:
    """Готовит подключённый файл случая; (значение `file:`, путь от корня дерева)."""
    f = f"ref{word(b.rng)}.yml"
    if case == "outside_no_paths":
        rel = f"free{word(b.rng)}/{f}"
        b.put({rel: leaf(b)})
        return f"../{rel}", rel
    if case == "symlink_out_of_perimeter":
        target = f"free{word(b.rng)}/{f}"
        b.put({target: leaf(b)})
        rel = f"deploy/link{word(b.rng)}.yml"
        (b.tree / rel).symlink_to(os.path.join("..", target))
        b.commit(rel)
        return os.path.basename(rel), rel
    if case == "symlink_out_of_tree":
        outside = b.temp / f"outside{word(b.rng)}.yml"
        outside.write_text(leaf(b), encoding="utf-8")
        rel = f"deploy/link{word(b.rng)}.yml"
        (b.tree / rel).symlink_to(outside)
        b.commit(rel)
        return os.path.basename(rel), rel
    rel = f"deploy/{f}"
    if case == "missing":
        return f, rel
    if case == "not_committed":
        b.write(rel, leaf(b))
        return f, rel
    if case == "modified_on_disk":
        b.put({rel: leaf(b)})
        b.write(rel, leaf(b) + f"  evil{word(b.rng)}:\n    image: busybox\n")
        return f, rel
    if case == "not_utf8":
        b.put({rel: b"services:\n  web:\n    image: busy\xffbox\n"})
        return f, rel
    raise ValueError(f"неизвестный случай {case}")


def expected_reason(b: Bench, case: str, rel: str) -> str:
    """Причина отказа — вывод публичной проверки на том же входе (2-е решение гейта, решение 2)."""
    tree = str(b.tree)
    if case in ("outside_no_paths", "symlink_out_of_perimeter",
                "symlink_out_of_tree"):
        return acceptance.compose_field_protection("extends.file", rel, tree,
                                                   b.protected())
    if case == "missing":
        return (f"extends.file {rel} — "
                + acceptance.compose_regular_file_problem(os.path.join(tree, rel)))
    if case in ("not_committed", "modified_on_disk"):
        return acceptance.compose_git_file_refusal(tree, b.name, b.task,
                                                   "extends.file", rel)
    return f"extends.file {rel} — не прочитан как UTF-8 ("


@pytest.mark.parametrize("case", FUNCTION_CASES)
def test_ac5_connected_file_refused_with_function_reason(bench, case):
    """Подключённый файл вне `no_paths`, ссылка за перечень или за дерево, файла нет, не закоммичен, изменён, не UTF-8 — отказ с причиной, равной выводу проверки.

    Текст отказа называет файл ссылки (`compose_file` от корня дерева) и
    номер строки ключа `extends`, начинается «отказ запуска compose:»,
    кончается «; docker не вызывался», содержит целиком вывод
    соответствующей публичной проверки с меткой `extends.file` на пути
    подключённого файла от корня дерева; метки `compose_file` в нём нет.
    Вызовов `docker` нет.

    Ловит мутацию: причина берётся от соседней проверки (защищённость
    вместо сверки с git или наоборот) — вывод ожидаемой проверки в тексте
    не найден.
    Ловит мутацию: отказ по ссылке несёт метку `compose_file` вместо
    `extends.file`.
    Ловит мутацию: подключённый файл читается с заменой ошибочных байтов —
    байт `\\xff` не даёт отказа, прогон идёт.
    """
    b = bench
    value, rel = prepare_case(b, case)
    text, lines = compose_text(b, [value], b.rng.choice(("fs", "sf")))
    b.put({COMPOSE_REL: text})
    expected = expected_reason(b, case, rel)
    run = b.run()
    where = b.where(case, value, run.refusal or run.text()[-400:])
    assert_refused_quiet(b, run, where)
    assert expected.strip() and expected in run.refusal, f"{where}: {expected!r}"
    assert COMPOSE_REL in run.refusal, where
    assert has_line(run.refusal, lines[0]), where
    assert "compose_file" not in run.refusal, where


@pytest.mark.parametrize("case", ["absolute", "outside_tree"])
def test_ac5_absolute_or_outside_tree_path_refused(bench, case):
    """Абсолютный путь `file:` и путь вне дерева — отказ с причиной из `compose_extends_path`, файлом ссылки и строкой ключа.

    Абсолютный путь указывает на закоммиченный файл под `no_paths` того же
    дерева — единственная причина отказа в самой форме пути.

    Ловит мутацию: абсолютный путь склеивается `os.path.join` и
    проверяется как обычный подключённый файл — отказа нет, прогон идёт.
    Ловит мутацию: путь с `..` за корень проверяется по `realpath` без
    отказа по форме — причина в тексте не та.
    """
    b = bench
    rel = f"deploy/ref{word(b.rng)}.yml"
    b.put({rel: leaf(b)})
    if case == "absolute":
        value = str(b.tree / rel)
    else:
        outside = b.temp / f"outside{word(b.rng)}.yml"
        outside.write_text(leaf(b), encoding="utf-8")
        value = os.path.relpath(outside, b.tree / "deploy")
    text, lines = compose_text(b, [value], b.rng.choice(("fs", "sf")))
    b.put({COMPOSE_REL: text})
    reason = acceptance.compose_extends_path(COMPOSE_REL, value)[1]
    run = b.run()
    where = b.where(case, value, run.refusal or run.text()[-400:])
    assert_refused_quiet(b, run, where)
    assert reason.strip() and reason in run.refusal, f"{where}: {reason!r}"
    assert COMPOSE_REL in run.refusal, where
    assert has_line(run.refusal, lines[0]), where
    assert "compose_file" not in run.refusal, where


def test_ac5_service_first_block_checked_by_runner(bench):
    """Блок `extends` с порядком полей `service:` → `file:` на закоммиченный файл вне `no_paths` — отказ с меткой `extends.file`, файлом ссылки и строкой.

    Ссылка стоит второй в `compose_file` после ссылки на годный файл под
    `no_paths` (порядок `file:` → `service:`).

    Ловит мутацию: раннер разбирает ссылки сам и не видит ссылку с
    порядком полей `service:` → `file:` — подключённый файл не проверяется,
    прогон идёт.
    """
    b = bench
    good = f"deploy/ok{word(b.rng)}.yml"
    bad = f"free{word(b.rng)}/ref{word(b.rng)}.yml"
    b.put({good: leaf(b), bad: leaf(b)})
    first, first_lines = compose_text(b, [os.path.basename(good)], "fs")
    second, second_lines = compose_text(b, [f"../{bad}"], "sf")
    offset = first.count("\n") - 1
    text = first + second[len("services:\n"):]
    b.put({COMPOSE_REL: text})
    line = second_lines[0] + offset
    run = b.run()
    where = b.where(line, run.refusal or run.text()[-400:])
    assert_refused_quiet(b, run, where)
    assert "extends.file" in run.refusal, where
    assert COMPOSE_REL in run.refusal, where
    assert has_line(run.refusal, line), where


# --------------------------------------------------------------- AC-6

def chain(b: Bench, names: list, *, last: str | None = None,
          order: str = "fs") -> dict:
    """Файлы цепочки `compose_file` → names[0] → … → names[-1] (все под `deploy/`); последний — лист или ссылка на `last`."""
    files = {}
    paths = [COMPOSE_REL] + [f"deploy/{n}" for n in names]
    for here, nxt in zip(paths, names):
        files[here] = compose_text(b, [nxt], order)[0]
    files[paths[-1]] = compose_text(b, [last], order)[0] if last else leaf(b)
    return files


def test_ac6_include_in_connected_file_refused(bench):
    """Подключённый файл с `include` — отказ с путём подключённого файла и выводом `compose_key_refusal(<его текст>, <его путь>)`.

    Ловит мутацию: текст подключённого файла не проверяется правилом ключей
    — `include` в нём проходит, прогон идёт.
    Ловит мутацию: правило ключей подключённого файла зовётся с одним
    аргументом — текст называет `compose_file`, а не путь файла.
    """
    b = bench
    a = f"a{word(b.rng)}.yml"
    a_text = (f"include:\n  - {word(b.rng)}.yaml\n" + leaf(b))
    files = {COMPOSE_REL: compose_text(b, [a])[0], f"deploy/{a}": a_text}
    b.put(files)
    run = b.run()
    where = b.where(run.refusal or run.text()[-400:])
    assert_refused_quiet(b, run, where)
    expected = acceptance.compose_key_refusal(a_text, f"deploy/{a}")
    assert expected and expected in run.refusal, f"{where}: {expected!r}"
    assert f"deploy/{a}" in run.refusal, where


@pytest.mark.parametrize("order", ["fs", "sf"])
@pytest.mark.parametrize("third", ["under_no_paths", "outside_no_paths"])
def test_ac6_connected_file_extends_third_file(bench, third, order):
    """Подключённый файл ссылается дальше на третий файл: под `no_paths` — прогон идёт; вне `no_paths` — отказ, в том числе блоком `service:` → `file:`.

    Ловит мутацию: ссылки подключённого файла не проверяются (цепочка не
    обходится) — третий файл вне `no_paths` проходит.
    Ловит мутацию: раннер разбирает ссылки подключённого файла сам и не
    видит порядок `service:` → `file:` — третий файл не проверяется.
    """
    b = bench
    a = f"a{word(b.rng)}.yml"
    if third == "under_no_paths":
        rel = f"deploy/c{word(b.rng)}.yml"
        value = os.path.basename(rel)
    else:
        rel = f"free{word(b.rng)}/c{word(b.rng)}.yml"
        value = f"../{rel}"
    files = chain(b, [a], last=value, order=order)
    files[rel] = leaf(b)
    b.put(files)
    run = b.run()
    where = b.where(third, order, run.refusal or run.text()[-400:])
    if third == "under_no_paths":
        assert_proceeds(b, run, where)
    else:
        assert_refused_quiet(b, run, where)
        assert rel in run.refusal, where


def test_ac6_two_file_cycle_refused_as_cycle(bench):
    """Цикл из двух подключённых файлов — отказ со словом «цикл» и без слова «глубина».

    Ловит мутацию: проверки цикла нет — цикл получает отказ только по
    пределу глубины («глубина» в тексте) или обход не завершается.
    """
    b = bench
    a, c = f"a{word(b.rng)}.yml", f"b{word(b.rng)}.yml"
    files = chain(b, [a, c], last=a)
    b.put(files)
    run = b.run()
    where = b.where(run.refusal or run.text()[-400:])
    assert_refused_quiet(b, run, where)
    assert "цикл" in run.refusal, where
    assert "глубина" not in run.refusal, where


def test_ac6_self_reference_refused_as_cycle(bench):
    """Подключённый файл ссылается на самого себя — отказ со словом «цикл».

    Ловит мутацию: в цепочку не входит сам проверяемый файл (цикл ищется
    только среди предков) — ссылка на себя доходит до предела глубины или
    проходит.
    """
    b = bench
    a = f"a{word(b.rng)}.yml"
    files = chain(b, [a], last=a)
    b.put(files)
    run = b.run()
    where = b.where(run.refusal or run.text()[-400:])
    assert_refused_quiet(b, run, where)
    assert "цикл" in run.refusal, where


@pytest.mark.parametrize("length, refused", [(6, True), (5, False)])
def test_ac6_chain_depth_limit(bench, length, refused):
    """Цепочка из 6 различных файлов (считая `compose_file`) — отказ со словом «глубина»; из 5 — прогон идёт.

    Ловит мутацию: предел глубины на единицу смещён (`compose_file` не
    считается или считается дважды) — цепочка из 6 проходит или из 5
    отказана.
    Ловит мутацию: отказ без причины — слова «глубина» в тексте нет.
    """
    b = bench
    names = [f"c{i}{word(b.rng)}.yml" for i in range(length - 1)]
    b.put(chain(b, names))
    run = b.run()
    where = b.where(length, run.refusal or run.text()[-400:])
    if refused:
        assert_refused_quiet(b, run, where)
        assert "глубина" in run.refusal, where
    else:
        assert_proceeds(b, run, where)


def test_ac6_two_services_same_file_run(bench):
    """Два сервиса `compose_file` ссылаются через `extends` на один и тот же файл под `no_paths` — прогон идёт.

    Ловит мутацию: цикл ищется по множеству всех посещённых файлов —
    повторная ссылка на тот же файл получает отказ «цикл».
    """
    b = bench
    base = f"deploy/base{word(b.rng)}.yml"
    name = os.path.basename(base)
    b.put({base: leaf(b), COMPOSE_REL: compose_text(b, [name, name])[0]})
    run = b.run()
    assert_proceeds(b, run, b.where(run.refusal or run.text()[-400:]))


def test_ac6_rhombus_runs_and_checks_base_once(bench):
    """«Ромб» (`compose_file` → `a.yml` и `b.yml`, оба → `base.yml`) — прогон идёт, `base.yml` сверяется с git столько же раз, сколько при единственной ссылке.

    Сначала прогон цепочки `compose_file` → `a.yml` → `base.yml` в той же
    песочнице, счёт процессов `git` с аргументом `base.yml`; затем «ромб» и
    тот же счёт.

    Ловит мутацию: проверенный файл сверяется с git повторно — при «ромбе»
    процессов `git` с `base.yml` вдвое больше.
    Ловит мутацию: цикл ищется по множеству посещённых — «ромб» получает
    отказ.
    """
    b = bench
    base = leaf(b)
    a_text = compose_text(b, ["base.yml"])[0]
    b_text = compose_text(b, ["base.yml"])[0]
    b.put({"deploy/base.yml": base, "deploy/a.yml": a_text,
           "deploy/b.yml": b_text,
           COMPOSE_REL: compose_text(b, ["a.yml"])[0]})
    run = b.run()
    assert_proceeds(b, run, b.where("одна ссылка", run.refusal or ""))
    single = b.git_calls_with("base.yml")
    b.put({COMPOSE_REL: compose_text(b, ["a.yml", "b.yml"])[0]})
    run = b.run()
    assert_proceeds(b, run, b.where("ромб", run.refusal or ""))
    rhombus = b.git_calls_with("base.yml")
    where = b.where(f"одна ссылка {single}, ромб {rhombus}")
    assert single > 0, where
    assert rhombus == single, where


@pytest.mark.parametrize("s2_first", [False, True])
@pytest.mark.parametrize("long_branch, refused", [(3, True), (2, False)])
def test_ac6_uneven_rhombus_depth_independent_of_order(bench, s2_first,
                                                       long_branch, refused):
    """«Ромб с разной глубиной ветвей»: s1 → a → base → c и s2 → x1 … → base → c; цепочка 6 файлов — «глубина» при обоих порядках сервисов, 5 — прогон идёт.

    Ловит мутацию: проверенный файл пропускается без учёта остатка глубины
    — при порядке s1, s2 файл `base` из короткой ветви запомнен, длинная
    ветвь из 6 файлов проходит.
    Ловит мутацию: сравнение остатка глубины перевёрнуто — цепочка из 6
    файлов проходит при одном из порядков сервисов, или цепочка из 5
    получает отказ.
    """
    b = bench
    base, c, a = "base.yml", f"c{word(b.rng)}.yml", f"a{word(b.rng)}.yml"
    xs = [f"x{i}{word(b.rng)}.yml" for i in range(long_branch)]
    files = {f"deploy/{c}": leaf(b),
             f"deploy/{base}": compose_text(b, [c])[0],
             f"deploy/{a}": compose_text(b, [base])[0]}
    for here, nxt in zip(xs, xs[1:] + [base]):
        files[f"deploy/{here}"] = compose_text(b, [nxt])[0]
    refs = [xs[0], a] if s2_first else [a, xs[0]]
    files[COMPOSE_REL] = compose_text(b, refs)[0]
    b.put(files)
    run = b.run()
    where = b.where(long_branch, s2_first, run.refusal or run.text()[-400:])
    if refused:
        assert_refused_quiet(b, run, where)
        assert "глубина" in run.refusal, where
    else:
        assert_proceeds(b, run, where)
