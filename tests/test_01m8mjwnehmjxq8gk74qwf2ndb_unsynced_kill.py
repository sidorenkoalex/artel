"""`kill` при ссылке документов, не совпадающей с `origin`: задача закрывается без коммита закрытия, журнал называет обе головы, `doctor` предупреждает и досылает без force.

Группа: долгоживущий

Красен до реализации: `kill` при расходящейся ссылке пока отказывает `SystemExit` до смены состояния, у `store.set_state` нет признака расхождения, правил `unsynced_kill_*` и `unsynced_kill_refusal` нет, `doctor` не видит задач, убитых так, — методы о новом поведении красные; методы AC-5 и AC-8 «без признака» держат прежнее поведение и зелёные.

Песочница — настоящий git (`origin_real_git`, `tests/fixtures.py`): пульт —
`root`, его bare-origin — `add_origin()`. Задача артели `TASK` в `in_dev`;
ссылка документов `refs/artifacts/<id>` посеяна коммитом без родителя,
отправлена в `origin` и зафиксирована. «`origin` отклоняет отправку» —
хук `pre-receive` bare-origin, отвергающий запись `refs/artifacts/*`
(один `git push` без повторов); «`origin` не отвечает» — адрес `origin`
на несуществующий локальный путь. Шпион отправок стоит на
`subprocess.run`, которым пульт запускает каждый git.

Число коммитов, на которые локальная ссылка опережает `origin`, и
целевые состояния переходов — из `random`; зерно печатается и входит в
текст провала.
"""
import contextlib
import inspect
import io
import random
import subprocess
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

from orchestrator import (alerts, cleanup, config, doctor, fixation, fsm,
                          fsm_merge_gate, manual_check, snapshot, store)
from orchestrator.doctor import artifact_branches

pytestmark = pytest.mark.size("medium")

TASK = "01UNITKILLUNSYNCD001"
OTHER = "01UNITKILLUNSYNCD002"
REF_PREFIX = "refs/artifacts/"
KILLED_MARK = "state -> killed"
FIXED_MARK = "sha зафиксирован"
SAVED_PHRASE = "локальная ссылка сохранена"
FLAG_NAME = "docs_unsynced"
REJECT_HOOK = ("#!/bin/sh\n"
               "while read old new ref; do\n"
               "  case \"$ref\" in refs/artifacts/*) exit 1;; esac\n"
               "done\n"
               "exit 0\n")


# --- git-наблюдения --------------------------------------------------------


def ref_of(task_id: str = TASK) -> str:
    return REF_PREFIX + task_id


def local_head(sb, task_id: str = TASK) -> str:
    return sb.git("for-each-ref", "--format=%(objectname)",
                  ref_of(task_id)).strip()


def origin_head(sb, task_id: str = TASK) -> str:
    out = sb.git("ls-remote", sb.bare, ref_of(task_id)).split()
    return out[0] if out else ""


def parents(sb, sha: str) -> list:
    return sb.git("rev-list", "--parents", "-n", "1", sha).split()[1:]


def new_commit(sb, parent: str, message: str) -> str:
    tree = sb.git("rev-parse", f"{config.MAIN_BRANCH}^{{tree}}").strip()
    args = ["commit-tree", tree, "-m", message]
    if parent:
        args += ["-p", parent]
    return sb.git(*args).strip()


def move_ref(sb, sha: str, task_id: str = TASK) -> None:
    sb.git("update-ref", ref_of(task_id), sha)


def reject_ref_pushes(sb) -> None:
    hook = Path(sb.bare) / "hooks" / "pre-receive"
    hook.write_text(REJECT_HOOK, encoding="utf-8")
    hook.chmod(0o755)


def accept_ref_pushes(sb) -> None:
    (Path(sb.bare) / "hooks" / "pre-receive").unlink(missing_ok=True)


@contextlib.contextmanager
def git_spy():
    """Аргументы всех git-процессов внутри блока (настоящий git)."""
    calls = []
    real_run = subprocess.run

    def spy(cmd, *args, **kwargs):
        if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "git":
            calls.append([str(a) for a in cmd[1:]])
        return real_run(cmd, *args, **kwargs)

    with mock.patch.object(subprocess, "run", side_effect=spy):
        yield calls


