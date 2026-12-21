"""Подключения пересмотра к командам на временной БД.

Группа: разовый
Красен до реализации: публичная проекция сохранённых фактов ещё отсутствует.
"""

import sqlite3
from unittest import mock

import pytest

from orchestrator import config, fsm, runner, store


def prepare_reviews(sb):
    """Принять три вердикта штатным advance, не записывая новую схему БД."""
    sb.tdir.mkdir(parents=True, exist_ok=True)
    (sb.tdir / "SPEC.md").write_text(
        f"---\ntask: {sb.TASK}\ntype: spec\nauthor_role: analyst\n"
        "status: approved\nschema_version: 1\n---\n# SPEC\n")
    sb.write_plan_ready()
    for iteration in (1, 2, 3):
        sb.set_state("review")
        (sb.tdir / "REVIEW.md").write_text(
            f"---\ntask: {sb.TASK}\ntype: review\nauthor_role: reviewer\n"
            f"status: approved\niteration: {iteration}\nschema_version: 1\n---\n"
            "# REVIEW\n\n## Соответствие SPEC\n\n## Замечания\n\n"
            "## Вердикт\n\n## Проверено исполнением\n"
            "Проверен временный пример.\n")
        sb.capture(fsm.cmd_advance, sb.TASK)


def read_saved(task):
    """Новое соединение наблюдает только сохранённый результат."""
    with sqlite3.connect(config.DB) as conn:
        conn.row_factory = sqlite3.Row
        result = store.review_checkpoint_facts(conn, task)
        row = dict(store.get_task(conn, task))
    return result, row


@pytest.mark.parametrize("state,reason", [
    ("verifying", "нужна правка CI"),
    ("merge_gate", "нужна правка перед слиянием"),
])
def test_ac5_reject_saves_checkpoint_before_any_run(light_transition, state, reason):
    """Каждый самостоятельный reject сразу сохраняет возврат и блокировку.

    Ловит мутацию: защита есть в run, но reject оставляет in_dev без пересмотра.
    """
    assert hasattr(store, "review_checkpoint_facts"), "точки чтения ещё нет"
    from orchestrator import review_checkpoint as rule

    sb = light_transition
    prepare_reviews(sb)
    before, row = read_saved(sb.TASK)
    assert before["history"]["count"] == 3
    assert row["reviewed_iter"] == 3
    sb.set_state(state)
    before, row = read_saved(sb.TASK)
    facts = dict(before, code_sha="a" * 40, spec_sha="b" * 40, docs_sha="c" * 40,
                 blockers=[], answer=None, escalated_from=None, return_reason=None,
                 basis_current=True, spent_usd=row["spent_usd"], budget_usd=row["budget_usd"])
    expected = rule.decide(facts, dict(kind="reject", reason=reason))
    assert expected["review_required"] is True
    with mock.patch.object(runner, "spawn_agent") as spawn:
        sb.capture(fsm.cmd_reject, sb.TASK, reason)
        saved, after = read_saved(sb.TASK)
    assert saved["state"] == "escalated"
    assert saved["checkpoint"]["id"]
    assert reason in saved["checkpoint"]["reason"]
    assert saved["history"] == before["history"]
    for field in ("review_iters", "accept_rejects", "reviewed_iter", "spent_usd"):
        assert after[field] == row[field]
    assert spawn.call_count == 0
    reread, _ = read_saved(sb.TASK)
    assert reread["checkpoint"] == saved["checkpoint"]

# Дополнение Оператора по ANSWER-5. Прежние два сценария выше неизменны.
import contextlib
import io
import sys
from pathlib import Path

from orchestrator import answer, artel, artifact_branch, auto, catalog, fsm_merge_gate, watch
from tests import test_invariants as fixtures


@pytest.fixture
def cycle():
    """Временные БД и документы с перехватом git, CI, слияния и генерации карты."""
    env = fixtures.FsmTest()
    try:
        env.setUp()
        env.write_spec("ready")
        env.write_plan("ready")
        env.set_ci(fixtures.GREEN_CI)
        env.set_state("review", budget_usd=50)
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(
                runner, "spawn_agent", side_effect=AssertionError("реальная выдача запрещена")))
            env.versions = fake_sources(env, stack)
            yield env
    finally:
        env.doCleanups()


def verdict(env, number, status="approved"):
    env.set_state("review")
    env.write_review(status, number)
    if status == "escalate":
        doc = env.tdir / "REVIEW.md"
        doc.write_text(doc.read_text().replace("iteration:", "question: Как исправлять?\niteration:"), encoding="utf-8")
    return env.capture(fsm.cmd_advance, env.TASK)


def accepted(env, count=3):
    for number in range(1, count + 1):
        verdict(env, number)


def approve_to_end(env):
    # В песочнице файл карты живёт во временном ROOT. Git не обращается к сети.
    with mock.patch.object(artifact_branch, "ls_tree",
                           return_value=[f"tasks/{env.TASK}/SPEC.md"]):
        return env.capture(fsm.cmd_approve, env.TASK)


def fake_sources(env, stack):
    """Два независимых указателя версий, рабочие документы и публикация только в tmp."""
    from orchestrator import gitcmd, workspace
    versions = dict(code="a" * 40, docs="b" * 40)
    ls_files = gitcmd.ls_tree_files

    def ls(rev, rel, **kw):
        if rel == ".":
            return []
        return ls_files(rev, rel, **kw)

    # Моделируем только слой Git. Настоящие commit_files, подготовка,
    # проверка родителя, публикация и запись результата в БД выполняются.
    import subprocess
    original_repo = gitcmd.in_repo
    original_show = gitcmd.show
    passport = artifact_branch.PASSPORT_REL_TMPL.format(task_id=env.TASK)
    initial = versions["docs"]
    objects = {initial: (None, {passport: "# PASSPORT\n"})}

    def write(repo, files, message, *args, parent=None, **kwargs):
        if parent not in objects:
            raise AssertionError("неизвестный родитель")
        sha = f"{int(initial, 16) + len(objects):040x}"
        objects[sha] = (parent, dict(files))
        return sha

    def show(rev, rel, **kw):
        if rel == passport and rev in objects:
            while rev is not None:
                parent, files = objects[rev]
                if rel in files:
                    return files[rel], None
                rev = parent
            return None, "нет паспорта"
        return original_show(rev, rel, **kw)

    def git(repo, *args, **kw):
        def response(text="", rc=0):
            return subprocess.CompletedProcess(args, rc, text, "")

        if args[:5] == ("diff-tree", "--no-commit-id", "--name-status", "-r", "--no-renames"):
            def tree(sha):
                changes = []
                while sha is not None:
                    sha, files = objects[sha]
                    changes.append(files)
                return {k: v for files in reversed(changes) for k, v in files.items()}

            if len(args) != 7 or any(sha not in objects for sha in args[5:]):
                return response(rc=1)
            old, new = map(tree, args[5:])
            lines = []
            for key in sorted(old.keys() | new.keys()):
                if key not in old or key not in new or old[key] != new[key]:
                    status = "A" if key not in old else "D" if key not in new else "M"
                    lines.append(f"{status}\t{key}\n")
            return response("".join(lines))
        if args[:4] == ("rev-list", "--parents", "-n", "1") and args[4] in objects:
            return response(args[4] + " " + objects[args[4]][0])
        if args[:2] == ("rev-parse", "--verify") and args[2].endswith("^"):
            child = args[2][:-1]
            if child in objects:
                return response(objects[child][0])
        if args[:2] == ("update-ref", artifact_branch.branch_name(env.TASK)):
            child, parent = args[2:]
            if parent != versions["docs"] or child not in objects or objects[child][0] != parent:
                return response(rc=1)
            for key, text in objects[child][1].items():
                (env.tdir / Path(key).name).write_text(text, encoding="utf-8")
            versions["docs"] = child
            return response()
        return original_repo(repo, *args, **kw)

    stack.enter_context(mock.patch.object(gitcmd, "in_repo", git))
    stack.enter_context(mock.patch.object(gitcmd, "show", show))
    stack.enter_context(mock.patch.object(artifact_branch, "task_repo", return_value=config.ROOT))
    stack.enter_context(mock.patch.object(artifact_branch, "write_commit", write))
    stack.enter_context(mock.patch.object(artifact_branch, "_send", return_value=None))
    stack.enter_context(mock.patch.object(gitcmd, "ls_tree_files", ls))
    stack.enter_context(mock.patch.object(gitcmd, "branch_head_sha",
                                          side_effect=lambda branch, **k: versions[
                                              "docs" if branch.startswith("refs/artifacts/") else "code"]))
    stack.enter_context(mock.patch.object(artifact_branch, "ref_head",
                                          side_effect=lambda *a: versions["docs"]))
    stack.enter_context(mock.patch.object(workspace, "on_task_branch", return_value=None))
    from orchestrator.advance_gates.tests_writing import SPEC_GATE_PASSED_DETAIL
    with contextlib.closing(store.db()) as conn:
        store.journal(conn, env.TASK, "fsm", "state -> tests_writing", SPEC_GATE_PASSED_DETAIL)
        store.record_fixation(conn, env.TASK)
        versions["spec"] = versions["docs"]
        assert "артефакты=" + versions["spec"] in store.task_steps(conn, env.TASK)[-1]["detail"]
    return versions


