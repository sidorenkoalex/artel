"""`doctor` о неотправленном на настоящем git: строка `task-branch-sync` о кодовых ветках незакрытых задач и досылка ссылок документов под `doctor --fix`.

Группа: долгоживущий

Красен до реализации: проверки `task-branch-sync` и досылки ссылок документов незакрытых задач ещё нет, модуля `orchestrator.doctor.unsent` нет — строк `task-branch-sync` и `[FIX]` о досылке в выводе `doctor` нет, ссылки в `origin` не двигаются; методы о том, чего команда делать не должна (задача без локальной ссылки, совпадающая ссылка), зелёные и до реализации.

Планка провалидирована временным стабом `orchestrator/doctor/unsent.py`
с подключением в `cli.py`: все методы зелёные, стаб удалён.

Связка, которую держит файл: «строки БД задач (`tasks.state`,
`tasks.is_canary`, `tasks.branch`, `leases`) — git клона проекта и его
`origin` — `doctor.cmd_doctor` с настоящим `all_checks`». Песочница —
`origin_real_git` (`tests/fixtures.py`): пульт — `root`, он же клон артели,
база проекта — `config.MAIN_BRANCH`; `origin` — временный bare-дублёр
(`add_origin`), не настоящий репозиторий. Внешние процессы, кроме git,
Python и `ps`, не запускаются (ответ — код 127; приём
`tests/test_01m6kbd9fc36warwsy9z0jdmg5_doctor_failure_errors.py`); сети нет:
`origin` — локальный путь. Запуски git видит подмена `subprocess.run`
внутри процесса теста с отбором `cmd[0] == "git"`; запуск git «проверки
`task-branch-sync`» или «досылки» — тот, в стеке вызовов которого есть кадр
модуля `orchestrator.doctor.unsent` (требование 7 кладёт новый код туда).

«`origin` отклоняет приём» — хук `pre-receive` дублёра, отвергающий
`refs/artifacts/*` (неповторяемый отказ); «`origin` не отвечает» — адрес на
несуществующий локальный путь. Живой lease — строка `leases` со свежей
отметкой и pid живого дочернего процесса этой машины. Число коммитов
впереди `origin` и состояние незакрытой задачи — из `random`; зерно
печатается и входит в текст провала.
"""
import inspect
import io
import os
import random
import re
import socket
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import config, doctor, fixation, snapshot, store
from tests.sandbox import (_alive_foreign_pid, _dead_pid, _ts_ago,
                           isolate_orphan_sweep)

pytestmark = pytest.mark.size("medium")

UNSENT_MODULE = "orchestrator.doctor.unsent"
CHECK = "task-branch-sync"
REF_SYNC = "artifact-ref-sync"
REF_PREFIX = "refs/artifacts/"
PUSH_FAILED = "push артефактной ветки FAILED"
OPEN_STATES = ("in_dev", "review", "tests_writing")
LINE_RE = re.compile(r"^\s*\[(ok|WARN|FAIL|skip|FIX|!!)\]\s?(.*)$")
REJECT_HOOK = ("#!/bin/sh\n"
               "while read old new ref; do\n"
               "  case \"$ref\" in refs/artifacts/*) exit 1;; esac\n"
               "done\n"
               "exit 0\n")
NETWORK = ("ls-remote", "fetch", "pull", "push")


# --- запуски процессов ------------------------------------------------------


def git_args(cmd) -> list | None:
    """Аргументы git-запуска без `git`; не git — None."""
    if not isinstance(cmd, (list, tuple)) or not cmd:
        return None
    if Path(os.fsdecode(cmd[0])).name != "git":
        return None
    return [os.fsdecode(a) for a in cmd[1:]]


def subcommand(args: list) -> list:
    """Подкоманда git с её аргументами: без ведущих `-C <путь>`, `-c <ключ>` и прочих общих ключей."""
    rest = list(args)
    while rest and rest[0].startswith("-"):
        rest = rest[2:] if rest[0] in ("-C", "-c") else rest[1:]
    return rest


def from_unsent() -> bool:
    frame = inspect.currentframe()
    while frame is not None:
        if frame.f_globals.get("__name__") == UNSENT_MODULE:
            return True
        frame = frame.f_back
    return False


def wants_text(kwargs) -> bool:
    return bool(kwargs.get("text") or kwargs.get("encoding")
                or kwargs.get("universal_newlines"))


