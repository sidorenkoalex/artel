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
from _checkpoint_stand import (accepted_prefix, command, open_checkpoint,
                               process_double, projection, restored_state, steps)
from orchestrator import answer, artifact_branch, config, fsm, gitcmd, runner, store, workspace


@pytest.mark.parametrize("external_change", [False, True])
def test_ac9_real_commit_does_not_allow_review_after_stop(external_change):
    """Пробы 1,8,10–13: реальный коммит работы и чужой потомок не дают права ревью.

    Ловит мутацию: текущий HEAD принимается за разрешение нового reviewer после stop.
    """
    with git_stand() as case:
        before_sha = gitcmd.branch_head_sha(case.task_row()["branch"], repo=config.ROOT)
        with process_double(case) as (spawn, claim):
            original = spawn.side_effect
            committed = []
            def work(*args, **kwargs):
                committed.append(case.code_commit("VALUE = 1\n"))
                return original(*args, **kwargs)
            spawn.side_effect = work
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        own_sha = committed[0]
        assert len(own_sha) == 40 and own_sha != before_sha
        wt = workspace.path(case.TASK, config.DEFAULT_TARGET)
        parent = gitcmd.in_repo(wt, "rev-parse", "HEAD^").stdout.strip()
        assert parent == before_sha
        assert any(s["action"] == "agent run finished" for s in steps(case))
        restored_state(case, "review")
        # Штатный отдельный процесс ревью до остановки.
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        opened = open_checkpoint(case)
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
        if external_change:
            external_sha = case.code_commit("VALUE = 2\n")
            assert external_sha != own_sha
        restored_state(case, "review")
        before_price = case.task_row()["spent_usd"]
        with process_double(case) as (spawn, claim):
            for sid in ["new-review-client", "repeated-review-client"]:
                command(runner.cmd_run, case.TASK, session_id=sid)
            assert spawn.call_count == claim.call_count == 0
        after = projection(case)
        assert after["checkpoint_id"] == opened["checkpoint_id"]
        assert after["code_sha"] == opened["code_sha"]
        assert case.task_row()["spent_usd"] == before_price


@pytest.mark.parametrize("interrupt_publish", [False, True])
def test_ac19_answer_publication_has_real_sha_and_never_resumes(interrupt_publish):
    """Пробы 25,30: подготовленный commit не равен опубликованной ссылке ANSWER.

    Ловит мутацию: локальный объект объявлен ответом до update-ref,
    либо успешный answer предлагает approve для снятия stop.
    """
    with git_stand() as case:
        restored_state(case, "review")
        opened = open_checkpoint(case)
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
            with mock.patch.object(gitcmd, "in_repo", side_effect=interruption):
                command(answer.cmd_answer, case.TASK, str(text))
            assert prepared, "Граница публикации не достигнута"
            candidate = prepared[-1][prepared[-1].index(branch) + 1]
            assert len(candidate) == 40 and candidate != old_ref
            root = workspace.repo(config.DEFAULT_TARGET)
            assert gitcmd.in_repo(root, "cat-file", "-e", candidate + "^{commit}").returncode == 0
            assert artifact_branch.ref_head(case.TASK) == old_ref
            failed = projection(case)
            assert failed["answer_sha"] == opened["answer_sha"]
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
            from orchestrator import review_checkpoint
            expected = review_checkpoint.answer_notice(case.TASK, "escalated", True, "ANSWER создан")
            assert expected["hint"] in output
            added = steps(case)[len(before):]
            assert sum(s["action"] == expected["action"] for s in added) == 1
            assert spawn.call_count == claim.call_count == 0
            command(fsm.cmd_approve, case.TASK, seen["code_sha"])
            assert case.state() == "escalated"
            assert projection(case) == seen
            assert artifact_branch.ref_head(case.TASK) == published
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