@pytest.fixture(name="light_transition")
def local_versions(light_transition):
    """Те же входы Git для обоих возвратов AC-5."""
    with contextlib.ExitStack() as stack:
        light_transition.tdir.mkdir(parents=True, exist_ok=True)
        light_transition.versions = fake_sources(light_transition, stack)
        yield light_transition


def facts_for(env):
    """Декларированные факты из БД и известные входы стенда."""
    saved, row = read_saved(env.TASK)
    basis = saved["checkpoint"] or {}
    return dict(saved, code_sha=env.versions["code"], docs_sha=env.versions["docs"],
                spec_sha=env.versions["spec"], answer=None,
                basis_current=True, blockers=[], escalated_from=row["escalated_from"],
                return_reason=basis.get("reason"), spent_usd=row["spent_usd"],
                budget_usd=row["budget_usd"])


def reject_at(env, state):
    env.set_state(state)
    return env.capture(fsm.cmd_reject, env.TASK, "возврат из " + state)


def open_gate(env, state="verifying"):
    accepted(env)
    reject_at(env, state)
    return facts_for(env)


def outcome(fn, *args):
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream):
        try:
            fn(*args)
        except SystemExit as error:
            print(error)
    return stream.getvalue()


@pytest.mark.parametrize("count", [1, 2])
def test_ac1_before_return(cycle, count):
    """Обычный возврат до третьего вердикта не требует пересмотра.

    Ловит мутацию: возврат после второго approved уже блокирует разработку.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    accepted(cycle, count)
    reject_at(cycle, "verifying")
    saved = facts_for(cycle)
    assert saved["history"]["count"] == count
    assert saved["checkpoint"] is None
    assert saved["state"] == "in_dev"


def test_ac2_positive_route(cycle):
    """После двух возвратов третий approved разрешает завершение.

    Ловит мутацию: пересмотр по одному порогу блокирует одобрение приёмки.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import review_checkpoint as rule
    for number in (1, 2):
        verdict(cycle, number)
        reject_at(cycle, "verifying")
        assert cycle.state() == "in_dev"
    verdict(cycle, 3)
    before = facts_for(cycle)
    expected = rule.decide(before, dict(kind="approve"))
    assert before["history"]["count"] == 3
    assert before["state"] == "acceptance"
    assert expected["allow"] is True and expected["review_required"] is False
    cycle.capture(fsm.cmd_approve, cycle.TASK)
    assert cycle.state() == "merge_gate"
    assert facts_for(cycle)["checkpoint"] is None
    approve_to_end(cycle)
    assert cycle.state() == "done"
    assert "merge" in cycle.git_spy.git_subcommands()


@pytest.mark.parametrize("prior", [0, config.LIMIT_ACCEPT_REJECTS])
def test_ac3_accepted_then_rejected(cycle, prior):
    """Даже при сработавшем лимите приёмки причина пересмотра сохраняется.

    Ловит мутацию: возврат при нуле замечаний оставляет разработку доступной.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import review_checkpoint as rule
    accepted(cycle)
    cycle.set_state("acceptance", accept_rejects=prior)
    before = facts_for(cycle)
    expected = rule.decide(before, dict(kind="reject", reason="возврат из acceptance"))
    assert expected["review_required"] is True
    reject_at(cycle, "acceptance")
    saved = facts_for(cycle)
    assert saved["state"] == "escalated"
    assert "возврат из acceptance" in saved["checkpoint"]["reason"]
    assert saved["review_iters"] == 0
    assert saved["accept_rejects"] == min(prior + 1, config.LIMIT_ACCEPT_REJECTS)
    assert saved["history"] == before["history"]


@pytest.mark.parametrize("status", ["changes_requested", "escalate"])
def test_ac4_other_verdict(cycle, status):
    """Третий иной вердикт наблюдается вместе с замечанием или вопросом.

    Ловит мутацию: при вопросе исчезает исходное основание эскалации.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import review_checkpoint as rule
    accepted(cycle, 2)
    cycle.set_state("review")
    before = facts_for(cycle)
    verdict(cycle, 3, status)
    saved = facts_for(cycle)
    event = saved["history"]["events"][-1]
    assert saved["history"]["count"] == 3
    assert (event["iteration"], event["status"]) == (3, status)
    assert saved["state"] == "escalated"
    if status == "changes_requested":
        assert rule.decide(before, event)["review_required"] is True
        assert saved["checkpoint"]["id"]
        assert saved["review_iters"] == 1
    else:
        assert "Как исправлять" in event["question"]
        assert cycle.task_row()["answer_baseline"] is not None
        outcome(fsm.cmd_approve, cycle.TASK, cycle.versions["docs"])
        assert cycle.state() == "escalated"
        assert facts_for(cycle)["attempt"] is None


@pytest.mark.parametrize("state", ["merge_gate", "verifying"])
def test_ac5_reject_effects(cycle, state):
    """Вход reject не расходует шаг, не занимает зону и не пишет лишний вердикт.

    Ловит мутацию: именно reject берёт зону до открытия гейта.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import review_checkpoint as rule, zone_lock
    accepted(cycle)
    cycle.set_state(state)
    before = facts_for(cycle)
    event = dict(kind="reject", reason="возврат из " + state)
    expected = rule.decide(before, event)
    assert expected["review_required"] is True and expected["allow"] is False
    with mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim) as claim, \
            mock.patch.object(runner, "spawn_agent") as spawn:
        reject_at(cycle, state)
        after = facts_for(cycle)
    assert claim.call_count == spawn.call_count == 0
    assert after["state"] == "escalated"
    assert event["reason"] in after["checkpoint"]["reason"]
    assert after["checkpoint"]["id"] == facts_for(cycle)["checkpoint"]["id"]
    for field in ("spent_usd", "review_iters", "accept_rejects", "history"):
        assert before[field] == after[field]


def test_ac6_fresh_only(cycle):
    """Учитывается принятый номер, включая разрыв, только после проверок.

    Ловит мутацию: до проверки формата записан седьмой вердикт.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import review_checkpoint as rule
    verdict(cycle, 1)
    h1 = facts_for(cycle)["history"]
    assert h1["count"] == h1["last_iteration"] == 1
    cycle.set_state("review")
    cycle.write_review("approved", 7)
    path = cycle.tdir / "REVIEW.md"
    path.write_text(path.read_text().split("## Вердикт")[0], encoding="utf-8")
    cycle.capture(fsm.cmd_advance, cycle.TASK)
    assert cycle.state() == "review"
    assert facts_for(cycle)["history"] == h1
    assert cycle.task_row()["reviewed_iter"] == 1
    verdict(cycle, 7)
    h2 = facts_for(cycle)["history"]
    assert [v["iteration"] for v in h2["events"]] == [1, 7]
    assert h2["count"] == 2 and h2["last_iteration"] == 7
    assert h2["incomplete"] is False
    expected = rule.record(h1, h2["events"][-1])
    for field in ("count", "last_iteration", "incomplete", "possible_count", "events"):
        assert h2[field] == expected[field]
    for stale in (7, 1):
        verdict(cycle, stale)
        assert facts_for(cycle)["history"] == h2
        assert cycle.task_row()["reviewed_iter"] == 7


