"""Подключение команд к общему решению о дисковой сдаче.

Группа: разовый
Красен до реализации: preflight ещё не получает решение evaluate о сдаче.
"""
import copy
import importlib.util
import io
import json
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import sys
import subprocess
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _submission_commands import command_sandbox
from orchestrator import artifact_branch, config, preflight, runner, store


def _snapshot(case, docs):
    return {
        "database": list(store.db().iterdump()),
        "refs": case.git("show-ref"),
        "docs": {p.relative_to(docs).as_posix(): p.read_bytes()
                 for p in docs.rglob("*") if p.is_file()},
    }


def _preflight(case, docs, expected):
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission
    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    evaluate = test_submission.evaluate
    observed = []
    def spy(context):
        result = evaluate(context)
        observed.append((copy.deepcopy(context), copy.deepcopy(result)))
        return result
    before = _snapshot(case, docs)
    executions, processes = [], []
    original_profile = sys.getprofile()
    original_popen = subprocess.Popen
    roots = (docs.resolve(), case.tdir.resolve())
    def profile(frame, event, arg):
        if event == "call":
            filename = Path(frame.f_code.co_filename).resolve()
            if any(filename.is_relative_to(root / "acceptance_tests") for root in roots):
                executions.append((str(filename), frame.f_code.co_name))
        if original_profile is not None:
            original_profile(frame, event, arg)
    def popen(*args, **kwargs):
        processes.append(args[0] if args else kwargs.get("args"))
        return original_popen(*args, **kwargs)
    output = io.StringIO()
    exit_code = 0
    with patch.object(test_submission, "evaluate", side_effect=spy), patch.object(
            runner, "cmd_run", side_effect=AssertionError("preflight вызвал роль")), patch.object(
                subprocess, "Popen", side_effect=popen), redirect_stdout(output), redirect_stderr(output):
        sys.setprofile(profile)
        try:
            try:
                preflight.cmd_preflight(case.TASK)
            except SystemExit as exc:
                exit_code = exc.code
        finally:
            sys.setprofile(original_profile)
    assert not executions, ("preflight импортировал или исполнил носитель", executions)
    assert not any("pytest" in str(command) or "--collect-only" in str(command)
                   for command in processes), ("preflight запустил сбор/исполнение", processes)
    assert _snapshot(case, docs) == before
    assert observed, output.getvalue()
    context, verdict = observed[-1]
    assert context["mode"] == "preflight"
    assert verdict == evaluate(context)
    assert verdict["outcome"] == expected
    if expected == "refuse":
        assert exit_code == 1
    else:
        assert exit_code == 0
    for issue in verdict["issues"]:
        assert issue["reason"] in output.getvalue()
        assert issue["action"] in output.getvalue()
        if issue["scenario"]:
            assert issue["scenario"] in output.getvalue()
    return verdict, output.getvalue()


