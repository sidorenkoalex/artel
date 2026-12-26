"""Выбранный источник SPEC и эффекты одобрения на временных данных.

Группа: разовый
Красен до реализации: публичное правило контрактов и отказ approve ещё отсутствуют.
"""
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
from contextlib import contextmanager
from unittest import mock

import pytest
from orchestrator import artifact_source, config, fsm, lease, runner, store, workspace
from orchestrator.advance_gates import spec_audit
from tests.sandbox import RealGitSandbox, capture, network_guarded_real_run, _REAL_POPEN

TASK = "01MAA6SPEVXJFZ97D70BWZ3TB7"


def checker():
    assert importlib.util.find_spec("orchestrator.spec_contract") is not None, "модуля ещё нет"
    from orchestrator import spec_contract
    assert hasattr(spec_contract, "check"), "функции ещё нет"
    return spec_contract.check


def spec(complete=False, legacy=False, justified=False):
    text = (f"---\ntask: {TASK}\ntype: spec\nauthor_role: analyst\n"
            "status: ready\nschema_version: 5\nzones: app/core.py\n"
            "budget_usd: 25\n---\n# SPEC\n## Контекст\nПроверка.\n"
            "## Требования\n1. Проверка.\n## Критерии приёмки\n")
    rows = []
    for i, name in enumerate(["a.allowed", "b.allowed"], 1):
        text += f"AC-{i}. Проверка.\n"
        if not legacy:
            text += f"Поверхность решения: {name}(count) -> boolean\n"
        elif justified:
            text += "Поверхностей нет: документный факт.\n"
        rows.append({"function": name, "acs": [i], "signature": name + "(count)",
                     "inputs": {"count": {"type": {"type": "integer"}, "required": True}},
                     "output": {"type": "boolean"}, "observe": "Сравнить результат вызова.",
                     "multiple_outcomes": True,
                     "examples": [{"kind": "normal", "input": {"count": 3}, "output": False},
                                  {"kind": "boundary", "input": {"count": 2}, "output": True}]})
    if not legacy:
        text += "## Контракты проверок\n```json\n" + json.dumps(
            {"version": 1, "schemas": {}, "contracts": rows if complete else []}) + "\n```\n"
    return text + "## Оценка объёма и деление\nЕдиное правило; деление не требуется.\n## Не входит\nДругие изменения.\n"


@contextmanager
def sandbox():
    processes = []
    def popen(*args, **kwargs):
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(*args, **kwargs)
        processes.append(proc)
        return proc
    def run(*args, **kwargs):
        kwargs["timeout"] = 8
        start = len(processes)
        try:
            return network_guarded_real_run(*args, **kwargs)
        except subprocess.TimeoutExpired:
            for proc in processes[start:]:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            raise
    with mock.patch.object(subprocess, "Popen", popen), mock.patch.object(subprocess, "run", run):
        sb = RealGitSandbox()
        try:
            sb.setUp()
            sb.use_role_map()
            sb.add_synced_origin()
            conn = store.db()
            branch = f"task/{TASK.lower()}-contracts"
            store.insert_task(conn, TASK, "Контракты", "spec_gate", branch, config.DEFAULT_TARGET, 25.0)
            conn.close()
            wt, error = workspace.ensure(TASK, branch)
            assert error is None, error
            yield sb, Path(wt)
        finally:
            assert sb.doCleanups(), "Ошибка уборки временного стенда"


def prepare(sb, selected, foreign, alternative, state="spec_gate"):
    ref = f"refs/artifacts/{TASK}"
    rel = f"tasks/{TASK}/SPEC.md"
    disk = sb.root / rel
    disk.parent.mkdir(parents=True, exist_ok=True)
    disk.write_text(alternative if foreign else selected)
    (disk.parent / "TZ.md").write_text("ТЗ фикстуры.\n")
    payload = sb.root / ".artel" / "contract-blob"
    index = sb.root / ".artel" / "contract-index"
    payload.write_text(selected if foreign else alternative)
    sha = sb.git("hash-object", "-w", "--no-filters", str(payload)).strip()
    with mock.patch.dict(os.environ, {"GIT_INDEX_FILE": str(index)}):
        sb.git("read-tree", "--empty")
        sb.git("update-index", "--add", "--cacheinfo", f"100644,{sha},{rel}")
        tree = sb.git("write-tree").strip()
    revision = sb.git("commit-tree", tree, "-m", "Контракт фикстуры").strip()
    sb.git("update-ref", ref, revision)
    conn = store.db()
    store.update_task(conn, TASK, state=state, escalated_from="spec_audit" if state == "escalated" else None)
    store.record_fixation(conn, TASK)
    conn.close()
    return ref, disk


