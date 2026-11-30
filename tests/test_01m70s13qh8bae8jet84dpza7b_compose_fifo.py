"""Раннер `compose`: поле записи или `env_file`, указывающие на именованный канал, — отказ до чтения файла.

Группа: долгоживущий
Красен до реализации: раннер не проверяет тип файла `compose_file` и `env_file` — канал передаётся `docker` (подменённый `docker` его не читает), прогон доходит до `run` и возвращает зелёный итог без отказа «поле указывает не на обычный файл».

Большие тесты: чтение именованного канала (FIFO) в процессе теста повесило
бы сам прогон, поэтому раннер зовётся в дочернем интерпретаторе Python
(не pytest и не `artel.py`) с отдельной группой процессов
(`start_new_session`): он получает пути `config` песочницы
(`ALL_CONFIG_ATTRS`), собирает профиль записи и зовёт `acceptance.report_run`.
Родитель ждёт его ответа не дольше `CHILD_LIMIT_SEC` (30 с), по истечении
снимает всю группу (`os.killpg`) и проваливает тест. `os.fork` не годится:
соединения SQLite не переживают `fork`, и `store.db_usable` в потомке
отвечает «не пригодна».

Связка, которую держит файл: «запись проекта в `targets.yaml` песочницы —
клон проекта и рабочая копия задачи на настоящем git — `acceptance.report_run`
— вызовы подменённой программы `docker`». Песочница — `real_git`; проект —
`make_project_repo` с bare-`origin`, задача — `store.insert_task` и
`workspace.ensure`. Подменённый `docker` пишет журнал вызовов и отвечает на
`config --format json` и `config --no-interpolate --format json` разными
конфигурациями (во втором выводе `env_file` сервиса — путь канала, как его
выдаёт Compose v2.39.4); сами файлы `-f`/`env_file` он не открывает. git
песочницы — программа `git` из PATH с пределом времени.

Имена проекта, сервисов, каталога монтирования, id задачи — из `random`
при каждом запуске; зерно печатается и входит в текст провала.
"""
import json
import os
import random
import shutil
import signal
import string
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

import orchestrator
from orchestrator import config, project_profile, store, targets, workspace
from tests.sandbox import ALL_CONFIG_ATTRS, artel_target_entry, make_project_repo

pytestmark = pytest.mark.size("large")

CHILD_LIMIT_SEC = 30
CODE_ROOT = Path(orchestrator.__file__).resolve().parent.parent
# Дочерний интерпретатор: пути `config` песочницы, профиль записи проекта,
# `acceptance.report_run` по рабочей копии задачи; ответ — строка JSON.
CHILD = r'''
import json
import sys
from pathlib import Path

from orchestrator import acceptance, config, project_profile, targets

args = json.loads(sys.argv[1])
for attr, value in args["config"].items():
    setattr(config, attr, Path(value))
values = targets.target(args["name"])[targets.PROFILE_FIELD]
profile = project_profile.with_tools(
    args["name"], project_profile.Profile.from_values(values))
run = acceptance.report_run(profile, Path(args["tree"]), [args["test"]], 60.0,
                            task_id=args["task"])
print(json.dumps({"refusal": run.refusal, "text": run.text()[-500:]}))
'''
GIT = shutil.which("git") or "/usr/bin/git"
GIT_TIMEOUT = 60
LETTERS = string.ascii_lowercase
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
COMPOSE_REL = "deploy/compose.yaml"
TEMPLATE_REL = "deploy/env.template"
ENV_REL = "deploy/.env.run"
NOT_REGULAR = "указывает не на обычный файл"

FAKE_DOCKER = r'''#!@PYTHON@
import json
import os
import sys

STATE = @STATE@
VALUED = ("--project-name", "-p", "--project-directory", "-f", "--file",
          "--env-file", "--profile", "--ansi", "--progress", "--parallel")


def main():
    args = sys.argv[1:]
    with open(os.path.join(STATE, "scenario.json"), encoding="utf-8") as fh:
        sc = json.load(fh)
    kind = args[0] if args else ""
    opts, i = {}, 1
    while kind == "compose" and i < len(args) and args[i].startswith("-"):
        if args[i] in VALUED and i + 1 < len(args):
            opts[args[i]] = args[i + 1]
            i += 2
        else:
            i += 1
    sub = args[i] if kind == "compose" and i < len(args) else \
        (args[1] if len(args) > 1 else "")
    rest = args[i + 1:] if kind == "compose" else args[2:]
    key = sub if kind == "compose" else kind
    if key == "config" and "--no-interpolate" in rest:
        key = "config_ni"
    with open(os.path.join(STATE, "calls.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"argv": args, "key": key}) + "\n")
    tree = os.path.dirname(opts.get("--project-directory", "").rstrip("/"))
    if key in ("config", "config_ni"):
        sys.stdout.write(json.dumps(sc[key])
                         .replace("@PROJECT@", opts.get("--project-name", ""))
                         .replace("@TREE@", tree))
    elif key == "run":
        target = ""
        for j, arg in enumerate(rest):
            if arg == "--junitxml" and j + 1 < len(rest):
                target = rest[j + 1]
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
    sys.stdout.flush()
    sys.exit(0)


main()
'''