def test_ac6_query_is_read_only(cycle):
    """Публичное чтение оставляет транзакцию и неподтверждённые записи владельцу.

    Ловит мутацию: проекция подтверждает чужую транзакцию.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    with contextlib.closing(sqlite3.connect(config.DB)) as db:
        db.row_factory = sqlite3.Row
        db.execute("CREATE TEMP TABLE sentinel(value INTEGER)")
        db.execute("INSERT INTO sentinel VALUES (7)")
        changes = db.total_changes
        db.execute("PRAGMA query_only=ON")
        saved = store.review_checkpoint_facts(db, cycle.TASK)
        assert saved["history"]["count"] == 0
        assert saved["checkpoint"] is None and saved["attempt"] is None
        assert db.in_transaction and db.total_changes == changes
        assert db.execute("SELECT value FROM sentinel").fetchone()[0] == 7


@pytest.mark.parametrize("command,state,role", [
    ("run", "in_dev", "developer"), ("resume", "in_dev", "developer"),
    ("run", "review", "reviewer"), ("auto", "in_dev", "developer"),
    ("approve", "escalated", "developer"), ("advance", "escalated", "developer"),
    ("advance", "verifying", "reviewer"),
])
def test_ac7_held_commands(cycle, command, state, role):
    """Блокировка переживает новый сеанс, подготовленную ветку и повторный вход.

    Ловит мутацию: ожидание в auto или повторный вход позволяют запустить роль.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import review_checkpoint as rule, zone_lock
    opened = open_gate(cycle)
    assert opened["checkpoint"]["id"]
    cycle.set_state(state)
    if command == "resume":
        cycle.write_review("approved", 4)
    before = facts_for(cycle)
    if state == "verifying":
        expected = rule.decide(before, dict(kind="advance"))
    elif state == "review":
        expected = rule.decide(before, dict(kind="run", role=role))
    else:
        expected = rule.launch_decision(before, role)
    assert expected["allow"] is False and expected["review_required"] is True
    with mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim) as claim, \
            mock.patch.object(runner, "spawn_agent", side_effect=AssertionError("выдача")) as spawn:
        if command == "auto":
            cycle.write_plan("draft")
            output = auto_output(cycle)
        elif command == "approve":
            output = outcome(fsm.cmd_approve, cycle.TASK, cycle.versions["docs"], "session-B")
        elif command == "advance":
            output = outcome(fsm.cmd_advance, cycle.TASK, "session-B")
        else:
            output = outcome(runner.cmd_run, cycle.TASK, "session-B")
    assert claim.call_count == spawn.call_count == 0
    after = facts_for(cycle)
    for key in ("checkpoint", "history", "spent_usd", "attempt", "state"):
        assert after[key] == before[key]
    if command in ("run", "resume", "auto", "approve"):
        assert "пересмотр" in output.lower() or opened["checkpoint"]["id"] in output
    if command == "auto":
        assert "artel.py kill " not in output and "artel.py budget " not in output


def operator_text(saved, action="review_once", amount=5):
    cp = saved["checkpoint"]
    history = saved["history"]
    return f"""### Основание
task_id={saved['task_id']} checkpoint_id={cp['id']} count={history['count']} last_iteration={history['last_iteration']} incomplete=false
code_sha={cp['code_sha']} spec_sha={cp['spec_sha']} docs_sha={cp['docs_sha']}
Причина — {cp['reason']}.
### Динамика
Ревью 1, 2, 3 approved. На стенде три шага по $0. Две приёмки не проводились, после третьего вердикта произошёл возврат.
Итого ${saved['spent_usd']}, остаток ${saved['budget_usd'] - saved['spent_usd']}. Повторных и закрытых замечаний нет.
### Диагноз
При возврате потеряна причина. Пример — отказ без причины после перезапуска.
Гипотеза — разрыв записи. Остальные ветви не проверены. Сбоя среды и новых пожеланий нет.
### Варианты
Точечная правка — ${amount}, риск пропуска ветви, Оператор, причина сохранена.
Пересмотр решения — $8, риск задержки, Оператор, согласован новый подход.
Разделение неприменимо, одна запись в одном переходе.
Пауза — $0, риск задержки, Оператор, нет запусков.
### Матрица неослабления
| Что меняется | Прежнее свойство | Сохранение | Проверка | Решение |
|---|---|---|---|---|
| Запись причины | Лимит возвратов | Да | Повтор отказа | Сохранить |
### Рекомендация
Одна правка до ${amount} для локальной причины. Остановка при новом возврате.
### Решение Оператора
action={action} limit_usd={amount} checkpoint_id={cp['id']}
Выбираю {action} для восстановления причины возврата в пределах указанной суммы."""


def submit(env, text):
    path = env.tdir.parent / "decision.txt"
    path.write_text(text, encoding="utf-8")
    env.capture(answer.cmd_answer, env.TASK, str(path))
    return env.versions["docs"]


def approve_once(env, checkpoint_id, sha):
    # Реальный разбор команды. Временный ROOT не является git-worktree.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp, mock.patch.object(config, "ROOT", Path(tmp)), \
            mock.patch.object(sys, "argv", ["artel.py", "approve", env.TASK,
                                            sha, "--review-once", checkpoint_id]):
        return outcome(artel.main)


@pytest.mark.parametrize("bad", ["matrix", "decision", "id", "task", "code", "spec",
                                 "stale", "prefix", "shift", "plain", "forged", "pause", "split", "redesign"])
def test_ac8_no_implicit_permission(cycle, bad):
    """Ни ложное основание, ни рекомендация, ни ответ без команды не дают права.

    Ловит мутацию: согласование верит тексту роли или игнорирует версию.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    saved = open_gate(cycle)
    cp = saved["checkpoint"]
    text = operator_text(saved, bad if bad in ("pause", "split", "redesign") else "review_once")
    if bad == "matrix":
        text = text.split("### Матрица")[0] + "### Рекомендация" + text.split("### Рекомендация")[1]
    if bad == "decision":
        text = text.split("### Решение Оператора")[0]
    if bad in ("code", "spec"):
        key = bad + "_sha="
        text = text.replace(key + cp[bad + "_sha"], key + "e" * 40)
    if bad == "task":
        text = text.replace(cycle.TASK, "01J00000000000000000000001")
    if bad == "forged":
        cycle.write_answer(1)
        path = cycle.tdir / "ANSWER-1.md"
        path.write_text(path.read_text().replace("OK", text))
        sha = cycle.versions["docs"]
    else:
        sha = submit(cycle, text)
    assert facts_for(cycle)["attempt"] is None
    if bad == "shift":
        cycle.versions["code"] = "e" * 40
    if bad == "prefix":
        sha = sha[:12]
    if bad == "plain":
        outcome(fsm.cmd_approve, cycle.TASK, sha)
    else:
        approve_once(cycle, cp["id"] + ("-other" if bad == "id" else ""),
                     saved["docs_sha"] if bad == "stale" else sha)
    after = facts_for(cycle)
    assert after["attempt"] is None
    assert after["state"] != "in_dev"
    assert after["spent_usd"] == saved["spent_usd"]
    assert after["budget_usd"] == saved["budget_usd"]


def authorize_one(env, saved, amount=5):
    text = operator_text(saved, amount=amount)
    sha = submit(env, text)
    key = saved["checkpoint"]["id"]
    return sha, approve_once(env, key, sha)


def test_ac9_real_authorization(cycle):
    """Полный операторский ответ и явная команда выдают одну попытку.

    Ловит мутацию: повтор команды возобновляет уже выданное разрешение.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import review_checkpoint as rule, zone_lock
    saved = open_gate(cycle)
    key = saved["checkpoint"]["id"]
    text = operator_text(saved)
    sha = submit(cycle, text)
    answered = facts_for(cycle)
    assert sha != saved["docs_sha"]
    assert answered["attempt"] is None and answered["state"] == "escalated"
    request = dict(task_id=cycle.TASK, review_once=key, docs_sha=sha, actor="operator")
    source = dict(actor="operator", before_sha=saved["docs_sha"], after_sha=sha)
    assert rule.authorize(dict(answered, answer=source), text, request)["allow"] is True
    with mock.patch.object(runner, "spawn_agent") as spawn, \
            mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim) as claim:
        result = approve_once(cycle, key, sha)
        granted = facts_for(cycle)
        assert granted["state"] == "in_dev", result
        assert granted["checkpoint"] is None
        assert granted["attempt"]["checkpoint_id"] == key
        assert granted["attempt"]["limit_usd"] == 5
        assert granted["attempt"]["stage"] == "developer"
        assert granted["attempt"]["started"] is False
        approve_once(cycle, key, sha)
        reread = facts_for(cycle)
        assert reread["attempt"] == granted["attempt"]
        assert reread["spent_usd"] == saved["spent_usd"]
        assert spawn.call_count == claim.call_count == 0


def auto_output(cycle):
    import signal
    previous = signal.getsignal(signal.SIGTERM)
    try:
        return outcome(auto.cmd_auto, cycle.TASK, "session-B", True)
    finally:
        signal.signal(signal.SIGTERM, previous)


