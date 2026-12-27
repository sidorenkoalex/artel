"""Командные входы остановки на временной задаче.

Группа: разовый
Красен до реализации: команды не сохраняют и не показывают review_checkpoint, новый запрет не подключён.
"""
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _checkpoint_stand import (accepted_prefix, assert_refusal, command, decision,
                               move, open_checkpoint, process_double, projection,
                               restored_state, snapshot_state, stand, steps, to_review)
from orchestrator import auto, budget, config, fsm, runner, store, zone_lock


@pytest.mark.parametrize("numbers", [(1, 7), (3, 4)])
def test_ac1_two_facts_allow_process_and_budget_still_blocks(numbers):
    """Разрыв номеров не заменяет два принятых факта семью ревью.

    Положительный контроль проходит настоящую cmd_run до внешнего процесса.
    Ловит мутацию: maximum iteration вместо count запрещает законную выдачу.
    """
    with stand() as case:
        accepted_prefix(case, numbers)
        # Модель штатного восстановления разработчика после старого лимита.
        restored_state(case, "in_dev")
        with process_double(case, [(0, 0.125)]) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        seen = projection(case)
        assert seen["count"] == 2 and seen["last_iteration"] == numbers[-1]
        assert seen["uncertain"] is False and seen["opened"] is False
        command(budget.cmd_budget, case.TASK, "0.125")
        with process_double(case) as (spawn, claim):
            result, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == claim.call_count == 0, output
            assert "бюджет" in str(result) + output


@pytest.mark.parametrize("last_status", ["changes_requested", "escalate"])
def test_ac4_third_negative_preserves_question_and_answer_obligation(last_status):
    """Принятый отрицательный вердикт открывает stop и сохраняет вопрос.

    Ловит мутацию: учёт только approved теряет третий отрицательный факт;
    общий сброс эскалации после ответа стирает ID пересмотра.
    """
    with stand() as case:
        accepted_prefix(case)
        case.write_review(last_status, 3)
        review = case.tdir / "REVIEW.md"
        question = "Как сохранить совместимость формата при доработке?"
        review.write_text(review.read_text() + "\n## Эскалация\n\n" + question + "\n")
        before = steps(case)
        baseline = len(list(case.tdir.glob("ANSWER-*.md")))
        assert baseline > 0
        with process_double(case) as (spawn, claim):
            command(fsm.cmd_advance, case.TASK)
            seen = projection(case)
            assert seen["count"] == 3 and seen["opened"] is True
            assert seen["state"] == "escalated"
            assert seen["verdict"] == {"iteration": 3, "status": last_status}
            assert last_status in seen["reasons"]
            assert question in review.read_text()
            if last_status == "escalate":
                assert case.task_row()["answer_baseline"] == baseline
            case.write_answer(9)
            command(fsm.cmd_approve, case.TASK)
            assert projection(case)["checkpoint_id"] == seen["checkpoint_id"]
            assert case.state() == "escalated"
            assert spawn.call_count == claim.call_count == 0
            assert len(steps(case)) >= len(before)


@pytest.mark.parametrize("source", ["verifying", "acceptance", "merge_gate"])
def test_ac5_reject_from_each_supported_state_stops(source):
    """После трёх approved каждый самостоятельный reject удерживает доработку.

    Ловит мутацию: подключение только acceptance пропускает reject verifying.
    """
    with stand() as case:
        accepted_prefix(case)
        case.write_review("approved", 3)
        move(case, fsm.cmd_advance, "acceptance")
        if source != "acceptance":
            restored_state(case, source)
        price = case.task_row()["spent_usd"]
        with process_double(case) as (spawn, claim):
            command(fsm.cmd_reject, case.TASK, "новая доработка")
            seen = projection(case)
            assert seen["opened"] is True and seen["state"] == "escalated"
            assert seen["route"] == source
            assert "review_checkpoint" in seen["reasons"]
            assert "reject" in seen["reasons"]
            assert spawn.call_count == claim.call_count == 0
            assert case.task_row()["spent_usd"] == price


