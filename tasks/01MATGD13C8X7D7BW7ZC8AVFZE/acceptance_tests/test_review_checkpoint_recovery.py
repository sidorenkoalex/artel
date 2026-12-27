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
from _checkpoint_stand import (accepted_prefix, command, move, open_checkpoint,
                               process_double, projection, restored_state,
                               snapshot_state, stand, steps, to_review)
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
        case.write_review("approved", iteration)
        path = case.tdir / "REVIEW.md"
        valid = path.read_text()
        path.write_text(valid.replace("## Соответствие SPEC", "## Незавершённый документ"))
        command(fsm.cmd_advance, case.TASK)
        assert case.task_row()["reviewed_iter"] == 0
        # Существующий guard может эскалировать отказ; это не принятый вердикт.
        restored_state(case, "review")
        path.write_text(valid)
        move(case, fsm.cmd_advance, "acceptance")
        first = projection(case)
        assert first["count"] == 1 and first["last_iteration"] == 1
        assert first["verdict"] == {"iteration": 1, "status": "approved"}
        for _ in [1, 2]:
            with contextlib.closing(store.db()):
                pass  # настоящее повторное открытие/миграция схемы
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
        target, name = (gitcmd, "head_sha") if version == "code" else (artifact_branch, "ref_head")
        with mock.patch.object(target, name, return_value="") as missing:
            command(fsm.cmd_reject, case.TASK, "нужна доработка при недоступной опоре")
            seen = projection(case)
            assert missing.called
            assert seen["opened"] is True and seen["state"] == "escalated"
            assert seen[version + "_sha"] is None or len(seen[version + "_sha"]) == 40
            assert seen["uncertain"] is True
        again = projection(case)
        assert again["checkpoint_id"] == seen["checkpoint_id"]
        assert again["opened"] is True
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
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
        case.write_review("escalate", 3)
        samples = []
        real_connect = sqlite3.connect
        observing = False
        def observe():
            nonlocal observing
            if observing:
                return
            observing = True
            try:
                with contextlib.closing(store.db_readonly(config.DB)) as reader:
                    samples.append((projection(case, reader), dict(store.get_task(reader, case.TASK))))
            finally:
                observing = False
        def connect(*args, **kwargs):
            base = kwargs.get("factory", sqlite3.Connection)
            class ObservedConnection(base):
                def commit(self):
                    observe()
                    result = super().commit()
                    observe()
                    return result
                def execute(self, sql, parameters=()):
                    result = super().execute(sql, parameters)
                    if str(sql).strip().upper().startswith(("COMMIT", "END")):
                        observe()
                    return result
            if not observing and args and str(args[0]) == str(config.DB):
                kwargs["factory"] = ObservedConnection
            return real_connect(*args, **kwargs)
        with mock.patch.object(sqlite3, "connect", side_effect=connect), \
                process_double(case) as (spawn, claim):
            command(fsm.cmd_advance, case.TASK)
            final = projection(case)
            assert final["opened"] is True and final["count"] == 3
            assert samples, "Граница фиксации не достигнута"
            for view, row in samples:
                if view["count"] == old["count"]:
                    assert view["opened"] is False and row["reviewed_iter"] == 2
                    assert view["state"] == row["state"] == "review"
                else:
                    assert view["count"] == 3 and row["reviewed_iter"] == 3
                    assert view["opened"] is True
                    assert view["checkpoint_id"] == final["checkpoint_id"]
                    assert view["state"] == row["state"] == "escalated"
                    assert row["answer_baseline"] is not None
            assert spawn.call_count == claim.call_count == 0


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
        parent_pipe, child_pipe = multiprocessing.get_context("fork").Pipe(duplex=False)
        def worker():
            os.setsid()
            parent_pipe.close()
            original_connect = sqlite3.connect
            original_db = store.db
            held_connections = []
            def retained_db():
                conn = original_db()
                held_connections.append(conn)
                conn.monitor_commit = True
                return conn
            busy = False
            def connect(*args, **kwargs):
                base = kwargs.get("factory", sqlite3.Connection)
                class InterruptibleConnection(base):
                    def commit(self):
                        nonlocal busy
                        if busy:
                            return super().commit()
                        busy = True
                        try:
                            pending = projection(case, self)
                            changed = pending["count"] != old["count"] or pending["opened"]
                            if changed and edge == "before":
                                child_pipe.send(("reached", projection(case), pending))
                                os._exit(0)
                            result = super().commit()
                            if changed and edge == "after":
                                child_pipe.send(("reached", projection(case), pending))
                                os._exit(0)
                            return result
                        finally:
                            busy = False
                if args and str(args[0]) == str(config.DB) and not busy:
                    kwargs["factory"] = InterruptibleConnection
                return original_connect(*args, **kwargs)
            try:
                with mock.patch.object(sqlite3, "connect", side_effect=connect), \
                        mock.patch.object(store, "db", side_effect=retained_db), \
                        process_double(case) as (spawn, claim):
                    command(fsm.cmd_advance, case.TASK)
                    child_pipe.send(("not-reached", spawn.call_count, claim.call_count))
            except BaseException as exc:
                child_pipe.send(("error", type(exc).__name__, str(exc), __import__("traceback").format_exc()))
            finally:
                child_pipe.close()
        process = multiprocessing.get_context("fork").Process(target=worker)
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
            visible = event[1]
            if edge == "before":
                assert visible == old
            else:
                assert visible["count"] == 3
                assert visible["state"] == ("acceptance" if status == "approved" else "escalated")
                assert visible["opened"] is (status != "approved")
            with process_double(case) as (spawn, claim):
                command(fsm.cmd_advance, case.TASK)
                final = projection(case)
                assert final["count"] == 3 and final["last_iteration"] == 3
                assert final["state"] == ("acceptance" if status == "approved" else "escalated")
                assert final["opened"] is (status != "approved")
                command(fsm.cmd_advance, case.TASK)
                assert projection(case) == final
                assert spawn.call_count == claim.call_count == 0
        finally:
            if process.is_alive():
                os.killpg(process.pid, signal.SIGKILL)
                process.join(timeout=10)
            parent_pipe.close()
