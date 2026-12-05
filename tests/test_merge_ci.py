"""Окончательный цвет CI main после слияния: модуль `orchestrator.merge_ci`,
таблица `merge_ci_watch` и её четыре функции `store`.

Группа: долгоживущий

Красен до реализации: модуля `orchestrator.merge_ci` ещё нет — первое утверждение каждого теста `importlib.util.find_spec("orchestrator.merge_ci") is not None` падает провалом проверки.

Модуль импортируется внутри теста, после утверждения о его наличии: импорт
на уровне файла уронил бы сбор до кода. Входы — литералы теста; сети,
настоящего git и дочерних процессов нет. Сценарий AC-3 идёт на песочнице
`initialized_tmp_root` с подменёнными часами `store.now` и подменённым
чтением цвета `merge_ci.read_colour`.
"""
import importlib.util
import sqlite3

import pytest

from orchestrator import alerts, ci, config, session, store

DAY = "2026-12-05 "


def ts(clock: str) -> str:
    """Строка времени формата `store.now` для часов «ЧЧ:ММ:СС» дня теста."""
    return f"{DAY}{clock}Z"


def test_ac1_constants_and_verdict():
    """Константы модуля равны литералам требования 3, `verdict` решает исход по цвету, возрасту и числу поздних чтений.

    Входы `verdict` — граница предела (1799 против 1800), одно и два
    поздних чтения, красный сразу, неизвестный цвет до и после предела.

    Ловит мутацию: неизвестный цвет принят зелёным — (`MAIN_UNKNOWN`, 4000, 0)
    даёт «green» вместо «late»; строгое сравнение с пределом — (`MAIN_RUNNING`,
    1800, 0) даёт `None`; «не окончательный» после одного чтения —
    (`MAIN_RUNNING`, 1800, 0) даёт «timeout»; красный ждёт предела —
    (`MAIN_RED`, 0, 0) даёт `None`; интервал чтения не 90 с или иной предел —
    равенство констант падает.
    """
    assert importlib.util.find_spec("orchestrator.merge_ci") is not None, \
        "модуля orchestrator.merge_ci ещё нет"
    from orchestrator import merge_ci
    assert hasattr(merge_ci, "PENDING_ACTION"), "константы PENDING_ACTION ещё нет"
    assert hasattr(merge_ci, "verdict"), "функции verdict ещё нет"

    assert merge_ci.MIN_AGE_SEC == 300
    assert merge_ci.READ_INTERVAL_SEC == 90
    assert merge_ci.FINAL_LIMIT_SEC == 1800
    assert merge_ci.LATE_READS == 2
    assert merge_ci.PENDING_ACTION == "CI main после мержа: ждёт окончательного цвета"
    assert merge_ci.GREEN_ACTION == "CI main после мержа: зелёный"
    assert merge_ci.NOT_GREEN_ACTION == "CI main после мержа: не зелёный"
    assert merge_ci.ACTOR == "orchestrator"
    assert merge_ci.ALERT_SOURCE == "merge.main_ci"
    assert merge_ci.ALERT_MESSAGE == (
        "CI main после слияния не зелёный или не окончательный — разбор по "
        "записи «CI main после мержа: не зелёный» в журнале задачи; "
        "подтверди alert-ack с решением")
    assert merge_ci.FAILURE_MESSAGE == (
        "доведение цвета CI main после слияния не выполнено — разбор по "
        "журналу процесса; ожидающие строки merge_ci_watch не читаются")

    assert merge_ci.verdict(ci.MAIN_GREEN, 0, 0) == "green"
    assert merge_ci.verdict(ci.MAIN_RED, 0, 0) == "red"
    assert merge_ci.verdict(ci.MAIN_RUNNING, 1799, 0) is None
    assert merge_ci.verdict(ci.MAIN_RUNNING, 1800, 0) == "late"
    assert merge_ci.verdict(ci.MAIN_RUNNING, 1800, 1) == "timeout"
    assert merge_ci.verdict(ci.MAIN_UNKNOWN, 10, 5) is None
    assert merge_ci.verdict(ci.MAIN_UNKNOWN, 4000, 0) == "late"


