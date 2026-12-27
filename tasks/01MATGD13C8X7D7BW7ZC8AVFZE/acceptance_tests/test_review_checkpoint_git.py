"""Версии и публикация на настоящем временном Git.

Группа: разовый
Красен до реализации: после реальных коммитов нет сохранённого stop и его опубликованной проекции.
"""
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _checkpoint_git import git_stand
from _checkpoint_stand import (accepted_prefix, assert_refusal, command, open_checkpoint,
                               process_double, projection, restored_state, steps)
from orchestrator import answer, artifact_branch, catalog, ci, config, fsm, gitcmd, runner, store, watch, workspace


def developer_versions(journal):
    """Сопоставить фиксации только с завершённым интервалом разработчика."""
    active = None
    proven = set()
    for step in journal:
        action, actor = step["action"], step["actor"]
        if actor == "developer" and action == "agent run started":
            active = set()
        elif active is not None and actor == "fsm" and action == "sha зафиксирован":
            for field in step["detail"].split(", "):
                if field.startswith("код=") and len(field) == 44:
                    active.add(field[4:])
        elif actor == "developer" and action == "agent run finished":
            assert active is not None and step["detail"].startswith("rc=0,")
            proven.update(active)
            active = None
    assert active is None
    return proven


@pytest.mark.parametrize("external_change", [False, True])
def test_ac9_real_commit_does_not_allow_review_after_stop(external_change):
    """Пробы 1,8,10–13: реальный коммит работы и чужой потомок не дают права ревью.

    Ловит мутацию: текущий HEAD принимается за разрешение нового reviewer после stop.
    """
    with git_stand() as case:
        before_sha = gitcmd.branch_head_sha(case.task_row()["branch"], repo=config.ROOT)
        start = len(steps(case))
        with process_double(case) as (spawn, claim):
            original = spawn.side_effect
            committed = []
            def work(*args, **kwargs):
                committed.append(case.code_commit("VALUE = 1\n"))
                proc = original(*args, **kwargs)
                plan = case.tdir / "PLAN.md"
                plan.write_text(plan.read_text() + "\nПроверена версия " + committed[-1] + "\n")
                return proc
            spawn.side_effect = work
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
            assert claim.call_count == 1
        own_sha = committed[0]
        assert len(own_sha) == 40 and own_sha != before_sha
        wt = workspace.path(case.TASK, config.DEFAULT_TARGET)
        parent = gitcmd.in_repo(wt, "rev-parse", "HEAD^").stdout.strip()
        assert parent == before_sha
        assert gitcmd.head_sha(wt) == gitcmd.branch_head_sha(case.task_row()["branch"], repo=config.ROOT) == own_sha
        assert gitcmd.in_repo(wt, "show", own_sha + ":checkpoint_sample.py").stdout == "VALUE = 1\n"
        interval = steps(case)[start:]
        assert [s["actor"] for s in interval if s["action"] == "agent run finished"] == ["developer"]
        assert developer_versions(interval) == {own_sha}, interval
        assert any(s["action"] == "agent run finished" for s in steps(case))
        restored_state(case, "review")
        # Штатный отдельный процесс ревью до остановки.
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        assert [s["actor"] for s in steps(case)[start:] if s["action"] == "agent run finished"] == [
            "developer", "reviewer"]
        checked = []
        original_head = ci.head_sha
        def ci_head(*args, **kwargs):
            result = original_head(*args, **kwargs)
            checked.append(result[0])
            return result
        with mock.patch.object(ci, "head_sha", side_effect=ci_head):
            opened = open_checkpoint(case)
        assert checked and set(checked) == {own_sha}
        assert any(s["action"] == "state -> review" and own_sha[:8] in s["detail"] and "зелён" in s["detail"]
                   for s in steps(case)[start:])
        assert opened["code_sha"] == own_sha
        assert opened["docs_sha"] == artifact_branch.ref_head(case.TASK)
        spec_text, error = gitcmd.show(artifact_branch.branch_name(case.TASK), f"tasks/{case.TASK}/SPEC.md")
        assert not error and spec_text
        spec_version = opened["spec_sha"]
        assert isinstance(spec_version, str) and len(spec_version) == 40
        kind = gitcmd.in_repo(config.ROOT, "cat-file", "-t", spec_version)
        assert kind.returncode == 0, "Версия SPEC не подтверждается Git-объектом"
        address = spec_version if kind.stdout.strip() == "blob" else spec_version + f":tasks/{case.TASK}/SPEC.md"
        stored = gitcmd.in_repo(config.ROOT, "show", address)
        assert stored.returncode == 0 and stored.stdout == spec_text
        restored_state(case, "in_dev")
        before_external = steps(case)
        if external_change:
            external_sha = case.code_commit("VALUE = 2\n")
            assert external_sha != own_sha
            assert gitcmd.in_repo(wt, "rev-parse", external_sha + "^").stdout.strip() == own_sha
        real_head = external_sha if external_change else own_sha
        assert gitcmd.branch_head_sha(case.task_row()["branch"], repo=config.ROOT) == real_head
        assert gitcmd.head_sha(wt) == real_head
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert_refusal(output, opened, state="in_dev")
            assert spawn.call_count == claim.call_count == 0
        assert projection(case)["code_sha"] == own_sha
        assert case.task_row()["spent_usd"] == opened["spent_usd"]
        restored_state(case, "review")
        before_price = case.task_row()["spent_usd"]
        with process_double(case) as (spawn, claim):
            for sid in ["new-review-client", "repeated-review-client"]:
                _, output = command(runner.cmd_run, case.TASK, session_id=sid)
                assert_refusal(output, opened, state="review")
            assert spawn.call_count == claim.call_count == 0
        after = projection(case)
        assert after["checkpoint_id"] == opened["checkpoint_id"]
        assert after["code_sha"] == opened["code_sha"]
        assert case.task_row()["spent_usd"] == before_price == opened["spent_usd"]
        journal = steps(case)
        assert journal[:len(before_external)] == before_external
        assert developer_versions(journal[start:]) == {own_sha}
        assert not any(s["action"] in ("agent run started", "agent run finished")
                       for s in journal[len(before_external):])


