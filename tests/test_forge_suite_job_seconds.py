"""Длительность полного набора `forge.suite_job_seconds`: незавершённая попытка итогового задания — отказ и при наличии частей.

Малый тест чистой функции на фиксированных словарях проверок: без git, без
`gh` и без песочницы. Случаи критериев SPEC — в `tests/test_forge.py`; здесь
предусловие, сохранённое со старого кода `ci_suite_report` (ревью задачи
01M8WG37MED5QWDVMJT07D6GA6, R1-F1).
"""
from datetime import datetime, timedelta

import pytest

from orchestrator import ci, forge

pytestmark = pytest.mark.size("small")

START = datetime(2026, 12, 1, 10, 0, 0)


def check(name: str, number: int, suite: int, seconds: int | None,
          status: str = "completed", conclusion: str | None = "success") -> dict:
    """Check run коммита: `seconds` — длительность `started_at`–
    `completed_at`; `None` у незавершённой проверки — без `completed_at`."""
    run = {"name": name, "id": number, "status": status,
           "conclusion": conclusion, "check_suite": {"id": suite},
           "started_at": START.strftime("%Y-%m-%dT%H:%M:%SZ")}
    if seconds is not None:
        run["completed_at"] = (START + timedelta(seconds=seconds)
                               ).strftime("%Y-%m-%dT%H:%M:%SZ")
    return run


def test_suite_job_seconds_refuses_unfinished_final_attempt_with_parts():
    """Попытка итогового задания не завершена — отказ и при завершённых частях.

    Сценарий: итоговое задание в check suite 7 ещё идёт (`in_progress`, без
    `completed_at`), части 1–4 того же suite завершены — `(None, причина)`
    «попытка не завершена»; та же незавершённая попытка без частей — тот же
    отказ.

    Ловит мутацию: проверка завершённости попытки итогового задания живёт
    только в ветке «частей нет» — при частях отдаётся 480, и цена набора
    пишется по попытке без склеенного отчёта.
    """
    attempt = check(ci.FULL_SUITE_JOB, 100, 7, None, status="in_progress",
                    conclusion=None)
    parts = [check(f"{ci.FULL_SUITE_PART_PREFIX}{k}/4", 10 + k, 7, seconds)
             for k, seconds in ((1, 300), (2, 480), (3, 410), (4, 350))]
    seconds, reason = forge.suite_job_seconds(attempt, [attempt, *parts])
    assert seconds is None, seconds
    assert "не завершена" in reason, reason
    seconds, reason = forge.suite_job_seconds(attempt, [attempt])
    assert seconds is None, seconds
    assert "не завершена" in reason, reason