def test_ac2_final_detail_and_read_colour(monkeypatch):
    """Детали исхода сравниваются целиком; `read_colour` читает свой sha и превращает сбой чтения в «неизвестен».

    `final_detail` при подменённом пределе 3600 с называет «60 мин».
    Заглушка `ci.main_line_status` отвечает зелёным только на свой sha; сбой
    `RuntimeError` даёт `MAIN_UNKNOWN` с текстом сбоя, `KeyboardInterrupt`
    уходит наружу.

    Ловит мутацию: в детали 8 знаков sha вместо полного, «красный» в
    зелёной детали или иная форма детали — сравнение целиком падает; предел
    литералом «30 мин» — при 3600 деталь без «60 мин»; `read_colour` читает
    короткий sha или голову `origin/main` — заглушка бросает «не тот sha», и
    исход не зелёный; исключение чтения уходит наружу вместо `MAIN_UNKNOWN`;
    `except BaseException` глотает `KeyboardInterrupt`.
    """
    assert importlib.util.find_spec("orchestrator.merge_ci") is not None, \
        "модуля orchestrator.merge_ci ещё нет"
    from orchestrator import merge_ci
    assert hasattr(merge_ci, "final_detail"), "функции final_detail ещё нет"
    assert hasattr(merge_ci, "read_colour"), "функции read_colour ещё нет"

    s = "a" * 40
    n = "Часть полного набора 2/4=failure"
    assert merge_ci.final_detail(s, "green", n) == s + ": " + n
    assert merge_ci.final_detail(s, "red", n) == s + ": красный — " + n
    assert merge_ci.final_detail(s, "timeout", n) == (
        s + ": не окончательный за 30 мин после двух чтений — " + n)
    monkeypatch.setattr(merge_ci, "FINAL_LIMIT_SEC", 3600)
    longer = merge_ci.final_detail(s, "timeout", n)
    assert "60 мин" in longer and "30 мин" not in longer, longer

    own = "b" * 40

    def only_own(sha, repo=None):
        if sha != own:
            raise RuntimeError("не тот sha")
        return ci.MainLineStatus(ci.MAIN_GREEN, own, [], [], "",
                                 "зелёный, проверок 2")

    monkeypatch.setattr(ci, "main_line_status", only_own)
    status = merge_ci.read_colour(own)
    assert status.kind == ci.MAIN_GREEN, status
    assert status.note == "зелёный, проверок 2", status

    def gh_fails(sha, repo=None):
        raise RuntimeError("сбой gh")

    monkeypatch.setattr(ci, "main_line_status", gh_fails)
    status = merge_ci.read_colour("a" * 40)
    assert status.kind == ci.MAIN_UNKNOWN, status
    assert "сбой gh" in status.note, status

    def interrupted(sha, repo=None):
        raise KeyboardInterrupt

    monkeypatch.setattr(ci, "main_line_status", interrupted)
    with pytest.raises(KeyboardInterrupt):
        merge_ci.read_colour("a" * 40)


