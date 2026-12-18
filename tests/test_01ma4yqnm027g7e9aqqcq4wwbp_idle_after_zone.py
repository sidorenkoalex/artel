"""Предупреждение после исчерпания ожидания зоны на искусственных данных.

Группа: долгоживущий
Красен до реализации: модуля idle_after_zone и его правила warnings ещё нет; первая проверка каждого теста падает утверждением.
"""

import importlib.util
import builtins
import io
import os
import sqlite3
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from orchestrator import auto, config, doctor, fsm, lease, liveness, store, zone_lock
from orchestrator.doctor import cli


A = "01K00000000000000000000000A"
B = "01K00000000000000000000000B"
STAMP = "2026-01-15 12:00:00Z"
STOP = "in_dev: потолок ожидания зоны исчерпан"
NORMAL_STOP = "in_dev: штатная остановка — команда stop"


def task(task_id=A, target="artel", state="in_dev", paused=0):
    return dict(id=task_id, target=target, state=state, paused=paused)


def event(number, action, detail="", task_id=A):
    return dict(id=number, task_id=task_id, actor="auto", action=action,
                detail=detail, ts=STAMP)


@pytest.mark.parametrize("target,state,paused,history,count", [
    ("artel", "in_dev", 0, "stop", 1),
    (None, "in_dev", 0, "stop", 1),
    ("external", "in_dev", 0, "stop", 0),
    ("artel", "in_dev", 1, "stop", 0),
    ("artel", "spec_writing", 0, "stop", 0),
    ("artel", "spec_audit", 0, "stop", 0),
    ("artel", "spec_gate", 0, "stop", 0),
    ("artel", "tests_writing", 0, "stop", 0),
    ("artel", "review", 0, "stop", 0),
    ("artel", "verifying", 0, "stop", 0),
    ("artel", "acceptance", 0, "stop", 0),
    ("artel", "merge_gate", 0, "stop", 0),
    ("artel", "awaiting_human", 0, "stop", 0),
    ("artel", "escalated", 0, "stop", 0),
    ("artel", "done", 0, "stop", 0),
    ("artel", "killed", 0, "stop", 0),
    ("artel", "in_dev", 0, "empty", 0),
    ("artel", "in_dev", 0, "waiting", 0),
    ("artel", "in_dev", 0, "interrupted", 0),
    ("artel", "in_dev", 0, "other_reason", 0),
    ("artel", "in_dev", 0, "twice", 1),
])
def test_ac1_eligible_task_has_one_warning(target, state, paused, history, count):
    """Состояние, проект и итог отличают остановку от одного ожидания.

    Ловит мутацию: снятый фильтр проекта/паузы/состояния даёт лишний warn;
    принятие прерывания вместо итога даёт лишнюю находку; выдача по каждому
    стопу даёт две вместо одной, зависимость от текущего конфликта теряет её.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    histories = {
        "stop": [event(10, "auto остановлен", STOP)],
        "empty": [],
        "waiting": [event(10, zone_lock.wait_enter_action("src/example.py", B, "in_dev"))],
        "interrupted": [event(10, zone_lock.wait_interrupted_action(
            "потолок ожидания зоны исчерпан", 15, B))],
        "other_reason": [event(10, "auto остановлен", NORMAL_STOP)],
        "twice": [event(20, "auto остановлен", STOP),
                  event(10, "auto остановлен", STOP)],
    }
    # Контракт не несёт текущего конфликта: одной истории достаточно.
    result = idle_after_zone.warnings(
        [task(target=target, state=state, paused=paused)], histories[history], [])
    assert isinstance(result, list)
    assert len(result) == count
    assert [item["task_id"] for item in result] == [A] * count
    assert all(item["status"] == "warn" for item in result)


@pytest.mark.parametrize("actions,expected", [
    ([(10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (11, "auto остановлен", "in_dev: штатная остановка — команда stop")], 0),
    ([(11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (10, "auto остановлен", "in_dev: штатная остановка — команда stop")], 1),
    ([(10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (11, "auto старт", "")], 0),
    ([(11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (10, "auto старт", "")], 1),
    ([(10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (11, "цикл оборван", "")], 0),
    ([(11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (10, "цикл оборван", "")], 1),
    ([(10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (11, "state -> review", "")], 0),
    ([(11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (10, "state -> review", "")], 1),
    ([(10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (11, "state -> review", ""), (12, "state -> in_dev", "")], 0),
    ([(10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (11, "agent run started", ""), (12, "agent run finished", "")], 0),
    ([(10, "agent run started", ""), (11, "agent run finished", ""),
      (12, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан")], 1),
    ([(10, "agent run started", ""),
      (11, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан")], 0),
    ([(10, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан"),
      (11, "заметка", "состояние не менялось")], 1),
])
def test_ac2_latest_outcome_follows_ids_not_input_order(actions, expected):
    """При равном времени перестановка входа не меняет актуальность итога.

    Ловит мутацию: выбор любого подходящего стопа, сортировка по ts вместо
    id или игнорирование нового запуска оставляют устаревшее предупреждение;
    запрет по любому старому запуску либо нейтральной записи теряет актуальное.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    steps = [event(number, action, detail) for number, action, detail in actions]
    # Три фиксированных порядка, включая перемешанный трёхэлементный вход.
    for ordered in (steps, list(reversed(steps)), steps[1:] + steps[:1]):
        result = idle_after_zone.warnings([task()], ordered, [])
        assert len(result) == expected
        assert [item["task_id"] for item in result] == [A] * expected


