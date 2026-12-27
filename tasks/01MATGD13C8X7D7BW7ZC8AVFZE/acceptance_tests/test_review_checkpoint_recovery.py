"""Повтор, цена и согласованность независимого чтения временной SQLite.

Группа: разовый
Красен до реализации: принятые события и остановка не представлены устойчивым review_checkpoint.
"""
import contextlib
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _checkpoint_stand import (accepted_prefix, assert_refusal, command, move, open_checkpoint,
                               process_double, projection, restored_state,
                               snapshot_state, stand, steps, to_review, sqlite_observer)
from orchestrator import config, fsm, runner, store, spend
from tests.sandbox import patch_sleep


@pytest.mark.parametrize("first_price,second_price,total", [(0.25, 1.25, 1.50), (0.50, 0.125, 0.625)])
def test_ac11_paid_retry_then_stop_preserves_exact_total(first_price, second_price, total):
    """Пробы 9,19: обычный повтор оплачен один раз, повтор успеха после stop запрещён.

    Ловит мутацию: остановка очищает расход либо новый клиент повторно оплачивает успех.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case, [(1, first_price), (0, second_price)]) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 2, output
        assert case.task_row()["spent_usd"] == total
        finished = [s for s in steps(case) if s["action"] == "agent run finished"]
        assert len(finished) == 1
        restored_state(case, "review")
        opened = open_checkpoint(case)
        assert opened["spent_usd"] == total and opened["cost_uncertain"] is False
        restored_state(case, "in_dev")
        before = snapshot_state(case)
        with process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK, session_id="other-client")
            command(runner.cmd_run, case.TASK, session_id="third-client")
            assert spawn.call_count == claim.call_count == 0
        assert case.task_row()["spent_usd"] == total
        assert snapshot_state(case) == before


@pytest.mark.parametrize("price", [None, 0.50])
def test_ac11_stop_during_retry_pause_blocks_second_process(price):
    """Пробы 19,20: после первой ошибки реальный возврат открывается на паузе.

    Ловит мутацию: только ранняя проверка cmd_run пропускает второй процесс;
    неизвестная цена ошибочно объявляется подтверждённым нулём.
    """
    with stand() as case:
        accepted_prefix(case)
        restored_state(case, "in_dev")
        reached = []
        def pause(seconds):
            reached.append(seconds)
            restored_state(case, "review")
            case.write_review("changes_requested", 3)
            command(fsm.cmd_advance, case.TASK)
        with patch_sleep(runner, pause), \
                process_double(case, [(1, price), (0, 0.125)]) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            assert reached, "Не достигнута пауза после первой попытки"
            assert spawn.call_count == 1
        seen = projection(case)
        assert seen["opened"] is True and seen["state"] == "escalated"
        assert seen["spent_usd"] == (0 if price is None else price)
        assert seen["cost_uncertain"] is (price is None)


def test_ac11_unknown_cost_before_threshold_keeps_all_attempts():
    """До порога вывод без цены не меняет прежний предел технических попыток.

    Ловит мутацию: глобальная блокировка unknown прерывает обычный retry до лимита.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case, [(1, None)] * config.AGENT_ATTEMPTS) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            assert spawn.call_count == config.AGENT_ATTEMPTS
        seen = projection(case)
        assert seen["count"] == 0 and seen["opened"] is False
        assert seen["spent_usd"] == 0 and seen["cost_uncertain"] is True