def run_cli(args):
    from types import SimpleNamespace
    isolated = SimpleNamespace(**dict(vars(config), ROOT=config.DB.parent.parent))
    # Среда временного терминала. Настоящие окружение и процессы не меняются.
    terminal = SimpleNamespace(**dict(vars(artel.os), environ={"HOME": str(isolated.ROOT)}))
    with (mock.patch.object(artel, "config", isolated),
          mock.patch.object(artel, "os", terminal),
          mock.patch.object(sys, "argv", ["artel.py", *args])):
        return outcome(artel.main)


@pytest.mark.parametrize("entry", ["attach", "background", "wait", "prepared"])
def test_ac7_continuations(cycle, entry):
    """Ожидание и ранее подготовленный запуск сверяются с живым состоянием.

    Ловит мутацию: роль выдаётся по старому решению после появления пересмотра.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import session, role_prompt, zone_lock
    from tests.sandbox import patch_sleep
    accepted(cycle, 2)
    cycle.set_state("in_dev")
    cycle.write_plan("draft")
    before = cycle.task_row()["spent_usd"]
    checkpoints = []

    def interrupt():
        cycle.set_state("review")
        cycle.write_review("approved", 3)
        with contextlib.closing(store.db()) as conn:
            holder = store.lease_row(conn, cycle.TASK)
            sid = holder["session_id"] if holder else "session-B"
        fsm.cmd_advance(cycle.TASK, sid)
        assert cycle.state() == "acceptance"
        cycle.set_state("verifying")
        fsm.cmd_reject(cycle.TASK, "возврат из verifying", sid)
        cp = facts_for(cycle)["checkpoint"]
        assert cp is not None
        checkpoints.append(cp["id"])
        cycle.set_state("in_dev")
        cycle.write_review("approved", 4)

    with mock.patch.object(runner, "spawn_agent", side_effect=AssertionError("выдача")) as issued:
        if entry == "prepared":
            build = role_prompt.mission_brief_package

            def prepare(*args, **kw):
                package = build(*args, **kw)
                if not checkpoints:
                    interrupt()
                return package

            with mock.patch.object(role_prompt, "mission_brief_package", prepare):
                output = outcome(runner.cmd_run, cycle.TASK, "session-B")
        elif entry == "wait":
            conflict = "T9910"
            zone = "orchestrator/sample.py"
            cycle.set_state("in_dev", zones=zone)
            boundary = []
            with contextlib.closing(store.db()) as db:
                store.insert_task(db, conflict, "Занято", "in_dev", "task/other", "artel", 50)
                store.update_task(db, conflict, zones=zone)
                store.journal(db, conflict, "developer", "agent run started", "")

                def released(*args):
                    if not checkpoints:
                        assert store.get_task(db, conflict)["state"] == "in_dev"
                        waiting = zone_lock.wait_enter_action(zone, conflict, "in_dev")
                        assert any(r["action"] == waiting for r in store.task_steps(db, cycle.TASK))
                        interrupt()
                        boundary.append(store.task_steps(db, cycle.TASK)[-1]["id"])
                        db.execute("UPDATE tasks SET state='done' WHERE id=?", (conflict,))
                        db.commit()

                with patch_sleep(auto, released):
                    output = auto_output(cycle)
                assert boundary and store.get_task(db, conflict)["state"] == "done"
                assert not any(r["action"] == zone_lock.CLAIM_ACTION and r["id"] > boundary[0]
                               for r in store.task_steps(db, cycle.TASK))
                assert "artel.py kill " not in output and "artel.py budget " not in output
        else:
            args = ["run", cycle.TASK, "--attach"]
            if entry == "background":
                with contextlib.closing(store.db()) as db:
                    obs = store.register_observation(db, "artel", "codex", "fixture",
                                                     session.resolve_session_id(None), [cycle.TASK])
                    assert store.touch_observation(db, obs)
                with mock.patch.object(artel.subprocess, "Popen") as process:
                    process.return_value.pid = 123456
                    launched = run_cli(["run", cycle.TASK, "--observation", obs])
                    assert process.called, launched
                    command = process.call_args.args[0]
                    args = command[command.index("run"):]
            interrupt()
            with mock.patch.object(artel.subprocess, "Popen",
                                   side_effect=AssertionError("повторный процесс")):
                output = run_cli(args)
        assert not issued.called
    assert len(checkpoints) == 1
    assert "пересмотр" in output.lower() or checkpoints[0] in output
    final = facts_for(cycle)
    assert final["checkpoint"]["id"] == checkpoints[0] and final["attempt"] is None
    assert final["spent_usd"] == before


def test_ac7_adjacent_task(cycle):
    """Чужой пересмотр не отнимает возможность начать обычный шаг.

    Ловит мутацию: при любом открытом пересмотре запрещается выдача всем задачам.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    initial = open_gate(cycle)
    neighbor = "01J00000000000000000000002"
    with contextlib.closing(store.db()) as db:
        store.insert_task(db, neighbor, "Соседняя", "in_dev", "task/neighbor", "artel", 50)
    other = cycle.tdir.parent / neighbor
    other.mkdir()
    for name in ("SPEC.md", "PLAN.md"):
        (other / name).write_text((cycle.tdir / name).read_text().replace(cycle.TASK, neighbor))
    with mock.patch.object(runner, "spawn_agent", side_effect=SystemExit("выдача соседу")) as spawn:
        output = outcome(runner.cmd_run, neighbor, "session-B")
        assert spawn.called and "выдача соседу" in output, output
    assert facts_for(cycle) == initial


def test_ac9_two_operators(cycle):
    """Два независимых сеанса одновременно используют одно основание.

    Ловит мутацию: оба согласования проходят после чтения одного пересмотра.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    saved = open_gate(cycle)
    key = saved["checkpoint"]["id"]
    sha = submit(cycle, operator_text(saved))
    from threading import local
    from orchestrator import lease, session
    from types import SimpleNamespace
    isolated = SimpleNamespace(**dict(vars(config), ROOT=config.DB.parent.parent))
    identity = local()
    barrier = Barrier(2, timeout=8)
    seen = set()

    def resolve(session_id=None):
        seen.add(identity.sid)
        return session_id or identity.sid

    def worker(sid):
        identity.sid = sid
        barrier.wait()
        try:
            artel.main()
        except SystemExit as err:
            return str(err)
        return "finished"

    # Одинаковая команда для двух сеансов. Ни один поток не меняет argv.
    argv = ["artel.py", "approve", cycle.TASK, sha, "--review-once", key]
    with (mock.patch.object(artel, "config", isolated),
          mock.patch.object(sys, "argv", argv),
          mock.patch.object(session, "resolve_session_id", resolve),
          mock.patch.object(lease, "resolve_session_id", resolve),
          mock.patch.object(runner, "spawn_agent", side_effect=AssertionError("автозапуск")),
          ThreadPoolExecutor(max_workers=2) as pool):
        jobs = [pool.submit(worker, sid) for sid in ("op-A", "op-B")]
        results = [job.result(timeout=15) for job in jobs]
    assert seen == {"op-A", "op-B"}
    row = facts_for(cycle)
    assert row["state"] == "in_dev", results
    assert row["attempt"]["checkpoint_id"] == key
    assert row["attempt"]["started"] is False
    steps = store.task_steps(store.db(), cycle.TASK)
    assert sum(step["action"] == "state -> in_dev" for step in steps) == 1
    assert row["spent_usd"] == saved["spent_usd"]


def fake_step(cost, rc=0):
    import json
    data = dict(type="result", result="готово", total_cost_usd=cost)
    return fixtures.FakeProc([json.dumps(data) + "\n"], rc)


@pytest.mark.parametrize("status,returned", [
    ("changes_requested", False), ("approved", True), ("approved", False),
])
def test_ac10_one_attempt_to_fourth(cycle, status, returned):
    """Одна доработка с техническим повтором передаёт право одному ревью.

    Ловит мутацию: повтор теряет списание или четвёртый возврат использует старое право.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from tests.sandbox import patch_retry_pause
    from orchestrator import zone_lock
    initial = open_gate(cycle)
    previous = initial["checkpoint"]["id"]
    sha, response = authorize_one(cycle, initial)
    assert cycle.state() == "in_dev", response
    permit = facts_for(cycle)["attempt"]
    with mock.patch.object(zone_lock, "claim", return_value=("занято", False)) as occupied, \
            mock.patch.object(runner, "spawn_agent") as unused:
        outcome(runner.cmd_run, cycle.TASK)
    assert occupied.called and not unused.called
    assert facts_for(cycle)["attempt"] == permit
    with mock.patch.object(runner, "spawn_agent", side_effect=[
            fake_step(0.5, 1), fake_step(1.5), fake_step(0.5)]) as issued, \
            fixtures.patch_sleep(runner, lambda _: None), patch_retry_pause([]):
        outcome(runner.cmd_run, cycle.TASK, "dev-A")
        assert issued.call_count == 2
        assert cycle.task_row()["spent_usd"] == initial["spent_usd"] + 2
        cycle.capture(fsm.cmd_advance, cycle.TASK)
        assert cycle.state() == "verifying"
        cycle.capture(fsm.cmd_advance, cycle.TASK)
        assert cycle.state() == "review"
        next_step = facts_for(cycle)["attempt"]
        assert next_step["stage"] == "reviewer"
        assert next_step["checkpoint_id"] == previous and next_step["spent_usd"] == 2
        cycle.write_review(status, 4)
        outcome(runner.cmd_run, cycle.TASK, "review-B")
        assert issued.call_count == 3
        cycle.capture(fsm.cmd_advance, cycle.TASK)
    after = facts_for(cycle)
    assert after["history"]["count"] == 4
    assert after["spent_usd"] == initial["spent_usd"] + 2.5
    if status == "approved":
        assert after["state"] == "acceptance" and after["checkpoint"] is None
        assert after["attempt"]["stage"] == "finished"
        assert after["attempt"]["spent_usd"] == 2.5
        if not returned:
            cycle.capture(fsm.cmd_approve, cycle.TASK)
            assert cycle.state() == "merge_gate"
            approve_to_end(cycle)
            assert cycle.state() == "done"
            return
        reject_at(cycle, "acceptance")
    blocked = facts_for(cycle)
    assert blocked["state"] == "escalated"
    assert blocked["checkpoint"]["id"] != previous
    assert blocked["attempt"] is None
    approve_once(cycle, previous, sha)
    assert facts_for(cycle)["checkpoint"] == blocked["checkpoint"]
    assert facts_for(cycle)["attempt"] is None