def snapshot(sb, wt, disk):
    # Новый читатель открывается после завершения команды и не держит транзакцию писателя.
    conn = store.db()
    try:
        row = dict(store.get_task(conn, TASK))
        steps = [dict(r) for r in store.task_steps(conn, TASK)]
    finally:
        conn.close()
    files = {p.relative_to(disk.parent).as_posix(): p.read_bytes()
             for p in disk.parent.rglob("*") if p.is_file()}
    return row, steps, (sb.git("show-ref"), sb.git("status", "--porcelain"),
                        sb.git("-C", str(wt), "status", "--porcelain"), files)


@pytest.mark.parametrize("foreign,accept_fail", [(False, False), (True, False), (False, True), (True, True)])
def test_ac8_refusal_preserves_state_and_selected_source(foreign, accept_fail):
    """Неполный выбранный источник отказывает при полном альтернативном.

    Ловит мутацию: отказ после записи zones меняет строку; журнал по дефекту даёт два события.
    """
    check = checker()
    selected = spec()
    decision = check(selected)
    assert len(decision["issues"]) == 2 and decision["refusal"]
    with sandbox() as (sb, wt):
        ref, disk = prepare(sb, selected, foreign, spec(complete=True))
        if accept_fail:
            conn = store.db()
            store.journal(conn, TASK, "fsm", spec_audit.VERDICT_ACTION, "вердикт fail; сигналы: нет")
            conn.close()
        with mock.patch.object(artifact_source, "resolve", return_value=(ref, foreign)), \
                mock.patch.object(runner, "cmd_run") as launch, \
                mock.patch.object(store, "charge", wraps=store.charge) as charge:
            # Положительный контроль того же наблюдателя, затем чистый журнал вызовов.
            runner.cmd_run(TASK)
            launch.assert_called_once_with(TASK)
            launch.reset_mock()
            # Lease уже принадлежит вызывающей сессии; его первоначальное
            # приобретение не относится к событию структурного отказа.
            conn = store.db()
            error, _ = lease.acquire(conn, TASK, "contract-probe")
            conn.close()
            assert error is None, error
            before = snapshot(sb, wt, disk)
            output = capture(lambda: fsm.cmd_approve(TASK, session_id="contract-probe", accept_audit_fail="Принято" if accept_fail else None))
            after = snapshot(sb, wt, disk)
            launch.assert_not_called()
            charge.assert_not_called()
            # Контроль после обоих снимков не меняет вход approve. Проверяем и
            # вызов, и видимость реального списания новым читателем временной БД.
            writer = store.db()
            try:
                store.charge(writer, TASK, 0.25)
                charge.assert_called_once_with(writer, TASK, 0.25)
            finally:
                writer.close()
            charged = snapshot(sb, wt, disk)
            assert charged[0]["spent_usd"] == after[0]["spent_usd"] + 0.25
        assert after[0] == before[0], output
        assert after[2] == before[2], output
        events = [r for r in after[1] if r["id"] not in {x["id"] for x in before[1]}]
        assert len(events) == 1, events
        assert events[0]["actor"] == "operator" and events[0]["action"] == "approve отклонён", events
        assert decision["refusal"] in events[0]["detail"] and decision["refusal"] in output


@pytest.mark.parametrize("foreign,kind", [(False, "fixed"), (True, "fixed"), (False, "legacy"),
                                          (True, "legacy"), (False, "justified"), (True, "justified")])
