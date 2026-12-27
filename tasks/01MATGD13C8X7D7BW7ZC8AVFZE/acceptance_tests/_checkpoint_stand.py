"""Локальный стенд команд; решения FSM исполняются настоящие."""
import contextlib
import io
import subprocess
from types import SimpleNamespace
from unittest import mock

from orchestrator import acceptance, ci, config, fsm, fsm_merge_gate, gitcmd, store
from tests.test_invariants import FsmTest, FAKE_SHA, GREEN_CI, _registered_task_fixture


@contextlib.contextmanager
def stand():
    import importlib.util
    if importlib.util.find_spec("orchestrator.review_checkpoint") is not None:
        __import__("orchestrator.review_checkpoint")
    case = FsmTest()
    try:
        case.setUp()
        _registered_task_fixture(case)
        with contextlib.ExitStack() as patches:
            # Полные доступные версии — явная предпосылка отрицательных контролей.
            patches.enter_context(mock.patch.object(gitcmd, "head_sha", lambda *a, **kw: FAKE_SHA))
            patches.enter_context(mock.patch.object(gitcmd, "branch_head_sha", lambda *a, **kw: FAKE_SHA))
            patches.enter_context(mock.patch.object(artifact_branch, "ref_head", lambda *a, **kw: "d" * 40))
            original_ls = gitcmd.ls_tree_files
            patches.enter_context(mock.patch.object(gitcmd, "ls_tree_files",
                lambda branch, rel, **kwargs: ["checkpoint_sample.py"] if rel == "."
                else original_ls(branch, rel, **kwargs)))
            patches.enter_context(mock.patch.object(ci, "gh", lambda *a, **kw:
                subprocess.CompletedProcess(a, 0, GREEN_CI, "")))
            patches.enter_context(mock.patch.object(ci, "head_sha", lambda *a, **kw: (FAKE_SHA, "")))
            patches.enter_context(mock.patch.object(acceptance, "acceptance_suite", lambda *a, **kw:
                SimpleNamespace(green=True, detail="стенд: внешний набор зелёный", digest="стенд", outcome="green")))
            patches.enter_context(mock.patch.object(fsm_merge_gate, "_task_docs_files", lambda *a, **kw:
                ("d" * 40, [f"tasks/{case.TASK}/SPEC.md"], "")))
            case.write_spec("ready")
            case.write_plan("ready")
            case.set_state("review")
            yield case
    finally:
        errors = []
        while case._cleanups:
            fn, args, kwargs = case._cleanups.pop()
            try:
                fn(*args, **kwargs)
            except Exception as exc:
                errors.append(exc)
        if errors:
            raise RuntimeError(f"Ошибка уборки: {errors}")


def command(fn, *args, **kwargs):
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        try:
            result = fn(*args, **kwargs)
        except SystemExit as exc:
            result = exc.code
            if isinstance(exc.code, str):
                print(exc.code)
    return result, output.getvalue()


def steps(case):
    return [dict(row) for row in store.task_steps(store.db(), case.TASK)]


# Наблюдение по ANSWER-3: независимое соединение, штатная проекция show.
import json
from orchestrator import catalog, artifact_branch, runner, zone_lock, models, stack, agent_log
from tests.sandbox import FakeProc


def projection(case, reader=None):
    owns = reader is None
    reader = reader or store.db_readonly(config.DB)
    try:
        with mock.patch.object(store, "db", return_value=reader):
            result, output = command(catalog.cmd_show, case.TASK)
        return read_snapshot(output, case.TASK)
    finally:
        if owns:
            reader.close()


def move(case, fn, expected, *args, **kwargs):
    result, output = command(fn, case.TASK, *args, **kwargs)
    assert case.state() == expected, output
    return result, output


def to_review(case):
    move(case, fsm.cmd_advance, "verifying")
    move(case, fsm.cmd_advance, "review")


def accepted_prefix(case, numbers=(1, 2)):
    """Реальные approved/reject; до третьего факта новый stop не нужен."""
    for number in numbers:
        case.write_review("approved", number)
        move(case, fsm.cmd_advance, "acceptance")
        command(fsm.cmd_reject, case.TASK, "нужна доработка")
        if case.state() == "escalated":
            case.write_answer(number)
            move(case, fsm.cmd_approve, "in_dev")
        else:
            assert case.state() == "in_dev"
        to_review(case)