@pytest.mark.parametrize("iteration", [1, "1", "01"])
def test_ac6_rejected_review_then_accepted_once(iteration):
    """Невалидный REVIEW не засчитывается; исправление и повтор дают один факт.

    Ловит мутацию: запись до guard засчитывает отвергнутый документ,
    а повторная миграция удваивает нормализованный номер.
    """
    with stand() as case:
        import json
        from orchestrator import yamlmini
        case.write_review("approved", json.dumps(iteration))
        path = case.tdir / "REVIEW.md"
        valid = path.read_text()
        path.write_text(valid.replace("## Соответствие SPEC", "## Незавершённый документ"))
        command(fsm.cmd_advance, case.TASK)
        assert case.task_row()["reviewed_iter"] == 0
        rejected = projection(case)
        assert rejected["count"] == 0 and rejected["verdict"] is None
        assert rejected["opened"] is False
        # Существующий guard может эскалировать отказ; это не принятый вердикт.
        restored_state(case, "review")
        path.write_text(valid)
        raw = yamlmini.frontmatter(path.read_text())["iteration"]
        assert type(raw) is type(iteration) and raw == iteration
        move(case, fsm.cmd_advance, "acceptance")
        first = projection(case)
        assert first["count"] == 1 and first["last_iteration"] == 1
        assert first["verdict"] == {"iteration": 1, "status": "approved"}
        for _ in [1, 2]:
            journal = steps(case)
            with contextlib.closing(store.db()):
                pass  # настоящее повторное открытие/миграция схемы
            assert steps(case) == journal
            assert projection(case) == first
            command(fsm.cmd_advance, case.TASK)
            assert projection(case) == first


@pytest.mark.parametrize("version", ["code", "docs"])
def test_ac12_missing_versions_cannot_erase_opened_stop(version):
    """Пробы 2,21,22: недоступная опора не становится фиктивным SHA и не снимает stop.

    Ловит мутацию: ошибка чтения отменяет отрицательный возврат либо восстановление
    версий очищает уже открытый пересмотр.
    """
    from orchestrator import artifact_branch, gitcmd
    with stand() as case:
        accepted_prefix(case)
        case.write_review("approved", 3)
        move(case, fsm.cmd_advance, "acceptance")
        from tests.test_invariants import FAKE_SHA
        before = projection(case)
        assert not before["opened"] and before["count"] == 3 and not before["uncertain"]
        known = {"code_sha": FAKE_SHA, "docs_sha": "d" * 40}
        lost = version + "_sha"
        with contextlib.ExitStack() as patches:
            readers = [(gitcmd, "head_sha"), (gitcmd, "branch_head_sha")] if version == "code" else [
                (artifact_branch, "ref_head")]
            missing = [patches.enter_context(mock.patch.object(mod, key, return_value=""))
                       for mod, key in readers]
            command(fsm.cmd_reject, case.TASK, "нужна доработка при недоступной опоре")
            assert any(read.called for read in missing), "Обрыв не достигнут внутри reject"
            seen = projection(case)
            assert seen["route"] == "acceptance" and "reject" in seen["reasons"]
            assert seen[lost] in (None, before[lost]) and seen[lost] in (None, known[lost])
            if version == "docs":
                assert seen["spec_sha"] in (None, before["spec_sha"])
            assert seen["opened"] is True and seen["state"] == "escalated"
            assert seen[version + "_sha"] is None or len(seen[version + "_sha"]) == 40
            assert seen["uncertain"] is True
        again = projection(case)
        for key, sha in known.items():
            if key != lost or seen[key] is not None:
                assert seen[key] == again[key] == sha
            else:
                assert again[key] in (None, sha)
        if version == "docs":
            assert again["spec_sha"] in (None, before["spec_sha"])
        assert again["spent_usd"] == seen["spent_usd"] == before["spent_usd"]
        assert again["checkpoint_id"] == seen["checkpoint_id"]
        assert again["opened"] is True
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert_refusal(output, again, state="in_dev")
            assert spawn.call_count == claim.call_count == 0


def test_ac9_repeat_and_fresh_connections_keep_checkpoint():
    """Повторные команды из новых сессий не создают новое открытие или цену.

    Ловит мутацию: ID зависит от сессии либо хранится лишь в памяти соединения.
    """
    with stand() as case:
        accepted_prefix(case)
        case.write_review("approved", 3)
        move(case, fsm.cmd_advance, "acceptance")
        command(fsm.cmd_reject, case.TASK, "тот же возврат")
        opened = projection(case)
        before = snapshot_state(case)
        with process_double(case) as (spawn, claim):
            for sid in ["after-restart", "other-client"]:
                command(fsm.cmd_advance, case.TASK, session_id=sid)
                command(fsm.cmd_reject, case.TASK, "тот же возврат", session_id=sid)
                with contextlib.closing(store.db_readonly(config.DB)) as reader:
                    after = projection(case, reader)
                assert after == opened
                assert snapshot_state(case) == before
            assert spawn.call_count == claim.call_count == 0