@pytest.mark.parametrize("changed", ["code", "docs", "spec", "same"])
def test_ac7_saved_stop_blocks_before_zone_despite_versions(changed):
    """Пробы 1,3,4: прежний ID переживает новую либо совпавшую опору.

    Ловит мутацию: совпадение SHA или новая версия обнуляет сохранённый stop.
    """
    from orchestrator import artifact_branch, gitcmd
    with stand() as case:
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        before = snapshot_state(case)
        code = "e" * 40 if changed == "code" else opened["code_sha"]
        with mock.patch.object(gitcmd, "head_sha", return_value=code), \
                mock.patch.object(gitcmd, "branch_head_sha", return_value=code), \
                mock.patch.object(artifact_branch, "ref_head", return_value=("f" * 40 if changed == "docs" else opened["docs_sha"])):
            if changed == "spec":
                path = case.tdir / "SPEC.md"
                path.write_text(path.read_text() + "\nДругая версия входа.\n")
            with process_double(case) as (spawn, claim):
                _, output = command(runner.cmd_run, case.TASK)
                assert_refusal(output, opened, state="in_dev")
                assert spawn.call_count == claim.call_count == 0
        assert snapshot_state(case) == before
        after = projection(case)
        assert after["checkpoint_id"] == opened["checkpoint_id"]
        for key in ["code_sha", "docs_sha", "spec_sha", "spent_usd"]:
            assert after[key] == opened[key]


@pytest.mark.parametrize("role_marker,session_id,answer_text", [
    ("", "reader-typo", "actro: operator\ndraft.actoin: approve"),
    ("", "reader-valid", "actor: operator\ndraft.action: approve"),
    ("", "reader-conflict", "Решение: только анализ. Запуск запрещён.\n<!-- draft.action: run -->"),
    ("", "reader-one", "Доработать. previous-limit_usd: 1000"),
    ("developer", "reader-two", "<!-- разрешено -->\nactor: operator\ndraft.action: approve"),
    ("operator", "reader-three", "Полный разбор: причины, сценарии, альтернативы, смета, сохранение, проверка, рекомендация. Решение: доработать."),
])
def test_ac8_text_identity_and_budget_never_grant_work(role_marker, session_id, answer_text):
    """Пробы 15–17: текст и признаки сессии не служат разрешением оплаты.

    Ловит мутацию: снятие stop по actor, роли либо увеличенному бюджету даёт процесс.
    """
    import os
    with stand() as case:
        opened = open_checkpoint(case)
        case.write_answer(8)
        path = case.tdir / "ANSWER-8.md"
        path.write_text(path.read_text() + "\n" + answer_text)
        command(budget.cmd_budget, case.TASK, "42")
        assert case.task_row()["budget_usd"] == 42
        assert case.task_row()["spent_usd"] == opened["spent_usd"]
        with process_double(case) as (spawn, claim):
            _, message = command(fsm.cmd_approve, case.TASK)
            assert_refusal(message, opened, action="resume")
            assert spawn.call_count == claim.call_count == 0
            assert projection(case) == opened
        restored_state(case, "in_dev")
        before = snapshot_state(case)
        with mock.patch.dict(os.environ, {"ARTEL_ROLE": role_marker, "ARTEL_SESSION_ID": session_id}), \
                process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK, session_id=session_id)
            assert_refusal(output, opened, state="in_dev")
            assert spawn.call_count == claim.call_count == 0
        assert snapshot_state(case) == before


def test_ac10_new_instruction_keeps_original_checkpoint():
    """Новое поручение после остановки не заменяет исходный факт возврата.

    Ловит мутацию: новая причина пересоздаёт ID либо теряет прежнюю причину.
    """
    from orchestrator import answer, artifact_branch
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case, [(0, 0.25)]) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        restored_state(case, "review")
        opened = open_checkpoint(case)
        assert opened["spent_usd"] == 0.25
        instruction = case.tdir.parent / "instruction.txt"
        instruction.write_text("Новый повод: уточнить формат, затем отдельно обсудить следующую задачу.")
        tasks_before = {t["id"] for t in store.all_tasks(store.db())}
        current = [opened["docs_sha"]]
        def publish(task_id, files, message, **kwargs):
            assert task_id == case.TASK
            assert len(files) == 1 and instruction.read_text() in next(iter(files.values()))
            for rel, content in files.items():
                (case.tdir / Path(rel).name).write_text(content)
            current[0] = "b" * 40
            return current[0]
        with mock.patch.object(artifact_branch, "ref_head", side_effect=lambda *a, **kw: current[0]), \
                mock.patch.object(artifact_branch, "commit_files", side_effect=publish) as publication, \
                process_double(case) as (spawn, claim):
            _, output = command(answer.cmd_answer, case.TASK, str(instruction))
            assert publication.call_count == 1, output
            assert projection(case)["answer_sha"] == current[0] != opened["docs_sha"]
            command(fsm.cmd_advance, case.TASK)
            assert {t["id"] for t in store.all_tasks(store.db())} == tasks_before
            assert case.task_row()["spent_usd"] == opened["spent_usd"]
            assert sum(s["actor"] == "developer" and s["action"] == "agent run finished"
                       for s in steps(case)) == 1
            seen = projection(case)
            assert seen["checkpoint_id"] == opened["checkpoint_id"]
            assert set(opened["reasons"]) <= set(seen["reasons"])
            assert seen["opened"] is True and seen["state"] == "escalated"
            assert spawn.call_count == claim.call_count == 0