def open_checkpoint(case, status="changes_requested"):
    accepted_prefix(case)
    case.write_review(status, 3)
    command(fsm.cmd_advance, case.TASK)
    snapshot = projection(case)
    assert snapshot["opened"] is True
    assert snapshot["state"] == case.state() == "escalated"
    assert snapshot["count"] == 3
    assert snapshot["last_iteration"] == 3
    assert isinstance(snapshot["checkpoint_id"], str) and snapshot["checkpoint_id"]
    return snapshot


def restored_state(case, state):
    """Модель восстановления прежнего state: уже сохранённые факты не меняются."""
    conn = store.db()
    store.set_state(conn, case.TASK, state, "recovery-fixture",
                    expected_state=case.state(), detail="модель восстановления состояния")


def snapshot_state(case):
    """Все строки временной БД, без зависимости от новых имён таблиц."""
    with contextlib.closing(store.db_readonly(config.DB, rows=False)) as conn:
        tables = sorted(row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"))
        return {name: sorted(conn.execute('SELECT * FROM "' + name.replace('"', '""') + '"').fetchall(), key=repr)
                for name in tables}


@contextlib.contextmanager
def process_double(case, attempts=((0, 0.0),)):
    """Только внешний процесс и сведения установленного CLI; решения run настоящие."""
    supplied = iter(attempts)
    def spawn(*args, **kwargs):
        rc, price = next(supplied)
        tdir = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
        tdir.mkdir(parents=True, exist_ok=True)
        name = "REVIEW.md" if case.state() == "review" else "PLAN.md"
        source = case.tdir / name
        (tdir / name).write_text(source.read_text() if source.exists() else "маркер\n")
        lines = ["тестовый исполнитель\n"]
        if price is not None:
            lines.append(json.dumps({"type": "result", "subtype": "success" if rc == 0 else "error_during_execution",
                                     "is_error": rc != 0, "total_cost_usd": price}) + "\n")
        return FakeProc(lines, rc)
    with contextlib.ExitStack() as patches:
        patches.enter_context(mock.patch.object(stack, "installed_cli_version",
            lambda tool=None: max(m.min_cli_version for m in models.load_catalog().models.values())))
        patches.enter_context(mock.patch.object(agent_log, "environment_fingerprint", return_value="тестовое окружение"))
        spawned = patches.enter_context(mock.patch.object(runner, "spawn_agent", side_effect=spawn))
        claimed = patches.enter_context(mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim))
        yield spawned, claimed


def decision(snapshot, action, state=None):
    import importlib.util
    assert importlib.util.find_spec("orchestrator.review_checkpoint") is not None, "модуля ещё нет"
    from orchestrator import review_checkpoint
    assert hasattr(review_checkpoint, "decision"), "D ещё нет"
    return review_checkpoint.decision(snapshot["count"], snapshot["uncertain"], snapshot["opened"],
                                      action, state or snapshot["state"], True)


def assert_refusal(output, snapshot, action="paid", state=None):
    expected = decision(snapshot, action, state)
    assert expected["allow"] is False
    assert expected["reason"] in output, output
    assert "пересмотр" in output.lower(), output
    assert snapshot["checkpoint_id"] in output, output


def sibling(case):
    """Вторая задача в той же временной БД с непересекающейся зоной."""
    import copy
    from orchestrator import idgen
    other = copy.copy(case)
    other.TASK = idgen.new_task_id()
    other.branch = "task/" + other.TASK.lower() + "-neighbor"
    other.tdir = config.TASKS / other.TASK
    store.insert_task(store.db(), other.TASK, "Соседняя задача", "in_dev",
                      other.branch, config.DEFAULT_TARGET, 25.0)
    other.tdir.mkdir(parents=True)
    other.write_spec("ready")
    # Поле зоны принадлежит старой публичной схеме задачи, а не новой истории.
    store.update_task(store.db(), other.TASK, zones="neighbor.py")
    other.write_plan("ready")
    _registered_task_fixture(other)
    return other