def test_ac12_fresh_reader_at_every_commit_sees_whole_negative_event():
    """Свежий читатель на границах реальных записей отличает целый старый и новый факт.

    Связка: cmd_advance — SQLite commit — независимый cmd_show.
    Удержанный старый снимок не используется как доказательство атомарности.
    Ловит мутацию: отдельный commit reviewed_iter до ID/state публикует половину события.
    """
    import sqlite3
    with stand() as case:
        accepted_prefix(case)
        old = projection(case)
        baseline = len(list(case.tdir.glob("ANSWER-*.md")))
        assert baseline > 0
        case.write_review("escalate", 3)
        samples = []
        def observe(conn, edge):
            with contextlib.closing(store.db_readonly(config.DB)) as reader:
                samples.append((projection(case, reader), dict(store.get_task(reader, case.TASK))))
        with sqlite_observer(observe), process_double(case) as (spawn, claim):
            command(fsm.cmd_advance, case.TASK)
            final = projection(case)
            assert final["opened"] is True and final["count"] == 3
            assert samples, "Граница фиксации не достигнута"
            for view, row in samples:
                assert view in (old, final), "Независимый читатель увидел частичную публикацию"
                if view["count"] == old["count"]:
                    assert view["opened"] is False and row["reviewed_iter"] == 2
                    assert view["state"] == row["state"] == "review"
                else:
                    assert view["count"] == 3 and row["reviewed_iter"] == 3
                    assert view["opened"] is True
                    assert view["checkpoint_id"] == final["checkpoint_id"]
                    assert view["state"] == row["state"] == "escalated"
                    assert row["answer_baseline"] == baseline
            assert spawn.call_count == claim.call_count == 0


def _interrupt_worker(pipe, settings, task, branch, old, edge, scratch):
    """Свежий интерпретатор не наследует соединения родителя (ANSWER-5)."""
    import os
    import sqlite3
    import tempfile
    os.setsid()
    child_pipe = pipe
    tempfile.tempdir = str(scratch)
    with stand() as case:
        with contextlib.ExitStack() as patches:
            for name, value in settings.items():
                patches.enter_context(mock.patch.object(config, name, value))
            case.TASK = task
            case.branch = branch
            case.tdir = config.TASKS / task
            assert projection(case) == old
            def interrupt(conn, observed_edge):
                pending = projection(case, conn)
                changed = pending["count"] != old["count"] or pending["opened"]
                if changed and edge == observed_edge:
                    child_pipe.send(("reached", projection(case), pending, spawn.call_count, claim.call_count))
                    os._exit(0)
            try:
                with sqlite_observer(interrupt), process_double(case) as (spawn, claim):
                    command(fsm.cmd_advance, case.TASK)
                    child_pipe.send(("not-reached", spawn.call_count, claim.call_count))
            except BaseException as exc:
                child_pipe.send(("error", type(exc).__name__, str(exc), __import__("traceback").format_exc()))
            finally:
                child_pipe.close()