@pytest.mark.parametrize("charge", [1, 1.5])
def test_ac11_attempt_exhausted(cycle, charge):
    """Равенство и превышение суммы удерживают следующий платный шаг.

    Ловит мутацию: до потолка задачи оставались деньги, поэтому вторую роль запустили.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    saved = open_gate(cycle)
    authorize_one(cycle, saved, amount=1)
    assert cycle.state() == "in_dev"
    with mock.patch.object(runner, "spawn_agent", side_effect=[fake_step(charge)]) as issued:
        outcome(runner.cmd_run, cycle.TASK)
        assert issued.call_count == 1
        for expected in ("in_dev", "verifying"):
            if cycle.state() == expected:
                outcome(fsm.cmd_advance, cycle.TASK)
        outcome(runner.cmd_run, cycle.TASK, "different-session")
        assert issued.call_count == 1
    after = facts_for(cycle)
    assert after["attempt"]["spent_usd"] == charge
    assert after["spent_usd"] == saved["spent_usd"] + charge
    assert after["budget_usd"] == saved["budget_usd"]


def test_ac11_budget_does_not_authorize(cycle):
    """Рост бюджета сам не является решением пересмотра.

    Ловит мутацию: бюджетная команда снимает оба независимых запрета.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import budget
    saved = open_gate(cycle)
    cycle.capture(budget.cmd_budget, cycle.TASK, "51")
    assert cycle.task_row()["budget_usd"] == 51
    after = facts_for(cycle)
    assert after["checkpoint"]["id"] == saved["checkpoint"]["id"]
    assert after["attempt"] is None
    assert after["state"] == "escalated"


@contextlib.contextmanager
def at_state_write(env, callback, abort=False):
    """Сбой SQLite после изменения строки до фиксации, только в соединениях стенда."""
    original = store.db
    connections = []

    def connected():
        conn = original()
        connections.append(conn)
        conn.create_function("checkpoint_probe", 0, callback)
        finish = "SELECT RAISE(ABORT, 'checkpoint-probe');" if abort else ""
        conn.execute("""
            CREATE TEMP TRIGGER checkpoint_boundary AFTER UPDATE OF state ON tasks
            WHEN NEW.state <> OLD.state
            BEGIN
                SELECT checkpoint_probe();
            """ + finish + " END")
        return conn

    try:
        with mock.patch.object(store, "db", connected):
            yield
    finally:
        for conn in connections:
            with contextlib.suppress(sqlite3.ProgrammingError):
                conn.close()


def prepare_boundary(env, source):
    if source == "review":
        accepted(env, 2)
        env.set_state("review")
        env.write_review("approved", 3)
        return fsm.cmd_advance, (env.TASK,)
    accepted(env)
    env.set_state(source)
    return fsm.cmd_reject, (env.TASK, "возврат из " + source)


@pytest.mark.parametrize("source", ["verifying", "merge_gate", "review"])
def test_ac12_abort(cycle, source):
    """Прерванный переход сохраняет согласованную историю и блокировку.

    Ловит мутацию: номер записан отдельно или возврат открыт раньше пересмотра.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    operation, args = prepare_boundary(cycle, source)
    before, row = read_saved(cycle.TASK)
    hits = []
    with at_state_write(cycle, lambda: hits.append(source), abort=True):
        try:
            operation(*args)
        except (sqlite3.Error, SystemExit):
            # Обязателен фактический вызов триггера независимо от обработки ошибки.
            pass
    assert hits, "точка записи состояния не достигнута"
    saved, after = read_saved(cycle.TASK)
    assert after["spent_usd"] == row["spent_usd"]
    for field in ("review_iters", "accept_rejects"):
        assert after[field] == row[field]
    if source == "review":
        count = saved["history"]["count"]
        assert count in (2, 3)
        assert count == after["reviewed_iter"] == saved["history"]["last_iteration"]
        assert [v["iteration"] for v in saved["history"]["events"]] == list(range(1, count + 1))
        if count == 3:
            assert saved["history"]["events"][-1]["status"] == "approved"
            cycle.capture(fsm.cmd_advance, cycle.TASK)
            assert facts_for(cycle)["history"]["count"] == 3
    else:
        assert saved["history"] == before["history"]
        assert saved["state"] == source and saved["checkpoint"] is None
        assert saved["attempt"] is None


@pytest.mark.parametrize("source", ["verifying", "merge_gate"])
def test_ac12_concurrent_return(cycle, source):
    """Второй сеанс начинает выдачу во время записи самостоятельного возврата.

    Ловит мутацию: параллельный run видит промежуточный in_dev и захватывает зону.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event, get_ident
    from orchestrator import zone_lock
    operation, args = prepare_boundary(cycle, source)
    owner = get_ident()
    entered = Event()
    overlapped = []
    observed = []
    original = store.db

    def competitor():
        snapshot, _ = read_saved(cycle.TASK)
        observed.append((snapshot["state"], snapshot["checkpoint"]))
        try:
            runner.cmd_run(cycle.TASK, "competing-reader")
        except SystemExit:
            return

    def reader_connect():
        if get_ident() != owner:
            entered.set()
            return original()
        return writer()

    with ThreadPoolExecutor(max_workers=1) as pool, \
            mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim) as claim, \
            mock.patch.object(runner, "spawn_agent", side_effect=AssertionError("процесс")) as issued:
        jobs = []

        def concurrent():
            if not jobs:
                jobs.append(pool.submit(competitor))
                overlapped.append(entered.wait(timeout=5))

        with at_state_write(cycle, concurrent):
            writer = store.db
            with mock.patch.object(store, "db", reader_connect):
                operation(*args)
                assert len(jobs) == 1
                jobs[0].result(timeout=10)
        assert entered.is_set() and overlapped == [True]
        assert len(observed) == 1
        state, checkpoint = observed[0]
        assert (state == source and checkpoint is None) or (
            state == "escalated" and checkpoint and checkpoint["id"]
            and source in checkpoint["reason"])
        assert claim.call_count == issued.call_count == 0
    saved = facts_for(cycle)
    assert saved["state"] == "escalated" and saved["checkpoint"]["id"]
    assert source in saved["checkpoint"]["reason"]
    if checkpoint is not None:
        assert checkpoint == saved["checkpoint"]
    assert saved["spent_usd"] == 0