def test_ac9_repair_and_compatible_sources(foreign, kind):
    """После отказа исправленный выбранный текст продолжает обычное одобрение.

    Ловит мутацию: безусловный отказ или чтение неполного альтернативного источника блокирует исправление.
    """
    check = checker()
    with sandbox() as (sb, wt):
        ref, disk = prepare(sb, spec(), foreign, spec(complete=True))
        with mock.patch.object(artifact_source, "resolve", return_value=(ref, foreign)):
            output = capture(fsm.cmd_approve, TASK)
        assert snapshot(sb, wt, disk)[0]["state"] == "spec_gate", output
        fixed = spec(complete=True, legacy=kind != "fixed", justified=kind == "justified")
        assert check(fixed) == {"issues": [], "refusal": None}
        ref, disk = prepare(sb, fixed, foreign, spec())
        with mock.patch.object(artifact_source, "resolve", return_value=(ref, foreign)):
            output = capture(fsm.cmd_approve, TASK)
        assert snapshot(sb, wt, disk)[0]["state"] == "tests_writing", output


@pytest.mark.parametrize("foreign,reason", [(False, "audit"), (True, "audit"), (False, "zones"),
                                            (True, "zones"), (False, "d2"), (True, "d2"),
                                            (False, "source"), (True, "source")])
def test_ac8_previous_refusals_keep_priority(foreign, reason):
    """Предшествующий отказ не дополняется структурным отказом контрактов.

    Ловит мутацию: новый рубеж до D2 скрывает неверную строку ожидания зелёных AC.
    """
    check = checker()
    selected = spec()
    if reason == "zones":
        selected = selected.replace("zones: app/core.py", "zones: skills/spec-authoring.md")
    elif reason == "d2":
        selected = selected.replace("## Контекст\n", "## Контекст\nОжидаемые зелёные AC: неверно\n")
    assert check(selected)["refusal"]
    with sandbox() as (sb, wt):
        ref, disk = prepare(sb, selected, foreign, spec(complete=True))
        conn = store.db()
        if reason == "audit":
            store.journal(conn, TASK, "fsm", spec_audit.VERDICT_ACTION, "вердикт fail; сигналы: нет")
        error, _ = lease.acquire(conn, TASK, "contract-priority")
        conn.close()
        assert error is None, error
        if reason == "source":
            if foreign:
                sb.git("update-ref", "-d", ref)
            else:
                disk.unlink()
        before = snapshot(sb, wt, disk)
        with mock.patch.object(artifact_source, "resolve", return_value=(ref, foreign)):
            output = capture(lambda: fsm.cmd_approve(TASK, session_id="contract-priority"))
        after = snapshot(sb, wt, disk)
        assert after[0] == before[0] and after[2] == before[2], output
        events = [r for r in after[1] if r["id"] not in {x["id"] for x in before[1]}]
        assert len(events) == 1, events
        assert "Неполные контракты:" not in output
        assert "Неполные контракты:" not in events[0]["detail"]
        if reason == "audit":
            assert "fail" in output
        elif reason == "d2":
            from orchestrator import spec_green_check
            assert spec_green_check.check(selected)["refusal"] in output
        elif reason == "zones":
            assert "skills/spec-authoring.md" in output


@pytest.mark.parametrize("foreign,stage", [(False, "analyst_submit"), (True, "analyst_submit"),
                                           (False, "operator_submit"), (True, "operator_submit"),
                                           (False, "manual_audit"), (True, "manual_audit"),
                                           (False, "audit_return"), (True, "audit_return")])
def test_ac9_other_entries_do_not_check_contracts(foreign, stage):
    """Неполный контракт не добавляет отказ на четырёх прежних входах.

    Ловит мутацию: общий рубеж проверяет контракты независимо от стадии и блокирует аудит.
    """
    check = checker()
    selected = spec()
    assert check(selected)["refusal"]
    state = "spec_writing" if stage.endswith("submit") else "escalated" if stage == "audit_return" else "spec_gate"
    command = fsm.cmd_advance if stage.endswith("submit") else fsm.cmd_approve if stage == "audit_return" else fsm.cmd_spec_audit
    with sandbox() as (sb, wt):
        ref, disk = prepare(sb, selected, foreign, spec(complete=True), state)
        with mock.patch.object(artifact_source, "resolve", return_value=(ref, foreign)), \
                mock.patch.object(runner, "step_role", return_value="analyst" if stage == "analyst_submit" else None):
            output = capture(command, TASK)
        assert "Неполные контракты:" not in output
        assert snapshot(sb, wt, disk)[0]["state"] == ("spec_gate" if stage == "operator_submit" else "spec_audit"), output
