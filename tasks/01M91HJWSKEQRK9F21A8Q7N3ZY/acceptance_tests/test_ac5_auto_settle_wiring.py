"""Подключение `merge_ci.settle` в цикле `auto` и в надзоре эпика (требование 9).

Группа: разовый

Красен до реализации: модуля `orchestrator.merge_ci` ещё нет — первое утверждение `importlib.util.find_spec("orchestrator.merge_ci") is not None` падает провалом проверки.

Песочница — фикстура `initialized_tmp_root`. Шаг роли (`runner.cmd_run`)
подменён заглушкой, которая переводит задачу в следующее состояние
(`spec_writing` → `spec_audit` → `spec_gate`) и пишет «agent run
finished»; роль состояния отдаёт подменённый `runner.step_role` (ТЗ в
песочнице не заводится); предварительный `fsm.cmd_advance` — холостой.
`merge_ci.settle` подменён заглушкой, записывающей состояние задачи при
каждом вызове и возвращающей перечень с уникальной меткой.
"""
# AC-6: manual — критерий исполняет независимый проверяющий приёмки вне планки: дочерний pytest по 38 тяжёлым файлам слияния и цикла со счётчиком чтений merge_ci_read_counter.py (лежит в документах задачи) не укладывается в предел времени планки config.ACCEPTANCE_TIMEOUT_SEC, а итог критерия — отметка Оператора manual-check.
import importlib.util

from orchestrator import auto, config, fsm, runner, store

LABEL = "МЕТКА-SETTLE-7f3a"
NEXT_STATE = {"spec_writing": "spec_audit", "spec_audit": "spec_gate"}
ROLE = {"spec_writing": "analyst", "spec_audit": "spec_auditor"}


def test_ac5_settle_at_pass_start_final_stop_verifying_and_epic_poll(
        initialized_tmp_root, monkeypatch, capsys):
    """Три входа: цикл двух шагов ролей до `spec_gate`, проход `verifying`, надзор эпика с одной паузой.

    Цикл ролей: заглушка `settle` вызвана не меньше трёх раз, среди
    состояний вызовов есть `spec_writing` и `spec_audit`, последний вызов —
    в `spec_gate`; метки нет ни в выводе `auto`, ни в `action`/`detail`
    журнала задачи. Проход `verifying`: заглушка вызвана ровно раз, в
    `verifying`, и раньше опроса. Надзор открытого эпика без задач:
    перечень событий — «settle», «пауза», «settle».

    Ловит мутацию: `settle` пропущен в начале проходов — нет вызовов в
    `spec_writing`/`spec_audit`; пропущен перед финальной остановкой —
    последний вызов не в `spec_gate`; пропущен в надзоре эпика — ноль
    вызовов «settle»; сверка после ветви `verifying` — на входе `verifying`
    ноль вызовов или «settle» после «опрос»; сверка перед паузой опроса, а
    не до проверки остановки — в надзоре один вызов вместо двух;
    подключение печатает или журналирует перечень `settle` — метка в
    выводе или в записи журнала задачи.
    """
    assert importlib.util.find_spec("orchestrator.merge_ci") is not None, \
        "модуля orchestrator.merge_ci ещё нет"
    from orchestrator import merge_ci

    conn = store.db()
    events = []
    current = {"task": None}

    def settle_stub(connection):
        if current["task"] is None:
            events.append("settle")
        else:
            events.append(("settle", store.get_task(
                store.db(), current["task"])["state"]))
        return [LABEL]

    def fake_run(task_id, session_id=None):
        db = store.db()
        state = store.get_task(db, task_id)["state"]
        db.execute("UPDATE tasks SET state=? WHERE id=?",
                   (NEXT_STATE[state], task_id))
        db.commit()
        store.journal(db, task_id, ROLE[state], "agent run finished",
                      "rc=0, заглушка шага роли")

    monkeypatch.setattr(merge_ci, "settle", settle_stub)
    monkeypatch.setattr(runner, "step_role", lambda t: ROLE.get(t["state"]))
    monkeypatch.setattr(runner, "cmd_run", fake_run)
    monkeypatch.setattr(fsm, "cmd_advance",
                        lambda task_id, session_id=None: False)

    # ---- вход 1: два шага роли и гейт SPEC
    task = "T-ROLES"
    store.insert_task(conn, task, task, "spec_writing", "task/roles",
                      config.DEFAULT_TARGET, 10.0)
    current["task"] = task
    capsys.readouterr()
    auto.cmd_auto(task)
    out = capsys.readouterr()
    assert store.get_task(store.db(), task)["state"] == "spec_gate", out.out
    states = [state for _, state in events]
    assert len(states) >= 3, states
    assert "spec_writing" in states and "spec_audit" in states, states
    assert states[-1] == "spec_gate", states
    assert LABEL not in out.out and LABEL not in out.err, out
    leaked = [dict(r) for r in store.task_steps(store.db(), task)
              if LABEL in (r["action"] or "") or LABEL in (r["detail"] or "")]
    assert leaked == [], leaked

    # ---- вход 2: проход verifying
    events.clear()
    task = "T-VERIFY"
    store.insert_task(conn, task, task, "verifying", "task/verify",
                      config.DEFAULT_TARGET, 10.0)
    current["task"] = task

    def poll_stub(connection, task_id, session_id):
        events.append("опрос")
        return True

    monkeypatch.setattr(auto, "_advance_verifying_poll", poll_stub)
    auto.cmd_auto(task)
    settles = [ev for ev in events if ev != "опрос"]
    assert settles == [("settle", "verifying")], events
    assert "опрос" in events, events
    assert events.index(("settle", "verifying")) < events.index("опрос"), events

    # ---- вход 3: надзор эпика, единственный опрос доходит до паузы
    events.clear()
    current["task"] = None
    epic = "EPIC-SETTLE"
    store.insert_epic(conn, epic, config.DEFAULT_TARGET, "Эпик", "цель", None)
    conn.commit()
    monkeypatch.setattr(auto, "_epic_stop_requested", False)

    def sleep_stub(seconds=None):
        events.append("пауза")
        monkeypatch.setattr(auto, "_epic_stop_requested", True)

    def launch_child(*args, **kwargs):
        raise AssertionError("у эпика без задач дочерних запусков нет")

    monkeypatch.setattr(auto, "_epic_sleep", sleep_stub)
    auto._supervise(conn, epic, "observation", launch_child)
    assert events == ["settle", "пауза", "settle"], events