def test_ac12_unproven_seven(cycle):
    """Старый номер без истории не становится восемью доказанными событиями.

    Ловит мутацию: повторная инициализация БД или восьмой вердикт устраняет пробел.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    cycle.set_state("review", reviewed_iter=7)
    with earlier_database(cycle, 7):
        with contextlib.closing(store.db()) as conn:
            store.migrate(conn)
            first = store.review_checkpoint_facts(conn, cycle.TASK)
            store.migrate(conn)
            second = store.review_checkpoint_facts(conn, cycle.TASK)
        assert first["history"] == second["history"]
        assert first["history"]["count"] == 0 and first["history"]["incomplete"] is True
        verdict(cycle, 8)
        fresh = facts_for(cycle)["history"]
        assert fresh["count"] == 1 and fresh["last_iteration"] == 8
        assert fresh["incomplete"] is True
        reject_at(cycle, "verifying")
        assert facts_for(cycle)["checkpoint"]["id"]


@pytest.mark.parametrize("source", ["verifying", "merge_gate", "review"])
def test_ac12_first_commit(cycle, source):
    """Внешний читатель проверяет публикацию при каждом действии писателя.

    Ловит мутацию: один коммит публикует состояние, следующий добавляет блокировку.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    operation, args = prepare_boundary(cycle, source)
    original, samples, errors, opened = store.db, [], [], []
    with contextlib.closing(store.db_readonly(config.DB)) as reader:
        def observe():
            # Отдельный снимок на каждое наблюдение. Своих незавершённых
            # записей читатель не видит, имя и форма SQL писателя безразличны.
            reader.execute("BEGIN")
            try:
                row = store.get_task(reader, cycle.TASK)
                snap = store.review_checkpoint_facts(reader, cycle.TASK)
                samples.append((row["state"], row["reviewed_iter"],
                                snap["history"]["count"], snap["checkpoint"]))
            finally:
                reader.rollback()

        def inspect(_):
            try:
                observe()
            except Exception as exc:
                errors.append(str(exc))

        def connect():
            db = original()
            opened.append(db)
            db.set_trace_callback(inspect)
            return db

        observe()
        try:
            with mock.patch.object(store, "db", connect):
                operation(*args)
        finally:
            for db in opened:
                db.close()
        assert not errors and len(samples) > 1, errors
        observe()
    if source == "review":
        assert any(count == 3 for _, _, count, _ in samples)
        assert all(last == count for _, last, count, _ in samples)
    else:
        assert any(state == "escalated" and cp for state, _, _, cp in samples)
        for state, _, _, cp in samples:
            assert (state == source and not cp) or (state == "escalated" and cp)
    after = facts_for(cycle)
    assert after["history"]["count"] == 3
    assert bool(after["checkpoint"]) == (source != "review")


@contextlib.contextmanager
def earlier_database(cycle, number):
    """Старая БД содержит только прежние поля и журнал, без таблиц новой версии."""
    closed = "T002"
    path = config.DB.parent / "legacy-cycle.sqlite"
    with contextlib.closing(store.db()) as current:
        row = dict(store.get_task(current, cycle.TASK))
        # Никаких записей, созданных новой реализацией учёта.
        steps = []

        def step(actor, action, detail):
            steps.append(dict(task_id=cycle.TASK, target="artel", ts=row["created_at"],
                              actor=actor, action=action, detail=detail, session_id="legacy"))

        def version(head):
            step("fsm", "sha зафиксирован",
                 f"target=artel, sha={head}, чисто=True, код={cycle.versions['code']}, артефакты={head}")

        step("fsm", "state -> tests_writing", "гейт SPEC пройден — приёмочные тесты до кода")
        version(cycle.versions["spec"])
        if number == 1:
            step("fsm", "state -> review", "проверка пройдена")
            version(cycle.versions["spec"])
            step("fsm", "state -> acceptance", "ревью пройдено — вход в приёмку")
            version(cycle.versions["docs"])
    with contextlib.closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE tasks (
              id TEXT PRIMARY KEY, title TEXT, state TEXT, branch TEXT,
              review_iters INTEGER DEFAULT 0, accept_rejects INTEGER DEFAULT 0,
              reviewed_iter INTEGER DEFAULT 0, budget_usd REAL, spent_usd REAL DEFAULT 0,
              created_at TEXT, updated_at TEXT, target TEXT, fixed_sha TEXT
            );
            CREATE TABLE steps (
              id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT, target TEXT,
              ts TEXT, actor TEXT, action TEXT, detail TEXT, session_id TEXT
            );
        """)
        db.execute("""INSERT INTO tasks (id,title,state,branch,reviewed_iter,budget_usd,
                   target,fixed_sha,created_at,updated_at)
                   VALUES (:id,:title,:state,:branch,:reviewed_iter,:budget_usd,
                           :target,:fixed_sha,:created_at,:updated_at)""",
                   dict(row, reviewed_iter=number))
        db.execute("""INSERT INTO tasks (id,state,target,reviewed_iter,spent_usd)
                   VALUES (?, 'done','artel',7,11.75)""", (closed,))
        db.executemany("""INSERT INTO steps (task_id,target,ts,actor,action,detail,session_id)
                   VALUES (:task_id,:target,:ts,:actor,:action,:detail,:session_id)""", steps)
        db.commit()
    with mock.patch.object(config, "DB", path):
        yield closed


@pytest.mark.parametrize("matching", [True, False])
def test_ac12_supported_history(cycle, matching):
    """Перенос старого перехода с его REVIEW и повторный вход в БД.

    Ловит мутацию: миграция теряет единственный доказанный вердикт или меняет done.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    verdict(cycle, 1)
    if not matching:
        cycle.write_review("approved", 2)
    with earlier_database(cycle, 1) as done:
        for _ in range(2):
            with contextlib.closing(store.db()) as db:
                closed = store.get_task(db, done)
                assert (closed["state"], closed["reviewed_iter"], closed["spent_usd"]) == (
                    "done", 7, 11.75)
                assert not store.task_steps(db, done)
                first = store.review_checkpoint_facts(db, cycle.TASK)
                history = first["history"]
                if matching:
                    assert history["count"] == 1 and history["last_iteration"] == 1
                    assert [v["status"] for v in history["events"]] == ["approved"]
                else:
                    assert history["count"] == 0 and not history["events"]
                    assert history["incomplete"] is True
                assert first["checkpoint"] is None


@pytest.mark.parametrize("command", ["status", "show"])
def test_ac13_status_output(cycle, command):
    """Краткая и полная карточки показывают основание решения из БД.

    Ловит мутацию: реальный вывод скрывает пересмотр при нуле замечаний.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import review_checkpoint as rule
    cycle.set_state("review", spent_usd=12.25)
    accepted(cycle, 2)
    verdict(cycle, 7)
    reject_at(cycle, "verifying")
    before = facts_for(cycle)
    assert before["history"]["count"] == 3 and before["history"]["last_iteration"] == 7
    expected = rule.presentation(before, [], [])
    assert expected["messages"]
    card = (cycle.capture(catalog.cmd_status) if command == "status"
            else cycle.capture(catalog.cmd_show, cycle.TASK))
    cp = before["checkpoint"]
    for item in (cycle.TASK, cp["id"]):
        assert item in card and item in " ".join(expected["messages"])
    import re
    visible = card.replace(cycle.TASK, "")
    for key in ("code_sha", "spec_sha", "docs_sha"):
        visible = visible.replace(cp[key], "").replace(cp[key][:7], "")
    for value in (3, 7):
        assert re.search(rf"(?<!\d){value}(?!\d)", visible)
    money = visible.replace(",", ".")
    assert "12.25" in money and "37.75" in money
    assert any(word in card.lower() for word in ("answer", "заключен", "решени", "ответ"))
    assert "пересмотр" in card.lower()
    if command == "show":
        for key in ("code_sha", "spec_sha", "docs_sha"):
            assert cp[key][:7] in card
        assert "возврат из verifying" in card
    assert facts_for(cycle) == before


def test_ac13_watch_events(cycle):
    """Один дозор получает по одному уведомлению на открытие и решение.

    Ловит мутацию: повторный отказ публикуется как второе открытие.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    from orchestrator import session, review_checkpoint as rule
    from tests.sandbox import patch_sleep
    accepted(cycle)
    cycle.set_state("verifying")
    obs = store.register_observation(store.db(), "artel", "codex", "fixture",
                                     session.resolve_session_id(None), [cycle.TASK])
    reject_at(cycle, "verifying")
    before = facts_for(cycle)
    cp = before["checkpoint"]
    opened = dict(cp, id="first", kind="opened", checkpoint_id=cp["id"],
                  action="prepare_answer")
    expected = rule.presentation(before, [opened], [])
    assert len(expected["notifications"]) == 1
    stream = io.StringIO()
    phase = []
    from types import SimpleNamespace
    platform = SimpleNamespace(**dict(vars(sys), platform="linux"))

    def notices():
        return [line for line in stream.getvalue().splitlines()
                if line.startswith("уведомление:") and cp["id"] in line
                and cycle.TASK in line and "пересмотр" in line.lower()]

    def tick(_):
        seen = len(notices())
        if not phase:
            if seen == 1:
                phase.append("открытие")
                outcome(fsm.cmd_approve, cycle.TASK, cycle.versions["docs"])
        elif phase[-1] == "открытие":
            assert seen == 1
            phase.append("отказ")
            authorize_one(cycle, facts_for(cycle))
        elif phase[-1] == "отказ":
            if seen == 2:
                phase.append("решение")
        else:
            assert seen == 2
            store.stop_observation(store.db(), obs)
        assert seen <= 2
        ticks.append(seen)
        assert len(ticks) <= 12, stream.getvalue()

    ticks = []
    with mock.patch.object(watch, "sys", platform), patch_sleep(watch, tick), \
            contextlib.redirect_stdout(stream):
        watch.cmd_watch(["--observation", obs, "--notify"])
    output = stream.getvalue()
    assert phase == ["открытие", "отказ", "решение"] and len(notices()) == 2, output
    assert notices()[0] != notices()[1], output
    assert cp["id"] in output and cycle.TASK in output
    assert facts_for(cycle)["attempt"]["checkpoint_id"] == cp["id"]