def ref_pushes(calls, task_id: str = TASK) -> list:
    ref = ref_of(task_id)
    return [c for c in calls if "push" in c and any(ref in a for a in c)]


# --- пульт -----------------------------------------------------------------


def task_row(task_id: str = TASK):
    return store.get_task(store.db(), task_id)


def state(task_id: str = TASK) -> str:
    return task_row(task_id)["state"]


def steps(task_id: str = TASK) -> list:
    return list(store.task_steps(store.db(), task_id))


def actions(task_id: str = TASK) -> list:
    return [r["action"] for r in steps(task_id)]


def details(action: str, task_id: str = TASK) -> list:
    return [r["detail"] or "" for r in steps(task_id) if r["action"] == action]


def run_cmd(fn, *args, **kwargs) -> str:
    buf = io.StringIO()
    with redirect_stdout(buf):
        try:
            fn(*args, **kwargs)
        except SystemExit as exc:
            buf.write(f"\nSystemExit: {exc}")
    return buf.getvalue()


def kill() -> str:
    return run_cmd(cleanup.cmd_kill, TASK)


def doctor_fix() -> str:
    """`doctor --fix`: починки; проверки — отдельным `check_artifact_ref_sync`."""
    with mock.patch.object(doctor, "all_checks", lambda conn: []):
        return run_cmd(doctor.cmd_doctor, fix=True)


def problems_about(task_id: str = TASK) -> list:
    return [c.detail for c in doctor.check_artifact_ref_sync(store.db())
            if c.status != "ok" and task_id in (c.detail or "")]


def flag_name() -> str | None:
    """Имя признака расхождения `set_state`: `docs_unsynced`, иначе
    единственный keyword-only параметр со значением по умолчанию `False`."""
    params = inspect.signature(store.set_state).parameters
    if FLAG_NAME in params:
        return FLAG_NAME
    extra = [p.name for p in params.values()
             if p.kind is inspect.Parameter.KEYWORD_ONLY
             and p.default is False]
    return extra[0] if len(extra) == 1 else None


def why(e, text: str) -> str:
    return f"{text} (зерно {e.seed})"


@pytest.fixture(autouse=True)
def no_manual_check():
    """Отметки manual-критериев (SPEC 01M8Y1F3H4E1WSP8RGMMP0NA8V) — не предмет
    стенда: SPEC.md и планки в ссылке документов нет."""
    with mock.patch.object(manual_check, "approve_refuses",
                           return_value=False):
        yield