class Pult:
    """Песочница сценария: git-наблюдения, строки БД, прогон `doctor`."""

    def __init__(self, sb, real_run, real_popen):
        self.sb = sb
        self.real_run = real_run
        self.real_popen = real_popen
        self.seed = random.randrange(2 ** 32)
        print(f"зерно: {self.seed}")
        self.rng = random.Random(self.seed)
        self.calls = []
        self.interceptors = []

    # процессы

    def run(self, cmd, *args, **kwargs):
        words = git_args(cmd)
        if words is not None:
            unsent = from_unsent()
            self.calls.append((words, unsent))
            for interceptor in list(self.interceptors):
                res = interceptor(cmd, words, kwargs, unsent)
                if res is not None:
                    return res
            return self.real_run(cmd, *args, **kwargs)
        if self.local_process(cmd):
            return self.real_run(cmd, *args, **kwargs)
        empty = "" if wants_text(kwargs) else b""
        return subprocess.CompletedProcess(cmd, 127, empty, empty)

    def popen(self, cmd, *args, **kwargs):
        if git_args(cmd) is not None or self.local_process(cmd):
            return self.real_popen(cmd, *args, **kwargs)
        raise FileNotFoundError(f"песочница: внешний процесс {cmd!r} не запускается")

    @staticmethod
    def local_process(cmd) -> bool:
        if not isinstance(cmd, (list, tuple)) or not cmd:
            return False
        first = os.fsdecode(cmd[0])
        name = Path(first).name
        return name == "ps" or name.startswith("python") or first == sys.executable

    def unsent_calls(self) -> list:
        return [subcommand(args) for args, unsent in self.calls if unsent]

    # git

    def git(self, *args: str) -> str:
        return self.sb.git(*args)

    def head(self, ref: str) -> str:
        return self.git("for-each-ref", "--format=%(objectname)", ref).strip()

    def origin_head(self, ref: str) -> str:
        out = self.git("ls-remote", self.sb.bare, ref).split()
        return out[0] if out else ""

    def commit(self, parent: str, message: str) -> str:
        tree = self.git("rev-parse", f"{config.MAIN_BRANCH}^{{tree}}").strip()
        args = ["commit-tree", tree, "-m", f"{message} {self.seed}"]
        if parent:
            args += ["-p", parent]
        return self.git(*args).strip()

    def chain(self, parent: str, count: int, message: str) -> str:
        head = parent
        for i in range(count):
            head = self.commit(head, f"{message} {i}")
        return head

    def base(self) -> str:
        return self.head(f"refs/heads/{config.MAIN_BRANCH}")

    def ahead(self, branch: str) -> int:
        return int(self.git("rev-list", "--count",
                            f"origin/{config.MAIN_BRANCH}..{branch}").strip())

    def reject_ref_pushes(self) -> None:
        hook = Path(self.sb.bare) / "hooks" / "pre-receive"
        hook.write_text(REJECT_HOOK, encoding="utf-8")
        hook.chmod(0o755)

    def accept_ref_pushes(self) -> None:
        (Path(self.sb.bare) / "hooks" / "pre-receive").unlink(missing_ok=True)

    def silence_origin(self) -> Path:
        missing = self.sb.root / ".artel" / f"no-origin-{self.seed}.git"
        self.git("remote", "set-url", "origin", str(missing))
        return missing

    # задачи

    def task(self, tid: str, state: str | None = None, canary: bool = False,
             branch: str | None = None) -> dict:
        state = state or self.rng.choice(OPEN_STATES)
        branch = branch or f"task/{tid.lower()}-{self.seed % 10000}"
        store.insert_task(store.db(), tid, "Задача", state, branch,
                          config.DEFAULT_TARGET, 25.0, is_canary=canary)
        return {"id": tid, "state": state, "canary": canary, "branch": branch}

    def code_branch(self, t: dict, pushed: bool, local_ahead: int | None = None,
                    start: str | None = None) -> dict:
        """Кодовая ветка задачи: `pushed` — первый коммит ветки есть в `origin`; локально ещё `local_ahead` коммитов."""
        first = self.chain(start or self.base(), self.rng.randint(1, 3),
                           f"{t['id']}: код")
        t["origin_code"] = None
        if pushed:
            self.git("push", "-q", "origin", f"{first}:refs/heads/{t['branch']}")
            t["origin_code"] = first
        count = self.rng.randint(1, 3) if local_ahead is None else local_ahead
        t["local_code"] = self.chain(first, count, f"{t['id']}: код локально")
        self.git("update-ref", f"refs/heads/{t['branch']}", t["local_code"])
        return t

    def docs_ref(self, t: dict, in_origin: bool = True,
                 local_ahead: int | None = None) -> dict:
        """Ссылка документов задачи, зафиксированная пультом: `in_origin` — первая голова отправлена; локально ещё `local_ahead` коммитов (перефиксированы — сдвига мимо пульта нет)."""
        ref = REF_PREFIX + t["id"]
        head0 = self.commit("", f"{t['id']}: документы")
        self.git("update-ref", ref, head0)
        if in_origin:
            self.git("push", "-q", "origin", f"{ref}:{ref}")
        store.record_fixation(store.db(), t["id"])
        count = self.rng.randint(1, 3) if local_ahead is None else local_ahead
        head = head0
        for i in range(count):
            head = self.commit(head, f"{t['id']}: правка {i}")
            self.git("update-ref", ref, head)
            store.record_fixation(store.db(), t["id"])
        t.update(ref=ref, head0=head0, local_docs=head,
                 origin_docs=head0 if in_origin else "")
        return t

    def lease(self, tid: str, kind: str) -> None:
        """Строка lease: `stale` — отметка старше потолка, pid живой этой машины; `dead_pid` — свежая, эта машина, pid мёртв; `foreign` — свежая, чужой host, pid здесь не существует; `live` — свежая, эта машина, pid живой."""
        host = socket.gethostname()
        fresh = _ts_ago(5)
        if kind == "stale":
            row = (_alive_foreign_pid(self.sb), host,
                   _ts_ago(config.LEASE_STALE_AFTER_SEC + 900))
        elif kind == "dead_pid":
            row = (_dead_pid(), host, fresh)
        elif kind == "foreign":
            row = (_dead_pid(), f"artel-foreign-host-{self.seed}", fresh)
        else:
            row = (_alive_foreign_pid(self.sb), host, fresh)
        pid, hostname, ts = row
        store.insert_lease(store.db(), tid, f"session-{tid}", pid, hostname, ts)

    def steps(self, tid: str) -> list:
        return list(store.task_steps(store.db(), tid))

    # doctor

    def doctor(self, fix: bool = False) -> str:
        self.calls.clear()
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                doctor.cmd_doctor(fix=fix)
            except SystemExit as exc:
                buf.write(f"\nSystemExit: {exc}")
        return buf.getvalue()

    def why(self, text: str) -> str:
        return f"{text} (зерно {self.seed})"