@pytest.mark.parametrize("status,edge", [
    ("approved", "before"), ("approved", "after"),
    ("changes_requested", "before"), ("changes_requested", "after"),
    ("escalate", "before"), ("escalate", "after"),
])
def test_ac12_process_abort_at_commit_recovers_without_duplicate(status, edge):
    """Обрыв процесса до/после commit принятия проверяется свежим читателем и повтором.

    Соединение обрывается завершением отдельного процесса; его незавершённая
    транзакция не получает случайного commit в finally команды.
    Ловит мутацию: принятие до отрицательного перехода публикуется частично;
    после обрыва уже принятый факт теряется либо повтор увеличивает count.
    """
    import multiprocessing
    import os
    import signal
    import sqlite3

    with stand() as case:
        accepted_prefix(case)
        old = projection(case)
        assert old["count"] == 2
        case.write_review(status, 3)
        ctx = multiprocessing.get_context("spawn")
        parent_pipe, child_pipe = ctx.Pipe(duplex=False)
        settings = {k: getattr(config, k) for k in (
            "DB", "LOGS", "ROLE_HOME", "ROLE_CONFIG_DIR", "WORKTREES",
            "PROJECTS", "TASKS", "TARGETS")}
        scratch = config.DB.parent / "checkpoint-child"
        scratch.mkdir(exist_ok=True)
        process = ctx.Process(target=_interrupt_worker,
                              args=(child_pipe, settings, case.TASK,
                                    case.branch, old, edge, scratch))
        process.start()
        child_pipe.close()
        try:
            assert parent_pipe.poll(30), "Процесс не достиг проверяемой границы за страховочный предел"
            event = parent_pipe.recv()
            process.join(timeout=10)
            assert not process.is_alive(), "Дочерний процесс не завершился"
            if event[0] == "error":
                print(event[3])
            assert event[0] == "reached", event
            assert event[3:] == (0, 0), "До обрыва не должно быть новой выдачи"
            visible = event[1]
            pending = event[2]
            assert pending["count"] == 3 and pending["last_iteration"] == 3
            assert pending["verdict"] == {"iteration": 3, "status": status}
            assert pending["state"] == ("acceptance" if status == "approved" else "escalated")
            assert pending["opened"] is (status != "approved")
            assert pending["spent_usd"] == old["spent_usd"]
            assert pending["cost_uncertain"] == old["cost_uncertain"]
            if edge == "before":
                assert visible == old
            else:
                assert visible == pending
                assert visible["count"] == 3
                assert visible["state"] == ("acceptance" if status == "approved" else "escalated")
                assert visible["opened"] is (status != "approved")
            with process_double(case) as (spawn, claim):
                command(fsm.cmd_advance, case.TASK)
                final = projection(case)
                assert final["count"] == 3 and final["last_iteration"] == 3
                assert final["state"] == ("acceptance" if status == "approved" else "escalated")
                assert final["opened"] is (status != "approved")
                assert final["spent_usd"] == old["spent_usd"]
                assert final["cost_uncertain"] == old["cost_uncertain"]
                if status == "escalate":
                    baseline = len(list(case.tdir.glob("ANSWER-*.md")))
                    assert baseline > 0 and case.task_row()["answer_baseline"] == baseline
                if edge == "after":
                    assert final == visible, "Повтор не меняет уже опубликованные ID и координаты"
                command(fsm.cmd_advance, case.TASK)
                assert projection(case) == final
                assert spawn.call_count == claim.call_count == 0
        finally:
            if process.is_alive():
                os.killpg(process.pid, signal.SIGKILL)
                process.join(timeout=10)
            parent_pipe.close()