def test_ac3_settle_record_frequency_outcome_alert_failure(
        initialized_tmp_root, monkeypatch, capsys):
    """Сценарий «запись — частота — исход — алерт — сбой» на базе песочницы.

    Задачи A–H артели; часы `store.now` двигает тест; цвет по sha отдаёт
    подменённый `merge_ci.read_colour`, записывая каждый прочитанный sha.
    (а) запись и частота чтений по таблице; (б) исходы, алерты, гонка
    записи исхода; (в) сбой чтения и сбои базы; (г) вызовы четырёх функций
    `store` при открытой транзакции соединения; (д) откат транзакции при
    исключении внутри (триггеры SQLite).

    Ловит мутацию: чтение раньше `MIN_AGE_SEC` (10:04:59); `<` вместо `<=` у
    `recorded_before` (10:05:00, 10:08:00) и у `read_before` (прямой
    `merge_ci_due` в 10:06:30, 10:08:00); интервал не 90 с (10:06:29 против
    10:08:00); частота держится переменной процесса, модуля или соединения
    (новое соединение, «другой процесс»); исход относится к голове, а не к
    sha строки (разные цвета a/b/c); алерт на зелёном исходе (10:08:30);
    timeout без алерта (10:31:30 после ack); пустой sha без алерта (F);
    алерт без проверки «`merge_ci_finish` вернула True» и чужой исход в
    перечне (гонка D); повторная запись исхода (прямой повторный
    `merge_ci_finish` даёт True); «не окончательный» после одного чтения
    (10:30:00); `settle` печатает или отдаёт неверный перечень; пустой вызов
    пишет в базу (`total_changes` в 10:04:59); исключение чтения роняет
    `settle` или поднимает `warning` (E); постоянный сбой базы без следа или
    с двумя алертами; исключение `raise_alert` не глушится;
    `KeyboardInterrupt` проглочен или даёт `warning`; повторный
    `record_merge` пишет вторую запись журнала (A в 10:00:30). Нет commit
    перед `BEGIN IMMEDIATE` в любой из четырёх функций — вызов (г) падает
    «cannot start a transaction within a transaction» или след не виден
    новому соединению. Своя вставка в `steps` без `target`, `session_id`
    или `ts` либо с чужими значениями — колонки записей A и C не равны
    ожидаемым. Нет отката при исключении — соединение остаётся в
    транзакции, и `commit` фиксирует первую запись (строка `1…` без
    журнала, `outcome` у `e…`, первая отметка чтения, `merge_ci_late`).
    """
    assert importlib.util.find_spec("orchestrator.merge_ci") is not None, \
        "модуля orchestrator.merge_ci ещё нет"
    from orchestrator import merge_ci
    assert hasattr(merge_ci, "settle"), "функции settle ещё нет"
    assert hasattr(merge_ci, "record_merge"), "функции record_merge ещё нет"

    clock = {"now": ts("09:00:00")}
    monkeypatch.setattr(store, "now", lambda: clock["now"])
    conn = store.db()
    for task in ("A", "B", "C", "D", "E", "F", "G", "H"):
        store.insert_task(conn, task, f"Задача {task}", "done",
                          f"task/{task.lower()}", config.DEFAULT_TARGET, 10.0)

    a, b, c, d, e, f = ("a" * 40, "b" * 40, "c" * 40, "d" * 40, "e" * 40,
                        "f" * 40)
    one = "1" * 40
    colours = {a: ci.MAIN_RUNNING, b: ci.MAIN_RUNNING, c: ci.MAIN_GREEN}
    hooks = {}
    reads = []

    def fake_read_colour(sha):
        reads.append(sha)
        if sha in hooks:
            return hooks[sha](sha)
        return ci.MainLineStatus(colours[sha], sha, [], [], "",
                                 f"цвет {colours[sha]}")

    original_read_colour = merge_ci.read_colour
    monkeypatch.setattr(merge_ci, "read_colour", fake_read_colour)
    sid = session.resolve_session_id(None)

    def settle_at(clock_text, connection=None):
        clock["now"] = ts(clock_text)
        reads.clear()
        capsys.readouterr()
        result = merge_ci.settle(connection if connection is not None else conn)
        out = capsys.readouterr()
        assert out.out == "" and out.err == "", (clock_text, out)
        return result

    def rows(task, action):
        return [r for r in store.task_steps(store.db(), task)
                if r["action"] == action]

    def outcomes(task):
        return [r for r in store.task_steps(store.db(), task)
                if r["action"] in (merge_ci.GREEN_ACTION,
                                   merge_ci.NOT_GREEN_ACTION)]

    def watch(sha, connection=None):
        return (connection or store.db()).execute(
            "SELECT * FROM merge_ci_watch WHERE sha=?", (sha,)).fetchone()

    def source_alerts(kind=None):
        return [r for r in alerts.open_alerts(store.db(), kind)
                if r["source"] == "merge.main_ci"]

    def ack_source_alerts():
        for row in source_alerts():
            assert alerts.ack(conn, row["id"], "test") is None

    # ---- (а) запись и частота
    clock["now"] = ts("10:00:00")
    merge_ci.record_merge(conn, "A", a)
    clock["now"] = ts("10:00:30")
    merge_ci.record_merge(conn, "A", a)
    table = store.db().execute("SELECT * FROM merge_ci_watch").fetchall()
    assert [r["sha"] for r in table] == [a], [dict(r) for r in table]
    assert table[0]["recorded_at"] == ts("10:00:00")
    pending = rows("A", merge_ci.PENDING_ACTION)
    assert len(pending) == 1, [dict(r) for r in pending]
    assert a in pending[0]["detail"]
    assert pending[0]["target"] == config.DEFAULT_TARGET
    assert pending[0]["session_id"] == sid
    assert pending[0]["ts"] == ts("10:00:00")
    assert pending[0]["actor"] == merge_ci.ACTOR

    clock["now"] = ts("10:03:00")
    merge_ci.record_merge(conn, "B", b)
    clock["now"] = ts("10:03:30")
    merge_ci.record_merge(conn, "C", c)

    changes = conn.total_changes
    steps_before = store.db().execute("SELECT COUNT(*) FROM steps").fetchone()[0]
    assert settle_at("10:04:59") == []
    assert reads == []
    assert conn.total_changes == changes
    assert store.db().execute(
        "SELECT COUNT(*) FROM steps").fetchone()[0] == steps_before

    assert settle_at("10:05:00") == []
    assert reads == [a]
    assert watch(a)["last_read_at"] == ts("10:05:00")

    assert settle_at("10:06:29", store.db()) == []
    assert reads == []

    due = store.merge_ci_due(store.db(), ts("10:06:30"), ts("10:01:30"),
                             ts("10:05:00"))
    assert [r["sha"] for r in due] == [a]
    assert settle_at("10:06:30") == []
    assert reads == []

    assert settle_at("10:08:00") == []
    assert sorted(reads) == [a, b]

    assert settle_at("10:08:30") == ["C " + merge_ci.GREEN_ACTION]
    assert reads == [c]
    green_c = rows("C", merge_ci.GREEN_ACTION)
    assert len(green_c) == 1, [dict(r) for r in green_c]
    assert green_c[0]["detail"].startswith(c)
    assert green_c[0]["target"] == config.DEFAULT_TARGET
    assert green_c[0]["session_id"] == sid
    assert green_c[0]["ts"] == ts("10:08:30")
    assert source_alerts() == []

    # ---- (б) исходы и алерты
    colours[b] = ci.MAIN_RED
    assert settle_at("10:09:30") == ["B " + merge_ci.NOT_GREEN_ACTION]
    assert sorted(reads) == [a, b]
    red_b = rows("B", merge_ci.NOT_GREEN_ACTION)
    assert len(red_b) == 1
    assert "красный" in red_b[0]["detail"] and b in red_b[0]["detail"]
    opened = source_alerts()
    assert len(opened) == 1, [dict(r) for r in opened]
    assert opened[0]["kind"] == "incident"
    assert opened[0]["message"] == merge_ci.ALERT_MESSAGE
    b_steps = len(store.task_steps(store.db(), "B"))
    settle_at("10:11:00")
    assert b not in reads
    assert len(store.task_steps(store.db(), "B")) == b_steps
    ack_source_alerts()

    assert settle_at("10:30:00") == []
    assert a in reads
    assert outcomes("A") == []
    assert source_alerts() == []
    settle_at("10:31:29")
    assert a not in reads
    assert settle_at("10:31:30") == ["A " + merge_ci.NOT_GREEN_ACTION]
    late_a = rows("A", merge_ci.NOT_GREEN_ACTION)
    assert len(late_a) == 1 and "не окончательный" in late_a[0]["detail"]
    opened = source_alerts()
    assert len(opened) == 1
    assert opened[0]["kind"] == "incident"
    assert opened[0]["message"] == merge_ci.ALERT_MESSAGE
    ack_source_alerts()

    clock["now"] = ts("10:40:00")
    merge_ci.record_merge(conn, "D", d)
    race = []

    def other_process_first(sha):
        race.append(store.merge_ci_finish(
            store.db(), d, "green", merge_ci.ACTOR, merge_ci.GREEN_ACTION,
            d + ": другой процесс"))
        return ci.MainLineStatus(ci.MAIN_RED, sha, [], [], "", "красный")

    hooks[d] = other_process_first
    assert settle_at("10:45:00") == []
    assert reads == [d]
    assert race == [True]
    d_outcomes = outcomes("D")
    assert [r["action"] for r in d_outcomes] == [merge_ci.GREEN_ACTION]
    assert source_alerts() == []
    d_steps = len(store.task_steps(store.db(), "D"))
    assert store.merge_ci_finish(conn, d, "red", merge_ci.ACTOR,
                                 merge_ci.NOT_GREEN_ACTION, "x") is False
    assert len(store.task_steps(store.db(), "D")) == d_steps
    settle_at("10:47:00")
    assert d not in reads

    merge_ci.record_merge(conn, "F", "")
    empty_f = rows("F", merge_ci.NOT_GREEN_ACTION)
    assert [r["detail"] for r in empty_f] == [
        "голова main после мержа не определена"]
    assert watch("") is None
    opened = source_alerts()
    assert len(opened) == 1
    assert opened[0]["kind"] == "incident"
    assert opened[0]["message"] == merge_ci.ALERT_MESSAGE
    ack_source_alerts()

    # ---- (в) сбои
    clock["now"] = ts("10:50:00")
    merge_ci.record_merge(conn, "E", e)

    def gh_fails(sha, repo=None):
        raise RuntimeError("сбой gh")

    monkeypatch.setattr(ci, "main_line_status", gh_fails)
    hooks[e] = original_read_colour
    assert settle_at("10:55:00") == []
    assert reads == [e]
    assert outcomes("E") == []
    assert source_alerts() == []

    def locked(*args, **kwargs):
        raise sqlite3.OperationalError("database is locked")

    with monkeypatch.context() as m:
        m.setattr(store, "merge_ci_due", locked)
        assert settle_at("10:56:00") == []
        assert settle_at("10:56:30") == []
    opened = source_alerts()
    assert len(opened) == 1, [dict(r) for r in opened]
    assert opened[0]["kind"] == "warning"
    assert opened[0]["message"] == merge_ci.FAILURE_MESSAGE + ": OperationalError"
    ack_source_alerts()

    with monkeypatch.context() as m:
        m.setattr(store, "merge_ci_due", locked)
        m.setattr(alerts, "raise_alert", locked)
        settle_at("10:57:00")

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    with monkeypatch.context() as m:
        m.setattr(store, "merge_ci_due", interrupted)
        clock["now"] = ts("10:57:30")
        with pytest.raises(KeyboardInterrupt):
            merge_ci.settle(conn)
    assert source_alerts("warning") == []

    # ---- (г) открытая транзакция у каждой из четырёх функций
    clock["now"] = ts("11:00:00")
    conn.execute("BEGIN")
    assert conn.in_transaction
    merge_ci.record_merge(conn, "G", f)
    assert watch(f) is not None
    assert len(rows("G", merge_ci.PENDING_ACTION)) == 1

    conn.execute("BEGIN")
    assert store.merge_ci_late(conn, f) == 1
    assert watch(f)["late_reads"] == 1

    conn.execute("BEGIN")
    due = store.merge_ci_due(conn, ts("11:10:00"), ts("11:05:00"),
                             ts("10:54:00"))
    assert [r["sha"] for r in due] == [f]
    assert watch(f)["last_read_at"] == ts("11:10:00")

    conn.execute("BEGIN")
    assert store.merge_ci_finish(conn, f, "green", merge_ci.ACTOR,
                                 merge_ci.GREEN_ACTION, f + ": g") is True
    assert watch(f)["outcome"] == "green"
    assert len(rows("G", merge_ci.GREEN_ACTION)) == 1

    # ---- (д) откат при исключении внутри транзакции
    def trigger(sql):
        other = store.db()
        other.execute(sql)
        other.commit()

    trigger("CREATE TRIGGER fail_steps BEFORE INSERT ON steps "
            "BEGIN SELECT RAISE(ABORT, 'сбой журнала'); END")
    clock["now"] = ts("11:20:00")
    with pytest.raises(sqlite3.DatabaseError):
        store.merge_ci_watch_add(conn, "H", one, merge_ci.ACTOR,
                                 merge_ci.PENDING_ACTION, one)
    assert not conn.in_transaction
    conn.commit()
    assert watch(one) is None
    assert store.task_steps(store.db(), "H") == []

    with pytest.raises(sqlite3.DatabaseError):
        store.merge_ci_finish(conn, e, "green", merge_ci.ACTOR,
                              merge_ci.GREEN_ACTION, e + ": g")
    assert not conn.in_transaction
    conn.commit()
    assert watch(e)["outcome"] == ""
    assert rows("E", merge_ci.GREEN_ACTION) == []
    trigger("DROP TRIGGER fail_steps")

    store.merge_ci_watch_add(conn, "H", one, merge_ci.ACTOR,
                             merge_ci.PENDING_ACTION, one)
    assert watch(one) is not None
    assert len(rows("H", merge_ci.PENDING_ACTION)) == 1

    trigger("CREATE TRIGGER fail_second_mark BEFORE UPDATE ON merge_ci_watch "
            "WHEN EXISTS (SELECT 1 FROM merge_ci_watch "
            "WHERE last_read_at = NEW.last_read_at) "
            "BEGIN SELECT RAISE(ABORT, 'сбой второй отметки'); END")
    with pytest.raises(sqlite3.DatabaseError):
        store.merge_ci_due(conn, ts("11:40:00"), ts("11:35:00"), ts("11:38:30"))
    assert not conn.in_transaction
    conn.commit()
    assert watch(e)["last_read_at"] == ts("10:55:00")
    assert watch(one)["last_read_at"] == ""
    trigger("DROP TRIGGER fail_second_mark")

    trigger("CREATE TRIGGER fail_update BEFORE UPDATE ON merge_ci_watch "
            "BEGIN SELECT RAISE(ABORT, 'сбой обновления'); END")
    with pytest.raises(sqlite3.DatabaseError):
        store.merge_ci_late(conn, one)
    assert not conn.in_transaction
    conn.commit()
    assert watch(one)["late_reads"] == 0
    trigger("DROP TRIGGER fail_update")