@pytest.fixture
def env(origin_real_git):
    """Пульт с bare-origin; задача артели `TASK` в `in_dev`, её ссылка документов совпадает с `origin` и зафиксирована."""
    sb = origin_real_git
    sb.add_origin()
    sb.git("push", "-q", "origin", f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
    seed = random.randrange(2 ** 32)
    print(f"зерно: {seed}")
    store.insert_task(store.db(), TASK, "Задача", "in_dev",
                      f"task/{TASK.lower()}-x", config.DEFAULT_TARGET, 25.0)
    head0 = new_commit(sb, "", f"{TASK}: документы {seed}")
    move_ref(sb, head0)
    sb.git("push", "-q", "origin", ref_of(TASK))
    store.record_fixation(store.db(), TASK)
    return SimpleNamespace(sb=sb, seed=seed, rng=random.Random(seed),
                           head0=head0, ref=ref_of(TASK))


def advance_local(e) -> str:
    """Локальная ссылка уходит вперёд `origin` на 1–3 коммита пульта
    (перефиксированы — сдвига мимо пульта нет); `origin` не трогается."""
    head = e.head0
    for i in range(e.rng.randint(1, 3)):
        head = new_commit(e.sb, head, f"{TASK}: правка {i} {e.seed}")
    move_ref(e.sb, head)
    store.record_fixation(store.db(), TASK)
    return head


def diverge(e) -> str:
    """Сценарий AC-1: `origin` отклоняет отправку, локальная ссылка впереди."""
    reject_ref_pushes(e.sb)
    return advance_local(e)


# --- AC-1, AC-2: kill закрывает задачу --------------------------------------


def test_ac1_rejected_push_kill_closes_and_journals_both_heads(env):
    """`origin` отклоняет отправку ссылки — `kill` закрывает задачу, снимает lease и пишет запись журнала с обеими головами после перехода.

    Сценарий: хук `pre-receive` отвергает `refs/artifacts/*`, локальная
    ссылка опережает `origin`; `cleanup.cmd_kill`. Задача `killed`, lease
    снят; запись `KILL_UNSYNCED_JOURNAL_ACTION` несёт полный локальный sha
    и sha в `origin` и стоит после `state -> killed`; локальная голова
    прежняя; вывод без `SystemExit` называет ссылку, обе головы и
    «локальная ссылка сохранена».

    Ловит мутацию: `kill` по-прежнему отказывает при расхождении
    (`_refuse_unsynced_docs` не снят) — задача остаётся в `in_dev`, вывод
    несёт `SystemExit`; либо запись журнала пишется до перехода — она
    стоит раньше `state -> killed`.
    """
    local = diverge(env)

    out = kill()

    assert "SystemExit" not in out, why(env, out)
    assert state() == "killed", why(env, out)
    assert store.lease_row(store.db(), TASK) is None, why(env, out)
    acts = actions()
    assert cleanup.KILL_UNSYNCED_JOURNAL_ACTION in acts, why(env, f"{acts}")
    record = len(acts) - 1 - acts[::-1].index(cleanup.KILL_UNSYNCED_JOURNAL_ACTION)
    assert KILLED_MARK in acts[:record], why(env, f"запись до перехода: {acts}")
    detail = steps()[record]["detail"] or ""
    assert local in detail and env.head0 in detail, why(env, detail)
    assert local_head(env.sb) == local, why(env, "локальная голова сдвинута")
    for part in (env.ref, local, env.head0, SAVED_PHRASE):
        assert part in out, why(env, f"вывод без {part!r}:\n{out}")


@pytest.mark.parametrize("case", ["origin_silent", "absent_in_origin"])
def test_ac2_silent_or_absent_origin_kill_closes(env, case):
    """`origin` не отвечает либо ссылки в нём нет и отправку он отклоняет — `kill` закрывает задачу, деталь журнала называет причину или «в origin: нет».

    Сценарий (а): адрес `origin` указывает на несуществующий локальный
    путь, локальная ссылка впереди — деталь несёт локальный sha и текст
    отказа git (он называет этот путь), sha в `origin` в ней нет.
    Сценарий (б): ссылка удалена из `origin`, хук отклоняет её отправку —
    деталь несёт локальный sha и «в origin: нет». В обоих: `killed`, lease
    снят, локальная голова прежняя.

    Ловит мутацию: неответивший `origin` или отсутствие ссылки в нём
    оставлены отказом `kill` (закрывается только случай «оба sha есть») —
    задача остаётся в `in_dev`; либо деталь вместо причины пишет пустой
    sha в `origin`.
    """
    sb = env.sb
    if case == "origin_silent":
        local = advance_local(env)
        missing = sb.root / ".artel" / f"no-origin-{env.seed}.git"
        sb.git("remote", "set-url", "origin", str(missing))
    else:
        sb.git("push", "-q", "origin", f":{env.ref}")
        reject_ref_pushes(sb)
        local = local_head(sb)

    out = kill()

    assert state() == "killed", why(env, out)
    assert store.lease_row(store.db(), TASK) is None, why(env, out)
    assert local_head(sb) == local, why(env, "локальная голова сдвинута")
    records = details(cleanup.KILL_UNSYNCED_JOURNAL_ACTION)
    assert records, why(env, f"нет записи журнала:\n{out}")
    detail = records[-1]
    assert local in detail, why(env, detail)
    if case == "origin_silent":
        assert missing.name in detail, why(env, f"нет текста отказа git: {detail}")
        assert env.head0 not in detail, why(env, detail)
    else:
        assert "в origin: нет" in detail, why(env, detail)


# --- AC-4, AC-12, AC-15, AC-16: doctor ----------------------------------------


def test_ac4_doctor_warns_then_fix_resends_and_goes_quiet(env):
    """После `kill` с отклонённой отправкой `doctor` предупреждает о задаче; `origin` начал принимать — `doctor --fix` досылает, предупреждение уходит.

    Ловит мутацию: `check_artifact_ref_sync` пропускает `killed` без
    коммита закрытия — `doctor` молчит о неотправленных документах; либо
    `--fix` досылает только коммиты закрытия — голова в `origin` остаётся
    прежней.
    """
    local = diverge(env)
    out = kill()
    assert state() == "killed", why(env, out)

    assert problems_about(), why(env, "doctor молчит о неотправленной ссылке")

    accept_ref_pushes(env.sb)
    fix_out = doctor_fix()

    assert origin_head(env.sb) == local, why(env, fix_out)
    assert problems_about() == [], why(env, fix_out)


def test_ac12_ref_moved_after_kill_not_resent_and_plain_killed_ignored(env):
    """Ссылка, сдвинутая после такого `kill`, не досылается и остаётся в предупреждении; `killed` без записи журнала и коммита закрытия под сверку не попадает.

    Сценарий: сценарий AC-1, затем новый локальный коммит поверх ссылки,
    `origin` начал принимать; рядом — задача `OTHER` в `killed` с
    локальной ссылкой, которой нет в `origin`, без записи
    `KILL_UNSYNCED_JOURNAL_ACTION` и коммита закрытия. После `doctor --fix`
    голова `TASK` в `origin` прежняя, `doctor` о ней предупреждает; ссылки
    `OTHER` в `origin` нет, `doctor` о ней молчит.

    Ловит мутацию: досылка не сверяет локальную голову с опорной точкой из
    журнала — сдвинутая ссылка уезжает в `origin`; либо такие задачи
    отбираются по отсутствию коммита закрытия — `OTHER` досылается и
    предупреждается.
    """
    sb = env.sb
    local = diverge(env)
    out = kill()
    assert state() == "killed", why(env, out)
    moved = new_commit(sb, local, f"{TASK}: после kill {env.seed}")
    move_ref(sb, moved)
    store.insert_task(store.db(), OTHER, "Другая", "killed",
                      f"task/{OTHER.lower()}-x", config.DEFAULT_TARGET, 25.0)
    move_ref(sb, new_commit(sb, "", f"{OTHER}: документы {env.seed}"), OTHER)
    accept_ref_pushes(sb)

    fix_out = doctor_fix()

    assert origin_head(sb) == env.head0, why(env, fix_out)
    assert problems_about(), why(env, "doctor молчит о сдвинутой ссылке")
    assert origin_head(sb, OTHER) == "", why(env, fix_out)
    assert problems_about(OTHER) == [], why(env, f"{problems_about(OTHER)}")


def test_ac15_no_local_ref_kill_closes_and_fix_sends_nothing(env):
    """Локальной ссылки нет, в `origin` есть — `kill` закрывает без коммита закрытия, `doctor --fix` ничего не отправляет, `doctor` предупреждает с `docs --fetch-all`.

    Ловит мутацию: пустая опорная точка разрешает досылку — `--fix` зовёт
    `git push` ссылки; либо случай «локальной ссылки нет» не считается
    расхождением — `kill` отказывает, задача остаётся в `in_dev`.
    """
    sb = env.sb
    sb.git("update-ref", "-d", env.ref)

    out = kill()

    assert state() == "killed", why(env, out)
    assert local_head(sb) == "", why(env, "у задачи появился коммит закрытия")
    assert snapshot.CLOSING_ACTION not in actions(), why(env, out)
    records = details(cleanup.KILL_UNSYNCED_JOURNAL_ACTION)
    assert records and "локально: нет" in records[-1], why(env, f"{records}")

    with git_spy() as calls:
        fix_out = doctor_fix()

    assert ref_pushes(calls) == [], why(env, fix_out)
    assert origin_head(sb) == env.head0, why(env, fix_out)
    problems = problems_about()
    assert problems and any("docs --fetch-all" in p for p in problems), (
        why(env, f"{problems}"))


def test_ac16_fix_does_not_force_over_rewritten_origin(env):
    """Голова в `origin` переписана на коммит вне истории локальной — `doctor --fix` пытается дослать, отправка отклонена, `origin` прежний, предупреждение остаётся.

    Ловит мутацию: досылка с `--force` (или `+` в refspec) — голова в
    `origin` перезаписана локальной.
    """
    sb = env.sb
    diverge(env)
    out = kill()
    assert state() == "killed", why(env, out)
    accept_ref_pushes(sb)
    foreign = new_commit(sb, "", f"{TASK}: чужая голова {env.seed}")
    sb.git("push", "-q", "--force", "origin", f"{foreign}:{env.ref}")

    with git_spy() as calls:
        fix_out = doctor_fix()

    assert ref_pushes(calls), why(env, f"досылка не пыталась:\n{fix_out}")
    assert origin_head(sb) == foreign, why(env, fix_out)
    assert problems_about(), why(env, "doctor молчит о расхождении")


# --- AC-17: подключение правил к командам ---------------------------------------


@pytest.mark.parametrize("case", ["origin_differs", "absent_in_origin",
                                  "no_local", "synced_after_resend"])
def test_ac17_commands_follow_rules(env, case):
    """Во всех состояниях убитой так задачи деталь журнала, строка `doctor` и решение `doctor --fix` о досылке совпадают с выводом правил на том же входе.

    Состояния: (а) sha в `origin` отличается от локального; (б) ссылки в
    `origin` нет; (в) локальной ссылки нет; (г) локальная ссылка совпала с
    `origin` после досылки.

    Ловит мутацию: `check_artifact_ref_sync` пропускает задачу при
    `origin == ""` — строки `doctor` нет, а правило её даёт; либо `kill`
    пишет деталь своим текстом мимо `cleanup.unsynced_kill_detail`; либо
    `--fix` досылает и при совпавшей ссылке.
    """
    sb = env.sb
    if case in ("origin_differs", "synced_after_resend"):
        anchor, origin_at_kill = diverge(env), env.head0
    elif case == "absent_in_origin":
        sb.git("push", "-q", "origin", f":{env.ref}")
        reject_ref_pushes(sb)
        anchor, origin_at_kill = env.head0, ""
    else:
        sb.git("update-ref", "-d", env.ref)
        anchor, origin_at_kill = "", env.head0

    out = kill()

    assert state() == "killed", why(env, out)
    records = details(cleanup.KILL_UNSYNCED_JOURNAL_ACTION)
    assert records, why(env, f"нет записи журнала:\n{out}")
    assert records[-1] == cleanup.unsynced_kill_detail(anchor, origin_at_kill, ""), (
        why(env, records[-1]))
    if case == "synced_after_resend":
        accept_ref_pushes(sb)
        doctor_fix()
    local, origin = local_head(sb), origin_head(sb)
    if case == "synced_after_resend":
        assert local == origin, why(env, "досылка не свела ссылку")

    expected = artifact_branches.unsynced_kill_problem(TASK, env.ref, local, origin)
    assert problems_about() == ([] if expected is None else [expected]), (
        why(env, f"ожидалось {expected!r}"))

    with git_spy() as calls:
        fix_out = doctor_fix()

    resend = artifact_branches.unsynced_kill_resend(anchor, local, origin)
    assert bool(ref_pushes(calls)) == bool(resend), why(env, fix_out)


# --- AC-5: прежнее поведение ---------------------------------------------------


def test_ac5_synced_kill_keeps_passport_and_closing_commit_in_origin(env):
    """Ссылка совпадает с `origin` — `kill` пишет строку паспорта `killed` и коммит закрытия с RETRO, и он есть в `origin`.

    Ловит мутацию: признак расхождения передаётся и при совпадающей
    ссылке — переход идёт без паспорта, коммита закрытия нет.
    """
    sb = env.sb

    out = kill()

    assert "SystemExit" not in out, why(env, out)
    assert state() == "killed", why(env, out)
    head = local_head(sb)
    passport = parents(sb, head)
    assert len(passport) == 1, why(env, f"{passport}")
    assert parents(sb, passport[0]) == [env.head0], why(env, out)
    changed = sb.git("diff", "--name-only", env.head0, passport[0]).split()
    assert changed and all(p.endswith("/PASSPORT.md") for p in changed), (
        why(env, f"{changed}"))
    names = sb.git("ls-tree", "-r", "--name-only", head).split()
    assert any(n.endswith(f"/{TASK}/RETRO.md") for n in names), why(env, f"{names}")
    assert snapshot.CLOSING_ACTION in actions(), why(env, out)
    assert origin_head(sb) == head, why(env, out)


def test_ac5_merge_gate_still_refuses_unsynced_ref(env):
    """Ссылка расходится с `origin` — `approve` на гейте мержа пишет `MERGE_UNSYNCED_JOURNAL_ACTION`, задача остаётся в `merge_gate`.

    Ловит мутацию: снятие отказа `kill` задело общую сверку — гейт мержа
    пропускает расходящуюся ссылку, записи отказа нет.
    """
    store.update_task(store.db(), TASK, state="merge_gate")
    diverge(env)

    out = run_cmd(fsm.cmd_approve, TASK)

    assert fsm_merge_gate.MERGE_UNSYNCED_JOURNAL_ACTION in actions(), why(env, out)
    assert state() == "merge_gate", why(env, out)


# --- AC-6, AC-9, AC-10: переход kill с расхождением -------------------------------


def test_ac6_unsynced_kill_writes_no_passport_and_keeps_fixation(env):
    """После `kill` с расходящейся ссылкой нового коммита паспорта нет, `fixed_sha` прежний, записей «sha зафиксирован» и инцидента целостности не прибавилось.

    Ловит мутацию: `_cmd_kill` не передаёт признак в `set_state` — переход
    пишет коммит паспорта в ссылку и перефиксирует её; либо путь
    расхождения зовёт `fixation.journal_drift` — в журнале запись
    инцидента целостности.
    """
    local = diverge(env)
    fixed_before = task_row()["fixed_sha"]
    fixed_records = len(details(FIXED_MARK))

    out = kill()

    assert state() == "killed", why(env, out)
    assert local_head(env.sb) == local, why(env, "в ссылке новый коммит")
    assert task_row()["fixed_sha"] == fixed_before, why(env, out)
    assert len(details(FIXED_MARK)) == fixed_records, why(env, out)
    assert details(fixation.DOCS_REF_INCIDENT_ACTION) == [], why(env, out)


def test_ac9_unsynced_kill_raises_closing_incident(env):
    """У задачи, убитой с расходящейся ссылкой, поднято открытое incident-оповещение с источником `snapshot.CLOSING_INCIDENT_SOURCE` на target задачи.

    Ловит мутацию: путь расхождения пропускает коммит закрытия молча (без
    `_closing_failed`) — оповещения о незаписанном RETRO нет.
    """
    conn = store.db()
    known = {r["id"] for r in alerts.open_alerts(conn, "incident")}
    diverge(env)

    out = kill()

    assert state() == "killed", why(env, out)
    target = store.task_target(conn, TASK)
    fresh = [r for r in alerts.open_alerts(conn, "incident")
             if r["id"] not in known
             and r["source"] == snapshot.CLOSING_INCIDENT_SOURCE
             and r["target"] == target]
    assert fresh, why(env, f"нет incident-оповещения:\n{out}")


def test_ac10_one_ref_push_per_kill(env):
    """За один `kill` при `origin`, отклоняющем отправку хуком, `git push` ссылки делается ровно один раз.

    Ловит мутацию: путь расхождения досылает ссылку дважды (сверка и
    `send_pending` закрытия) или переход без признака дописывает паспорт и
    отправляет его — отправок две и больше.
    """
    diverge(env)

    with git_spy() as calls:
        out = kill()

    assert state() == "killed", why(env, out)
    assert len(ref_pushes(calls)) == 1, why(env, f"{ref_pushes(calls)}")


# --- AC-8: признак в set_state ------------------------------------------------------


def test_ac8_flag_is_keyword_only_and_off_by_default(env):
    """Признак расхождения `set_state` — только ключевой аргумент со значением по умолчанию «нет»; позиционная передача даёт `TypeError`.

    Ловит мутацию: признак объявлен позиционным (или со значением по
    умолчанию `True`) — вызовы `set_state` без него идут без паспорта.
    """
    name = flag_name()
    assert name, "у set_state нет признака расхождения"
    param = inspect.signature(store.set_state).parameters[name]
    assert param.kind is inspect.Parameter.KEYWORD_ONLY
    assert not param.default

    with pytest.raises(TypeError):
        store.set_state(store.db(), TASK, "killed", "operator", True,
                        expected_state="in_dev")
    assert state() == "in_dev"


@pytest.mark.parametrize("from_state", ["in_dev", "review", "merge_gate"])
def test_ac8_flag_with_other_target_refused_without_side_effects(env, from_state):
    """Признак включён, цель не `killed` — `set_state` бросает исключение с текстом `unsynced_kill_refusal`, состояние, журнал и ссылка не меняются.

    Ловит мутацию: `set_state` проверяет признак только при `killed` —
    переход в другое состояние с признаком идёт без паспорта и
    фиксации, состояние меняется.
    """
    conn = store.db()
    store.update_task(conn, TASK, state=from_state)
    target = env.rng.choice([s for s in fsm.STATES if s != "killed"])
    refusal = store.unsynced_kill_refusal(target, True)
    assert refusal, why(env, f"нет отказа для {target}")
    before = (state(), len(steps()), local_head(env.sb), origin_head(env.sb),
              task_row()["fixed_sha"])

    with pytest.raises(BaseException) as info:
        store.set_state(conn, TASK, target, "operator",
                        expected_state=from_state, **{flag_name(): True})

    assert refusal in str(info.value), why(env, f"{target}: {info.value!r}")
    after = (state(), len(steps()), local_head(env.sb), origin_head(env.sb),
             task_row()["fixed_sha"])
    assert after == before, why(env, target)


@pytest.mark.parametrize("from_state", ["in_dev", "review", "merge_gate"])
def test_ac8_flag_checked_before_moved_head(env, from_state):
    """Голова ссылки сдвинута мимо пульта, признак включён, цель `done` — отказ исключением раньше сверки головы: задача не в `escalated`, записи инцидента нет.

    Ловит мутацию: проверка признака стоит после `_escalate_on_moved_ref`
    — задача уходит в `escalated`, в журнале запись инцидента целостности.
    """
    sb = env.sb
    store.update_task(store.db(), TASK, state=from_state)
    move_ref(sb, new_commit(sb, env.head0, f"{TASK}: мимо пульта {env.seed}"))
    refusal = store.unsynced_kill_refusal("done", True)

    with pytest.raises(BaseException) as info:
        store.set_state(store.db(), TASK, "done", "operator",
                        expected_state=from_state, **{flag_name(): True})

    assert refusal and refusal in str(info.value), why(env, f"{info.value!r}")
    assert state() == from_state, why(env, f"{actions()}")
    assert details(fixation.DOCS_REF_INCIDENT_ACTION) == [], why(env, f"{actions()}")


@pytest.mark.parametrize("from_state", ["in_dev", "review", "merge_gate"])
def test_ac8_without_flag_transition_keeps_passport_and_fixation(env, from_state):
    """Без признака переход из тех же состояний идёт как раньше: коммит паспорта поверх прежней головы, фиксация на новой голове, она же в `origin`.

    Ловит мутацию: признак по умолчанию считается включённым (или ветка
    без паспорта срабатывает без признака) — коммита паспорта нет,
    `fixed_sha` прежний.
    """
    sb = env.sb
    conn = store.db()
    store.update_task(conn, TASK, state=from_state)
    target = env.rng.choice(("escalated", "verifying"))
    before = local_head(sb)
    fixed_records = len(details(FIXED_MARK))

    run_cmd(store.set_state, conn, TASK, target, "fsm",
            expected_state=from_state, detail="переход теста")

    assert state() == target, why(env, target)
    head = local_head(sb)
    assert head != before and parents(sb, head) == [before], why(env, target)
    assert task_row()["fixed_sha"] == head, why(env, target)
    assert len(details(FIXED_MARK)) == fixed_records + 1, why(env, target)
    assert origin_head(sb) == head, why(env, target)


@pytest.mark.parametrize("drift", ["unread", "moved"])
def test_ac8_flag_with_killed_keeps_drift_records(env, drift):
    """Признак включён, цель `killed`, голова ссылки не прочитана или сдвинута мимо пульта — `set_state` пишет ту же запись дрейфа, что без признака.

    Ловит мутацию: признак глушит и ветку дрейфа (`drift is not None`) —
    записи `DOCS_REF_UNREAD_ACTION` / `DOCS_REF_INCIDENT_ACTION` нет.
    """
    sb = env.sb
    if drift == "unread":
        sb.git("update-ref", "-d", env.ref)
        action = fixation.DOCS_REF_UNREAD_ACTION
    else:
        move_ref(sb, new_commit(sb, env.head0, f"{TASK}: мимо пульта {env.seed}"))
        action = fixation.DOCS_REF_INCIDENT_ACTION
    name = flag_name()
    assert name, "у set_state нет признака расхождения"

    out = run_cmd(store.set_state, store.db(), TASK, "killed", "operator",
                  expected_state="in_dev", **{name: True})

    assert state() == "killed", why(env, out)
    assert details(action), why(env, f"{actions()}")
