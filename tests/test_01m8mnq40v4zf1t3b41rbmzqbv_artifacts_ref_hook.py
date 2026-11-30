"""Хук `reference-transaction`: ссылку документов задачи `refs/artifacts/<имя>`
не заменить чужой командой git коммитом-непотомком.

Группа: долгоживущий
Красен до реализации: файлов scripts/git-hooks/reference-transaction и scripts/git-hooks/target-human/reference-transaction ещё нет — git не зовёт хук, откат ссылки проходит с кодом 0, а прямой вызов файла хука падает на отсутствующем файле без текста отказа.

Правило исполняет сценарий оболочки внутри git, публичной функции Python у
него нет: предмет проверки — настоящий git с хуком, скопированным из
проверяемого дерева (`scripts/git-hooks` целиком), во временных
репозиториях `tmp_path` по образцу `tests/test_push_hook_units.py`. Поэтому
git здесь зовётся напрямую — программой `GIT` (путь из `shutil.which`), а
не через помощников пульта: git — сам предмет теста, не история задачи.
Окружение каждого процесса: временный `HOME`, без системного слоя
конфигурации, без переменных `GIT_*` и `ARTEL_PULT_GIT` процесса теста;
каждый процесс — со своим пределом времени и в своей группе процессов
(по пределу группа снимается целиком).

Исходное положение сцены (AC-1 — AC-6): `origin` — bare-репозиторий,
`refs/artifacts/<имя>` в нём на коммите A; клон `origin` с
`core.hooksPath` на копию каталога хуков; в клоне та же ссылка на B,
потомке A, которого в `origin` нет. Кроме того в клоне есть объекты D
(потомок B) и C (корень без общей истории). Имена ссылок случайны на
каждом прогоне; зерно печатается и входит в текст провала.

AC-7 — связка хука с клоном пульта: песочница `real_git`, в корень которой
скопирован каталог хуков, клоны заведены `workspace.ensure_clone`, записи
ссылки — `commit_files` и область `deferred_sends` модуля
`orchestrator.artifact_branch` (берётся `importlib.import_module`: функции
названы в самом критерии SPEC).
"""
import importlib
import os
import random
import shutil
import signal
import subprocess
from pathlib import Path

import pytest

from orchestrator import config, idgen, store, targets, workspace

pytestmark = pytest.mark.size("medium")

GIT = shutil.which("git") or "/usr/bin/git"
SH = "/bin/sh"
CODE_ROOT = Path(__file__).resolve().parent.parent
HOOKS_SOURCE = CODE_ROOT / "scripts" / "git-hooks"
HOOK_NAME = "reference-transaction"
HOOK_DIRS = ("git-hooks", "git-hooks/target-human")
MARKER = "ARTEL_PULT_GIT"
BYPASS = "обход по решению Оператора: ARTEL_PULT_GIT=1"
ZERO = "0" * 40
TIMEOUT = 60


