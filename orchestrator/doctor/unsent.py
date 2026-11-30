"""Пакет orchestrator/doctor -- неотправленное в `origin`: строка
`task-branch-sync` о кодовых ветках незакрытых задач и досылка ссылок
документов незакрытых задач под `doctor --fix` (SPEC
01M8NKD6GPKEXYKSN6N7GSSGPY).

Кодовую ветку пульт отправляет только на рубежах переходов, ссылку
документов — один раз после записи: при недоступном хостинге и
остановленном цикле обе остаются только на машине пульта. Проверка их
показывает, досылка под `--fix` отправляет только ссылки документов —
кодовые ветки отправляет рубеж перехода.

git — только через `gitcmd.in_repo` (путь `subprocess.run`): подмена
`subprocess.run` в тестах видит каждый запуск.

Коллаборанты читаются лениво через фасад doctor (см. докстринг
orchestrator/doctor/__init__.py) -- не импортируются напрямую.
"""

from orchestrator import doctor, fsm

TASK_BRANCH_SYNC_CHECK = "task-branch-sync"
SEND = "отправить"
_UNREAD = object()


# --- правила ----------------------------------------------------------------

def branch_problem(task_id: str, state: str, canary: bool, branch: str,
                   local: str, origin: str | None, ahead: int | None,
                   live_lease: bool) -> str | None:
    """Текст предупреждения о кодовой ветке задачи либо `None`.

    `local` пуст — локальной ветки нет; `origin` `None` — ветки в `origin`
    нет; `ahead` `None` — число коммитов над базой не посчитано: задача не
    исключается (молча исключить неподсчитанное — спрятать неотправленное).
    """
    if (state in fsm.TERMINAL_STATES or state == fsm.AWAITING_HUMAN
            or canary or live_lease or not local or ahead == 0):
        return None
    if origin is None:
        return (f"{task_id}: ветка {branch} не отправлена — локально {local}, "
                f"в origin её нет")
    if origin == local:
        return None
    return (f"{task_id}: ветка {branch} расходится с origin — локально "
            f"{local}, в origin {origin}")


def ref_resend_decision(canary: bool, local: str, origin: str | None,
                        origin_is_ancestor: bool, live_lease: bool) -> str:
    """`SEND` либо причина, по которой ссылка документов не досылается."""
    if canary:
        return "канареечная задача"
    if live_lease:
        return "цикл задачи идёт (живой lease) — отправит сам"
    if not local:
        return "локальной ссылки нет"
    if origin is None:
        return SEND
    if origin == local:
        return "совпадает с origin — нечего отправлять"
    if not origin_is_ancestor:
        return (f"в origin есть коммиты, которых нет локально — локально "
                f"{local}, в origin {origin}")
    return SEND


def live_lease_tasks(conn) -> set:
    """id задач с живым lease — по правилу `parallel_limit.busy_other_tasks`
    (отметка не старше `LEASE_STALE_AFTER_SEC`; на своём host — живой pid),
    не `lease.is_live`: тот смотрит только возраст отметки. Пустой id —
    правило без исключения своей задачи."""
    return {row["task_id"]
            for row in doctor.parallel_limit.busy_other_tasks(conn, "")}


# --- git ----------------------------------------------------------------------

def _origin_configured(repo) -> bool:
    res = doctor.gitcmd.in_repo(repo, "remote", "get-url", "origin")
    return res is not None and res.returncode == 0 and bool(res.stdout.strip())


def _origin_heads(repo) -> tuple[dict | None, str]:
    """({ветка: sha} всех веток `origin`, "") — один `ls-remote` на клон;
    (None, причина) — `origin` не ответил."""
    res = doctor.gitcmd.in_repo(repo, "ls-remote", "--heads", "origin")
    if res is None:
        return None, "git не ответил"
    if res.returncode != 0:
        return None, (res.stderr or "").strip()[:200] or "ls-remote не удался"
    heads = {}
    for line in res.stdout.splitlines():
        sha, _, ref = line.partition("\t")
        ref = ref.strip()
        if sha and ref.startswith("refs/heads/"):
            heads[ref[len("refs/heads/"):]] = sha.strip()
    return heads, ""


def _local_branch_head(repo, branch: str):
    """sha головы ветки в клоне; "" — ветки нет (git ответил, что ссылки
    нет); `_UNREAD` — git не ответил или ответил ошибкой."""
    ref = f"refs/heads/{branch}"
    res = doctor.gitcmd.in_repo(repo, "for-each-ref",
                                "--format=%(objectname) %(refname)", ref)
    if res is None or res.returncode != 0:
        return _UNREAD
    for line in res.stdout.splitlines():
        sha, _, name = line.partition(" ")
        if name.strip() == ref:
            return sha.strip()
    return ""


def _ahead(repo, base: str, branch: str) -> int | None:
    """Коммиты ветки, которых нет в `refs/remotes/origin/<base>` клона (её
    подтягивает `check_branch_freshness` того же прогона); `None` — не
    посчитано."""
    res = doctor.gitcmd.in_repo(
        repo, "rev-list", "--count",
        f"refs/remotes/origin/{base}..refs/heads/{branch}")
    if res is None or res.returncode != 0:
        return None
    text = res.stdout.strip()
    return int(text) if text.isdigit() else None


# --- проверка task-branch-sync ------------------------------------------------