@contextlib.contextmanager
def sqlite_observer(callback):
    """Наблюдать готовые соединения: API commit, SQL COMMIT и контекстный менеджер.

    Сам наблюдатель не выбирает решение и не записывает данные. Удержание
    соединений и отложенное включение сохраняют жизненный цикл store.db.
    """
    import sqlite3
    real_connect, real_db = sqlite3.connect, store.db
    retained = []
    busy = False
    def notify(conn, edge):
        nonlocal busy
        if busy or not getattr(conn, "monitor_commit", False):
            return
        busy = True
        try:
            callback(conn, edge)
        finally:
            busy = False
    def committing(sql):
        word = str(sql).lstrip().split(None, 1)[0].rstrip(";").upper() if str(sql).strip() else ""
        return word in ("COMMIT", "END", "RELEASE")
    def connect(*args, **kwargs):
        base = kwargs.get("factory", sqlite3.Connection)
        class Observed(base):
            def commit(self):
                notify(self, "before")
                result = super().commit()
                notify(self, "after")
                return result
            def __exit__(self, kind, value, traceback):
                if kind is None:
                    notify(self, "before")
                result = super().__exit__(kind, value, traceback)
                if kind is None:
                    notify(self, "after")
                return result
            def execute(self, sql, parameters=()):
                if committing(sql):
                    notify(self, "before")
                result = super().execute(sql, parameters)
                if committing(sql) or not self.in_transaction:
                    notify(self, "after")
                return result
            def executescript(self, sql):
                # SQLite предварительно фиксирует незавершённую транзакцию.
                notify(self, "before")
                result = super().executescript(sql)
                notify(self, "after")
                return result
            def cursor(self, factory=sqlite3.Cursor):
                class ObservedCursor(factory):
                    def execute(cursor, sql, parameters=()):
                        if committing(sql):
                            notify(self, "before")
                        result = super().execute(sql, parameters)
                        if committing(sql) or not self.in_transaction:
                            notify(self, "after")
                        return result
                    def executescript(cursor, sql):
                        notify(self, "before")
                        result = super().executescript(sql)
                        notify(self, "after")
                        return result
                return super().cursor(ObservedCursor)
        if args and str(args[0]) == str(config.DB) and not busy:
            kwargs["factory"] = Observed
        conn = real_connect(*args, **kwargs)
        if isinstance(conn, Observed):
            pending = [False]
            def trace(sql):
                if busy or not getattr(conn, "monitor_commit", False):
                    return
                if pending[0]:
                    pending[0] = False
                    notify(conn, "after")
                if committing(sql):
                    notify(conn, "before")
                    pending[0] = True
            conn.set_trace_callback(trace)
        return conn
    def db():
        conn = real_db()
        retained.append(conn)
        conn.monitor_commit = True
        return conn
    with mock.patch.object(sqlite3, "connect", new=connect), \
            mock.patch.object(store, "db", new=db):
        yield


def normalize_snapshot(value):
    """Свободные дополнительные поля и порядок reasons не являются контрактом."""
    required = {"task_id", "state", "count", "last_iteration", "uncertain", "opened",
                "checkpoint_id", "route", "reasons", "verdict", "code_sha", "docs_sha",
                "spec_sha", "answer_sha", "spent_usd", "cost_uncertain", "next"}
    assert required <= value.keys(), value
    result = {key: value[key] for key in required}
    assert isinstance(result["reasons"], list)
    assert all(isinstance(reason, str) for reason in result["reasons"])
    result["reasons"] = sorted(set(result["reasons"]))
    if result["verdict"] is not None:
        assert {"iteration", "status"} <= result["verdict"].keys()
        result["verdict"] = {key: result["verdict"][key] for key in ("iteration", "status")}
    return result


def read_snapshot(output, task_id):
    values = []
    for line in output.splitlines():
        if "review_checkpoint=" not in line:
            continue
        value, _ = json.JSONDecoder().raw_decode(line.split("review_checkpoint=", 1)[1])
        if value.get("task_id") == task_id:
            values.append(value)
    assert len(values) == 1, f"Нет единственного снимка задачи {task_id}: {output}"
    return normalize_snapshot(values[0])