def test_ac13_help_and_protocol():
    """Справка пульта описывает явную одноразовую команду.

    Ловит мутацию: новый флаг доступен только из Python и отсутствует в справке.
    """
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp, mock.patch.object(config, "ROOT", Path(tmp)), \
            mock.patch.object(sys, "argv", ["artel.py", "--help"]):
        text = outcome(artel.main)
    assert "--review-once" in text


@pytest.mark.parametrize("command", ["status", "show"])
def test_ac13_unknown_price(cycle, command):
    """Без подтверждённой цены нельзя обещать определённый остаток.

    Ловит мутацию: неизвестный расход показывается как нулевая стоимость.
    """
    assert hasattr(store, "review_checkpoint_facts"), "нет публичного чтения"
    opened = open_gate(cycle)
    cycle.set_state("escalated", spent_usd=None)
    card = (cycle.capture(catalog.cmd_status) if command == "status"
            else cycle.capture(catalog.cmd_show, cycle.TASK))
    assert cycle.TASK in card and opened["checkpoint"]["id"] in card
    import re
    label = r"(?:расход\w*|потрач\w*|стоимост\w*|израсход\w*|цена|spent)"
    unknown = r"(?:неизвест\w*|нет данных|не определ\w*|н/д|не указан\w*|не установлен\w*|нет сведений|\?)"
    text = card.lower()
    assert re.search(rf"{label}(?: и остаток)?[ :=$—–-]*{unknown}|{unknown}[ :—–-]*{label}", text), card
    assert not re.search(rf"{label}[ :=$—–-]*0(?:[.,]0+)?(?![.,\d])", text), card
    assert cycle.task_row()["spent_usd"] is None


@pytest.mark.parametrize("status", ["approved", "escalate"])
def test_ac6_refusal_before_record(cycle, status):
    """После отказа тот же вердикт принимается один раз исправным повтором.

    Ловит мутацию: счёт и номер меняются до закрытия реестра или до
    успешного чтения состава ответов для нового раунда эскалации.
    """
    from orchestrator import zone_lock
    from orchestrator.advance_gates import refusal_classes
    from tests.test_review_registry_gate import REVIEW_MD, row

    verdict(cycle, 1)
    cycle.set_state("review")
    path = cycle.tdir / "REVIEW.md"
    if status == "approved":
        text = REVIEW_MD.format(task=cycle.TASK, rows=row("R2-F1", "fixed"))
        path.write_text(text.replace("iteration: 1", "iteration: 2"), encoding="utf-8")
    else:
        cycle.write_review("escalate", 2)
        path.write_text(path.read_text().replace(
            "iteration:", "question: Как исправлять?\niteration:"), encoding="utf-8")
        cycle.write_answer(1)
    before, old = read_saved(cycle.TASK)
    assert before["history"]["count"] == old["reviewed_iter"] == 1
    versions = dict(cycle.versions)
    with contextlib.closing(store.db()) as conn:
        step = max(r["id"] for r in store.task_steps(conn, cycle.TASK))
    with contextlib.ExitStack() as stack:
        claim = stack.enter_context(mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim))
        spawn = stack.enter_context(mock.patch.object(
            runner, "spawn_agent", side_effect=AssertionError("новый вызов запрещён")))
        if status == "escalate":
            stack.enter_context(mock.patch.object(artifact_branch, "ls_tree", return_value=None))
        refused = cycle.capture(fsm.cmd_advance, cycle.TASK)
    assert spawn.call_count == claim.call_count == 0
    assert cycle.versions == versions
    with contextlib.closing(store.db()) as conn:
        rows = [r for r in store.task_steps(conn, cycle.TASK) if r["id"] > step]
    if status == "approved":
        assert any(r["action"] == "переход отклонён: реестр замечаний" and
                   "R2-F1" in r["detail"] for r in rows), refused
    else:
        assert any(r["action"] == refusal_classes.BRANCH_UNREAD_REFUSAL_ACTION and
                   "ANSWER" in r["detail"] for r in rows), refused
    after, same = read_saved(cycle.TASK)
    assert same["state"] == "review"
    assert after["history"] == before["history"]
    assert after["checkpoint"] == before["checkpoint"]
    assert after["attempt"] == before["attempt"]
    for field in ("reviewed_iter", "review_iters", "spent_usd", "answer_baseline", "accept_rejects"):
        assert same[field] == old[field]
    if status == "approved":
        path.write_text(path.read_text().replace("| fixed |", "| accepted |"), encoding="utf-8")
    out = cycle.capture(fsm.cmd_advance, cycle.TASK)
    saved, current = read_saved(cycle.TASK)
    assert current["state"] == ("acceptance" if status == "approved" else "escalated"), out
    if status == "escalate":
        assert current["answer_baseline"] == 1
    assert current["reviewed_iter"] == 2
    history = saved["history"]
    assert history["count"] == history["last_iteration"] == 2
    assert history["events"][:-1] == before["history"]["events"]
    assert history["events"][-1]["iteration"] == 2
    assert history["events"][-1]["status"] == status
    assert current["spent_usd"] == old["spent_usd"]


@pytest.fixture
def no_paid_step():
    from orchestrator import zone_lock
    with mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim) as claim, mock.patch.object(
            runner, "spawn_agent", side_effect=AssertionError("выдача шага запрещена")) as spawn:
        yield
    assert spawn.call_count == claim.call_count == 0


@pytest.mark.parametrize("status,field", [("changes_requested", "review_iters"),
                                           ("escalate", "answer_baseline")])
@pytest.mark.parametrize("abort", ["none", "field", "state"])
def test_ac12_negative_publication(cycle, status, field, abort, no_paid_step):
    """История третьего вердикта и обязательное поле видны и откатываются вместе.

    Ловит мутацию: номер принят до записи счётчика замечаний или границы ответов.
    """
    accepted(cycle, 2)
    cycle.set_state("review")
    cycle.write_review(status, 3)
    if status == "escalate":
        path = cycle.tdir / "REVIEW.md"
        path.write_text(path.read_text().replace(
            "iteration:", "question: Как исправлять?\niteration:"), encoding="utf-8")
        cycle.write_answer(1)
    before, old = read_saved(cycle.TASK)
    assert before["history"]["count"] == old["reviewed_iter"] == 2
    assert old[field] != 1
    original, samples, errors, opened, hits = store.db, [], [], [], []
    with contextlib.closing(store.db_readonly(config.DB)) as reader:
        def observe(_=None):
            try:
                reader.execute("BEGIN")
                row = store.get_task(reader, cycle.TASK)
                snap = store.review_checkpoint_facts(reader, cycle.TASK)
                samples.append((snap["history"]["count"], row["reviewed_iter"], row[field]))
            except Exception as exc:
                errors.append(str(exc))
            finally:
                reader.rollback()

        def connect():
            conn = original()
            opened.append(conn)
            if abort != "none":
                target = field if abort == "field" else "state"
                conn.create_function("review_abort", 0, lambda: hits.append(field))
                conn.execute(f"""
                    CREATE TEMP TRIGGER fail_verdict AFTER UPDATE ON tasks
                    WHEN NEW.{target} IS NOT OLD.{target}
                    BEGIN
                        SELECT review_abort();
                        SELECT RAISE(ABORT, 'review-abort');
                    END""")
            conn.set_trace_callback(observe)
            return conn

        observe()
        try:
            with mock.patch.object(store, "db", connect):
                try:
                    cycle.capture(fsm.cmd_advance, cycle.TASK)
                except (sqlite3.Error, SystemExit):
                    if abort == "none":
                        raise
        finally:
            for db in opened:
                db.close()
        observe()
    assert not errors and len(samples) > 2, errors
    initial = (2, 2, old[field])
    if abort != "none":
        assert hits, "точка сбоя не достигнута"
        failed, same = read_saved(cycle.TASK)
        assert same["state"] == "review" and same["spent_usd"] == old["spent_usd"]
        assert failed["attempt"] == before["attempt"]
        if abort == "field" or failed["history"]["count"] == 2:
            assert failed["history"] == before["history"]
            for name in ("reviewed_iter", "review_iters", "answer_baseline"):
                assert same[name] == old[name]
            assert failed["checkpoint"] == before["checkpoint"]
            assert set(samples) == {initial}
        else:
            assert failed["history"]["count"] == same["reviewed_iter"] == 3
            assert same[field] == 1
            assert set(samples) == {initial, (3, 3, 1)}
            assert failed["history"]["events"][-1]["status"] == status
        cycle.capture(fsm.cmd_advance, cycle.TASK)
    else:
        assert set(samples) == {initial, (3, 3, 1)}
    saved, current = read_saved(cycle.TASK)
    assert current["state"] == "escalated"
    assert current[field] == 1 and current["spent_usd"] == old["spent_usd"]
    history = saved["history"]
    assert history["count"] == history["last_iteration"] == current["reviewed_iter"] == 3
    assert history["events"][:-1] == before["history"]["events"]
    event = history["events"][-1]
    assert (event["iteration"], event["status"]) == (3, status)
    assert saved["attempt"] is None
    if status == "changes_requested":
        assert saved["checkpoint"]["id"]
    else:
        assert "Как исправлять" in event["question"]