def check_task_branch_sync(conn) -> list[doctor.Check]:
    """Голова кодовой ветки каждой незакрытой задачи в клоне проекта против
    той же ветки в `origin` клона (SPEC 01M8NKD6GPKEXYKSN6N7GSSGPY,
    требования 1-3).

    Исключения без git (состояние, канарейка, живой lease) — до чтения
    головы: строка «голова ветки не прочитана» — только для задачи, их
    прошедшей. `origin` — один `ls-remote` на клон, своего `fetch` нет,
    в ссылки клона проверка не пишет. `origin` не настроен или не ответил —
    одна `skip` на клон."""
    live = live_lease_tasks(conn)
    groups: dict = {}
    for t in doctor.store.all_tasks(conn):
        if (t["state"] in fsm.TERMINAL_STATES or t["state"] == fsm.AWAITING_HUMAN
                or t["is_canary"] or not t["branch"] or t["id"] in live):
            continue
        ctx = doctor.repo_context.resolve(
            t["target"] or doctor.config.DEFAULT_TARGET)
        if ctx is None:
            continue
        groups.setdefault((ctx.path, ctx.base), []).append(t)
    problems, skips = [], []
    for (repo, base), tasks in groups.items():
        ids = ", ".join(t["id"] for t in tasks)
        if not _origin_configured(repo):
            skips.append(doctor.Check(
                TASK_BRANCH_SYNC_CHECK, "skip",
                f"origin клона {repo} не настроен — кодовые ветки не сверены "
                f"({ids})"))
            continue
        heads, reason = _origin_heads(repo)
        if heads is None:
            skips.append(doctor.Check(
                TASK_BRANCH_SYNC_CHECK, "skip",
                f"origin клона {repo} не ответил — кодовые ветки не сверены "
                f"({ids}): {reason}"))
            continue
        for t in tasks:
            local = _local_branch_head(repo, t["branch"])
            if local is _UNREAD:
                problems.append(f"{t['id']}: ветка {t['branch']} — голова "
                                f"ветки не прочитана")
                continue
            if not local:
                continue
            problem = branch_problem(
                task_id=t["id"], state=t["state"], canary=bool(t["is_canary"]),
                branch=t["branch"], local=local,
                origin=heads.get(t["branch"]),
                ahead=_ahead(repo, base, t["branch"]), live_lease=False)
            if problem:
                problems.append(problem)
    if problems or skips:
        return [doctor.Check(TASK_BRANCH_SYNC_CHECK, "warn", p)
                for p in problems] + skips
    return [doctor.Check(TASK_BRANCH_SYNC_CHECK, "ok",
                         "кодовые ветки незакрытых задач совпадают с origin")]


# --- досылка ссылок документов под --fix ---------------------------------------

def _fix_unsent_open_refs(conn) -> None:
    """`doctor --fix`: досылает в `origin` ссылки документов незакрытых задач
    (SPEC 01M8NKD6GPKEXYKSN6N7GSSGPY, требования 4-6) тем же узлом, что после
    записи документов (`artifact_branch._send`, без force; исход в журнал по
    его правилам), строка `[FIX]` — при любом исходе.

    По задаче: канарейка, живой lease (заново на каждую задачу — цикл мог
    начаться за время досылки предыдущих) и отбор по локальной ссылке, затем
    сверка с фиксацией, затем решение `ref_resend_decision`. Голова, ушедшая
    мимо пульта, не досылается (`[!!]` и запись журнала). Без БД — ничего."""
    if conn is None:
        return
    groups: dict = {}
    for t in doctor.store.all_tasks(conn):
        if t["state"] in fsm.TERMINAL_STATES or t["is_canary"]:
            continue
        repo = doctor.artifact_branch.repo_for_target(t["target"])
        if repo == doctor.artifact_branch._NO_REPO:
            continue
        groups.setdefault(repo, []).append(t)
    for repo, tasks in groups.items():
        if not _origin_configured(repo):
            continue
        remote = None
        for t in tasks:
            task_id = t["id"]
            live = task_id in live_lease_tasks(conn)
            local = "" if live else doctor.artifact_branch._head(task_id, repo)
            if live or not local:
                continue
            if remote is None:
                remote, reason = doctor._origin_artifact_refs(repo)
                if remote is None:
                    print(f"  [FIX] ссылки документов незакрытых задач не "
                          f"досланы: origin не ответил — {reason}")
                    break
            _resend_ref(conn, repo, t, local, remote)


def _resend_ref(conn, repo, t, local: str, remote: dict) -> None:
    task_id = t["id"]
    ref = doctor.artifact_branch.branch_name(task_id)
    drift = doctor.fixation.ref_drift(conn, task_id)
    if drift is not None:
        doctor.fixation.journal_drift(
            conn, task_id, drift, "doctor",
            "досылка ссылки документов в origin не выполнена")
        print(f"  [!!] {task_id}: досылка ссылки документов пропущена — "
              f"{drift.text()}")
        return
    origin = remote.get(ref)
    if origin == local:
        return
    ancestor = bool(origin) and doctor.gitcmd.is_ancestor(origin, local,
                                                         repo=repo)
    decision = ref_resend_decision(canary=bool(t["is_canary"]), local=local,
                                   origin=origin, origin_is_ancestor=ancestor,
                                   live_lease=False)
    if decision != SEND:
        print(f"  [FIX] {task_id}: {ref} не дослана — {decision}")
        return
    ok = doctor.artifact_branch._send(task_id, repo)
    print(f"  [FIX] {task_id}: {ref} {local} "
          f"{'дослана в origin' if ok else 'не дослана в origin — см. журнал задачи'}")
