"""Подключение новых правил к потребителям: `suite_job_seconds` — к цене набора `forge.ci_suite_report`, `full_suite_pending` — к статусу ветки `ci.verifying_status` и `ci.branch_status`.

Группа: разовый
Красен до реализации: `forge.ci_suite_report` отдаёт длительность попытки итогового задания (1563 с) вместо наибольшей из частей и не отказывает без части 3; `verifying_status`/`branch_status` читают зелёными проверки частей без итогового задания — утверждения о `job_seconds`, отказе и «идёт» падают.

Настоящий `gh` не вызывается: `ci.check_runs` и `ci.head_sha` подменены,
словари проверок без `check_suite` у статуса ветки и без
`details_url`/`html_url` (индекс прогонов не запрашивается), `ci.gh`
подменён отказом на случай непредвиденного вызова; запись проекта —
подменой `targets.target`, живой `targets.yaml` не читается; архив отчёта
— подменой закрытого помощника `forge._gh_attempt_archive`.
"""
import io
import subprocess
import zipfile
from datetime import datetime, timedelta

import pytest

from orchestrator import ci, config, forge, targets

SHA = "0123456789abcdef0123456789abcdef01234567"
BRANCH = "task/01abc-x"
START = datetime(2026, 12, 1, 10, 0, 0)
FINAL_SECONDS = 1563


def stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def timed(name: str, number: int, suite: int, seconds: int) -> dict:
    return {"name": name, "id": number, "status": "completed",
            "conclusion": "success", "check_suite": {"id": suite},
            "started_at": stamp(START),
            "completed_at": stamp(START + timedelta(seconds=seconds))}


def report_zip() -> bytes:
    xml = (b'<?xml version="1.0" encoding="utf-8"?>\n<testsuites '
           b'name="pytest tests"><testsuite name="pytest" errors="0" '
           b'failures="0" skipped="0" tests="2" time="123.5">\n'
           b'<testcase classname="tests.test_a" name="test_one" time="40.5"/>\n'
           b'<testcase classname="tests.test_b" name="test_two" time="80.0"/>\n'
           b'</testsuite></testsuites>\n')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("junit.xml", xml)
    return buf.getvalue()


@pytest.fixture
def no_gh(monkeypatch):
    """`ci.gh` — отказ вместо настоящего `gh` при непредвиденном вызове."""
    monkeypatch.setattr(ci, "gh", lambda *a, **k: subprocess.CompletedProcess(
        list(a), 1, "", "gh отключён тестом"))


@pytest.mark.parametrize("state", ["all_parts_finished", "part_3_missing"])
def test_ac11_ci_suite_report_uses_suite_job_seconds(monkeypatch, no_gh, state):
    """`ci_suite_report` берёт длительность набора у `suite_job_seconds`: наибольшая часть или отказ с частью.

    Сценарий: проверки коммита (подменённый `ci.check_runs`) — итоговое
    задание в check suite 7 (1563 с) и четыре части того же suite (300,
    480, 410, 350 с); архив отчёта — подменённый закрытый помощник
    скачивания. (1) Части есть и все завершены — `job_seconds == 480`,
    время тестов и `testsuite@time` (123.5) из архива, пустая причина.
    (2) Тот же вход без части 3 — `(None, None, None, причина)`, причина
    называет «часть 3/4».

    Ловит мутацию: `ci_suite_report` не зовёт `suite_job_seconds` и
    отдаёт длительность попытки итогового задания (1563); отказ
    `suite_job_seconds` подменяется длительностью итогового задания или
    отчётом с ней.
    """
    assert hasattr(forge, "suite_job_seconds"), "функции ещё нет"
    parts = [timed(f"Часть полного набора {k}/4", 10 + k, 7, seconds)
             for k, seconds in ((1, 300), (2, 480), (3, 410), (4, 350))
             if not (state == "part_3_missing" and k == 3)]
    runs = [timed("guard", 5, 7, 20),
            timed(ci.FULL_SUITE_JOB, 100, 7, FINAL_SECONDS), *parts]
    monkeypatch.setattr(targets, "target",
                        lambda name: {"forge": "github"})
    monkeypatch.setattr(ci, "check_runs", lambda sha, **kw: (runs, ""))
    monkeypatch.setattr(forge, "_gh_attempt_archive",
                        lambda target, run, job, artifact:
                        (report_zip(), "архив теста", ""))
    got = forge.ci_suite_report(config.DEFAULT_TARGET, SHA)
    if state == "all_parts_finished":
        assert got == ({"tests.test_a::test_one": 40.5,
                        "tests.test_b::test_two": 80.0}, 123.5, 480, ""), got
    else:
        assert got[:3] == (None, None, None), got
        assert "часть 3/4" in got[3], got


def branch_runs(with_final: bool) -> list:
    """Проверки коммита без связки с прогоном: части 1–4 зелёные, `guard`
    зелёный, итоговое задание — по `with_final`."""
    runs = [{"name": "guard", "status": "completed", "conclusion": "success"}]
    runs += [{"name": f"Часть полного набора {k}/4", "status": "completed",
              "conclusion": "success"} for k in range(1, 5)]
    if with_final:
        runs.append({"name": ci.FULL_SUITE_JOB, "status": "completed",
                     "conclusion": "success"})
    return runs


@pytest.mark.parametrize("with_final", [False, True])
def test_ac12_branch_status_consumers_wait_for_final_job(monkeypatch, no_gh,
                                                         with_final):
    """Оба потребителя статуса ветки артели: части зелёные без итогового задания — «идёт», с ним — зелёный.

    Сценарий: подменены `ci.head_sha` и `ci.check_runs`, вход один и тот
    же для обоих. (1) `ci.verifying_status` — части 1–4 зелёные,
    итогового задания нет — `VERIFYING_RUNNING` («идёт»); с зелёным
    итоговым заданием — `VERIFYING_GREEN`. (2) `ci.branch_status` на том
    же входе — `False` с «идёт» в пояснении; с зелёным итоговым —
    `True`.

    Ловит мутацию: `full_suite_pending` не подключён к
    `_unexecuted_full_suite` — оба зелёные без итогового задания;
    незавершённые части учтены только в `verifying_status`, а
    `branch_status` показывает зелёный.
    """
    assert hasattr(ci, "full_suite_pending"), "функции ещё нет"
    runs = branch_runs(with_final)
    monkeypatch.setattr(ci, "head_sha", lambda branch, **kw: (SHA, ""))
    monkeypatch.setattr(ci, "check_runs", lambda sha, **kw: (runs, ""))
    status, note = ci.verifying_status(BRANCH)
    green, branch_note = ci.branch_status(BRANCH)
    if with_final:
        assert status == ci.VERIFYING_GREEN, note
        assert green is True, branch_note
    else:
        assert status == ci.VERIFYING_RUNNING, note
        assert green is False, branch_note
        assert "идёт" in branch_note, branch_note