def test_ac10_preflight_reads_incomplete_disk_against_complete_ref():
    """Полная опубликованная сдача не скрывает потерю command в черновике.

    Ловит мутацию: preflight берёт полную ссылку вместо неполного диска;
    результат ready ошибочно заменяет отказ с channel-command.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    with command_sandbox() as (case, spec, files, submission):
        docs = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "SPEC.md").write_bytes(spec)
        for rel, data in files.items():
            target = docs / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        submission["evidence"] = submission["evidence"][1:]
        (docs / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
        verdict, output = _preflight(case, docs, "refuse")
        assert any(i["scenario"] == "channel-command" and i["ac"] == 1 for i in verdict["issues"])


@pytest.mark.parametrize("basis, expected", [("trace", "ready"), ("mixed", "not_checked")])
def test_ac11_preflight_distinguishes_readable_form_from_unexecuted_command(basis, expected):
    """Диск содержит ready, ссылка — draft того же утверждённого основания.

    Ловит мутацию: неизвестное исполнение command называется ready либо
    читаемая source-трассировка всегда объявляется NOT_CHECKED.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    with command_sandbox("draft-complete", basis) as (case, spec, files, submission):
        docs = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "SPEC.md").write_bytes(spec)
        for rel, data in files.items():
            target = docs / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        submission["status"] = "ready"
        (docs / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
        verdict, output = _preflight(case, docs, expected)
        if expected == "not_checked":
            assert "NOT_CHECKED" in output
            assert "channel-command" in output
        else:
            assert verdict == {"outcome": "ready", "issues": []}


def _role_command(command, status):
    from _submission_commands import role_environment
    from orchestrator import auto, github_adapter
    from tests.sandbox import FakeProc, event

    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission
    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    with command_sandbox("draft-complete") as (case, spec, files, submission):
        calls, evaluations, prs = [], [], []
        start_cost = case.row()["spent_usd"]
        evaluate = test_submission.evaluate
        def provider(argv, **kwargs):
            row = dict(case.row())
            role = runner.step_role(row)
            calls.append((role, row, copy.deepcopy(evaluations)))
            if role == "developer":
                assert command == "auto" and status == "ready"
                assert row["tests_locked_sha"]
                assert evaluations[-1][1]["outcome"] == "ready"
                # Дублёр следующей роли фиксирует выдачу и останавливает опыт.
                raise StopIteration("разработка наблюдена после фиксации")
            assert role == "test_author"
            assert len(calls) == 1, "повторный платный шаг автора"
            docs = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
            submission["status"] = status
            (docs / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
            return FakeProc([event(type="result", subtype="success", is_error=False,
                                  result="готово", total_cost_usd=0.125)], 0)
        def observed(context):
            verdict = evaluate(context)
            if context["mode"] == "transition":
                evaluations.append((copy.deepcopy(context), copy.deepcopy(verdict), dict(case.row())))
            return verdict
        def hosting(conn, task_id, row):
            prs.append((dict(row), copy.deepcopy(evaluations)))
        with role_environment(case), patch.object(runner, "spawn_agent", side_effect=provider), patch.object(
                test_submission, "evaluate", side_effect=observed), patch.object(
                github_adapter, "ensure_draft_mr", side_effect=hosting):
            output = io.StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                try:
                    if command == "run":
                        runner.cmd_run_and_advance(case.TASK)
                    else:
                        auto.cmd_auto(case.TASK)
                except StopIteration as exc:
                    assert str(exc) == "разработка наблюдена после фиксации"
        assert [call[0] for call in calls].count("test_author") == 1, output.getvalue()
        assert evaluations, output.getvalue()
        context, verdict, boundary = evaluations[-1]
        assert verdict == evaluate(context)
        expected = "ready" if status == "ready" else "refuse"
        assert verdict["outcome"] == expected
        assert boundary["spent_usd"] == pytest.approx(start_cost + 0.125)
        assert case.row()["spent_usd"] == pytest.approx(start_cost + 0.125)
        if status == "draft":
            assert dict(case.row()) == boundary
            assert case.state() == "tests_writing"
            assert case.row()["tests_locked_sha"] is None
            assert not prs
            assert [call[0] for call in calls] == ["test_author"]
            for issue in verdict["issues"]:
                assert issue["reason"] in output.getvalue()
                assert issue["action"] in output.getvalue()
        else:
            assert case.state() == "in_dev", output.getvalue()
            assert case.row()["tests_locked_sha"]
            assert len(prs) == 1
            assert prs[0][0]["tests_locked_sha"] == case.row()["tests_locked_sha"]
            assert prs[0][1][-1][1]["outcome"] == "ready"
            if command == "auto":
                assert [call[0] for call in calls] == ["test_author", "developer"], output.getvalue()
        case.on_artifact_branch()
        for rel, data in files.items():
            assert (case.tdir / rel).read_bytes() == data
        assert json.loads((case.tdir / "TEST-SUBMISSION.json").read_text()) == submission


def test_ac12_run_accounts_once_and_preserves_rejected_draft():
    """Успешный процесс автора оставляет draft; отказ следует после учёта стоимости.

    Ловит мутацию: rc=0 заменяет ready, либо отказ запускает второго автора;
    состояние, число вызовов, стоимость и сохранённый JSON расходятся.
    """
    _role_command("run", "draft")


def test_ac15_run_accepts_author_delivery_once():
    """Один шаг автора сохраняет ready, затем открывается PR с проверенным локом.

    Ловит мутацию: run игнорирует ready или повторяет платный шаг автора;
    отсутствует лок либо число вызовов/стоимость удваиваются.
    """
    _role_command("run", "ready")


def test_ac16_auto_stops_after_rejected_author_delivery():
    """Автоцикл исполняет автора один раз и сохраняет draft после отказа.

    Ловит мутацию: auto повторяет автора после отказа вместо остановки;
    второй вызов провайдера обнаруживается до нового платного процесса.
    """
    _role_command("auto", "draft")


def test_ac17_auto_issues_development_after_verified_lock():
    """Дублёр разработчика наблюдает уже принятый комплект после одного автора.

    Ловит мутацию: разработка выдана до ready/лока либо стоимость автора
    учтена дважды; наблюдение следующей роли и итоговый счёт расходятся.
    """
    _role_command("auto", "ready")


import copy
import hashlib
import importlib.util
import io
import json
import re
import sys
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _submission_commands import command_sandbox, role_environment
from orchestrator import artifact_branch, auto, config, github_adapter, runner, store
from tests.sandbox import FakeProc, event, patch_retry_pause


def _require_submission():
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "нет модуля сдачи"
    from orchestrator import test_submission
    assert hasattr(test_submission, "evaluate"), "нет evaluate"
    return test_submission


def _steps(case):
    with closing(store.db()) as conn:
        return [dict(row) for row in store.task_steps(conn, case.TASK)]


def _check_missing(verdict, names, *messages):
    assert verdict["outcome"] == "refuse", verdict
    missing = [i for i in verdict["issues"] if i["code"] == "evidence"]
    assert [(i["ac"], i["scenario"]) for i in missing] == [(1, name) for name in names], verdict
    assert not any(i["code"] == "status" for i in verdict["issues"]), verdict
    for text in messages:
        assert re.search(r"(?i)\bAC\s*[-–:#№]?\s*1\b", text), text
        for issue in missing:
            for field in ("scenario", "reason", "action"):
                assert issue[field] and issue[field] in text, (field, issue, text)


@pytest.mark.parametrize("keep_command", [True, False], ids=["unexecuted-plus-missing", "two-missing"])
def test_ac10_preflight_known_gaps_precede_unknown_execution(keep_command):
    """У готовой по статусу сдачи на диске нет одного или обоих свидетельств.

    Ловит мутацию: NOT_CHECKED для команды скрыл отсутствие source или
    первая недостача оборвала диагностику остальных обязательств AC-1.
    """
    _require_submission()
    with command_sandbox() as (case, spec, files, submission):
        docs = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
        for rel, data in {"SPEC.md": spec, **files}.items():
            target = docs / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        assert submission["status"] == "ready"
        submission["evidence"] = submission["evidence"][:1] if keep_command else []
        (docs / "TEST-SUBMISSION.json").write_text(json.dumps(submission), encoding="utf-8")
        with patch.object(github_adapter, "ensure_draft_mr") as hosting, patch.object(
                runner, "spawn_agent", side_effect=AssertionError("выдана роль")) as process:
            verdict, output = _preflight(case, docs, "refuse")
        hosting.assert_not_called()
        process.assert_not_called()
        names = ["channel-trace"] if keep_command else ["channel-command", "channel-trace"]
        _check_missing(verdict, names, output)


def _exercise(command, variant):
    module = _require_submission()
    evaluate = module.evaluate
    with command_sandbox("draft-complete") as (case, spec, files, submission):
        initial = dict(case.row())
        assert initial["state"] == "tests_writing" and initial["tests_locked_sha"] is None
        assert initial["budget_usd"] > initial["spent_usd"]
        start = initial["spent_usd"]
        attempts = config.AGENT_ATTEMPTS if variant == "attempts" else 1
        price = initial["budget_usd"] - start if variant == "budget" else 0.125
        calls, observations, output = [], [], io.StringIO()
        question = "какое состояние считать допустимым"
        delivery = copy.deepcopy(submission)
        delivery["status"] = "ready"
        if variant == "missing":
            delivery["evidence"] = delivery["evidence"][1:]
        if variant == "marker":
            path = "acceptance_tests/test_channel.py"
            files[path] += ("\n# AC-1: escalate — " + question + "\n").encode()
            delivery["files"]["docs/" + path] = hashlib.sha256(files[path]).hexdigest()
        payload = json.dumps(delivery).encode()

        def provider(argv, **kwargs):
            calls.append(runner.step_role(case.row()))
            assert calls[-1] == "test_author" and len(calls) <= attempts, (calls, output.getvalue())
            docs = artifact_branch.docs_dir(case.TASK, config.DEFAULT_TARGET)
            if variant == "marker":
                (docs / path).write_bytes(files[path])
            (docs / "TEST-SUBMISSION.json").write_bytes(payload)
            rc = int(variant == "attempts")
            return FakeProc([event(type="result", subtype="error" if rc else "success",
                                   is_error=bool(rc), result="ошибка" if rc else "готово",
                                   total_cost_usd=price)], rc)

        def observe(context):
            before = copy.deepcopy(context)
            result = evaluate(context)
            if calls and before["mode"] == "transition":
                observations.append((before, copy.deepcopy(result), dict(case.row())))
            return result

        with role_environment(case), patch_retry_pause([]), patch.object(
                runner, "spawn_agent", side_effect=provider), patch.object(
                github_adapter, "ensure_draft_mr") as hosting, patch.object(
                module, "evaluate", side_effect=observe), redirect_stdout(output), redirect_stderr(output):
            offset = len(_steps(case))
            if command == "auto":
                auto.cmd_auto(case.TASK)
            else:
                runner.cmd_run_and_advance(case.TASK)
        text = output.getvalue()
        assert calls == ["test_author"] * attempts, (calls, text)
        hosting.assert_not_called()
        row = dict(case.row())
        assert row["budget_usd"] == initial["budget_usd"]
        assert row["spent_usd"] == pytest.approx(start + attempts * price), text
        assert row["tests_locked_sha"] is None, text
        steps = _steps(case)[offset:]
        assert not any(s["action"] == "state -> in_dev" for s in steps), steps
        if variant == "missing":
            assert observations, text
            context, result, boundary = observations[-1]
            assert json.loads(context["submission"]) == delivery
            assert result == evaluate(context)
            assert row == boundary and row["state"] == "tests_writing", text
            finished = [n for n, s in enumerate(steps) if s["action"] == "agent run finished"]
            assert len(finished) == 1, steps
            journal = "\n".join(s["action"] + " " + (s["detail"] or "")
                                for s in steps[finished[0] + 1:])
            _check_missing(result, ["channel-command"], text, journal)
        else:
            assert row["state"] == "escalated" and row["escalated_from"] == "tests_writing", text
            reasons = [s["detail"] for s in steps if s["action"] == "state -> escalated"]
            assert len(reasons) == 1, (reasons, text)
            if variant == "marker":
                assert question in reasons[0] and "AC-1" in reasons[0], reasons
                assert row["answer_baseline"] is not None
            elif variant == "budget":
                assert "бюджет исчерпан" in reasons[0], reasons
            else:
                assert f"агент не отработал за {attempts} " in reasons[0], reasons
                assert sum(s["action"] == "agent run retry" for s in steps) == attempts - 1
                assert sum(s["action"] == "agent run FAILED" for s in steps) == attempts
        if variant != "attempts":
            case.on_artifact_branch()
            assert (case.tdir / "TEST-SUBMISSION.json").read_bytes() == payload
            for rel, data in files.items():
                assert (case.tdir / rel).read_bytes() == data


def test_ac12_run_ready_missing_command_preserves_paid_result():
    """Успешный процесс передаёт ready только с source вместо двух обязательств.

    Ловит мутацию: run пропускает неполный ready или оплачивает повтор.
    """
    _exercise("run", "missing")


def test_ac16_auto_ready_missing_command_stops_with_repair_action():
    """Отказ относится к сохранённому ready после автора, не к исходному draft.

    Ловит мутацию: auto повторяет автора или теряет адрес и действие отказа.
    """
    _exercise("auto", "missing")


@pytest.mark.parametrize("variant", ["budget", "attempts", "marker"])
def test_ac17_auto_ready_respects_independent_limits_and_question(variant):
    """Полный манифест не отменяет бюджет, предел попыток и вопрос автора.

    Ловит мутацию: ready обходит эскалацию либо возврат ведёт к разработчику.
    """
    _exercise("auto", variant)