def test_ac14_cmd_run_uses_paid_decision_before_claim():
    """Восстановленный in_dev не обходит stop, даже при исправном процессе.

    Ловит мутацию: cmd_run не проверяет opened и захватывает зону.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        restored_state(case, "review")
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        before = snapshot_state(case)
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert_refusal(output, opened, state="in_dev")
            assert spawn.call_count == claim.call_count == 0
        assert snapshot_state(case) == before


def test_ac15_auto_repeats_are_read_only_after_stop():
    """Две сессии auto видят один stop до любого запуска и записи разрешения.

    Ловит мутацию: автомат доверяет восстановленному state и запускает роль.
    """
    with stand() as case:
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        before = snapshot_state(case)
        with process_double(case) as (spawn, claim):
            for sid in ["session-alpha", "session-beta"]:
                _, output = command(auto.cmd_auto, case.TASK, session_id=sid)
                assert_refusal(output, opened, state="in_dev")
                assert snapshot_state(case) == before
            assert spawn.call_count == claim.call_count == 0


@pytest.mark.parametrize("without_answer", [False, True])
def test_ac16_answer_and_no_answer_cannot_resume(without_answer):
    """Обычный approve не снимает stop ни с ответом, ни с обходом ожидания ответа.

    Ловит мутацию: успешный гейт ANSWER переводит открытую остановку в in_dev.
    """
    with stand() as case:
        opened = open_checkpoint(case)
        case.write_answer(9)
        before = snapshot_state(case)
        with process_double(case) as (spawn, claim):
            _, output = command(fsm.cmd_approve, case.TASK,
                                no_answer="ответ не нужен" if without_answer else None)
            assert_refusal(output, opened, action="resume")
            assert spawn.call_count == claim.call_count == 0
        assert snapshot_state(case) == before


def test_ac17_reject_three_approved_keeps_both_reasons():
    """Три approved с нулём замечаний открывают stop одновременно со старым лимитом.

    Ловит мутацию: ранний выход по accept_rejects теряет review_checkpoint.
    """
    with stand() as case:
        accepted_prefix(case)
        case.write_review("approved", 3)
        move(case, fsm.cmd_advance, "acceptance")
        assert case.task_row()["review_iters"] == 0
        before = projection(case)
        expected = decision(before, "return", "acceptance")
        assert expected["allow"] is False and expected["open"] is True
        with process_double(case) as (spawn, claim):
            command(fsm.cmd_reject, case.TASK, "доработать результат")
            after = projection(case)
            assert after["opened"] is True and after["state"] == "escalated"
            assert after["route"] == "acceptance"
            assert {"review_checkpoint", "accept_rejects", "reject"} <= set(after["reasons"])
            assert case.task_row()["accept_rejects"] == config.LIMIT_ACCEPT_REJECTS
            assert after["spent_usd"] == before["spent_usd"]
            assert spawn.call_count == claim.call_count == 0


def test_ac18_advance_third_changes_requested_once():
    """Третий принятый отрицательный REVIEW и повтор advance сохраняют один факт.

    Ловит мутацию: повторное чтение документа удваивает count либо ID открытия.
    """
    with stand() as case:
        accepted_prefix(case)
        before = projection(case)
        assert before["count"] == 2
        case.write_review("changes_requested", 3)
        with process_double(case) as (spawn, claim):
            command(fsm.cmd_advance, case.TASK)
            first = projection(case)
            saved = snapshot_state(case)
            for _ in [1, 2]:
                command(fsm.cmd_advance, case.TASK)
                assert projection(case) == first
                assert snapshot_state(case) == saved
            assert first["count"] == 3 and first["last_iteration"] == 3
            assert first["state"] == "escalated" and first["opened"] is True
            assert spawn.call_count == claim.call_count == 0


def assert_claim_history(case, start, inherited):
    """Журнал захвата с момента перед первым claim, включая унаследованный."""
    events = [(s["actor"], s["action"]) for s in steps(case)[start:]
              if s["action"] in (zone_lock.CLAIM_ACTION, "zone claim released", "agent run started")]
    expected = [("developer", zone_lock.CLAIM_ACTION)]
    if not inherited:
        expected.append(("fsm", "zone claim released"))
    assert events == expected


@pytest.mark.parametrize("drift,preclaimed", [("code", False), ("code", True), ("spec", False), ("docs", False)])
def test_ac7_late_stop_after_successful_claim_does_not_spawn(drift, preclaimed):
    """Пробы 5–7: ранний допуск проходит, затем настоящий возврат меняет опору.

    Ловит мутацию: нет последней проверки перед процессом; безусловный release
    снимает захват, унаследованный до этого вызова.
    """
    from orchestrator import artifact_branch, gitcmd
    with stand() as case:
        accepted_prefix(case)
        restored_state(case, "in_dev")
        start = len(steps(case))
        if preclaimed:
            refusal, fresh = zone_lock.claim(store.db(), case.TASK, case.task_row())
            assert refusal is None and fresh is True
        reached = []
        evidence = []
        original_claim = zone_lock.claim
        with mock.patch.object(zone_lock, "release_claim", wraps=zone_lock.release_claim) as release:
            with process_double(case) as (spawn, claim):
                def change_after_claim(conn, tid, row):
                    result = original_claim(conn, tid, row)
                    assert result[0] is None
                    restored_state(case, "review")
                    case.write_review("changes_requested", 3)
                    command(fsm.cmd_advance, case.TASK)
                    assert result == (None, not preclaimed)
                    reached.append((projection(case), len(steps(case))))
                    return result
                claim.side_effect = change_after_claim
                # Ошибка чтения вводится лишь ПОСЛЕ успешного раннего захвата.
                original_head = gitcmd.head_sha
                original_ref = artifact_branch.ref_head
                original_show = gitcmd.show
                def head(*args, **kwargs):
                    if reached and drift == "code":
                        evidence.append("e" * 40)
                        return evidence[-1]
                    return original_head(*args, **kwargs)
                def ref(*args, **kwargs):
                    if reached and drift == "docs":
                        evidence.append("f" * 40)
                        return evidence[-1]
                    return original_ref(*args, **kwargs)
                def show(branch, rel, **kwargs):
                    if reached and drift == "spec" and rel.endswith("/SPEC.md"):
                        evidence.append("SPEC временно недоступна")
                        return None, evidence[-1]
                    return original_show(branch, rel, **kwargs)
                with mock.patch.object(gitcmd, "head_sha", side_effect=head), \
                        mock.patch.object(gitcmd, "branch_head_sha", side_effect=head), \
                        mock.patch.object(artifact_branch, "ref_head", side_effect=ref), \
                        mock.patch.object(gitcmd, "show", side_effect=show):
                    result, output = command(runner.cmd_run, case.TASK)
                    assert len(reached) == 1 and evidence, "Не достигнута поздняя граница"
                    saved, boundary = reached[0]
                    assert saved["opened"] and saved["state"] == "escalated"
                    seen = projection(case)
                    assert seen["checkpoint_id"] == saved["checkpoint_id"]
                    assert {"review_checkpoint", "changes_requested"} <= set(seen["reasons"])
                    for field in ("code_sha", "docs_sha", "spec_sha", "spent_usd"):
                        assert saved[field] == seen[field]
                final = projection(case)
                assert final["opened"] and final["checkpoint_id"] == saved["checkpoint_id"]
                assert set(saved["reasons"]) <= set(final["reasons"])
                assert case.task_row()["spent_usd"] == saved["spent_usd"]
                facts = [r.lower() for r in set(final["reasons"]) - set(saved["reasons"])]
                facts += [(s["action"] + " " + (s["detail"] or "")).lower()
                          for s in steps(case)[boundary:]]
                if drift == "spec":
                    assert any("spec" in fact and any(marker in fact for marker in
                               ("недоступ", "ошиб", "unavailable", "не проч", "missing", "error"))
                               for fact in facts), facts
                else:
                    assert saved[drift + "_sha"] and saved[drift + "_sha"] != evidence[0]
                    if drift == "docs":
                        assert any(evidence[0] in fact or (
                            ("документ" in fact or "docs" in fact) and any(
                                word in fact for word in ("сдвиг", "измен", "расхожд", "drift", "mismatch", "changed")))
                            for fact in facts), facts
                    else:
                        assert evidence[0] in output or any(evidence[0] in fact for fact in facts)
                assert_claim_history(case, start, preclaimed)
                assert spawn.call_count == 0
            assert release.call_count == (0 if preclaimed else 1)
            if release.called:
                assert release.call_args.args[1] == case.TASK
        assert projection(case)["opened"] is True


@pytest.mark.parametrize("arguments", [["--review-once"], ["--no-answer", "--review-once"]])
def test_ac16_unsupported_review_once_never_becomes_approve(arguments):
    """Проба 27: отдельный ключ и двусмысленное значение отвергаются до approve.

    Ловит мутацию: неизвестный флаг игнорируется или принимается за основание допуска.
    """
    from orchestrator import artel
    with stand() as case:
        opened = open_checkpoint(case)
        before = snapshot_state(case)
        with mock.patch.object(config, "ROOT", case.tdir.parent), \
                mock.patch.object(runner, "in_role_environment", return_value=False), \
                mock.patch.object(sys, "argv", ["artel.py", "approve", case.TASK, *arguments]), \
                mock.patch.object(fsm, "cmd_approve", wraps=fsm.cmd_approve) as approve, \
                process_double(case) as (spawn, claim):
            result, output = command(artel.main)
            assert result not in (None, 0), output
            assert approve.call_count == 0
            assert spawn.call_count == claim.call_count == 0
        assert snapshot_state(case) == before
        assert projection(case)["checkpoint_id"] == opened["checkpoint_id"]


def test_ac3_first_acceptance_rejection_after_mixed_three_verdicts():
    """История А: первый отказ приёмки после трёх фактов открывает пересмотр.

    Ловит мутацию: порог считается только по замечаниям либо старому лимиту отказов.
    """
    with stand() as case:
        case.write_review("changes_requested", 1)
        move(case, fsm.cmd_advance, "in_dev")
        to_review(case)
        case.write_review("escalate", 2)
        move(case, fsm.cmd_advance, "escalated")
        case.write_answer(1)
        move(case, fsm.cmd_approve, "in_dev")
        to_review(case)
        case.write_review("approved", 3)
        move(case, fsm.cmd_advance, "acceptance")
        assert case.task_row()["accept_rejects"] == 0
        with process_double(case) as (spawn, claim):
            command(fsm.cmd_reject, case.TASK, "первый отказ")
            seen = projection(case)
            assert seen["count"] == 3 and seen["opened"] is True
            assert seen["state"] == "escalated" and seen["route"] == "acceptance"
            assert {"review_checkpoint", "reject"} <= set(seen["reasons"])
            assert "accept_rejects" not in seen["reasons"]
            assert spawn.call_count == claim.call_count == 0


@pytest.mark.parametrize("preclaimed", [False, True])
def test_ac7_missing_exec_then_stop_with_working_cli(preclaimed):
    """Проба 14: отсутствующий CLI не достигает exec; исправный CLI не снимает stop.

    Ловит мутацию: повтор после установки CLI обходит сохранённую остановку.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        start = len(steps(case))
        if preclaimed:
            refusal, fresh = zone_lock.claim(store.db(), case.TASK, case.task_row())
            assert refusal is None and fresh
        before = case.task_row()["spent_usd"]
        with process_double(case) as (spawn, claim), \
                mock.patch.object(zone_lock, "release_claim", wraps=zone_lock.release_claim) as release:
            from orchestrator import doctor
            with mock.patch.object(doctor.shutil, "which", return_value=None) as missing, \
                    mock.patch.object(doctor, "preflight_checks", side_effect=lambda *a, **kw:
                                      [doctor.check_cli_found()]):
                _, output = command(runner.cmd_run, case.TASK)
                assert missing.called and "cli-found" in output, output
                assert spawn.call_count == 0, output
            assert case.task_row()["spent_usd"] == before
            assert_claim_history(case, start, preclaimed)
            assert release.call_count == (0 if preclaimed else 1)
        restored_state(case, "review")
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert_refusal(output, opened, state="in_dev")
            assert spawn.call_count == claim.call_count == 0
        assert case.task_row()["spent_usd"] == before