def make_pult(sb, push_main: bool):
    isolate_orphan_sweep(sb)
    sb.add_origin()
    if push_main:
        sb.git("push", "-q", "origin",
               f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
    p = Pult(sb, subprocess.run, subprocess.Popen)
    with mock.patch.object(subprocess, "run", p.run), \
            mock.patch.object(subprocess, "Popen", p.popen):
        yield p


@pytest.fixture
def pult(origin_real_git):
    """Пульт на настоящем git с bare-дублёром `origin`, в котором уже есть база проекта."""
    yield from make_pult(origin_real_git, push_main=True)


@pytest.fixture
def pult_without_base(origin_real_git):
    """Пульт с пустым bare-дублёром `origin`: базы проекта в нём нет, `refs/remotes/origin/<base>` в клоне нет."""
    yield from make_pult(origin_real_git, push_main=False)


def lines(out: str, label: str | None = None, name: str | None = None) -> list:
    """Строки вывода `doctor` вида `[метка] текст` без отступа; фильтр — по метке и по имени проверки."""
    found = []
    for raw in out.splitlines():
        m = LINE_RE.match(raw)
        if not m:
            continue
        if label is not None and m.group(1) != label:
            continue
        if name is not None and not m.group(2).startswith(f"{name}:"):
            continue
        found.append(raw.strip())
    return found


def sync_lines(out: str) -> list:
    return lines(out, name=CHECK)


def naming(found: list, tid: str) -> list:
    return [line for line in found if tid in line]


def expected_branch_line(p: Pult, t: dict, origin) -> str:
    from orchestrator.doctor import unsent
    text = unsent.branch_problem(
        task_id=t["id"], state=t["state"], canary=t["canary"],
        branch=t["branch"], local=t["local_code"], origin=origin,
        ahead=p.ahead(t["branch"]), live_lease=False)
    assert text, p.why(f"branch_problem молчит о {t}")
    return f"[WARN] {CHECK}: {text}"


# --- AC-2: строка кодовой ветки в doctor -----------------------------------------


def test_ac2_doctor_branch_line_outcomes(pult):
    """Все исходы строки кодовой ветки в одной песочнице: расхождение, «не отправлена», исключения по `is_canary`, `awaiting_human`, `done`, подтянутая база, нет локальной ветки; после отправки — одна строка `ok`.

    Сценарий: основная задача — ветка в `origin` есть, локально впереди;
    (а) ветки в `origin` нет; (б) канарейка по `tasks.is_canary`,
    (в) `awaiting_human`, (г) `done` — коммиты не в `origin`; (д)
    `refs/remotes/origin/<base>` отставлена на коммит от `<base>` в `origin`,
    ветка задачи — голова `<base>` в `origin`, самой ветки в `origin` нет;
    (з) `tasks.branch` задан, ветки в клоне нет. `doctor` с настоящим
    `all_checks`: строки основной и (а) равны выводу `branch_problem` на
    том же входе, по (б)–(д), (з) строк нет, команда не падает. Ветки
    основной и (а) отправлены — строка `task-branch-sync` одна, `ok`.

    Ловит мутацию: сверяется наличие имени ветки в `origin`, а не sha
    головы (основная задача без строки); случай «ветки в origin нет» не
    подключён (нет строки (а)); команда передаёт постоянные `canary=False`
    или состояние (строки (б)–(г)); `ahead` считается от ссылки базы без
    подтяжки или проверка стоит в `all_checks` раньше
    `check_branch_freshness` (строка (д)); команда падает на задаче без
    локальной ветки (исключение из `cmd_doctor`).
    """
    main = pult.code_branch(pult.task("01BRSYNCMAINTASK0000001"), pushed=True)
    absent = pult.code_branch(pult.task("01BRSYNCNOTSENT0000002"), pushed=False)
    canary = pult.code_branch(pult.task("01BRSYNCCANARY00000003", canary=True),
                              pushed=False)
    waiting = pult.code_branch(pult.task("01BRSYNCWAITING0000004",
                                         state="awaiting_human"), pushed=False)
    done = pult.code_branch(pult.task("01BRSYNCDONETASK000005", state="done"),
                            pushed=False)
    old_base = pult.base()
    new_base = pult.commit(old_base, "база вперёд")
    pult.git("push", "-q", "origin", f"{new_base}:refs/heads/{config.MAIN_BRANCH}")
    pult.git("update-ref", f"refs/remotes/origin/{config.MAIN_BRANCH}", old_base)
    behind = pult.task("01BRSYNCBASEBEHIND0006")
    pult.git("update-ref", f"refs/heads/{behind['branch']}", new_base)
    assert pult.ahead(behind["branch"]) == 1, pult.why("сценарий (д) не собран")
    missing = pult.task("01BRSYNCNOLOCALBR00007")

    out = pult.doctor()
    found = sync_lines(out)

    for t, origin in ((main, main["origin_code"]), (absent, None)):
        expected = expected_branch_line(pult, t, origin)
        assert expected in found, pult.why(f"нет {expected!r}:\n{out}")
    assert "не отправлена" in expected_branch_line(pult, absent, None)
    for t in (canary, waiting, done, behind, missing):
        assert naming(found, t["id"]) == [], pult.why(f"{t}:\n{out}")

    for t in (main, absent):
        pult.git("push", "-q", "origin", f"refs/heads/{t['branch']}:refs/heads/{t['branch']}")
    out = pult.doctor()
    found = sync_lines(out)

    assert len(found) == 1 and found[0].startswith(f"[ok] {CHECK}:"), (
        pult.why(f"{found}\n{out}"))


def test_ac2_doctor_lease_rule(pult):
    """Живость lease — по правилу `busy_other_tasks`: протухшая отметка и мёртвый pid своей машины — строка есть; свежая отметка чужого host — задача живая, строки нет.

    Три незакрытые задачи, у каждой кодовая ветка и ссылка документов
    опережают `origin`, у каждой строка lease: (е1) отметка старше
    `config.LEASE_STALE_AFTER_SEC` (pid живой), (е2) свежая, эта машина,
    pid мёртв, (е3) свежая, чужой host, pid здесь не существует.

    Ловит мутацию: любая строка lease считается живой (нет строк (е1),
    (е2)); живость только по возрасту отметки (`lease.is_live`) — нет
    строки (е2); pid проверяется и для чужого host — есть строка (е3).
    """
    tasks = {}
    for kind, tid in (("stale", "01BRSYNCLEASESTALE0001"),
                      ("dead_pid", "01BRSYNCLEASEDEAD00002"),
                      ("foreign", "01BRSYNCLEASEFOREIGN03")):
        t = pult.docs_ref(pult.code_branch(pult.task(tid), pushed=True))
        pult.lease(tid, kind)
        tasks[kind] = t

    out = pult.doctor()
    found = lines(out, label="WARN", name=CHECK)

    for kind in ("stale", "dead_pid"):
        assert naming(found, tasks[kind]["id"]), pult.why(f"{kind}:\n{out}")
    assert naming(sync_lines(out), tasks["foreign"]["id"]) == [], (
        pult.why(f"foreign:\n{out}"))


def test_ac2_doctor_unknown_ahead_warns(pult_without_base):
    """`ahead` не посчитан: в `origin` нет `<base>`, в клоне нет `refs/remotes/origin/<base>` — строка «не отправлена» по задаче есть и равна выводу `branch_problem`.

    Сценарий собран на настоящем git без подмен: `fetch` базы
    `check_branch_freshness` не проходит, `rev-list` от `origin/<base>`
    ответа не даёт, `ls-remote` к `origin` отвечает.

    Ловит мутацию: неподсчитанный `ahead` команда читает как 0 и молча
    исключает задачу — строки нет.
    """
    p = pult_without_base
    t = p.code_branch(p.task("01BRSYNCNOBASE00000001"), pushed=False)
    assert p.git("ls-remote", p.sb.bare).strip() == "", p.why("origin не пуст")
    assert p.head(f"refs/remotes/origin/{config.MAIN_BRANCH}") == ""

    out = p.doctor()

    from orchestrator.doctor import unsent
    text = unsent.branch_problem(
        task_id=t["id"], state=t["state"], canary=False, branch=t["branch"],
        local=t["local_code"], origin=None, ahead=None, live_lease=False)
    assert text and "не отправлена" in text, p.why(f"{text!r}")
    assert f"[WARN] {CHECK}: {text}" in sync_lines(out), p.why(out)


ORIGIN_CONFIG_REMOTE = (["remote"], ["remote", "-v"],
                        ["remote", "get-url", "origin"])


def origin_config_query(sub: list) -> bool:
    if sub in ORIGIN_CONFIG_REMOTE:
        return True
    return bool(sub) and sub[0] == "config" and any(
        a.startswith("remote.origin.") for a in sub[1:])


def failing_check_git(cmd, words, kwargs, unsent):
    """Каждый запуск git проверки — код 128 с текстом ошибки, кроме `ls-remote` и проверки настройки `origin`."""
    if not unsent:
        return None
    sub = subcommand(words)
    if (sub and sub[0] == "ls-remote") or origin_config_query(sub):
        return None
    err = "fatal: песочница: git не ответил\n"
    out, err = ("", err) if wants_text(kwargs) else (b"", err.encode())
    if kwargs.get("check"):
        raise subprocess.CalledProcessError(128, cmd, out, err)
    return subprocess.CompletedProcess(cmd, 128, out, err)


def test_ac2_doctor_head_unread(pult):
    """Сбой чтения локальной головы: git проверки отвечает кодом 128 — у задачи без lease строка «голова ветки не прочитана», у задачи с живым lease и у исключённых без git — строк нет.

    Отдельный прогон: подмена `subprocess.run` внутри процесса теста;
    `ls-remote`, `git remote`, `git remote -v`, `git remote get-url origin`
    и `git config remote.origin.*` идут к настоящему git. Задачи: незакрытая
    без lease с локальной веткой; незакрытая с живым lease (свежая отметка,
    pid живого процесса этой машины); канарейка, `done`, `awaiting_human`.

    Ловит мутацию: сбой чтения читается как отсутствие ветки и молча
    исключает задачу — строки нет; голова ветки читается до исключений
    требования 2 — строка «не прочитана» есть и у задачи с живым lease.
    """
    plain = pult.code_branch(pult.task("01BRSYNCUNREADPLAIN001"), pushed=False)
    leased = pult.code_branch(pult.task("01BRSYNCUNREADLEASE002"), pushed=False)
    pult.lease(leased["id"], "live")
    others = [pult.code_branch(pult.task(tid, state=state, canary=canary),
                               pushed=False)
              for tid, state, canary in (
                  ("01BRSYNCUNREADCANARY03", None, True),
                  ("01BRSYNCUNREADDONE0004", "done", False),
                  ("01BRSYNCUNREADWAIT0005", "awaiting_human", False))]
    pult.interceptors.append(failing_check_git)

    out = pult.doctor()
    found = sync_lines(out)

    expected = (f"[WARN] {CHECK}: {plain['id']}: ветка {plain['branch']} — "
                f"голова ветки не прочитана")
    assert expected in found, pult.why(f"нет {expected!r}:\n{out}")
    for t in [leased] + others:
        assert naming(found, t["id"]) == [], pult.why(f"{t}:\n{out}")


# --- AC-3: запрос к origin и недоступный origin ------------------------------------


def refs_snapshot(p: Pult) -> dict:
    out = p.git("for-each-ref", "--format=%(refname) %(objectname)",
                "refs/artifacts", "refs/remotes")
    snap = dict(line.split(" ", 1) for line in out.splitlines() if line)
    snap.pop(f"refs/remotes/origin/{config.MAIN_BRANCH}", None)
    return snap


def test_ac3_one_ls_remote_no_fetch_no_ref_writes(pult):
    """Три незакрытые задачи с ветками в одном клоне — проверка делает ровно один `ls-remote`, ни одного своего `fetch` и не пишет в локальные ссылки клона.

    Сценарий: у каждой задачи ветка в `origin` ушла вперёд
    `refs/remotes/origin/<ветка>` клона, а ссылка документов в `origin` —
    вперёд локальной: `fetch` или запись проверки сдвинули бы их локально.
    Счёт — запуски git с кадром `orchestrator.doctor.unsent` в стеке.

    Ловит мутацию: `origin` запрашивается на каждую задачу
    (`remote_branch_sha` в цикле) — `ls-remote` три; проверка делает свой
    `fetch` или второй запрос к `origin`; проверка записывает в локальные
    ссылки клона — снимок `refs/artifacts/*`, `refs/remotes/*` другой.
    """
    for n in range(3):
        t = pult.code_branch(pult.task(f"01BRSYNCQUERYCOUNT0{n:03d}"), pushed=True)
        tracking = f"refs/remotes/origin/{t['branch']}"
        if not pult.head(tracking):
            pult.git("update-ref", tracking, t["origin_code"])
        moved = pult.commit(t["origin_code"], f"{t['id']}: чужой коммит")
        pult.git("push", "-q", "origin", f"{moved}:refs/heads/{t['branch']}")
        pult.git("update-ref", tracking, t["origin_code"])
        t = pult.docs_ref(t, local_ahead=0)
        ahead = pult.commit(t["head0"], f"{t['id']}: документы мимо")
        pult.git("push", "-q", "origin", f"{ahead}:{t['ref']}")
    before = refs_snapshot(pult)

    out = pult.doctor()

    own = pult.unsent_calls()
    queries = [c for c in own if c and c[0] in NETWORK]
    assert [c[0] for c in queries] == ["ls-remote"], pult.why(f"{queries}\n{out}")
    assert not [c for c in own if c[:2] in (["remote", "update"], ["remote", "show"])], (
        pult.why(f"{own}"))
    assert refs_snapshot(pult) == before, pult.why("локальные ссылки клона сдвинуты")


@pytest.mark.parametrize("case", ["silent", "not_configured"])
def test_ac3_origin_unavailable_one_skip(pult, case):
    """`origin` клона не отвечает (путь не существует) либо не настроен — ровно одна строка `skip` проверки с причиной, строки `ok` нет.

    Ловит мутацию: молчащий `origin` читается как «расхождений нет» —
    строка `ok`; строка `skip` — на каждую задачу (их две).
    """
    for n in range(2):
        pult.code_branch(pult.task(f"01BRSYNCORIGINDOWN0{n:03d}"), pushed=True)
    if case == "silent":
        pult.silence_origin()
    else:
        pult.git("remote", "remove", "origin")

    out = pult.doctor()
    found = sync_lines(out)

    assert len(found) == 1, pult.why(f"{found}\n{out}")
    assert found[0].startswith(f"[skip] {CHECK}:"), pult.why(found[0])
    assert found[0].split(":", 1)[1].strip(), pult.why("skip без причины")


# --- AC-5: досылка под --fix, исход «отправить» ----------------------------------


def fix_lines(out: str) -> list:
    return lines(out, label="FIX")


def test_ac5_fix_resends_open_task_refs(pult):
    """`doctor --fix` досылает ссылки документов незакрытых задач через узел отправки: отказ хука журналируется и называется `[FIX]`, после снятия хука обе ссылки в `origin`, кодовая ветка — нет.

    Основная задача: ссылка в `origin` — предок локальной, кодовая ветка в
    `origin` есть и локально впереди; вторая: ссылки в `origin` нет.
    Первый прогон — хук `pre-receive` отклоняет `refs/artifacts/*`: голова
    в `origin` прежняя, в журнале «push артефактной ветки FAILED», `[FIX]` с
    id и «не дослано». Второй прогон — без хука: обе головы в `origin`
    равны локальным, в журнале основной — успех отправки, `[FIX]` называют
    обе задачи, строка `artifact-ref-sync` того же вывода о них молчит,
    голова кодовой ветки в `origin` прежняя и строка `task-branch-sync` о
    ней есть. `all_checks` настоящий.

    Ловит мутацию: досылка идёт после `all_checks` — `artifact-ref-sync`
    второго прогона предупреждает; ссылка незакрытой задачи не
    отправляется; проверка предка перевёрнута — основная не отправлена;
    `[FIX]` только при успехе — первого `[FIX]` нет; отправка мимо `_send`
    — отказа в журнале нет; `--fix` отправляет кодовые ветки — голова
    ветки в `origin` сдвинута.
    """
    main = pult.docs_ref(pult.code_branch(pult.task("01REFSENDMAINTASK00001"),
                                          pushed=True))
    second = pult.docs_ref(pult.task("01REFSENDSECONDTASK002"), in_origin=False)
    pult.reject_ref_pushes()
    failed_before = len([s for s in pult.steps(main["id"])
                         if s["action"] == PUSH_FAILED])

    out = pult.doctor(fix=True)

    assert pult.origin_head(main["ref"]) == main["head0"], pult.why(out)
    failed = [s for s in pult.steps(main["id"]) if s["action"] == PUSH_FAILED]
    assert len(failed) > failed_before, pult.why(f"нет отказа в журнале:\n{out}")
    assert [line for line in naming(fix_lines(out), main["id"])
            if "не дослан" in line], pult.why(out)

    pult.accept_ref_pushes()
    steps_before = len(pult.steps(main["id"]))
    out = pult.doctor(fix=True)

    for t in (main, second):
        assert pult.origin_head(t["ref"]) == t["local_docs"], pult.why(f"{t['id']}:\n{out}")
        assert naming(fix_lines(out), t["id"]), pult.why(f"нет [FIX] {t['id']}:\n{out}")
        assert naming(lines(out, label="WARN", name=REF_SYNC), t["id"]) == [], (
            pult.why(out))
    fresh = pult.steps(main["id"])[steps_before:]
    assert [s for s in fresh if "push артефактной ветки" in (s["detail"] or "")
            and "успех" in (s["detail"] or "")], pult.why(f"{[tuple(s) for s in fresh]}")
    assert pult.origin_head(f"refs/heads/{main['branch']}") == main["origin_code"], (
        pult.why("кодовая ветка отправлена"))
    assert naming(lines(out, label="WARN", name=CHECK), main["id"]), pult.why(out)


# --- AC-6: досылка под --fix, исходы отказа ----------------------------------------


def test_ac6_a_diverged_ref_not_sent(pult):
    """(а) В `origin` у ссылки документов коммит, которого нет локально, — отправки нет, обе головы прежние, `[FIX]` называет оба sha.

    Ловит мутацию: расходящаяся ссылка отправляется с force — голова в
    `origin` перезаписана; досылка записывает в локальные ссылки клона
    (подтягивает `origin`) — локальная голова сдвинута; строки `[FIX]` с
    обоими sha нет.
    """
    t = pult.docs_ref(pult.task("01REFSENDDIVERGED00001"), local_ahead=0)
    foreign = pult.commit(t["head0"], f"{t['id']}: коммит мимо пульта")
    pult.git("push", "-q", "origin", f"{foreign}:{t['ref']}")

    out = pult.doctor(fix=True)

    assert pult.origin_head(t["ref"]) == foreign, pult.why(out)
    assert pult.head(t["ref"]) == t["head0"], pult.why(out)
    assert [line for line in fix_lines(out)
            if t["head0"] in line and foreign in line], pult.why(out)


def test_ac6_b_live_lease_untouched(pult):
    """(б) Задача с живым lease (свежая отметка, pid живого процесса этой машины): ссылка и кодовая ветка в `origin` прежние, строки `task-branch-sync` о ней нет.

    Ловит мутацию: правило живого lease не подключено — ссылка дослана
    либо строка `task-branch-sync` о задаче есть.
    """
    t = pult.docs_ref(pult.code_branch(pult.task("01REFSENDLIVELEASE0001"),
                                       pushed=True))
    pult.lease(t["id"], "live")

    out = pult.doctor(fix=True)

    assert pult.origin_head(t["ref"]) == t["head0"], pult.why(out)
    assert pult.origin_head(f"refs/heads/{t['branch']}") == t["origin_code"], pult.why(out)
    assert naming(lines(out, label="WARN", name=CHECK), t["id"]) == [], pult.why(out)


def test_ac6_c_closed_tasks_untouched(pult):
    """(в) `done` со ссылкой, сдвинутой после коммита закрытия, и `killed` без коммита закрытия и записи `kill`, с локальной ссылкой впереди, — головы в `origin` прежние.

    Ловит мутацию: досылка перебирает все задачи, а не только незакрытые —
    ссылки закрытых уезжают в `origin`.
    """
    conn = store.db()
    done = pult.docs_ref(pult.task("01REFSENDCLOSEDDONE001"), local_ahead=0)
    snapshot.commit_closing(conn, done["id"], "done")
    store.update_task(conn, done["id"], state="done")
    closing = snapshot.closing_sha(conn, done["id"])
    assert closing and pult.origin_head(done["ref"]) == closing, pult.why("закрытие")
    moved = pult.commit(closing, f"{done['id']}: после закрытия")
    pult.git("update-ref", done["ref"], moved)
    killed = pult.docs_ref(pult.task("01REFSENDCLOSEDKILL002", state="killed"))

    out = pult.doctor(fix=True)

    assert pult.origin_head(done["ref"]) == closing, pult.why(out)
    assert pult.origin_head(killed["ref"]) == killed["head0"], pult.why(out)


def test_ac6_d_canary_untouched(pult):
    """(г) Незакрытая канарейка (`tasks.is_canary`) без lease, ссылка на коммит впереди `origin` — голова в `origin` прежняя, `[FIX]` о ней нет.

    Ловит мутацию: команда передаёт в `ref_resend_decision` постоянное
    `canary=False` или узнаёт канарейку не по `tasks.is_canary` — ссылка
    дослана, `[FIX]` есть.
    """
    t = pult.docs_ref(pult.task("01REFSENDCANARYTASK001", canary=True),
                      local_ahead=1)

    out = pult.doctor(fix=True)

    assert pult.origin_head(t["ref"]) == t["head0"], pult.why(out)
    assert naming(fix_lines(out), t["id"]) == [], pult.why(out)


def test_ac6_e_silent_origin_one_fix_line(pult):
    """(д) `origin` не отвечает, у двух незакрытых задач локальные ссылки есть — ровно одна строка `[FIX]` с причиной, строк `[FIX]` с id нет, новых отказов в журналах нет.

    Перед сценарием — прогон `doctor --fix` без задач: строки `[FIX]`
    прочих починок (хуки клона и т.п.; в песочнице клон — сам `root`, и
    они повторяются от прогона к прогону) запоминаются и в счёт не идут.

    Ловит мутацию: при молчащем `origin` отправка идёт по каждой задаче —
    строки `[FIX]` с id и записи «push артефактной ветки FAILED»; строки
    `[FIX]` с причиной нет.
    """
    others = set(fix_lines(pult.doctor(fix=True)))
    tasks = [pult.docs_ref(pult.task(f"01REFSENDORIGINDOWN{n:03d}"))
             for n in range(2)]
    failed_before = {t["id"]: len([s for s in pult.steps(t["id"])
                                   if s["action"] == PUSH_FAILED]) for t in tasks}
    pult.silence_origin()

    out = pult.doctor(fix=True)

    found = [line for line in fix_lines(out) if line not in others]
    assert len(found) == 1, pult.why(f"{found}\n{out}")
    assert found[0].split("]", 1)[1].strip(), pult.why(found[0])
    for t in tasks:
        assert naming(found, t["id"]) == [], pult.why(out)
        failed = [s for s in pult.steps(t["id"]) if s["action"] == PUSH_FAILED]
        assert len(failed) == failed_before[t["id"]], pult.why(out)


def test_ac6_f_lease_rule_under_fix(pult):
    """(е) Правило живого lease под `--fix`: протухшая отметка и мёртвый pid своей машины — ссылка дослана, строка `task-branch-sync` есть; свежая отметка чужого host — ссылка прежняя, строки нет.

    Ловит мутацию: любая строка lease считается живой — (е1), (е2) не
    досланы; живость только по возрасту (`lease.is_live`) — (е2) не
    дослана; pid проверяется и для чужого host — (е3) дослана.
    """
    tasks = {}
    for kind, tid in (("stale", "01REFSENDLEASESTALE001"),
                      ("dead_pid", "01REFSENDLEASEDEAD0002"),
                      ("foreign", "01REFSENDLEASEFOREIGN3")):
        t = pult.docs_ref(pult.code_branch(pult.task(tid), pushed=True))
        pult.lease(tid, kind)
        tasks[kind] = t

    out = pult.doctor(fix=True)
    warns = lines(out, label="WARN", name=CHECK)

    for kind in ("stale", "dead_pid"):
        t = tasks[kind]
        assert pult.origin_head(t["ref"]) == t["local_docs"], pult.why(f"{kind}:\n{out}")
        assert naming(warns, t["id"]), pult.why(f"{kind}:\n{out}")
    t = tasks["foreign"]
    assert pult.origin_head(t["ref"]) == t["head0"], pult.why(f"foreign:\n{out}")
    assert naming(warns, t["id"]) == [], pult.why(f"foreign:\n{out}")


def test_ac6_g_lease_checked_before_each_send(pult):
    """(ж) Во время отправки первой досылаемой ссылки у другой задачи появляется живой lease — её ссылка в `origin` прежняя.

    Lease вставляется перехватом запуска `git push` первой ссылки; сама
    отправка идёт настоящим git.

    Ловит мутацию: lease проверяется один раз в начале прогона — вторая
    ссылка дослана.
    """
    tasks = {t["ref"]: t for t in (
        pult.docs_ref(pult.task("01REFSENDLEASEMIDRUN01")),
        pult.docs_ref(pult.task("01REFSENDLEASEMIDRUN02")))}
    pid = _alive_foreign_pid(pult.sb)
    first = []

    def lease_on_first_push(cmd, words, kwargs, unsent):
        sub = subcommand(words)
        if first or not sub or sub[0] != "push":
            return None
        for ref, t in tasks.items():
            if any(ref in a for a in sub):
                first.append(t)
                other = next(o for o in tasks.values() if o is not t)
                store.insert_lease(store.db(), other["id"], f"session-{other['id']}",
                                   pid, socket.gethostname(), _ts_ago(1))
        return None

    pult.interceptors.append(lease_on_first_push)

    out = pult.doctor(fix=True)

    assert first, pult.why(f"ни одна ссылка не досылалась:\n{out}")
    sent = first[0]
    other = next(t for t in tasks.values() if t is not sent)
    assert pult.origin_head(sent["ref"]) == sent["local_docs"], pult.why(out)
    assert pult.origin_head(other["ref"]) == other["head0"], pult.why(out)


def test_ac6_h_no_local_ref_skipped_before_fixation(pult):
    """(з) Незакрытая задача без lease и без локальной ссылки при заданном `fixed_sha` — ни записи отказа, ни записи сверки с фиксацией, ни строки вывода о задаче.

    Ловит мутацию: сверка с фиксацией идёт до отбора по локальной ссылке —
    запись «голова не прочитана» в журнале и строка `[!!]`; отбор без
    проверки локальной ссылки — `_send` зовётся и пишет отказ.
    """
    t = pult.docs_ref(pult.task("01REFSENDNOLOCALREF001",
                                branch="task/no-such-branch"), local_ahead=0)
    pult.git("update-ref", "-d", t["ref"])
    assert store.get_task(store.db(), t["id"])["fixed_sha"], pult.why("нет фиксации")
    before = len(pult.steps(t["id"]))

    out = pult.doctor(fix=True)

    fresh = [s["action"] for s in pult.steps(t["id"])[before:]]
    for action in (PUSH_FAILED, fixation.DOCS_REF_INCIDENT_ACTION,
                   fixation.DOCS_REF_UNREAD_ACTION):
        assert action not in fresh, pult.why(f"{fresh}")
    assert [line for line in out.splitlines() if t["id"] in line] == [], pult.why(out)


def test_ac6_i_moved_ref_not_sent(pult):
    """(и) Голова ссылки сдвинута мимо пульта на коммит вперёд, `fixed_sha` прежний — отправки нет, запись инцидента целостности, строка `[!!]` с id и `drift.text()`.

    Ловит мутацию: досылка без сверки с фиксацией — сдвинутая голова в
    `origin`; расхождение не журналируется или печатается без `[!!]`.
    """
    t = pult.docs_ref(pult.task("01REFSENDMOVEDREF00001"), local_ahead=0)
    moved = pult.commit(t["head0"], f"{t['id']}: мимо пульта")
    pult.git("update-ref", t["ref"], moved)
    conn = store.db()
    fixed = store.get_task(conn, t["id"])["fixed_sha"]
    drift = fixation.ref_drift(conn, t["id"])
    assert drift is not None and drift.moved, pult.why("сценарий не собран")
    before = len(pult.steps(t["id"]))

    out = pult.doctor(fix=True)

    assert pult.origin_head(t["ref"]) == t["head0"], pult.why(out)
    assert pult.head(t["ref"]) == moved, pult.why(out)
    assert store.get_task(store.db(), t["id"])["fixed_sha"] == fixed, pult.why(out)
    fresh = [s["action"] for s in pult.steps(t["id"])[before:]]
    assert fixation.DOCS_REF_INCIDENT_ACTION in fresh, pult.why(f"{fresh}")
    assert [line for line in lines(out, label="!!")
            if t["id"] in line and drift.text() in line], pult.why(out)


def test_ac6_j_synced_ref_not_sent(pult):
    """(к) Локальная ссылка совпадает с `origin` — за прогон `doctor --fix` отправки этой ссылки нет, `[FIX]` о ней нет.

    Ловит мутацию: команда вызывает `_send` для совпадающей ссылки —
    `git push` ссылки в перехваченных запусках и строка `[FIX]`.
    """
    t = pult.docs_ref(pult.task("01REFSENDSYNCEDREF0001"), local_ahead=0)
    assert pult.origin_head(t["ref"]) == pult.head(t["ref"])

    out = pult.doctor(fix=True)

    pushes = [args for args, _ in pult.calls
              if "push" in subcommand(args)[:1] and any(t["ref"] in a for a in args)]
    assert pushes == [], pult.why(f"{pushes}")
    assert naming(fix_lines(out), t["id"]) == [], pult.why(out)