@pytest.mark.parametrize("terminal,terminal_id,live,count", [
    ("agent run finished", 6, False, 1),
    ("agent run FAILED", 6, False, 1),
    ("agent run TIMEOUT", 6, False, 1),
    ("agent run SKIPPED", 6, False, 1),
    ("шаг оборван смертью сессии test", 6, False, 1),
    ("agent run finished", 12, False, 1),
    ("agent run finished", 4, False, 0),
    ("agent run FAILED", 4, False, 0),
    ("agent run TIMEOUT", 4, False, 0),
    ("agent run SKIPPED", 4, False, 0),
    ("шаг оборван смертью сессии test", 4, False, 0),
    ("заметка", 6, False, 0),
    (None, 6, False, 0),
    ("agent run finished", 6, True, 0),
])
def test_ac3_live_lease_and_unfinished_step_exclude(terminal, terminal_id, live, count):
    """Аренда и незакрытый шаг — независимые свидетельства активности.

    Ловит мутацию: признание только успешного терминала теряет warn после
    FAILED/TIMEOUT/SKIPPED/обрыва; терминал до старта или нейтральная запись
    ошибочно закрывают шаг; игнорирование аренды добавляет warn.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    steps = [event(10, "auto остановлен", STOP), event(5, "agent run started")]
    if terminal is not None:
        steps.append(event(terminal_id, terminal))
    result = idle_after_zone.warnings([task()], steps, [A] if live else [])
    assert [item["task_id"] for item in result] == [A] * count
    # Аренда исключает и задачу вообще без старта роли в журнале.
    result = idle_after_zone.warnings(
        [task()], [event(10, "auto остановлен", STOP)], [A])
    assert result == []


@pytest.mark.parametrize("steps", [
    [(31, "agent run started", "", "01K00000000000000000000000A"),
     (32, "agent run finished", "", "01K00000000000000000000000A"),
     (47, "agent run started", "", "01K00000000000000000000000A"),
     (51, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан", "01K00000000000000000000000A")],
    [(101, "agent run started", "", "01K00000000000000000000000A"),
     (103, "auto остановлен", "in_dev: потолок ожидания зоны исчерпан", "01K00000000000000000000000A"),
     (107, "agent run finished", "", "01K00000000000000000000000B")],
])
def test_ac3_terminal_does_not_close_other_start_or_task(steps):
    """Старый терминал своей задачи и свежий чужой не закрывают новый шаг.

    Ловит мутацию: любой терминал в общей истории закрывает последний старт
    задачи A — появляется лишнее предупреждение при равных временах.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    events = [event(number, action, detail, task_id)
              for number, action, detail, task_id in reversed(steps)]
    assert idle_after_zone.warnings([task(), task(B)], events, []) == []


class FixedDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 1, 15, 12, tzinfo=timezone.utc).astimezone(tz)