def test_ac7_direct_attempt_under_lease_obeys_saved_stop():
    """Прямой публичный запуск попытки под lease не обходит остановку новой сессии.

    Ловит мутацию: guard есть только в cmd_run, прямой run_agent_once выдаёт процесс.
    """
    from orchestrator import lease
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case) as (spawn, claim):
            command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1
        restored_state(case, "review")
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        before = projection(case)
        with process_double(case) as (spawn, claim):
            _, output = command(lease.run_task_command, case.TASK, "direct-client",
                lambda conn, tid: runner.run_agent_once(conn, tid, "developer", "Исправить формат", 9))
            assert_refusal(output, opened, state="in_dev")
            assert spawn.call_count == claim.call_count == 0
        assert projection(case) == before


def test_ac5_verify_fail_retains_stop_after_three_approved():
    """Проверка проекта действительно принята verify-fail и возвращает на пересмотр.

    Ловит мутацию: самостоятельная команда проверки обходит правило reject.
    """
    from orchestrator import verify
    with stand() as case:
        accepted_prefix(case)
        case.write_review("approved", 3)
        move(case, fsm.cmd_advance, "acceptance")
        restored_state(case, "verifying")
        from orchestrator import targets
        store.update_task(store.db(), case.TASK, target="checkpoint-project")
        original_target = targets.target
        entry = {"forge": "gitlab", "base": config.MAIN_BRANCH,
                 "url": "https://localhost/grp/checkpoint-project",
                 "token_slot": "fixture", "no_paths": [], "project_skills": [],
                 "merge_gate": "target-human", "verify": ["human:checkpoint-check"]}
        with mock.patch.object(targets, "target", side_effect=lambda name:
                dict(entry) if name == "checkpoint-project" else original_target(name)), \
                process_double(case) as (spawn, claim):
            _, output = command(verify.cmd_verify_fail, case.TASK, "checkpoint-check", "нужна доработка")
            assert case.task_row()["verify_fails"] == 1, output
            seen = projection(case)
            assert seen["opened"] and seen["state"] == "escalated"
            assert seen["route"] == "verifying" and seen["count"] == 3
            assert spawn.call_count == claim.call_count == 0