def test_ac9_unbacked_sha_inside_process_is_not_a_commit():
    """Проба 13. Подмена значения на время заглушки не создаёт объект Git.

    Ловит мутацию: версия, заявленная процессом, подменяет реальную опору.
    """
    with git_stand() as case:
        branch = case.task_row()["branch"]
        actual = gitcmd.branch_head_sha(branch, repo=config.ROOT)
        fake = "9" * 40
        assert actual and actual != fake
        start = len(steps(case))
        with process_double(case) as (spawn, claim):
            original = spawn.side_effect
            def pretend(*args, **kwargs):
                with mock.patch.object(gitcmd, "head_sha", return_value=fake):
                    proc = original(*args, **kwargs)
                    path = case.tdir / "PLAN.md"
                    path.write_text(path.read_text() + "\nЗаявленная версия " + gitcmd.head_sha() + "\n")
                    return proc
            spawn.side_effect = pretend
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        assert gitcmd.branch_head_sha(branch, repo=config.ROOT) == actual
        assert gitcmd.in_repo(config.ROOT, "cat-file", "-e", fake + "^{commit}").returncode != 0
        journal = steps(case)[start:]
        assert [s["actor"] for s in journal if s["action"] == "agent run finished"] == ["developer"]
        assert fake not in developer_versions(journal)
        restored_state(case, "review")
        opened = open_checkpoint(case)
        assert opened["code_sha"] == actual
        restored_state(case, "review")
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert_refusal(output, opened, state="review")
            assert spawn.call_count == claim.call_count == 0
        assert projection(case)["checkpoint_id"] == opened["checkpoint_id"]


