"""Восстановление после отказа и сохранение прежних рубежей перехода.

Группа: разовый
Красен до реализации: отсутствует evaluate и подключение явной сдачи к advance.
"""
import copy
import importlib.util
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _submission_commands import command_sandbox
from orchestrator import fsm, github_adapter, store


def test_ac9_corrected_delivery_transitions_once():
    """После draft пересдаётся тот же комплект; повторный advance не создаёт второй PR.

    Ловит мутацию: отказ оставляет лок либо повторный вход повторяет
    фиксацию и открытие PR; сравниваются строка, ссылки и вызовы хостинга.
    """
    with command_sandbox("draft-complete") as (case, spec, files, submission):
        assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
        from orchestrator import test_submission
        assert hasattr(test_submission, "evaluate"), "функции ещё нет"
        evaluate = test_submission.evaluate
        observations, hosting = [], []
        def observe(context):
            verdict = evaluate(context)
            observations.append((copy.deepcopy(context), copy.deepcopy(verdict)))
            return verdict
        def open_pr(conn, task_id, row):
            hosting.append((task_id, dict(row), copy.deepcopy(observations)))
        with patch.object(test_submission, "evaluate", side_effect=observe), patch.object(
                github_adapter, "ensure_draft_mr", side_effect=open_pr):
            before = dict(case.row())
            refs = case.git("show-ref")
            first = case.capture(fsm.cmd_advance, case.TASK)
            assert observations and observations[-1][1]["outcome"] == "refuse", first
            assert dict(case.row()) == before
            assert case.git("show-ref") == refs
            assert not hosting
            case.on_artifact_branch()
            for rel, data in files.items():
                assert (case.tdir / rel).read_bytes() == data
            assert json.loads((case.tdir / "TEST-SUBMISSION.json").read_text()) == submission
            submission["status"] = "ready"
            (case.tdir / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
            case.commit_task_dir("исправленная явная сдача")
            second = case.capture(fsm.cmd_advance, case.TASK)
            assert observations[-1][1] == {"outcome": "ready", "issues": []}, second
            assert case.state() == "in_dev", second
            locked = case.row()["tests_locked_sha"]
            assert locked and len(hosting) == 1
            assert hosting[0][1]["tests_locked_sha"] == locked
            assert hosting[0][2][-1][1]["outcome"] == "ready"
            third = case.capture(fsm.cmd_advance, case.TASK)
            assert case.state() == "in_dev", third
            assert case.row()["tests_locked_sha"] == locked
            assert len(hosting) == 1
            steps = [dict(row) for row in store.task_steps(store.db(), case.TASK)]
            # Счётчик эффектов не зависит от имён новых записей журнала.
            assert sum(row["action"] == "state -> in_dev" for row in steps) == 1


from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Event

from _submission_exercises import (DELIVERY, HELPER, TEST, advance, encoded,
                                   observed, product, publish, refresh, sandbox)
from orchestrator import answer, config, fixation


def _journal(case):
    with closing(store.db()) as db:
        return [(row["action"], row["detail"]) for row in store.task_steps(db, case.TASK)]


def _assert_same(case, prior):
    assert (dict(case.row()), case.git("show-ref")) == prior


def _resume(case, message):
    reply = case.root / ".artel" / "decision.txt"
    reply.write_text(message, encoding="utf-8")
    case.capture(answer.cmd_answer, case.TASK, str(reply))
    result = case.capture(fsm.cmd_approve, case.TASK, case.head())
    assert case.state() == "tests_writing", result


def test_ac9_overlap_advance():
    """Ловит мутацию: обе сессии проходят к фиксации на одном снимке."""
    product()
    with sandbox() as (case, spec, files, delivery), observed(case) as result:
        entered, release = Event(), Event()
        schedule = []
        def hold():
            schedule.append("A.read")
            entered.set()
            assert release.wait(20), "B не закончил вход до фиксации A"
        def run(name):
            schedule.append(name + ".begin")
            report = advance(case, "session-" + name)
            schedule.append(name + ".end")
            return report
        result.after_ready = hold
        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(run, "A")
            try:
                assert entered.wait(30), first.result() if first.done() else schedule
                second = pool.submit(run, "B")
                other = second.result(timeout=15)
                result.blocked(other)
                assert len(result.checked) == 1
            finally:
                release.set()
            output = first.result(timeout=30)
        assert schedule == ["A.begin", "A.read", "B.begin", "B.end", "A.end"]
        locked = result.accepted(output)
        assert result.accepted(advance(case, "session-C")) == locked


def test_ac9_missing_evidence_then_correct_delivery():
    """Ловит мутацию: неполная ready закрепляется или повтор создаёт второй PR."""
    product()
    with sandbox(delivery="ready-missing-command") as (case, spec, files, delivery), observed(case) as result:
        from _submission_commands import channel
        prior = dict(case.row()), case.git("show-ref")
        output = advance(case)
        result.blocked(output)
        _assert_same(case, prior)
        assert result.checked[-1][1]["outcome"] == "refuse"
        assert any(i["scenario"] == "channel-command" for i in result.checked[-1][1]["issues"])
        delivery["evidence"] = channel(case.TASK)[2]["evidence"]
        publish(case, {DELIVERY: encoded(delivery)})
        locked = result.accepted(advance(case))
        assert result.accepted(advance(case)) == locked


@pytest.mark.parametrize("member", ["SPEC.md", TEST, HELPER])
def test_ac9_moved_ref_requires_recovery(member):
    """Ловит мутацию: ошибочная перефиксация чужого коммита или выдача PR после сдвига."""
    product()
    with sandbox() as (case, spec, files, delivery), observed(case) as result:
        from test_submission_sources import alter
        old = case.head()
        original = {"SPEC.md": spec, **files}
        changed = alter(member, original[member], False)
        moved = []
        def replace():
            case.on_artifact_branch()
            assert (case.tdir / member).read_bytes() == original[member]
            (case.tdir / member).write_bytes(changed)
            case.git("add", "--", f"tasks/{case.TASK}/{member}")
            case.git("commit", "-qm", "внешнее изменение")
            case.git("checkout", "-q", config.MAIN_BRANCH)
            moved.append(case.head())
        result.after_ready = replace
        before = len(_journal(case))
        output = advance(case)
        assert moved == [case.head()] and moved[0] != old
        assert case.git("show", f"{case.head()}:tasks/{case.TASK}/{member}").encode() == changed
        result.blocked(output, "escalated")
        assert case.row()["fixed_sha"] == old
        assert fixation.DOCS_REF_INCIDENT_ACTION in str(_journal(case)[before:]), output
        prior = dict(case.row()), case.git("show-ref")
        result.blocked(advance(case), "escalated")
        _assert_same(case, prior)
        # Восстановление только в песочнице, со сверкой прежнего и сдвинутого SHA.
        case.git("update-ref", "refs/heads/" + case.branch, old, moved[0])
        assert case.head() == old
        _resume(case, "Ссылка восстановлена, одобренный SPEC и исходные файлы проверены.")
        result.blocked("после восстановления")
        publish(case, {DELIVERY: encoded(delivery) + b"\n"}, "повторная сдача после восстановления")
        assert case.git("show", f"{case.head()}:tasks/{case.TASK}/SPEC.md").encode() == spec
        result.accepted(advance(case))


@pytest.mark.parametrize("variant", ["collect", "red", "question", "write", "read"])
def test_ac9_other_failures_cannot_be_overridden(variant):
    """Ловит мутацию: ready скрывает отказ старого гейта, ошибку ввода или частичный лок."""
    product()
    kind = variant if variant in {"collect", "red", "question"} else "comment"
    with sandbox(kind) as (case, spec, files, delivery), observed(case) as result:
        from orchestrator import artifact_branch
        from contextlib import ExitStack
        prior = dict(case.row()), case.git("show-ref")
        steps = len(_journal(case))
        injected = []
        with ExitStack() as changes:
            if variant == "write":
                def install():
                    with closing(store.db()) as conn:
                        conn.execute("""CREATE TRIGGER fail_lock BEFORE UPDATE OF tests_locked_sha
                                     ON tasks WHEN NEW.tests_locked_sha IS NOT NULL
                                     BEGIN SELECT RAISE(ABORT, 'submission-write-error'); END""")
                        conn.commit()
                    injected.append("write")
                result.after_ready = install
            elif variant == "read":
                for entry in ("show_bytes", "show"):
                    read = getattr(artifact_branch, entry)
                    def unreadable(task_id, rev, rel, _real=read):
                        if task_id == case.TASK and str(rel).endswith(DELIVERY):
                            injected.append("read")
                            return None, "submission-read-error"
                        return _real(task_id, rev, rel)
                    changes.enter_context(patch.object(artifact_branch, entry, side_effect=unreadable))
            output = advance(case)
        assert _journal(case)[steps:] and output.strip(), output
        if variant == "question":
            result.blocked(output, "escalated")
            assert case.row()["escalated_from"] == "tests_writing"
            _resume(case, "Вопрос разобран. Убрать пометку эскалации и пересдать комплект.")
            marker = "acceptance_tests/markers.py"
            del files[marker]
            refresh(spec, files, delivery)
            publish(case, {marker: None, DELIVERY: encoded(delivery)})
        else:
            result.blocked(output)
            _assert_same(case, prior)
            if variant == "red":
                assert any(word in output.lower() for word in ("зелён", "зелен", "green", "не провал проверки")), output
                return
            if variant == "collect":
                assert any(word in output.lower() for word in ("сбор", "collect", "теста нет в отчёте")), output
                files[TEST] = files[TEST].split(b"\nraise RuntimeError")[0]
                refresh(spec, files, delivery)
                publish(case, {TEST: files[TEST], DELIVERY: encoded(delivery)})
            if variant in {"read", "write"}:
                assert injected and set(injected) == {variant}
            if variant == "write":
                with closing(store.db()) as conn:
                    conn.execute("DROP TRIGGER fail_lock")
                    conn.commit()
        result.accepted(advance(case))


@pytest.mark.parametrize("member", ["SPEC.md", TEST, HELPER])
def test_ac9_disk_snapshot_changes_during_check(member, tmp_path):
    """Ловит мутацию: после ready сохраняется лок без сверки повторно прочитанных байтов.

    Модель дискового снимка подменяет только результат чтения выбранного
    документа для текущей версии. Версии Git и согласованный якорь неподвижны.
    """
    from contextlib import ExitStack
    from orchestrator import artifact_branch, gitcmd
    from test_submission_sources import alter
    product()
    with sandbox() as (case, spec, files, delivery), observed(case) as result:
        original = {"SPEC.md": spec, **files}
        path = tmp_path / "snapshot"
        path.write_bytes(original[member])
        changed = alter(member, original[member], False)
        ref = f"tasks/{case.TASK}/{member}"
        seen = []
        names = {case.head(), case.branch, artifact_branch.branch_name(case.TASK)}
        def read(rev, rel, current):
            if str(rev) not in names or str(rel) != ref or current is None:
                return current
            data = path.read_bytes()
            seen.append(data)
            return data if isinstance(current, bytes) else data.decode()
        def inject():
            assert path.read_bytes() == original[member]
            path.write_bytes(changed)
        with ExitStack() as patches:
            for name in ("show_bytes", "show"):
                actual = getattr(gitcmd, name)
                def reader(branch, rel, _actual=actual, **kwargs):
                    data, error = _actual(branch, rel, **kwargs)
                    return read(branch, rel, data), error
                patches.enter_context(patch.object(gitcmd, name, side_effect=reader))
            batch = artifact_branch._cat_paths
            def read_many(repo, rev, paths):
                values = batch(repo, rev, paths)
                assert len(paths) == len(values)
                return [read(rev, rel, value) for rel, value in zip(paths, values)]
            patches.enter_context(patch.object(artifact_branch, "_cat_paths", side_effect=read_many))
            prior = dict(case.row()), case.git("show-ref")
            result.after_ready = inject
            first = advance(case)
            result.blocked(first)
            assert result.checked[-1][1]["outcome"] == "ready" or any(
                verdict["outcome"] == "ready" for _, verdict in result.checked)
            assert path.read_bytes() == changed and changed in seen, (seen, first)
            _assert_same(case, prior)
            retry = advance(case)
            result.blocked(retry)
            _assert_same(case, prior)
            assert path.read_bytes() == changed
        # Штатная пересдача в той же песочнице. Для SPEC сначала доказываем,
        # что верные суммы новой версии всё равно не заменяют одобрение.
        if member == "SPEC.md":
            refresh(changed, files, delivery)
            publish(case, {member: changed, DELIVERY: encoded(delivery)})
            before = dict(case.row()), case.git("show-ref")
            result.blocked(advance(case))
            _assert_same(case, before)
            path.write_bytes(spec)
        else:
            files[member] = changed
        refresh(spec, files, delivery)
        publish(case, {member: path.read_bytes(), DELIVERY: encoded(delivery)})
        output = advance(case)
        result.accepted(output)
        final = result.checked[-1][0]
        assert bytes(final["current_spec"]) == bytes(final["approved_spec"]) == spec
        for name, data in files.items():
            assert bytes(final["files"]["docs/" + name]) == data