@pytest.fixture
def doctor_database(monkeypatch):
    """Настоящая схема в памяти; старые проверки doctor заменены дублёрами."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    store.create_schema(conn)
    monkeypatch.setattr(store, "db", lambda: conn)
    monkeypatch.setattr(liveness, "datetime", FixedDateTime)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    # Фиксирован перечень заменённых соседей, а не полный состав all_checks:
    # новая проверка сюда не попадает, и сама all_checks остаётся настоящей.
    single_checks = (
        "check_role_providers", "check_models_catalog", "check_models_local",
        "check_model_tariff_freshness", "check_model_tariff_vs_model_change",
        "check_model_provider_cli", "check_git_identity", "check_disk_space",
        "check_backup_age", "check_task_counters", "isolation_smoke",
        "check_foreign_provider_secrets", "check_role_git_boundary", "live_smoke",
        "check_compose_stands", "check_worktree_db_files", "check_root_pin",
        "check_pin_unpushed", "check_main_ci", "check_stale_cycles",
        "check_git_hooks", "check_codex_background_hooks", "check_observations",
        "check_role_log_pool_leak", "check_canary_pool_drift", "check_canary_sets",
        "check_canary_trigger", "check_canary_escalation_template",
        "check_canary_live", "check_pending_notes", "check_backlog_task_rows",
        "check_machine_load", "check_role_nproc",
    )
    list_checks = (
        "check_role_models", "provider_isolation_smokes", "check_orphans",
        "check_leases", "check_merge_lock", "check_merge_queue",
        "check_hung_test_runs", "check_zone_waits", "check_branch_freshness",
        "check_task_branch_sync", "check_artifact_ref_sync", "check_clone_hooks",
        "check_token_repo_scope", "check_map_growth", "check_suite_duration",
        "check_suite_cost",
    )
    for name in single_checks:
        monkeypatch.setattr(doctor, name, Mock(return_value=doctor.Check(name, "ok", "контроль")))
    for name in list_checks:
        monkeypatch.setattr(doctor, name, Mock(return_value=[]))
    monkeypatch.setattr(doctor, "provider_preflight_checks", lambda: {})
    monkeypatch.setattr(doctor.targets, "load", lambda: {})
    monkeypatch.setattr(cli, "targets_local_layer_check",
                        lambda: doctor.Check("targets-local-layer", "ok", "контроль"))
    monkeypatch.setattr(cli, "target_failure_errors_check",
                        lambda: doctor.Check("target-failure-errors", "ok", "контроль"))
    monkeypatch.setattr(doctor.stack, "check_stack", lambda: [])
    monkeypatch.setattr(doctor.runner, "wave_breaker_alerts_open", lambda conn: [])
    try:
        yield conn
    finally:
        conn.close()


def seed_database(conn, tasks, steps, ages):
    for row in tasks:
        conn.execute("INSERT INTO tasks (id, title, target, state, paused) "
                     "VALUES (:id, 'пример', :target, :state, :paused)", row)
    for row in steps:
        conn.execute("INSERT INTO steps (id, task_id, actor, action, detail, ts) "
                     "VALUES (:id, :task_id, :actor, :action, :detail, :ts)", row)
    for task_id, age in ages.items():
        heartbeat = (FixedDateTime.now(timezone.utc) - timedelta(seconds=age))
        store.insert_lease(conn, task_id, "foreign-session", 12345,
                           "different-host", heartbeat.strftime("%Y-%m-%d %H:%M:%SZ"))
    conn.commit()


@contextmanager
def observe_command(conn):
    """Наблюдает обращения, запрещая внешние мутации на время команды."""
    observations = dict(writes=[], effects=[], modules=[], reads=[])
    write_ops = {
        sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
        sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_DROP_TABLE,
        sqlite3.SQLITE_ALTER_TABLE, sqlite3.SQLITE_CREATE_INDEX,
        sqlite3.SQLITE_DROP_INDEX,
    }

    def authorize(operation, arg1, arg2, database, source):
        if operation in write_ops:
            observations["writes"].append((operation, arg1, arg2))
        if operation == sqlite3.SQLITE_READ:
            observations["reads"].append(arg1)
        return sqlite3.SQLITE_OK

    def profile(frame, kind, arg):
        if kind == "call":
            observations["modules"].append(frame.f_globals.get("__name__"))

    def forbidden(*args, **kwargs):
        observations["effects"].append((args, kwargs))
        raise RuntimeError("запрещённый побочный эффект новой проверки doctor")

    original_open, original_io_open, original_os_open = builtins.open, io.open, os.open

    def guarded_open(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            return forbidden(file, mode)
        return original_open(file, mode, *args, **kwargs)

    def guarded_io_open(file, mode="r", *args, **kwargs):
        if any(flag in mode for flag in "wax+"):
            return forbidden(file, mode)
        return original_io_open(file, mode, *args, **kwargs)

    def guarded_os_open(path, flags, *args, **kwargs):
        if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
            return forbidden(path, flags)
        return original_os_open(path, flags, *args, **kwargs)

    def guarded_signal(pid, signal):
        if signal != 0:  # читающее наблюдение разрешено, сигналы — нет.
            return forbidden(pid, signal)
        return None

    previous_profile = sys.getprofile()
    conn.set_authorizer(authorize)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(builtins, "open", guarded_open)
        patch.setattr(io, "open", guarded_io_open)
        patch.setattr(os, "open", guarded_os_open)
        for name in ("unlink", "remove", "rename", "replace", "mkdir", "rmdir", "chmod"):
            patch.setattr(os, name, forbidden)
        patch.setattr(os, "kill", guarded_signal)
        patch.setattr(os, "killpg", guarded_signal)
        patch.setattr(subprocess, "Popen", forbidden)
        patch.setattr(os, "system", forbidden)
        patch.setattr(lease, "acquire", forbidden)
        patch.setattr(lease, "release", forbidden)
        patch.setattr(doctor.runner, "cmd_run", forbidden)
        patch.setattr(auto, "cmd_auto", forbidden)
        patch.setattr(fsm, "cmd_advance", forbidden)
        sys.setprofile(profile)
        try:
            yield observations
        finally:
            sys.setprofile(previous_profile)
            conn.set_authorizer(None)


def test_ac5_doctor_prints_two_warnings_without_mutations(doctor_database, capsys):
    """Команда собирает две находки из БД и успешно печатает их рядом с контролем.

    Связка: cmd_doctor → настоящая all_checks → сбор задач/истории/аренд →
    предупреждения. Одна задача без конфликта, вторая с протухшей арендой
    и завершённым шагом; чужая, активная и незавершённая задачи исключены.
    Ловит мутацию: пропуск/дублирование подключения меняет число строк;
    потеря аренды или шага добавляет строку, признание протухшей аренды живой
    убирает строку; запись алерта/снятие аренды меняют БД или журнал вызовов.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    c, d, e, f, g = (
        "01K00000000000000000000000C", "01K00000000000000000000000D",
        "01K00000000000000000000000E", "01K00000000000000000000000F",
        "01K00000000000000000000000G",
    )
    rows = [task(), task(B, target=None), task(c), task(d),
            task(e, target="external"), task(f), task(g)]
    steps = [event(10, "auto остановлен", STOP),
             event(11, "agent run started", task_id=B),
             event(12, "agent run finished", task_id=B),
             event(13, "auto остановлен", STOP, B),
             event(14, "auto остановлен", NORMAL_STOP, c),
             event(15, "auto остановлен", STOP, e),
             event(16, "auto остановлен", STOP, f),
             event(17, "agent run started", task_id=g),
             event(18, "auto остановлен", STOP, g)]
    conn = doctor_database
    seed_database(conn, rows, steps,
                  {f: config.LEASE_STALE_AFTER_SEC - 1,
                   B: config.LEASE_STALE_AFTER_SEC + 1})
    # Пустая таблица блокировок означает отсутствие текущего конфликта.
    expected = idle_after_zone.warnings(rows, steps, [f])
    assert sorted(item["task_id"] for item in expected) == [A, B]
    assert all(item["status"] == "warn" for item in expected)
    before = list(conn.iterdump())
    with observe_command(conn) as observed:
        doctor.cmd_doctor()
    output = capsys.readouterr().out
    lines = [line for line in output.splitlines() if "idle-after-zone" in line]
    assert len(lines) == 2
    for finding in expected:
        matches = [line for line in lines if finding["task_id"] in line]
        assert len(matches) == 1
        assert "[WARN]" in matches[0]
        assert finding["detail"] in matches[0]
    assert "check_git_identity: контроль" in output
    assert "DOCTOR: ок" in output
    assert list(conn.iterdump()) == before
    assert observed["writes"] == []
    assert observed["effects"] == []
    assert "orchestrator.doctor.idle_after_zone" in observed["modules"]
    assert {"tasks", "steps", "leases"} <= set(observed["reads"])


