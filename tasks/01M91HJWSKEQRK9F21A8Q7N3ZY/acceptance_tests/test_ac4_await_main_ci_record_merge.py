"""Подключение `merge_ci.record_merge` в гейте мержа (требование 8).

Группа: разовый

Красен до реализации: модуля `orchestrator.merge_ci` ещё нет — первое утверждение `importlib.util.find_spec("orchestrator.merge_ci") is not None` падает провалом проверки.

Разовый: проверяет закрытую `fsm_merge_gate._await_main_ci`, которую
долгоживущему файлу звать нельзя. Две песочницы в одной функции, одна за
другой (вложенными их держать нельзя: подмена `gitcmd.subprocess.run`
лёгкой песочницы перебила бы настоящий git второй): прямые вызовы
`_await_main_ci` — в `InitializedTmpRootTest` (класс фикстуры
`initialized_tmp_root`); полный `approve` гейта мержа — в песочнице с
настоящим git (`RealGitSandbox` + `MergeEnv` файла
`tests/test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait.py`). Каждая
заводится внутри теста и убирается до следующей.
"""
import importlib.util
from datetime import datetime, timedelta, timezone

from orchestrator import alerts, ci, config, fsm_merge_gate, repo_context, store


def direct_calls(sb, m, merge_ci, capsys):
    """Прямые вызовы `_await_main_ci` в песочнице `InitializedTmpRootTest`
    (класс фикстуры `initialized_tmp_root`): пять ветвей первого чтения
    и внешний проект."""
    after_merge = fsm_merge_gate.MAIN_CI_AFTER_MERGE_ACTION
    conn = store.db()
    calls = []
    colour = {"kind": ci.MAIN_RUNNING}

    def fake_status(sha, repo=None):
        calls.append(sha)
        return ci.MainLineStatus(colour["kind"], sha, [], [], "",
                                 f"заметка {colour['kind']}")

    m.setattr(ci, "main_line_status", fake_status)
    artel_ctx = repo_context.resolve(config.DEFAULT_TARGET)

    def journal(task):
        return [(r["action"], r["detail"] or "")
                for r in store.task_steps(store.db(), task)]

    def watch(sha):
        return store.db().execute(
            "SELECT * FROM merge_ci_watch WHERE sha=?", (sha,)).fetchone()

    def source_alerts():
        return [r for r in alerts.open_alerts(store.db())
                if r["source"] == "merge.main_ci"]

    # ---- пять ветвей первого чтения у проекта пульта
    cases = [(ci.MAIN_RUNNING, "1", "идёт — цвет сверит следующий мерж"),
             (ci.MAIN_GREEN, "2", None),
             (ci.MAIN_RED, "3", "красный"),
             (ci.MAIN_UNKNOWN, "4", "не дождался")]
    for kind, digit, word in cases:
        task, sha = f"T-{kind}", digit * 40
        store.insert_task(conn, task, task, "done", f"task/{digit}",
                          config.DEFAULT_TARGET, 10.0)
        colour["kind"] = kind
        calls.clear()
        fsm_merge_gate._await_main_ci(conn, task, sha, artel_ctx)
        entries = journal(task)
        idx = [i for i, (action, _) in enumerate(entries) if action == after_merge]
        assert len(idx) == 1, (kind, entries)
        if word is not None:
            assert word in entries[idx[0]][1], (kind, entries)
        assert idx[0] + 1 < len(entries), (kind, entries)
        action, detail = entries[idx[0] + 1]
        assert action == merge_ci.PENDING_ACTION, (kind, entries)
        assert sha in detail, (kind, entries)
        row = watch(sha)
        assert row is not None, kind
        assert row["outcome"] == "", kind
        assert calls == [sha], (kind, calls)

    # ---- внешний проект
    ext_task, ext_sha = "T-EXT", "8" * 40
    store.insert_task(conn, ext_task, ext_task, "done", "task/ext", "demo", 10.0)
    ext_ctx = repo_context.RepoContext(path=sb.root / "demo",
                                       remote="http://localhost/demo",
                                       base=config.MAIN_BRANCH, target="demo")
    colour["kind"] = ci.MAIN_RUNNING
    fsm_merge_gate._await_main_ci(conn, ext_task, ext_sha, ext_ctx)
    ext_actions = [action for action, _ in journal(ext_task)]
    assert merge_ci.PENDING_ACTION not in ext_actions, ext_actions
    assert merge_ci.NOT_GREEN_ACTION not in ext_actions, ext_actions
    assert watch(ext_sha) is None
    assert source_alerts() == []

    # ---- пустая голова
    empty_task = "T-EMPTY"
    store.insert_task(conn, empty_task, empty_task, "done", "task/empty",
                      config.DEFAULT_TARGET, 10.0)
    calls.clear()
    fsm_merge_gate._await_main_ci(conn, empty_task, "", artel_ctx)
    entries = journal(empty_task)
    idx = [i for i, (action, _) in enumerate(entries) if action == after_merge]
    assert len(idx) == 1, entries
    assert "голова main после мержа не определена" in entries[idx[0]][1], entries
    assert idx[0] + 1 < len(entries), entries
    assert entries[idx[0] + 1] == (merge_ci.NOT_GREEN_ACTION,
                                   "голова main после мержа не определена"), entries
    opened = source_alerts()
    assert len(opened) == 1, [dict(r) for r in opened]
    assert opened[0]["kind"] == "incident"
    assert watch("") is None
    assert calls == []
    capsys.readouterr()