JUNIT = ('<?xml version="1.0" encoding="utf-8"?><testsuites>'
         '<testsuite name="pytest" errors="0" failures="0" skipped="0" '
         'tests="1" time="0.01"><testcase classname="tests.test_probe" '
         'name="test_ok" time="0.001"></testcase></testsuite></testsuites>')


def word(rng, k: int = 6) -> str:
    return "".join(rng.choices(LETTERS, k=k))


def git(cwd, *args: str) -> str:
    """git во временном репозитории теста с пределом времени; сбой — исключение."""
    res = subprocess.run([GIT, *args], cwd=str(cwd), capture_output=True,
                         text=True, timeout=GIT_TIMEOUT)
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} в {cwd}: {res.stderr}")
    return res.stdout.strip()


class Pipes:
    """Проект `compose` на настоящем git с рабочей копией задачи и подменённым `docker`."""

    def __init__(self, sandbox, monkeypatch, rng, seed):
        self.mp, self.rng, self.seed = monkeypatch, rng, seed
        self.name = f"p{word(rng)}"
        self.task = "01" + "".join(rng.choices(CROCKFORD, k=24))
        self.branch = f"task/{self.task.lower()}-fifo"
        self.left = f"src{word(rng)}"
        self.app = f"{self.left}/app{word(rng, 4)}"
        self.right = f"/w{word(rng, 4)}/{word(rng, 4)}"
        self.service = f"svc{word(rng)}"
        self.test_rel = f"{self.app}/tests/test_probe.py"
        self.temp = Path(tempfile.mkdtemp(prefix="artel-fifo-test-")).resolve()
        sandbox.addCleanup(shutil.rmtree, self.temp, True)

    def write_record(self, compose_file: str = COMPOSE_REL) -> None:
        fields = {"runner": "compose", "workdir": f'"{self.app}"',
                  "long_lived_dir": f'"{self.app}/tests"',
                  "long_lived_name": '"test_<id>_<name>.py"',
                  "report": "junit-xml", "compose_file": f'"{compose_file}"',
                  "compose_service": f'"{self.service}"',
                  "compose_env_file": f'"{ENV_REL}"',
                  "compose_env_template": f'"{TEMPLATE_REL}"',
                  "compose_mount": f'"{self.left}:{self.right}"',
                  "weakening_scope": f"[{self.app}/tests/**/*.py]",
                  "mutation_claim_scope": f"[{self.app}/tests/test_*.py]"}
        origin = config.PROJECTS / self.name / "origin.git"
        entry = (f"  {self.name}:\n    forge: github\n    url: file://{origin}\n"
                 f"    base: {config.MAIN_BRANCH}\n"
                 f"    token_slot: {self.name}-token\n    no_paths: [deploy/]\n"
                 f"    project_skills: []\n    merge_gate: operator\n"
                 f"    test_profile:\n"
                 + "".join(f"      {k}: {v}\n" for k, v in fields.items()))
        config.TARGETS.parent.mkdir(parents=True, exist_ok=True)
        config.TARGETS.write_text("targets:\n" + artel_target_entry() + entry,
                                  encoding="utf-8")

    def build(self) -> None:
        self.write_record()
        clone = make_project_repo(self.name).resolve()
        files = {self.test_rel: "def test_ok():\n    assert True\n",
                 COMPOSE_REL: f"services:\n  {self.service}:\n    build: .\n",
                 TEMPLATE_REL: f"PROBE_{word(self.rng).upper()}=1\n",
                 ".gitignore": f"{ENV_REL}\n"}
        for rel, text in files.items():
            path = clone / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        git(clone, "add", "-A")
        git(clone, "commit", "-q", "-m", "учебный проект compose")
        git(clone, "push", "-q", "origin", config.MAIN_BRANCH)
        store.insert_task(store.db(), self.task, "Задача compose", "in_dev",
                          self.branch, self.name, 25.0)
        wt, error = workspace.ensure(self.task, self.branch, self.name)
        if error:
            raise RuntimeError(f"рабочая копия не заведена: {error}")
        self.tree = Path(wt).resolve()

    def install_docker(self) -> None:
        self.state = self.temp / "state"
        self.state.mkdir()
        bindir = self.temp / "bin"
        bindir.mkdir()
        home = self.temp / "home"
        home.mkdir()
        docker = bindir / "docker"
        docker.write_text(FAKE_DOCKER.replace("@PYTHON@", sys.executable)
                          .replace("@STATE@", repr(str(self.state))),
                          encoding="utf-8")
        docker.chmod(0o755)
        self.mp.setenv("PATH", os.pathsep.join(
            [str(bindir),
             *[d for d in os.environ.get("PATH", "").split(os.pathsep) if d]]))
        self.mp.setenv("HOME", str(home))
        for name in (config.ARTEL_ROLE_ENV, "DOCKER_HOST", "DOCKER_CONFIG", "CI"):
            self.mp.delenv(name, raising=False)
        self.scenario()

    def scenario(self, env_file=None) -> None:
        tests = {"networks": {"default": None},
                 "volumes": [{"type": "bind", "source": f"@TREE@/{self.left}",
                              "target": self.right}],
                 "build": {"context": "@TREE@/deploy", "dockerfile": "Dockerfile"},
                 "working_dir": self.right}
        ni_tests = {"working_dir": self.right}
        if env_file is not None:
            ni_tests["env_file"] = [{"path": f"@TREE@/{env_file}",
                                     "required": True}]
        data = {"config": {"name": "@PROJECT@", "services": {self.service: tests},
                           "networks": {"default": {"name": "@PROJECT@_default"}}},
                "config_ni": {"services": {self.service: ni_tests}},
                "left": self.left, "right": self.right, "junit": JUNIT}
        (self.state / "scenario.json").write_text(json.dumps(data),
                                                  encoding="utf-8")

    def profile(self, compose_file: str = COMPOSE_REL):
        self.write_record(compose_file)
        values = targets.target(self.name)[targets.PROFILE_FIELD]
        return project_profile.with_tools(
            self.name, project_profile.Profile.from_values(values))

    def keys(self) -> list:
        path = self.state / "calls.jsonl"
        if not path.exists():
            return []
        return [json.loads(line)["key"] for line in
                path.read_text(encoding="utf-8").splitlines() if line]

    def where(self, *parts) -> str:
        return ", ".join([*map(str, parts), f"зерно {self.seed}"])


