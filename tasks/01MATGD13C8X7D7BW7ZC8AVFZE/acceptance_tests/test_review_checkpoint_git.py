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
            command(fsm.cmd_approve, case.TASK, published)
            assert case.state() == "escalated"