def test_ac10_additional_rejection_preserves_both_causes():
    """Проба 26: новый содержательный отказ добавляется к уже открытому возврату.

    Ловит мутацию: ранний отказ теряет новое основание либо создаёт второй ID.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case, [(0, 0.25)]) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        assert sum(s["actor"] == "developer" and s["action"] == "agent run finished"
                   for s in steps(case)) == 1
        restored_state(case, "review")
        opened = open_checkpoint(case)
        assert opened["spent_usd"] == 0.25
        # Восстановленная приёмка моделирует дополнительный независимый повод.
        restored_state(case, "acceptance")
        tasks_before = {t["id"] for t in store.all_tasks(store.db())}
        start = len(steps(case))
        with process_double(case) as (spawn, claim):
            command(fsm.cmd_reject, case.TASK, "новый повод после готовой разработки")
            assert {t["id"] for t in store.all_tasks(store.db())} == tasks_before
            assert not any(s["action"] == "agent run started" for s in steps(case)[start:])
            seen = projection(case)
            assert seen["checkpoint_id"] == opened["checkpoint_id"]
            assert "reject" not in opened["reasons"]
            assert set(opened["reasons"]) | {"reject"} <= set(seen["reasons"])
            assert seen["route"] == opened["route"] and case.state() == seen["state"] == "escalated"
            assert seen["verdict"] == opened["verdict"]
            assert seen["count"] == opened["count"] and seen["opened"]
            assert seen["spent_usd"] == opened["spent_usd"]
            assert spawn.call_count == claim.call_count == 0


@pytest.mark.parametrize("cause", ["question", "technical"])
def test_ac4_nonreview_escalation_does_not_invent_verdict(cause):
    """Вопрос по PLAN и технический сбой не являются третьим принятым REVIEW.

    Ловит мутацию: общий обработчик escalated засчитывает ложный вердикт и открывает stop.
    """
    with stand() as case:
        accepted_prefix(case)
        restored_state(case, "in_dev")
        if cause == "question":
            case.write_plan("escalate")
            command(fsm.cmd_advance, case.TASK)
        else:
            with process_double(case, [(1, None)] * config.AGENT_ATTEMPTS) as (spawn, claim):
                command(runner.cmd_run, case.TASK)
                assert spawn.call_count == config.AGENT_ATTEMPTS
        assert case.state() == "escalated"
        seen = projection(case)
        assert seen["count"] == 2 and seen["last_iteration"] == 2
        assert seen["opened"] is False and seen["checkpoint_id"] is None
        assert seen["verdict"] == {"iteration": 2, "status": "approved"}


def test_ac5_ci_wait_is_not_return_but_reject_is():
    """Ожидание внешнего CI при трёх фактах бесплатно; явная доработка открывает stop.

    Ловит мутацию: любой опрос красного CI сам открывает пересмотр либо reject его обходит.
    """
    import json
    import subprocess
    from orchestrator import ci
    with stand() as case:
        accepted_prefix(case)
        case.write_review("approved", 3)
        move(case, fsm.cmd_advance, "acceptance")
        restored_state(case, "verifying")
        for conclusion in ["", "FAILURE"]:
            data = json.dumps([{"name": "build", "status": "IN_PROGRESS" if not conclusion else "COMPLETED",
                                "conclusion": conclusion}])
            with mock.patch.object(ci, "gh", side_effect=lambda *a, **kw:
                                   subprocess.CompletedProcess(a, 0, data, "")), \
                    process_double(case) as (spawn, claim):
                command(fsm.cmd_advance, case.TASK)
                assert case.state() == "verifying"
                seen = projection(case)
                assert seen["count"] == 3 and seen["opened"] is False
                assert spawn.call_count == claim.call_count == 0
        command(fsm.cmd_reject, case.TASK, "CI подтвердил ошибку, нужна доработка")
        assert projection(case)["opened"] is True


@pytest.mark.parametrize("operation", ["merge", "rebase"])
def test_ac5_preparation_conflict_opens_checkpoint(operation):
    """Самостоятельные входы подтяжки и подготовки ветки достигают конфликта Git.

    Ловит мутацию: обработчик конфликта эскалирует, но не сохраняет запрет новой выдачи.
    """
    import subprocess
    from orchestrator import gitcmd, pull, targets
    with stand() as case:
        accepted_prefix(case)
        case.write_review("approved", 3)
        move(case, fsm.cmd_advance, "acceptance")
        restored_state(case, "in_dev")
        real_git = gitcmd.in_repo
        reached = []
        def git(root, *args, **kwargs):
            if operation in args and "--abort" not in args:
                reached.append(args)
                return subprocess.CompletedProcess(args, 1, "", "CONFLICT: checkpoint_sample.py")
            if "merge-base" in args:
                return subprocess.CompletedProcess(args, 0, "b" * 40, "")
            if "--diff-filter=U" in args:
                return subprocess.CompletedProcess(args, 0, "checkpoint_sample.py\n", "")
            if "--cached" in args and "--quiet" in args:
                return subprocess.CompletedProcess(args, 1, "", "")
            return real_git(root, *args, **kwargs)
        with mock.patch.object(gitcmd, "in_repo", side_effect=git), \
                mock.patch.object(gitcmd, "commits_behind", return_value=1), \
                mock.patch.object(gitcmd, "is_ancestor", return_value=False), \
                process_double(case) as (spawn, claim):
            if operation == "merge":
                result = pull.evaluate(store.db(), case.TASK, case.task_row(), "in_dev",
                    origin_main_source=lambda name: (None, "origin/main"),
                    origin_main_sha=lambda name: "b" * 40,
                    read_branch_text_or_refuse=lambda *a, **kw: "", operator_pull=True)
            else:
                result = pull.prepare_branch(store.db(), case.TASK, case.task_row(), "in_dev",
                    entry=targets.target(config.DEFAULT_TARGET), base="b" * 40, rebase=True)
            assert reached, result
            assert isinstance(result, pull.Conflict), result
            seen = projection(case)
            assert seen["opened"] and seen["count"] == 3
            assert seen["state"] == "escalated" and seen["route"] == "in_dev"
            assert spawn.call_count == claim.call_count == 0


def test_ac7_neighbor_and_foreign_claim_survive_late_stop():
    """Чужая занятость и соседняя задача сохраняются при позднем отказе текущей выдаче.

    Ловит мутацию: поздний release чистит все захваты либо один stop блокирует весь проект.
    """
    from _checkpoint_stand import sibling
    with stand() as case:
        other = sibling(case)
        refusal, fresh = zone_lock.claim(store.db(), other.TASK, other.task_row())
        assert refusal is None and fresh
        foreign_steps = [dict(s) for s in store.task_steps(store.db(), other.TASK)]
        accepted_prefix(case)
        restored_state(case, "in_dev")
        start = len(steps(case))
        original_claim = zone_lock.claim
        reached = []
        def late(conn, tid, row):
            result = original_claim(conn, tid, row)
            assert result == (None, True)
            restored_state(case, "review")
            case.write_review("changes_requested", 3)
            command(fsm.cmd_advance, case.TASK)
            reached.append(projection(case))
            return result
        with process_double(case) as (spawn, claim), \
                mock.patch.object(zone_lock, "release_claim", wraps=zone_lock.release_claim) as release:
            claim.side_effect = late
            command(runner.cmd_run, case.TASK)
            assert len(reached) == 1 and reached[0]["opened"]
            assert spawn.call_count == 0 and claim.call_count == 1
            assert release.call_count == 1 and release.call_args.args[1] == case.TASK
        assert_claim_history(case, start, False)
        assert [dict(s) for s in store.task_steps(store.db(), other.TASK)] == foreign_steps
        with process_double(other) as (spawn, claim):
            _, output = command(runner.cmd_run, other.TASK)
            assert spawn.call_count == 1, output
        assert projection(other)["opened"] is False
        assert projection(case)["checkpoint_id"] == reached[0]["checkpoint_id"]


@pytest.mark.parametrize("attached", [False, True])
def test_ac7_cli_attached_and_detached_paths_keep_stop(attached):
    """Публичный CLI проходит маршруты attach/фона, исполнитель модели остаётся дублёром.

    Ловит мутацию: иной маршрут CLI теряет сохранённый stop перед выдачей роли.
    """
    import os
    from types import SimpleNamespace
    from orchestrator import artel, session
    with stand() as case:
        opened = open_checkpoint(case)
        restored_state(case, "in_dev")
        observer = store.register_observation(store.db(), config.DEFAULT_TARGET,
            "codex", "checkpoint-fixture", "cli-fixture", [case.TASK])
        assert store.touch_observation(store.db(), observer)
        args = ["--attach"] if attached else ["--observation", observer]
        def launch(argv, **kwargs):
            assert "--attach" in argv
            with mock.patch.object(sys, "argv", [argv[2], *argv[3:]]):
                _, output = command(artel.main)
            print(output)
            return SimpleNamespace(pid=987654)
        with mock.patch.object(config, "ROOT", case.tdir.parent), \
                mock.patch.dict(os.environ, {"CODEX_SANDBOX": "", "ARTEL_SESSION_ID": "cli-fixture"}), \
                mock.patch.object(runner, "in_role_environment", return_value=False), \
                mock.patch.object(sys, "argv", ["artel.py", "run", case.TASK, *args]), \
                mock.patch.object(artel.subprocess, "Popen", side_effect=launch), \
                process_double(case) as (spawn, claim):
            _, output = command(artel.main)
            assert_refusal(output, opened, state="in_dev")
            assert spawn.call_count == claim.call_count == 0
        assert projection(case)["checkpoint_id"] == opened["checkpoint_id"]
        assert case.task_row()["spent_usd"] == opened["spent_usd"]


def test_ac3_second_rejection_of_history_b_preserves_all_reasons():
    """История Б: третий факт имеет номер 4, второй отказ не допускает новый цикл.

    Ловит мутацию: номер 4 считается четырьмя фактами либо лимит приёмки стирает stop.
    """
    with stand() as case:
        case.write_review("changes_requested", 1)
        move(case, fsm.cmd_advance, "in_dev")
        to_review(case)
        case.write_review("approved", 2)
        move(case, fsm.cmd_advance, "acceptance")
        move(case, fsm.cmd_reject, "in_dev", "первый отказ")
        to_review(case)
        case.write_review("approved", 4)
        move(case, fsm.cmd_advance, "acceptance")
        with process_double(case) as (spawn, claim):
            command(fsm.cmd_reject, case.TASK, "второй отказ")
            opened = projection(case)
            assert opened["count"] == 3 and opened["last_iteration"] == 4
            assert opened["opened"] and opened["state"] == "escalated"
            assert {"review_checkpoint", "reject"} <= set(opened["reasons"])
            if case.task_row()["accept_rejects"] >= config.LIMIT_ACCEPT_REJECTS:
                assert "accept_rejects" in opened["reasons"]
            saved = snapshot_state(case)
            command(fsm.cmd_reject, case.TASK, "второй отказ")
            command(fsm.cmd_advance, case.TASK)
            assert projection(case) == opened and snapshot_state(case) == saved
            assert spawn.call_count == claim.call_count == 0