@pytest.mark.parametrize("interrupt_publish", [False, True])
def test_ac19_answer_publication_has_real_sha_and_never_resumes(interrupt_publish):
    """Пробы 25,30: подготовленный commit не равен опубликованной ссылке ANSWER.

    Ловит мутацию: локальный объект объявлен ответом до update-ref,
    либо успешный answer предлагает approve для снятия stop.
    """
    with git_stand() as case:
        restored_state(case, "review")
        accepted_prefix(case)
        case.write_review("changes_requested", 3)
        conn = store.db()
        oid = store.register_observation(conn, config.DEFAULT_TARGET, "codex", "fixture", "fixture", [case.TASK])
        cursor = store.journal_maxima(conn)
        prefix = steps(case)
        command(fsm.cmd_advance, case.TASK)
        after_advance = steps(case)
        opened = projection(case)
        assert opened["opened"] and opened["state"] == "escalated" and opened["count"] == 3
        assert opened["checkpoint_id"] and opened["answer_sha"] is None
        from orchestrator import review_checkpoint
        from tests.sandbox import patch_sleep
        from _checkpoint_stand import read_snapshot
        expected = review_checkpoint.answer_notice(case.TASK, "escalated", True, "ANSWER создан")

        def check_history(journal, count):
            import json
            # Само открытие предшествует ANSWER. Зафиксированная история
            # целиком сохраняется после чтения, обрыва, ответа и approve.
            assert not any(s["action"] == "review checkpoint opened" for s in prefix)
            assert after_advance[:len(prefix)] == prefix
            assert journal[:len(after_advance)] == after_advance
            initial = after_advance[len(prefix):]
            assert sum(s["action"] == "state -> escalated" for s in initial) == 1
            assert opened["route"] == "review"
            assert opened["verdict"] == {"iteration": 3, "status": "changes_requested"}
            required = {"review_checkpoint", "changes_requested"}
            openings = [s for s in initial if s["action"] == "review checkpoint opened"]
            assert len(openings) == 1
            record = openings[0]
            assert record["actor"] == "fsm" and record["task_id"] == case.TASK
            event = json.loads(record["detail"])
            assert event["checkpoint_id"] == opened["checkpoint_id"]
            assert event["route"] == opened["route"]
            assert required <= set(event["reasons"]) <= set(opened["reasons"])
            accepted = [s for s in initial if s["action"] == "review accepted"]
            assert len(accepted) <= 1
            for row in accepted:
                assert row["actor"] == "fsm" and row["task_id"] == case.TASK
                verdict = json.loads(row["detail"])
                assert verdict["iteration"] == opened["verdict"]["iteration"]
                assert verdict["status"] == opened["verdict"]["status"]
            delta = journal[len(prefix):]
            assert sum(s["action"] == "state -> escalated" for s in delta) == 1
            publications = [s for s in delta if s["action"].startswith("ANSWER создан")]
            assert [(s["actor"], s["action"]) for s in publications] == [("operator", expected["action"])] * count
            for i, step in enumerate(delta):
                action = step["action"]
                if action in ("review checkpoint opened", "review accepted"):
                    assert i < len(initial)
                    continue
                assert action in ("state -> escalated", expected["action"], "sha зафиксирован") or (
                    step["actor"] == "lease" or action.startswith(store.REFUSAL_ACTION_PREFIX)), step
            return publications

        def verify_publication(view, count):
            nonlocal cursor
            assert view["checkpoint_id"] == opened["checkpoint_id"]
            assert view["state"] == case.state() == "escalated" and view["opened"] is True
            assert isinstance(view["checkpoint_id"], str) and view["checkpoint_id"]
            assert view["count"] == view["last_iteration"] == 3
            for key in ("code_sha", "docs_sha", "spec_sha", "verdict", "route"):
                assert view[key] == opened[key]
            assert view["spent_usd"] == case.task_row()["spent_usd"] == opened["spent_usd"]
            assert view["reasons"] == opened["reasons"]
            _, out = command(catalog.cmd_status)
            assert read_snapshot(out, case.TASK) == view
            with patch_sleep(watch, lambda _: pytest.fail("watch не завершился")):
                _, out = command(watch.cmd_watch, ["--tasks", case.TASK, "--until", "escalated"])
                assert read_snapshot(out, case.TASK) == view
            assert projection(case) == view
            with mock.patch.object(watch, "_notify") as notify:
                cursor, _ = command(watch._observation_events, conn, store.observation(conn, oid),
                                    *cursor, {"gates", "transitions", "steps"}, notify=True)
                notices.extend(notify.call_args_list)
            assert len(notices) == 1 and case.TASK in notices[0].args[0]
            return check_history(steps(case), count)
        notices = []
        verify_publication(opened, 0)
        text = case.tdir.parent / "answer-input.txt"
        text.write_text("Причины: возврат. Сценарии: воспроизведены. Альтернативы: новая задача.\nСмета: отдельно. Сохранение свойств: обязательно. Проверка: независимая.\nРекомендация: анализ. Решение Оператора: доработать отдельно; текущий ID не запускать.\n")
        branch = artifact_branch.branch_name(case.TASK)
        old_ref = artifact_branch.ref_head(case.TASK)
        prepared = []
        real_git = gitcmd.in_repo
        def interruption(root, *args, **kwargs):
            if "update-ref" in args and branch in args:
                prepared.append(args)
                return __import__("subprocess").CompletedProcess(args, 1, "", "модель обрыва публикации")
            return real_git(root, *args, **kwargs)
        if interrupt_publish:
            with mock.patch.object(gitcmd, "in_repo", side_effect=interruption), \
                    process_double(case) as (spawn, claim):
                command(answer.cmd_answer, case.TASK, str(text))
                assert spawn.call_count == claim.call_count == 0
            assert prepared, "Граница публикации не достигнута"
            candidate = prepared[-1][prepared[-1].index(branch) + 1]
            assert len(candidate) == 40 and candidate != old_ref
            root = workspace.repo(config.DEFAULT_TARGET)
            assert gitcmd.in_repo(root, "cat-file", "-e", candidate + "^{commit}").returncode == 0
            assert artifact_branch.ref_head(case.TASK) == old_ref
            failed = projection(case)
            assert failed["answer_sha"] == opened["answer_sha"]
            verify_publication(failed, 0)
            assert failed["checkpoint_id"] == opened["checkpoint_id"]
        before = steps(case)
        with process_double(case) as (spawn, claim):
            result, output = command(answer.cmd_answer, case.TASK, str(text))
            published = artifact_branch.ref_head(case.TASK)
            assert published and len(published) == 40 and published != old_ref, output
            seen = projection(case)
            assert seen["answer_sha"] == published
            assert seen["checkpoint_id"] == opened["checkpoint_id"]
            assert seen["state"] == "escalated" and seen["opened"] is True
            assert seen["spent_usd"] == opened["spent_usd"]
            publication, = verify_publication(seen, 1)
            assert gitcmd.in_repo(config.ROOT, "rev-parse", published + "^").stdout.strip() == old_ref
            changed = gitcmd.in_repo(config.ROOT, "diff", "--name-only", old_ref, published)
            assert changed.returncode == 0 and changed.stdout.splitlines() == [publication["detail"]]
            content = gitcmd.in_repo(config.ROOT, "show", published + ":" + publication["detail"])
            assert content.returncode == 0 and text.read_text().strip() in content.stdout
            assert expected["hint"] in output
            added = steps(case)[len(before):]
            assert sum(s["action"] == expected["action"] for s in added) == 1
            assert spawn.call_count == claim.call_count == 0
            command(fsm.cmd_approve, case.TASK, seen["code_sha"])
            assert case.state() == "escalated"
            assert projection(case) == seen
            assert artifact_branch.ref_head(case.TASK) == published
            verify_publication(seen, 1)
            assert spawn.call_count == claim.call_count == 0