@pytest.mark.parametrize("prior", [0, config.LIMIT_ACCEPT_REJECTS])
def test_ac12_acceptance_rollback(cycle, prior, no_paid_step):
    """Сбой возврата с приёмки не расходует лимит и не снимает пересмотр.

    Ловит мутацию: счётчик отказов фиксируется раньше возврата с блокировкой.
    """
    accepted(cycle)
    cycle.set_state("acceptance", accept_rejects=prior)
    before, old = read_saved(cycle.TASK)
    hits = []
    with at_state_write(cycle, lambda: hits.append(True), abort=True):
        try:
            fsm.cmd_reject(cycle.TASK, "возврат из acceptance")
        except (sqlite3.Error, SystemExit):
            pass
    assert hits
    failed, row = read_saved(cycle.TASK)
    assert failed["history"] == before["history"]
    assert failed["checkpoint"] is failed["attempt"] is None
    for field in ("state", "reviewed_iter", "review_iters", "spent_usd", "accept_rejects"):
        assert row[field] == old[field]
    cycle.capture(fsm.cmd_reject, cycle.TASK, "возврат из acceptance")
    after, done = read_saved(cycle.TASK)
    assert done["state"] == "escalated" and after["checkpoint"]["id"]
    assert "возврат из acceptance" in after["checkpoint"]["reason"]
    assert done["accept_rejects"] == min(prior + 1, config.LIMIT_ACCEPT_REJECTS)
    assert after["history"] == before["history"]
    assert after["attempt"] is None and done["spent_usd"] == old["spent_usd"]


def test_ac12_approved_progress(cycle, no_paid_step):
    """После падения между вердиктом и переходом тот же документ доводит шаг до приёмки.

    Ловит мутацию: третий номер уже занят, а повтор навсегда оставляет задачу в review.
    """
    operation, args = prepare_boundary(cycle, "review")
    before, old = read_saved(cycle.TASK)
    hits = []
    with at_state_write(cycle, lambda: hits.append(True), abort=True):
        try:
            operation(*args)
        except (sqlite3.Error, SystemExit):
            pass
    assert hits
    partial, row = read_saved(cycle.TASK)
    assert row["state"] == "review" and partial["history"]["count"] in (2, 3)
    cycle.capture(operation, *args)
    final, done = read_saved(cycle.TASK)
    assert done["state"] == "acceptance"
    assert final["history"]["events"][:-1] == before["history"]["events"]
    assert final["history"]["count"] == done["reviewed_iter"] == 3
    assert final["history"]["events"][-1]["status"] == "approved"
    assert final["attempt"] is final["checkpoint"] is None
    assert done["spent_usd"] == old["spent_usd"]


def test_ac12_gap_resolution(cycle, no_paid_step):
    """Пробел до восьмого события не закрывается и не лишает штатного решения.

    Ловит мутацию: неполная история превращает пересмотр в вечную блокировку.
    """
    cycle.set_state("review", reviewed_iter=7)
    with earlier_database(cycle, 7):
        with contextlib.closing(store.db()) as conn:
            store.migrate(conn)
            store.migrate(conn)
        verdict(cycle, 8)
        assert cycle.state() == "acceptance"
        cycle.capture(fsm.cmd_reject, cycle.TASK, "возврат из acceptance")
        opened = facts_for(cycle)
        assert opened["history"]["incomplete"] is True
        assert opened["history"]["count"] == 1
        assert opened["history"]["last_iteration"] == 8
        key = opened["checkpoint"]["id"]
        from orchestrator import review_checkpoint as rule
        text = operator_text(opened).replace("incomplete=false", "incomplete=true")
        text = text.split("### Динамика")[0] + (
            "### Динамика\nПодтверждено только ревью №8 approved. "
            "История до него неполна, число замечаний и цена прежних шагов неизвестны. "
            "Известный расход $0, остаток $50. Возврат с приёмки.\n### Диагноз"
        ) + text.split("### Диагноз")[1]
        sha = submit(cycle, text)
        answered = facts_for(cycle)
        request = dict(task_id=cycle.TASK, review_once=key, docs_sha=sha, actor="operator")
        source = dict(actor="operator", before_sha=opened["docs_sha"], after_sha=sha)
        facts = dict(answered, answer=source)
        assert rule.authorize(facts, text, request)["allow"] is True
        wrong = text.replace("incomplete=true", "incomplete=false")
        assert rule.authorize(facts, wrong, request)["allow"] is False
        result = approve_once(cycle, key, sha)
        done = facts_for(cycle)
        assert done["state"] == "in_dev", result
        assert done["checkpoint"] is None and done["attempt"]["checkpoint_id"] == key
        assert done["attempt"]["started"] is False
        assert done["history"] == opened["history"]
        assert done["spent_usd"] == opened["spent_usd"]
        approve_once(cycle, key, sha)
        assert facts_for(cycle)["attempt"] == done["attempt"]


@pytest.mark.parametrize("complete", [False, True])
def test_ac7_plain_approve_after_answer(cycle, complete, no_paid_step):
    """Подсказка после ответа не разрешает обход пересмотра командой без SHA.

    Ловит мутацию: обычный approve скрывает причину отказа или выдаёт попытку.
    """
    from tempfile import TemporaryDirectory
    opened = open_gate(cycle)
    key = opened["checkpoint"]["id"]
    text = operator_text(opened)
    if not complete:
        text = text.split("### Решение Оператора")[0]
    path = cycle.tdir.parent / "decision.txt"
    path.write_text(text, encoding="utf-8")
    hint = cycle.capture(answer.cmd_answer, cycle.TASK, str(path))
    assert f"artel.py approve {cycle.TASK} (снятие эскалации)" in hint
    sha = cycle.versions["docs"]
    assert len(sha) == 40 and sha != opened["docs_sha"]
    before = facts_for(cycle)
    assert before["attempt"] is None and before["checkpoint"]["id"] == key
    with contextlib.closing(store.db()) as db:
        last = max(r["id"] for r in store.task_steps(db, cycle.TASK))
    with TemporaryDirectory() as tmp, mock.patch.object(config, "ROOT", Path(tmp)), \
            mock.patch.object(sys, "argv", ["artel.py", "approve", cycle.TASK]):
        refusal = outcome(artel.main)
    after = facts_for(cycle)
    assert after["state"] == "escalated"
    for field in ("state", "checkpoint", "attempt", "history", "spent_usd", "budget_usd"):
        assert after[field] == before[field]
    assert key in refusal and "пересмотр" in refusal.lower()
    assert cycle.TASK in refusal and "оператор" in refusal.lower()
    if complete:
        assert f"approve {cycle.TASK} {sha} --review-once {key}" in refusal
    else:
        assert f"--review-once {key}" not in refusal
    with contextlib.closing(store.db()) as db:
        rows = [dict(r) for r in store.task_steps(db, cycle.TASK) if r["id"] > last]
    assert any("пересмотр" in str(r).lower() and key in str(r) for r in rows)