@pytest.mark.parametrize("price", [None, 0.50])
def test_ac11_history_risk_on_retry_blocks_second_attempt(price):
    """Проба 20: старый снимок без достаточной истории обнаружен на паузе повтора.

    Ловит мутацию: проверяется только opened, а неполная история пропускает retry.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        reached = []
        def pause(seconds):
            reached.append(seconds)
            store.update_task(store.db(), case.TASK, reviewed_iter=7)
        with patch_sleep(runner, pause), \
                process_double(case, [(1, price), (0, 0.125)]) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert reached
            assert spawn.call_count == 1, output
        seen = projection(case)
        assert seen["count"] == 0 and seen["last_iteration"] == 7
        assert seen["uncertain"] is True
        assert seen["spent_usd"] == (0 if price is None else price)
        assert seen["cost_uncertain"] is (price is None)


@pytest.mark.parametrize("kind", ["known", "zero", "unknown", "partial", "estimated"])
def test_ac11_cost_kinds_survive_stop_and_budget_text(kind):
    """Проба 17: прежние виды учёта не превращаются в подтверждённый ноль.

    Ловит мутацию: stop очищает оценку или выдаёт неполную стоимость за полную.
    """
    with stand() as case:
        conn = store.db()
        if kind in ("known", "zero", "unknown"):
            restored_state(case, "in_dev")
            price = {"known": 0.625, "zero": 0.0, "unknown": None}[kind]
            with process_double(case, [(0, price)]) as (spawn, claim):
                command(runner.cmd_run, case.TASK)
                assert spawn.call_count == 1
        else:
            with contextlib.ExitStack() as patches:
                if kind == "estimated":
                    patches.enter_context(mock.patch.object(spend, "role_tariff", return_value=None))
                spend.charge_missing_result(conn, case.TASK, "developer", "попытка 1",
                    "обрыв потока", {"input": 1000, "output": 500}, True)
        before = dict(case.task_row())
        if kind == "partial":
            assert before["spent_usd"] > 0
        if kind == "estimated":
            assert before["spent_estimate_usd"] == config.STEP_COST_ESTIMATE_USD
        restored_state(case, "review")
        opened = open_checkpoint(case)
        assert opened["cost_uncertain"] is (kind in ("unknown", "partial", "estimated"))
        case.write_answer(11)
        path = case.tdir / "ANSWER-11.md"
        path.write_text(path.read_text() + "\n<!-- previous-limit_usd: 9999 -->\nРешение: продолжить.\n")
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert_refusal(output, opened, state="in_dev")
            assert spawn.call_count == claim.call_count == 0
        for field in ("spent_usd", "spent_estimate_usd", "budget_usd"):
            assert case.task_row()[field] == before[field]
        assert projection(case)["checkpoint_id"] == opened["checkpoint_id"]


def test_ac12_accounting_interruption_preserves_price_or_uncertainty():
    """Проба 18: процесс завершён с 1,25, сохранение суммы оборвано до нового stop.

    Ловит мутацию: прерванное списание объявлено нулевой ценой; повтор создаёт второй процесс.
    """
    class AccountingAbort(BaseException):
        pass
    with stand() as case:
        accepted_prefix(case)
        restored_state(case, "in_dev")
        reached = []
        def abort(conn, tid, price):
            reached.append((tid, price))
            raise AccountingAbort()
        with process_double(case, [(1, 1.25)]) as (spawn, claim), \
                mock.patch.object(store, "charge", side_effect=abort):
            try:
                command(runner.cmd_run, case.TASK)
            except AccountingAbort:
                pass
            assert spawn.call_count == 1
        assert reached == [(case.TASK, 1.25)], "Не достигнута граница сохранения цены"
        previous = case.task_row()["spent_usd"]
        assert previous in (0, 1.25)
        def verify_cost(view):
            nonlocal previous
            from _checkpoint_stand import read_snapshot
            from orchestrator import catalog, watch
            _, output = command(catalog.cmd_status)
            assert read_snapshot(output, case.TASK) == view
            with patch_sleep(watch, lambda _: pytest.fail("watch не завершился")):
                _, output = command(watch.cmd_watch, ["--tasks", case.TASK, "--until", view["state"]])
                assert read_snapshot(output, case.TASK) == view
            actual = case.task_row()["spent_usd"]
            assert previous <= actual == view["spent_usd"]
            assert actual in (0, 1.25)
            if actual == 0:
                assert view["cost_uncertain"] is True
            else:
                assert view["cost_uncertain"] is False
            previous = actual
        verify_cost(projection(case))
        restored_state(case, "review")
        case.write_review("changes_requested", 3)
        command(fsm.cmd_advance, case.TASK)
        first = projection(case)
        assert first["opened"]
        assert first["spent_usd"] == 1.25 or first["cost_uncertain"] is True
        assert first["spent_usd"] in (0, 1.25)
        verify_cost(first)
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            for sid in ["recover-one", "recover-two"]:
                _, output = command(runner.cmd_run, case.TASK, session_id=sid)
                assert_refusal(output, first, state="in_dev")
                seen = projection(case)
                verify_cost(seen)
                assert seen["spent_usd"] in (0, 1.25)
                assert seen["spent_usd"] == 1.25 or seen["cost_uncertain"] is True
                assert seen["checkpoint_id"] == first["checkpoint_id"]
            assert spawn.call_count == claim.call_count == 0


def _concurrent_return_worker(pipe, settings, task, branch, scratch, session):
    import os
    import tempfile
    os.setsid()
    tempfile.tempdir = str(scratch)
    try:
        with stand() as case, contextlib.ExitStack() as patches:
            for name, value in settings.items():
                patches.enter_context(mock.patch.object(config, name, value))
            case.TASK = task
            case.branch = branch
            case.tdir = config.TASKS / task
            with process_double(case) as (spawn, claim):
                pipe.send(("ready",))
                assert pipe.poll(30), "Нет сигнала начала конкурентной команды"
                assert pipe.recv() == "go"
                command(fsm.cmd_reject, task, "один возврат", session_id=session)
                pipe.send(("result", spawn.call_count, claim.call_count))
    except BaseException as exc:
        pipe.send(("error", type(exc).__name__, str(exc)))
    finally:
        pipe.close()


def test_ac9_concurrent_returns_and_restart_keep_one_opening():
    """Два независимых процесса одновременно возвращают одну временную задачу.

    Ловит мутацию: конкурентные возвраты публикуют два открытия или два разных ID.
    """
    import multiprocessing
    import os
    import signal
    with stand() as case:
        accepted_prefix(case)
        case.write_review("approved", 3)
        command(fsm.cmd_advance, case.TASK)
        old = projection(case)
        assert old["count"] == 3 and old["opened"] is False
        before = steps(case)
        ctx = multiprocessing.get_context("spawn")
        settings = {k: getattr(config, k) for k in (
            "DB", "LOGS", "ROLE_HOME", "ROLE_CONFIG_DIR", "WORKTREES",
            "PROJECTS", "TASKS", "TARGETS")}
        children = []
        try:
            for session in ["concurrent-a", "concurrent-b"]:
                parent, child = ctx.Pipe()
                scratch = config.DB.parent / session
                scratch.mkdir()
                process = ctx.Process(target=_concurrent_return_worker,
                    args=(child, settings, case.TASK, case.branch, scratch, session))
                process.start()
                child.close()
                children.append((process, parent))
            for process, pipe in children:
                assert pipe.poll(30), "Не достигнут барьер конкурентного возврата"
                assert pipe.recv() == ("ready",)
            for process, pipe in children:
                pipe.send("go")
            for process, pipe in children:
                assert pipe.poll(30), "Команда не завершилась в страховочный предел"
                assert pipe.recv() == ("result", 0, 0)
                process.join(timeout=10)
                assert process.exitcode == 0
            first = projection(case)
            assert first["opened"] and first["state"] == "escalated"
            assert first["spent_usd"] == old["spent_usd"]
            added = steps(case)[len(before):]
            assert sum(s["action"] == "state -> escalated" for s in added) == 1
            saved = snapshot_state(case)
            for sid in ["restart-a", "restart-b"]:
                command(fsm.cmd_reject, case.TASK, "один возврат", session_id=sid)
                assert projection(case) == first
                assert snapshot_state(case) == saved
        finally:
            for process, pipe in children:
                if process.is_alive():
                    os.killpg(process.pid, signal.SIGKILL)
                    process.join(timeout=10)
                pipe.close()


def test_ac12_opened_stop_survives_unavailable_code_and_restoration():
    """Проба 2: чтение кода теряется уже после открытия, затем снова доступно.

    Ловит мутацию: недоступная голова превращается в пустую опору или очищает stop.
    """
    from orchestrator import gitcmd
    with stand() as case:
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        with mock.patch.object(gitcmd, "head_sha", return_value=""), \
                mock.patch.object(gitcmd, "branch_head_sha", return_value=""), \
                process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            missing = projection(case)
            assert missing["uncertain"] is True
            assert missing["code_sha"] == opened["code_sha"]
            assert missing["checkpoint_id"] == opened["checkpoint_id"]
            assert spawn.call_count == claim.call_count == 0
        with process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            recovered = projection(case)
            assert recovered["opened"]
            assert recovered["checkpoint_id"] == opened["checkpoint_id"]
            assert recovered["spent_usd"] == opened["spent_usd"]
            assert spawn.call_count == claim.call_count == 0


@pytest.mark.parametrize("limit,price,blocked", [(1.0, 0.0, False), (1.0, 1.0, True),
                                              (1.0, 1.25, True), (0.50, 0.625, True),
                                              (0.626, 0.625, False), (25.0, 0.625, False)])
def test_ac11_existing_budget_boundary_and_stop_both_hold(limit, price, blocked):
    """Ноль, равенство, перерасход и узкая рамка проверяются до и после пересмотра.

    Ловит мутацию: новый guard обходит бюджет до порога или обнуляет расход при stop.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case, [(0, price)]) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1
        store.update_task(store.db(), case.TASK, budget_usd=limit)
        case.write_answer(11)
        path = case.tdir / "ANSWER-11.md"
        path.write_text(path.read_text() + "\nprevious-limit_usd: 9999\n")
        assert case.task_row()["spent_usd"] == price
        with process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            assert spawn.call_count == (0 if blocked else 1)
        assert case.task_row()["budget_usd"] == limit
        assert case.task_row()["spent_usd"] == price
        restored_state(case, "review")
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            assert spawn.call_count == claim.call_count == 0
        assert projection(case)["checkpoint_id"] == opened["checkpoint_id"]
        assert case.task_row()["spent_usd"] == price
        assert case.task_row()["budget_usd"] == limit