@pytest.fixture
def pipes(real_git, monkeypatch):
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    p = Pipes(real_git, monkeypatch, random.Random(seed), seed)
    p.build()
    p.install_docker()
    return p


def run_in_child(p: Pipes) -> dict | None:
    """Прогон `report_run` в дочернем интерпретаторе своей группы процессов; ответ — словарь, `None` — предел истёк."""
    args = {"config": {attr: str(getattr(config, attr))
                       for attr in ALL_CONFIG_ATTRS},
            "name": p.name, "tree": str(p.tree), "test": p.test_rel,
            "task": p.task}
    proc = subprocess.Popen([sys.executable, "-c", CHILD, json.dumps(args)],
                            cwd=str(CODE_ROOT), env=dict(os.environ),
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        out, err = proc.communicate(timeout=CHILD_LIMIT_SEC)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        proc.communicate()
        return None
    lines = out.strip().splitlines()
    if proc.returncode != 0 or not lines:
        return {"error": f"код {proc.returncode}: {err[-800:]}"}
    return json.loads(lines[-1])


def test_ac6_compose_file_named_pipe_refused_before_read(pipes):
    """`compose_file` под `no_paths` — именованный канал в дереве прогона: отказ «поле указывает не на обычный файл» с полем и путём, `docker` не вызван.

    Дочерний процесс с отдельной группой и пределом 30 с: истечение
    предела — провал (раннер открыл канал и повис), группа снята.

    Ловит мутацию: тип файла поля не проверяется до чтения — раннер читает
    канал (поиск ключей) и виснет, либо передаёт его `docker` без отказа.
    """
    p = pipes
    rel = f"deploy/pipe{word(p.rng)}.yaml"
    os.mkfifo(p.tree / rel)
    p.profile(compose_file=rel)
    answer = run_in_child(p)
    where = p.where(answer)
    assert answer is not None, f"{where}: прогон не ответил за {CHILD_LIMIT_SEC} с"
    assert "error" not in answer, where
    refusal = answer["refusal"]
    assert refusal and NOT_REGULAR in refusal, where
    assert "compose_file" in refusal and rel in refusal, where
    assert p.keys() == [], f"{where}: docker вызван: {p.keys()}"


def test_ac8_env_file_named_pipe_refused_before_up(pipes):
    """`env_file` сервиса под `no_paths` — именованный канал: отказ «поле указывает не на обычный файл» с сервисом и путём; `config` ровно два, `up` и `run` нет.

    Путь канала приходит из вывода второго вызова `config --no-interpolate`;
    прочие служебные вызовы `docker` (`context inspect`) не ограничиваются.
    Дочерний процесс с отдельной группой и пределом 30 с: истечение
    предела — провал, группа снята.

    Ловит мутацию: тип файла `env_file` не проверяется до сверки —
    `hash-object` читает канал и виснет, либо прогон идёт дальше.
    """
    p = pipes
    rel = f"deploy/pipe{word(p.rng)}.env"
    os.mkfifo(p.tree / rel)
    p.scenario(env_file=rel)
    p.profile()
    answer = run_in_child(p)
    where = p.where(answer, p.keys())
    assert answer is not None, f"{where}: прогон не ответил за {CHILD_LIMIT_SEC} с"
    assert "error" not in answer, where
    refusal = answer["refusal"]
    assert refusal and NOT_REGULAR in refusal, where
    assert p.service in refusal and rel in refusal, where
    keys = p.keys()
    assert not {"up", "run"} & set(keys), where
    assert keys.count("config") == 1 and keys.count("config_ni") == 1, where