def test_ac6_doctor_reads_new_start_and_suppresses_old_stop(doctor_database, capsys):
    """Команда действительно проверяет снимок, но новый старт отменяет находку.

    Связка: cmd_doctor → all_checks → новая проверка → актуальная история БД.
    Равные времена и больший id старта исключают старый стоп; ещё две задачи
    имеют штатный стоп и пустую историю. Контрольная строка остаётся.
    Ловит мутацию: устаревшее чтение без нового старта выводит лишний WARN;
    отсутствие подключения не даёт исполнения модуля и чтения истории;
    запись в БД либо запуск действия нарушают снимок или журнал обращений.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    c = "01K00000000000000000000000C"  # третья задача вообще без остановки.
    rows = [task(), task(B), task(c)]
    steps = [event(10, "auto остановлен", STOP), event(11, "auto старт"),
             event(12, "auto остановлен", NORMAL_STOP, B)]
    conn = doctor_database
    seed_database(conn, rows, steps, {})
    assert idle_after_zone.warnings(rows, steps, []) == []
    before = list(conn.iterdump())
    with observe_command(conn) as observed:
        doctor.cmd_doctor()
    output = capsys.readouterr().out
    assert not [line for line in output.splitlines()
                if "idle-after-zone" in line and "[WARN]" in line]
    assert "check_git_identity: контроль" in output
    assert "DOCTOR: ок" in output
    assert list(conn.iterdump()) == before
    assert observed["writes"] == []
    assert observed["effects"] == []
    assert "orchestrator.doctor.idle_after_zone" in observed["modules"]
    assert {"tasks", "steps"} <= set(observed["reads"])