def run(argv: list, *, env: dict, cwd: Path | None = None,
        stdin: str | None = None) -> subprocess.CompletedProcess:
    """Процесс в своей группе с пределом времени; по пределу группа
    снимается целиком."""
    proc = subprocess.Popen(argv, cwd=cwd, env=env, text=True,
                            stdin=subprocess.PIPE if stdin is not None
                            else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            start_new_session=True)
    try:
        out, err = proc.communicate(stdin, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, err = proc.communicate()
        raise AssertionError(f"{argv}: предел времени {TIMEOUT} с; {err}")
    return subprocess.CompletedProcess(argv, proc.returncode, out, err)


def clean_env(home: Path) -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_") and k not in (MARKER, config.ARTEL_TASK_ENV)}
    env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    return env


def write_home(home: Path) -> None:
    home.mkdir(parents=True, exist_ok=True)
    (home / ".gitconfig").write_text(
        "[user]\n\tname = artel tests\n\temail = artel@example.invalid\n"
        "[init]\n\tdefaultBranch = main\n"
        "[protocol \"file\"]\n\tallow = always\n"
        "[gc]\n\tautoDetach = false\n", encoding="utf-8")


def with_marker(env: dict, value: str | None) -> dict:
    env = dict(env)
    if value is None:
        env.pop(MARKER, None)
    else:
        env[MARKER] = value
    return env


def assert_refusal_text(stderr: str, ref: str, head: str | None,
                        rejected: str | None, tag: str) -> None:
    """Текст отказа требования 4: ссылка, действующая голова, отклонённый
    коммит, «не изменена», команда чтения документов и слова обхода."""
    assert ref in stderr, f"{tag}: нет имени ссылки: {stderr}"
    if head:
        assert head[:7] in stderr, f"{tag}: нет головы {head}: {stderr}"
    if rejected:
        assert rejected[:7] in stderr, f"{tag}: нет коммита {rejected}: {stderr}"
    assert "не изменен" in stderr.lower(), f"{tag}: нет «не изменена»: {stderr}"
    assert "artel.py docs" in stderr, f"{tag}: нет artel.py docs: {stderr}"
    assert BYPASS in stderr, f"{tag}: нет слов обхода: {stderr}"


class Scene:
    """Сцена AC-1 — AC-6 (докстринг модуля): `origin`, клон с хуками,
    ссылка `self.ref` в `origin` на A, в клоне — на B."""

    def __init__(self, tmp: Path, seed: int, *, hooks_rel: str = "git-hooks",
                 extra_ref: bool = False, worktree: bool = False):
        rng = random.Random(seed)
        self.tag = f"зерно {seed}"
        self.tmp = tmp
        home = tmp / "home"
        write_home(home)
        self.env = clean_env(home)
        self.key = f"T{rng.randrange(16 ** 10):010X}"
        self.ref = f"refs/artifacts/{self.key}"
        self.other_ref = f"refs/artifacts/U{rng.randrange(16 ** 10):010X}"
        self.side = f"side{rng.randrange(10 ** 6)}"
        hooks = tmp / "pult-hooks"
        shutil.copytree(HOOKS_SOURCE, hooks,
                        ignore=shutil.ignore_patterns("__pycache__"))
        self.hooks_dir = hooks.joinpath(*hooks_rel.split("/")[1:])
        self.seed_repo = tmp / "seed"
        self.ok(tmp, "init", "-q", "-b", "main", str(self.seed_repo))
        self.a = self.commit("A")
        self.b = self.commit("B")
        self.d = self.commit("D")
        tree = self.ok(self.seed_repo, "mktree", stdin="").stdout.strip()
        self.c = self.ok(self.seed_repo, "commit-tree", tree, "-m",
                         f"C {seed}").stdout.strip()
        self.ok(self.seed_repo, "update-ref", "refs/heads/orphan", self.c)
        self.origin = tmp / "origin.git"
        self.ok(tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        self.ok(self.seed_repo, "push", "-q", str(self.origin),
                f"{self.a}:refs/heads/main", f"{self.a}:{self.ref}")
        self.clone = tmp / "clone"
        self.ok(tmp, "clone", "-q", str(self.origin), str(self.clone))
        self.ok(self.clone, "fetch", "-q", str(self.seed_repo),
                "+refs/heads/*:refs/seed/*")
        self.ok(self.clone, "update-ref", self.ref, self.b)
        self.ok(self.clone, "update-ref", f"refs/heads/{self.side}", self.b)
        self.ok(self.clone, "update-ref", f"refs/remotes/origin/{self.side}",
                self.b)
        if extra_ref:
            self.ok(self.clone, "update-ref", self.other_ref, self.a)
        self.worktree = tmp / "wt"
        if worktree:
            self.ok(self.clone, "worktree", "add", "-q", "--detach",
                    str(self.worktree), self.b)
        self.ok(self.clone, "config", "core.hooksPath", str(self.hooks_dir))

    def commit(self, label: str) -> str:
        self.ok(self.seed_repo, "commit", "-q", "--allow-empty", "-m", label)
        return self.ok(self.seed_repo, "rev-parse", "HEAD").stdout.strip()

    def git(self, repo: Path, *args: str, env: dict | None = None,
            stdin: str | None = None) -> subprocess.CompletedProcess:
        return run([GIT, "-C", str(repo), *args],
                   env=env if env is not None else self.env, stdin=stdin)

    def ok(self, repo: Path, *args: str, stdin: str | None = None):
        res = self.git(repo, *args, stdin=stdin)
        assert res.returncode == 0, f"{self.tag}: git {args}: {res.stderr}"
        return res

    def head(self, ref: str | None = None, repo: Path | None = None) -> str:
        res = self.git(repo or self.clone, "rev-parse", "-q", "--verify",
                       ref or self.ref)
        return res.stdout.strip() if res.returncode == 0 else ""

    def is_symbolic(self, ref: str | None = None) -> bool:
        res = self.git(self.clone, "symbolic-ref", "-q", ref or self.ref)
        return res.returncode == 0

    def fetch(self, env: dict | None = None, repo: Path | None = None):
        return self.git(repo or self.clone, "fetch", "origin",
                        f"+{self.ref}:{self.ref}", env=env)

    def call_hook(self, line: str, env: dict | None = None):
        """Прямой вызов файла хука оболочкой в каталоге клона."""
        return run([SH, str(self.hooks_dir / HOOK_NAME), "prepared"],
                   cwd=self.clone, env=env if env is not None else self.env,
                   stdin=line + "\n")


@pytest.fixture
def seed():
    value = random.randrange(2 ** 32)
    print(f"зерно: {value}")
    return value


@pytest.fixture
def scene(tmp_path, seed):
    return Scene(tmp_path, seed)


# --- AC-1: воспроизведение инцидента ----------------------------------------

def test_ac1_forced_fetch_of_origin_head_refused(scene):
    """Принудительный `fetch` головы `origin` поверх неотправленного B без
    переменной пульта: ненулевой код, ссылка клона — B, отказ назван.

    Сцена: в `origin` ссылка на A, в клоне — на B (потомок A, в `origin`
    его нет), как 08.11.2026. `git fetch origin "+<ссылка>:<ссылка>"`
    откатил бы ссылку на A. Текст в потоке ошибок называет ссылку, B и A,
    говорит, что ссылка не изменена, называет `artel.py docs` и обход
    словами существующих хуков.

    Ловит мутацию: хук печатает отказ, но завершается нулём (ссылка
    становится A); хук сверяет родство в обратную сторону (A — предок B,
    запись проходит); хук действует не на `prepared`, а после записи
    (ссылка уже A, код 0); текст отказа без слов обхода или без
    `artel.py docs`.
    """
    res = scene.fetch()
    assert res.returncode != 0, f"{scene.tag}: fetch прошёл: {res.stderr}"
    assert scene.head() == scene.b, scene.tag
    assert_refusal_text(res.stderr, scene.ref, scene.b, scene.a, scene.tag)


# --- AC-2: прочие формы отката ------------------------------------------------

@pytest.mark.parametrize("case", ["update-ref-unrelated", "update-ref-old-value",
                                  "push-force", "symbolic-ref"])
def test_ac2_other_rollback_forms_refused(scene, case):
    """Откат ссылки иными командами без переменной: ненулевой код, ссылка —
    B, обычная, не символическая.

    Случаи: `update-ref <ссылка> C` без прежнего значения (у git прежнее на
    входе хука — нули); `update-ref <ссылка> A B` (прежнее названо верно);
    `push --force <клон> A:<ссылка>` из другого репозитория (хук клона на
    приёме); `symbolic-ref <ссылка> refs/heads/<ветка>` (новое значение —
    `ref:<цель>`).

    Ловит мутацию: хук берёт прежнее значение из входа (у `update-ref` без
    прежнего оно нулевое — «ссылки нет», запись C проходит) вместо
    действующей головы; хук не стоит на приёме `push` в клон; строки со
    значением `ref:<цель>` хук пропускает, и ссылка становится
    символической.
    """
    if case == "update-ref-unrelated":
        res = scene.git(scene.clone, "update-ref", scene.ref, scene.c)
    elif case == "update-ref-old-value":
        res = scene.git(scene.clone, "update-ref", scene.ref, scene.a, scene.b)
    elif case == "push-force":
        res = scene.git(scene.seed_repo, "push", "--force", str(scene.clone),
                        f"{scene.a}:{scene.ref}")
    else:
        res = scene.git(scene.clone, "symbolic-ref", scene.ref,
                        f"refs/heads/{scene.side}")
    assert res.returncode != 0, f"{scene.tag} {case}: прошло: {res.stderr}"
    assert not scene.is_symbolic(), f"{scene.tag} {case}: ссылка символическая"
    assert scene.head() == scene.b, f"{scene.tag} {case}"


@pytest.mark.parametrize("case", ["missing-commit", "stale-old-value",
                                  "head-read-fails"])
def test_ac2_direct_hook_call_refuses_with_named_text(scene, case):
    """Прямой вызов файла хука с аргументом `prepared`: отказ с текстом
    хука, ссылка — B.

    `missing-commit` — строка «B <sha несуществующего коммита> <ссылка>»:
    родство не сверить. `stale-old-value` — строка «A A <ссылка>» при
    действующей голове B (A не потомок B). `head-read-fails` — git внутри
    хука отвечает ошибкой (в `PATH` первым стоит `git`, который всегда
    завершается кодом 128): голову ссылки не прочитать. Во всех случаях
    утверждается не только ненулевой код, но и текст отказа хука, чтобы
    падение оболочки на входе не выдавалось за отказ.

    Ловит мутацию: несверенное родство считается разрешением
    (`missing-commit` выходит с 0); хук сверяет с прежним значением со
    входа, а не с текущей головой ссылки (`stale-old-value`: A равно A —
    «то же значение», код 0); сбой чтения головы считается отсутствием
    ссылки, и замена проходит (`head-read-fails`, код 0).
    """
    env, head = None, scene.b
    if case == "missing-commit":
        rng = random.Random(scene.tag)
        rejected = "f" + "".join(rng.choice("0123456789abcdef")
                                 for _ in range(39))
        assert scene.git(scene.clone, "cat-file", "-e",
                         f"{rejected}^{{commit}}").returncode != 0
        line = f"{scene.b} {rejected} {scene.ref}"
    elif case == "stale-old-value":
        rejected = scene.a
        line = f"{scene.a} {scene.a} {scene.ref}"
    else:
        fake = scene.tmp / "failing-bin"
        fake.mkdir()
        (fake / "git").write_text("#!/bin/sh\necho 'fatal: сбой git' >&2\n"
                                  "exit 128\n", encoding="utf-8")
        (fake / "git").chmod(0o755)
        env = dict(scene.env, PATH=f"{fake}:/usr/bin:/bin")
        rejected, head = scene.c, None
        line = f"{scene.b} {scene.c} {scene.ref}"
    res = scene.call_hook(line, env=env)
    assert res.returncode != 0, f"{scene.tag} {case}: хук пропустил: {res.stderr}"
    if case == "head-read-fails":
        assert scene.ref in res.stderr, f"{scene.tag}: {res.stderr}"
        assert BYPASS in res.stderr, f"{scene.tag}: {res.stderr}"
    else:
        assert_refusal_text(res.stderr, scene.ref, head, rejected,
                            f"{scene.tag} {case}")
    assert scene.head() == scene.b, scene.tag


# --- AC-3: переменная пульта --------------------------------------------------

@pytest.mark.parametrize("value", ["1", "0", "true"])
@pytest.mark.parametrize("command", ["fetch", "update-ref-unrelated",
                                     "update-ref-old-value"])
def test_ac3_only_marker_value_one_bypasses(scene, command, value):
    """Команды AC-1 и первых двух случаев AC-2 с `ARTEL_PULT_GIT`: при «1» —
    код 0 и ссылка на новом коммите; при «0» и «true» — отказ, ссылка — B.

    Ловит мутацию: хук не смотрит переменную, и запись с
    `ARTEL_PULT_GIT=1` отклоняется наравне с прочими (пульт не может
    подтянуть `origin`); хук принимает любое непустое значение («0» и
    «true» проходят, ссылка откатывается).
    """
    env = with_marker(scene.env, value)
    if command == "fetch":
        res, target = scene.fetch(env=env), scene.a
    elif command == "update-ref-unrelated":
        res = scene.git(scene.clone, "update-ref", scene.ref, scene.c, env=env)
        target = scene.c
    else:
        res = scene.git(scene.clone, "update-ref", scene.ref, scene.a, scene.b,
                        env=env)
        target = scene.a
    where = f"{scene.tag} {command} {MARKER}={value}"
    if value == "1":
        assert res.returncode == 0, f"{where}: {res.stderr}"
        assert scene.head() == target, where
    else:
        assert res.returncode != 0, f"{where}: прошло: {res.stderr}"
        assert scene.head() == scene.b, where


# --- AC-4: разрешённое без переменной -----------------------------------------

@pytest.mark.parametrize("case", ["create-other", "advance-descendant",
                                  "fetch-descendant", "same-value",
                                  "branch-force", "remote-ref-force"])
def test_ac4_allowed_writes_without_marker(scene, case):
    """Разрешённые записи без переменной проходят кодом 0 и меняют ссылку.

    Случаи: создание новой `refs/artifacts/<другое имя>` (на C);
    `update-ref` ссылки с B на D (потомок B); `fetch` головы `origin`,
    когда там D; запись того же значения B; `branch -f` ветки с B на C и
    `update-ref` ссылки `refs/remotes/origin/<имя>` с B на C (не потомки).

    Ловит мутацию: хук отклоняет любую запись без переменной (отказ уже на
    создании и продвижении); условие имени шире `refs/artifacts/` (ветка и
    `refs/remotes/origin/*` на непотомка отклоняются); запись того же
    значения считается откатом.
    """
    if case == "create-other":
        ref, want = scene.other_ref, scene.c
        res = scene.git(scene.clone, "update-ref", ref, want)
    elif case == "advance-descendant":
        ref, want = scene.ref, scene.d
        res = scene.git(scene.clone, "update-ref", ref, want)
    elif case == "fetch-descendant":
        scene.ok(scene.seed_repo, "push", "-q", "--force", str(scene.origin),
                 f"{scene.d}:{scene.ref}")
        ref, want = scene.ref, scene.d
        res = scene.fetch()
    elif case == "same-value":
        ref, want = scene.ref, scene.b
        res = scene.git(scene.clone, "update-ref", ref, want)
    elif case == "branch-force":
        ref, want = f"refs/heads/{scene.side}", scene.c
        res = scene.git(scene.clone, "branch", "-f", scene.side, want)
    else:
        ref, want = f"refs/remotes/origin/{scene.side}", scene.c
        res = scene.git(scene.clone, "update-ref", ref, want)
    assert res.returncode == 0, f"{scene.tag} {case}: {res.stderr}"
    assert scene.head(ref) == want, f"{scene.tag} {case}"


def test_ac4_deletion_without_marker_passes(scene):
    """`git update-ref -d <ссылка>` без переменной проходит кодом 0: ссылки
    больше нет (требование 6 — удаление не отличить от упаковки, правило
    его не отклоняет; граница записана в «Не входит» SPEC).

    Ловит мутацию: хук считает нулевое новое значение откатом и отклоняет
    удаление — поведение меняется молча, вопреки требованию 6.
    """
    res = scene.git(scene.clone, "update-ref", "-d", scene.ref)
    assert res.returncode == 0, f"{scene.tag}: {res.stderr}"
    assert scene.head() == "", scene.tag


# --- AC-5: обслуживание -------------------------------------------------------

def test_ac5_pack_refs_and_gc_pass_packed_ref_still_protected(tmp_path, seed):
    """`pack-refs --all` и `gc` без переменной в клоне с двумя ссылками
    `refs/artifacts/*` — код 0, значения прежние; после упаковки откат
    `fetch` AC-1 по-прежнему отклоняется, ссылка — B.

    Ловит мутацию: хук считает нулевое новое значение откатом, и упаковка
    ссылок в клоне падает (строка «голова → нули» `pack-refs`); хук читает
    только отдельный файл ссылки и не защищает упакованную (после
    упаковки файла нет — `fetch` откатывает ссылку на A).
    """
    scene = Scene(tmp_path, seed, extra_ref=True)
    for args in (("pack-refs", "--all"), ("gc", "-q")):
        res = scene.git(scene.clone, *args)
        assert res.returncode == 0, f"{scene.tag} {args}: {res.stderr}"
        assert scene.head() == scene.b, f"{scene.tag} {args}"
        assert scene.head(scene.other_ref) == scene.a, f"{scene.tag} {args}"
    loose = scene.clone / ".git" / scene.ref
    assert not loose.exists(), f"{scene.tag}: ссылка не упакована"
    res = scene.fetch()
    assert res.returncode != 0, f"{scene.tag}: fetch прошёл: {res.stderr}"
    assert scene.head() == scene.b, scene.tag


# --- AC-6: оба каталога и рабочая копия ---------------------------------------

@pytest.mark.parametrize("hooks_rel", HOOK_DIRS)
def test_ac6_both_hook_dirs_refuse(tmp_path, seed, hooks_rel):
    """Файл хука есть и исполняем в каждом каталоге хуков проверяемого
    дерева; клон с `core.hooksPath` на копию этого каталога отказывает
    `fetch` AC-1, ссылка — B.

    Ловит мутацию: файл положен в один каталог из двух (второй параметр —
    файла нет, `fetch` проходит); файл без бита исполнения (git молча
    пропускает такой хук — откат проходит).
    """
    source = HOOKS_SOURCE.joinpath(*hooks_rel.split("/")[1:]) / HOOK_NAME
    assert source.is_file(), f"нет файла {source}"
    assert os.access(source, os.X_OK), f"файл {source} не исполняемый"
    scene = Scene(tmp_path, seed, hooks_rel=hooks_rel)
    res = scene.fetch()
    assert res.returncode != 0, f"{scene.tag} {hooks_rel}: {res.stderr}"
    assert scene.head() == scene.b, f"{scene.tag} {hooks_rel}"


def test_ac6_refused_from_linked_worktree(tmp_path, seed):
    """`fetch` AC-1, запущенный из рабочей копии клона (`git worktree
    add`), отклоняется: ссылка общая для клона и рабочей копии, она — B.

    Ловит мутацию: хук ищет ссылку относительно каталога git рабочей копии
    (`.git/worktrees/<имя>`), не находит её и считает запись созданием —
    откат проходит из рабочей копии задачи.
    """
    scene = Scene(tmp_path, seed, worktree=True)
    res = scene.fetch(repo=scene.worktree)
    assert res.returncode != 0, f"{scene.tag}: {res.stderr}"
    assert scene.head() == scene.b, scene.tag
    assert scene.head(repo=scene.worktree) == scene.b, scene.tag


# --- AC-7: подключение к клону пульта -----------------------------------------

class PultStand:
    """Песочница `real_git` с каталогом хуков проверяемого дерева в корне и
    записями проектов в локальном слое (образец —
    `tests/test_push_hook_stand.py`)."""

    def __init__(self, sandbox, monkeypatch, tmp_path: Path):
        self.tmp = tmp_path
        home = tmp_path / "home"
        write_home(home)
        monkeypatch.setenv("HOME", str(home))
        for name in list(os.environ):
            if name.startswith("GIT_") or name in (MARKER, config.ARTEL_TASK_ENV):
                monkeypatch.delenv(name, raising=False)
        self.env = clean_env(home)
        root = Path(config.ROOT)
        shutil.copytree(HOOKS_SOURCE, root / "scripts" / "git-hooks",
                        ignore=shutil.ignore_patterns("__pycache__"),
                        dirs_exist_ok=True)
        sandbox.git("add", "-A", "scripts")
        sandbox.git("commit", "-q", "--no-verify", "-m", "хуки пульта")
        self.projects: dict = {}

    def git(self, repo: Path, *args: str) -> subprocess.CompletedProcess:
        return run([GIT, "-C", str(repo), *args], env=self.env)

    def ok(self, repo: Path, *args: str) -> str:
        res = self.git(repo, *args)
        assert res.returncode == 0, f"git {args} в {repo}: {res.stderr}"
        return res.stdout.strip()

    def bare(self, name: str) -> Path:
        bare = self.tmp / f"{name}.git"
        self.ok(self.tmp, "init", "-q", "--bare", "-b", config.MAIN_BRANCH,
                str(bare))
        seed_repo = self.tmp / f"seed-{name}"
        self.ok(self.tmp, "init", "-q", "-b", config.MAIN_BRANCH, str(seed_repo))
        (seed_repo / "README").write_text(f"{name}\n", encoding="utf-8")
        self.ok(seed_repo, "add", "-A")
        self.ok(seed_repo, "commit", "-q", "--no-verify", "-m", f"init {name}")
        self.ok(seed_repo, "push", "-q", "--no-verify", str(bare),
                f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
        return bare

    def declare(self, name: str, gate: str, url: str) -> None:
        self.projects[name] = (gate, url)
        text = "targets:\n"
        for pname, (pgate, purl) in self.projects.items():
            text += (
                f"  {pname}:\n"
                f"    description:\n      base: {config.MAIN_BRANCH}\n"
                f"      test_profile:\n        command: [python3, -m, pytest]\n"
                f"        long_lived_dir: tests\n"
                f"        long_lived_name: test_<id>_<name>.py\n"
                f"    policy:\n      no_paths: []\n      project_skills: []\n"
                f"      merge_gate: {pgate}\n"
                f"      weakening_scope: [tests/**/*.py]\n"
                f"      mutation_claim_scope: [tests/test_*.py]\n"
                f"    machine:\n      forge: github\n"
                f"      url: {purl}\n"
                f"      token_slot: {pname}-token\n")
        local = targets.local_path()
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(text, encoding="utf-8")


@pytest.fixture
def pult_stand(real_git, monkeypatch, tmp_path):
    return PultStand(real_git, monkeypatch, tmp_path)


@pytest.mark.parametrize("gate", ["operator", "target-human"])
def test_ac7_pult_clone_keeps_unsent_commit(pult_stand, seed, gate):
    """Клон пульта (`ensure_clone`) с неотправленным коммитом области
    `deferred_sends`: сырой принудительный `fetch` без переменной
    отклонён, голова ссылки — второй коммит пульта.

    Сцена: проект с `merge_gate` `operator` либо `target-human`; первая
    запись `commit_files` — вне области, отправлена в `origin`; вторая —
    внутри области, ещё не отправлена. До чужой команды утверждается
    исходное положение (`ls-remote origin` — первый коммит, голова в
    клоне — второй). У обычного проекта после выхода из области ссылка в
    `origin` — второй коммит.

    Ловит мутацию: клон берёт хуки не из того каталога, куда положен файл
    (у проекта `target-human` — не из `target-human`), и без хука ссылка
    откатывается на первый коммит; условие по переменной перевёрнуто, и
    сырая команда без переменной проходит (а запись пульта отклонена —
    второго коммита нет); неотправленный коммит пульта теряется до
    отправки (`origin` после области — не второй коммит).
    """
    artifact_branch = importlib.import_module("orchestrator.artifact_branch")
    name = f"qproj{seed % 10 ** 6}"
    pult_stand.declare(name, gate, str(pult_stand.bare(name)))
    clone, error = workspace.ensure_clone(name)
    assert error is None, error
    task_id = idgen.new_task_id()
    store.insert_task(store.db(), task_id, "Задача", "in_dev",
                      f"task/{task_id.lower()}-a-b", name,
                      config.DEFAULT_BUDGET_USD)
    ref = artifact_branch.branch_name(task_id)
    tag = f"зерно {seed} {gate}"
    first = artifact_branch.commit_files(task_id, {"NOTE.md": "первая\n"},
                                         "первая запись", target=name)
    assert first, tag
    with artifact_branch.deferred_sends():
        second = artifact_branch.commit_files(task_id, {"NOTE.md": "вторая\n"},
                                              "вторая запись", target=name)
        assert second and second != first, tag
        remote = pult_stand.ok(clone, "ls-remote", "origin", ref).split()
        assert remote[:1] == [first], f"{tag}: origin {remote}"
        assert pult_stand.ok(clone, "rev-parse", ref) == second, tag
        res = pult_stand.git(clone, "fetch", "origin", f"+{ref}:{ref}")
        assert res.returncode != 0, f"{tag}: fetch прошёл: {res.stderr}"
        assert pult_stand.ok(clone, "rev-parse", ref) == second, tag
        assert ref in res.stderr, f"{tag}: {res.stderr}"
        assert "ARTEL_PULT_GIT=1" in res.stderr, f"{tag}: {res.stderr}"
    if gate == "operator":
        remote = pult_stand.ok(clone, "ls-remote", "origin", ref).split()
        assert remote[:1] == [second], f"{tag}: origin {remote}"