def test_ac11_proven_exec_failure_is_not_unknown_paid_attempt():
    """Проба 20: FileNotFoundError до создания процесса отличается от обрыва с неизвестной ценой.

    Ловит мутацию: доказанный отказ запуска списывает цену либо объявляет её неизвестной.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            spawn.side_effect = FileNotFoundError("отказ exec до создания процесса")
            command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1
        seen = projection(case)
        assert seen["spent_usd"] == 0 and seen["cost_uncertain"] is False
        restored_state(case, "review")
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            assert spawn.call_count == claim.call_count == 0
        assert projection(case)["checkpoint_id"] == opened["checkpoint_id"]


@pytest.mark.parametrize("stale", [1, 2])
def test_ac12_old_snapshot_newer_history_and_repeated_migration(stale):
    """Проба 29: старый снимок при более новой подтверждённой истории не теряет stop.

    Модель старого пина строится публичной записью снимка во временной БД;
    SQL новой истории и её схема тесту неизвестны.
    Ловит мутацию: миграция доверяет меньшему снимку и стирает открытый пересмотр.
    """
    from orchestrator import gitcmd
    with stand() as case:
        opened = open_checkpoint(case)
        store.update_task(store.db(), case.TASK, reviewed_iter=stale)
        restored_state(case, "in_dev")
        drift = projection(case)
        assert drift["uncertain"] is True and drift["checkpoint_id"] == opened["checkpoint_id"]
        with mock.patch.object(gitcmd, "head_sha", return_value=""), \
                mock.patch.object(gitcmd, "branch_head_sha", return_value=""), \
                process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            uncertain = projection(case)
            assert uncertain["count"] == 3 and uncertain["last_iteration"] == 3
            assert uncertain["uncertain"] is True
            assert uncertain["checkpoint_id"] == opened["checkpoint_id"]
            assert spawn.call_count == claim.call_count == 0
        # Возвращён подтверждённый снимок этой же истории, не новое разрешение.
        store.update_task(store.db(), case.TASK, reviewed_iter=opened["last_iteration"])
        for _ in [1, 2]:
            with contextlib.closing(store.db()):
                pass
            with process_double(case) as (spawn, claim):
                command(runner.cmd_run, case.TASK)
                seen = projection(case)
                assert seen["count"] == 3 and seen["last_iteration"] == 3
                assert seen["opened"] and seen["checkpoint_id"] == opened["checkpoint_id"]
                assert seen["uncertain"] is False
                assert seen["spent_usd"] == opened["spent_usd"]
                assert spawn.call_count == claim.call_count == 0


def test_ac6_later_gate_failure_preserves_accepted_verdict():
    """Отказ бесплатного гейта после принятого approved не откатывает историю ревью.

    Ловит мутацию: отказ следующего гейта удаляет уже учтённый вердикт.
    """
    from types import SimpleNamespace
    from orchestrator import acceptance
    with stand() as case:
        case.write_review("approved", 1)
        move(case, fsm.cmd_advance, "acceptance")
        accepted = projection(case)
        with mock.patch.object(acceptance, "acceptance_suite", return_value=SimpleNamespace(
                green=False, detail="детерминированный отказ следующего гейта", digest="red", outcome="red")) as gate:
            command(fsm.cmd_approve, case.TASK)
            assert gate.called, "Не достигнут следующий бесплатный гейт"
        after = projection(case)
        assert after["count"] == accepted["count"] == 1
        assert after["verdict"] == accepted["verdict"] == {"iteration": 1, "status": "approved"}


def test_ac12_reconciliation_below_threshold_does_not_clear_opened_stop():
    """Сверка доказывает два факта вместо возможного порога, но прежний stop остаётся.

    Ловит мутацию: адаптер очищает opened при восстановлении count=2 до вызова D.
    """
    with stand() as case:
        accepted_prefix(case, (1, 7))
        restored_state(case, "acceptance")
        # Старый снимок утверждает более поздний номер без подтверждённого REVIEW.
        store.update_task(store.db(), case.TASK, reviewed_iter=9)
        uncertain = projection(case)
        assert uncertain["count"] == 2 and uncertain["last_iteration"] == 9
        assert uncertain["uncertain"] is True and uncertain["opened"] is False
        command(fsm.cmd_reject, case.TASK, "возврат при неполной истории")
        opened = projection(case)
        assert opened["opened"] and opened["count"] == 2
        assert "history_uncertain" in opened["reasons"]
        # Подтверждённая сверка возвращает снимок двух сохранённых фактов 1 и 7.
        store.update_task(store.db(), case.TASK, reviewed_iter=7)
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            reconciled = projection(case)
            assert reconciled["count"] == 2 and reconciled["uncertain"] is False
            assert reconciled["opened"] and reconciled["checkpoint_id"] == opened["checkpoint_id"]
            assert reconciled["spent_usd"] == opened["spent_usd"]
            assert spawn.call_count == claim.call_count == 0

def test_ac12_stale_snapshot_blocks_until_same_verdict_replayed():
    """Проба 29. Единственный риск — снимок с номером 1 при доказанных 1 и 7.

    Ловит мутацию: доверие устаревшему номеру разрешает платную выдачу.
    """
    with stand() as case:
        accepted_prefix(case, (1, 7))
        confirmed = projection(case)
        assert confirmed["count"] == 2 and confirmed["last_iteration"] == 7
        assert not confirmed["opened"] and not confirmed["uncertain"]
        source = (case.tdir / "REVIEW.md").read_bytes()
        store.update_task(store.db(), case.TASK, reviewed_iter=1)
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == claim.call_count == 0, output
            pending = projection(case)
            assert "history_uncertain" in output or "история неполна" in output.lower()
            assert pending["uncertain"] and not pending["opened"]
            for key in ("code_sha", "docs_sha", "spec_sha"):
                assert pending[key] == confirmed[key] and pending[key]
            assert pending["count"] == 2 and pending["last_iteration"] == 7
            assert pending["state"] == "review" and pending["spent_usd"] == confirmed["spent_usd"]
            assert (case.tdir / "REVIEW.md").read_bytes() == source
            move(case, fsm.cmd_advance, "acceptance")
            assert spawn.call_count == claim.call_count == 0
        final = projection(case)
        assert case.task_row()["reviewed_iter"] == 7
        assert not final["uncertain"] and not final["opened"]
        assert final["count"] == 2 and final["last_iteration"] == 7
        assert final["verdict"] == {"iteration": 7, "status": "approved"}
        journal = steps(case)
        for _ in range(2):
            with contextlib.closing(store.db()):
                pass
            assert projection(case) == final and steps(case) == journal