@pytest.mark.parametrize("price", [None, 0.50])
def test_ac11_external_commit_during_retry_cannot_restart(price):
    """Проба 28: на паузе появляется реальный внешний коммит и отрицательный возврат.

    Ловит мутацию: новая голова сбрасывает stop либо повтор оплачивает ещё один процесс.
    """
    from tests.sandbox import patch_sleep
    with git_stand() as case:
        restored_state(case, "review")
        accepted_prefix(case)
        restored_state(case, "in_dev")
        before_sha = gitcmd.branch_head_sha(case.task_row()["branch"], repo=config.ROOT)
        changed = []
        def pause(seconds):
            changed.append(case.code_commit("EXTERNAL_CHANGE = True\n"))
            restored_state(case, "review")
            case.write_review("changes_requested", 3)
            command(fsm.cmd_advance, case.TASK)
        with patch_sleep(runner, pause), \
                process_double(case, [(1, price), (0, 0.125)]) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            assert len(changed) == 1 and changed[0] != before_sha
            assert spawn.call_count == 1
        root = workspace.path(case.TASK, config.DEFAULT_TARGET)
        assert gitcmd.in_repo(root, "rev-parse", changed[0] + "^").stdout.strip() == before_sha
        seen = projection(case)
        assert seen["opened"] and seen["count"] == 3
        assert seen["spent_usd"] == (0 if price is None else price)
        assert seen["cost_uncertain"] is (price is None)
        assert not any(s["action"] == "agent run finished" for s in steps(case))