def test_ac4_record_merge_after_every_first_read_and_not_in_approve(
        monkeypatch, capsys):
    """Пять ветвей первого чтения и внешний проект прямыми вызовами, затем полный `approve`.

    Прямые вызовы: у каждого цвета (`MAIN_RUNNING`, `MAIN_GREEN`,
    `MAIN_RED`, `MAIN_UNKNOWN`) следом за прежней записью «CI main после
    мержа» — запись `PENDING_ACTION` с полным sha и строка таблицы с пустым
    `outcome`, цвет прочитан ровно один раз для этого sha; пустая голова —
    `NOT_GREEN_ACTION` и алерт `incident` без чтения цвета и без строки;
    внешний проект — ни записи, ни строки, ни алерта. Полный `approve` при
    строке чужого sha "9"*40, годной к чтению: задача `done`, цвет читался
    только для прежней и новой головы `origin/main`, строка "9"*40 не
    тронута, строка новой головы есть.

    Ловит мутацию: `record_merge` только в ветке «идёт» — у `MAIN_GREEN`,
    `MAIN_RED`, `MAIN_UNKNOWN` нет строки и записи; `record_merge` у
    внешнего проекта — у внешней задачи появляется запись и строка;
    `record_merge` только при непустой голове (`if head:`) — у пустой
    головы нет `NOT_GREEN_ACTION` и алерта; лишнее чтение цвета в
    `_await_main_ci` — sha прочитан дважды; `settle` или иное чтение цвета
    в `approve` — "9"*40 среди прочитанных и `last_read_at` заполнен;
    запись перед прежней, а не после — следом за «CI main после мержа» не
    `PENDING_ACTION`; 8 знаков sha вместо полного — в детали нет полного sha.
    """
    assert importlib.util.find_spec("orchestrator.merge_ci") is not None, \
        "модуля orchestrator.merge_ci ещё нет"
    from orchestrator import merge_ci

    from tests.sandbox import InitializedTmpRootTest, RealGitSandbox

    sb = InitializedTmpRootTest()
    try:
        sb.setUp()
        with monkeypatch.context() as m:
            direct_calls(sb, m, merge_ci, capsys)
    finally:
        sb.doCleanups()

    # ---- полный approve гейта мержа: песочница с настоящим git
    from tests import test_01m6trm2ekzjv2fxp6c5yne9fc_main_ci_wait as wait_tests

    sb = RealGitSandbox()
    try:
        sb.setUp()
        env = wait_tests.MergeEnv(sb)
        env.setup()
        env.main_script[env.base_sha] = ["green"]
        env.main_default = ["running"]
        task = env.make_task()
        foreign = "9" * 40
        hour_ago = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime(
            "%Y-%m-%d %H:%M:%SZ")
        env.conn.execute(
            "INSERT INTO merge_ci_watch (sha, task_id, recorded_at) "
            "VALUES (?, ?, ?)", (foreign, task["id"], hour_ago))
        env.conn.commit()

        ok, out = env.cli("approve", task["id"])
        new_head = env.origin_main()

        assert env.state_of(task) == "done", env.msg(out)
        read = [key for key, _, _ in env.main_calls]
        assert foreign not in read, env.msg(f"прочитаны: {read}")
        assert set(read) <= {env.base_sha, new_head}, env.msg(
            f"прочитаны: {read}; прежняя {env.base_sha}, новая {new_head}")
        row = store.db().execute(
            "SELECT * FROM merge_ci_watch WHERE sha=?", (foreign,)).fetchone()
        assert row["last_read_at"] == "", env.msg(dict(row))
        assert row["outcome"] == "", env.msg(dict(row))
        assert store.db().execute(
            "SELECT 1 FROM merge_ci_watch WHERE sha=?",
            (new_head,)).fetchone() is not None, env.msg(out)
    finally:
        sb.doCleanups()
