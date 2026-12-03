"""Длительность полного набора по проверкам коммита `forge.suite_job_seconds`: без частей — попытка итогового задания, с частями — наибольшая из частей check suite попытки.

Группа: долгоживущий
Красен до реализации: функции `forge.suite_job_seconds` нет — первая проверка каждого варианта `hasattr(forge, "suite_job_seconds")` падает утверждением.

Малые тесты чистой функции на фиксированных словарях проверок: без git,
без `gh` и без песочницы. Варианты критерия перебираются литералами
`parametrize`; проверки строятся помощником `check` от номера, check
suite и длительности в секундах.
"""
from datetime import datetime, timedelta

import pytest

from orchestrator import ci, forge

pytestmark = pytest.mark.size("small")

START = datetime(2026, 12, 1, 10, 0, 0)
FINAL_SECONDS = 1563


def stamp(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def check(name: str, number: int, suite: int, seconds: int | None,
          status: str = "completed", conclusion: str | None = "success") -> dict:
    """Check run коммита: `seconds` — длительность `started_at`–
    `completed_at`; `None` у незавершённой проверки — без `completed_at`."""
    run = {"name": name, "id": number, "status": status,
           "conclusion": conclusion, "check_suite": {"id": suite},
           "started_at": stamp(START)}
    if seconds is not None:
        run["completed_at"] = stamp(START + timedelta(seconds=seconds))
    return run


def part(index: int, count: int, number: int, suite: int, seconds: int | None,
         **kwargs) -> dict:
    return check(f"Часть полного набора {index}/{count}", number, suite,
                 seconds, **kwargs)


def scene(kind: str) -> tuple[dict, list]:
    """(попытка итогового задания в check suite 7, проверки коммита)."""
    attempt = check(ci.FULL_SUITE_JOB, 100, 7, FINAL_SECONDS)
    guard = check("guard", 90, 7, 20)
    four = [part(1, 4, 11, 7, 300), part(2, 4, 12, 7, 480),
            part(3, 4, 13, 7, 410), part(4, 4, 14, 7, 350)]
    if kind == "parts":
        runs = four
    elif kind == "retried_part":
        runs = [part(1, 4, 21, 7, 300), part(2, 4, 11, 7, 600),
                part(2, 4, 15, 7, 470), part(3, 4, 23, 7, 410),
                part(4, 4, 24, 7, 350)]
    elif kind == "foreign_suite_part":
        runs = four + [part(2, 4, 40, 8, 900)]
    elif kind == "missing_part_3":
        runs = [r for r in four if not r["name"].endswith("3/4")]
    elif kind == "part_4_in_progress":
        runs = four[:3] + [part(4, 4, 14, 7, None, status="in_progress",
                                conclusion=None)]
    elif kind == "mixed_counts":
        runs = [part(1, 4, 11, 7, 300), part(2, 3, 12, 7, 480)]
    elif kind == "no_parts":
        runs = []
    elif kind == "parts_only_in_other_suite":
        runs = [part(k, 4, 50 + k, 8, 300 + k) for k in range(1, 5)]
    else:
        raise ValueError(kind)
    return attempt, [guard, attempt, *runs]


@pytest.mark.parametrize("kind, expected", [
    ("parts", 480),
    ("retried_part", 470),
    ("foreign_suite_part", 480),
    ("no_parts", FINAL_SECONDS),
])
def test_ac7_suite_job_seconds_values(kind, expected):
    """Длительность набора: наибольшая из частей check suite попытки, без частей — попытка итогового задания.

    Сценарий: попытка итогового задания в check suite 7 (1563 с). Части
    1–4 того же suite 300, 480, 410, 350 с — 480; у части 2 две проверки
    (номер 11 — 600 с, номер 15 — 470 с) — берётся номер 15, итог 470;
    проверка части 2 из check suite 8 (900 с) не учитывается — 480;
    частей у коммита нет — длительность самой попытки.

    Ловит мутацию: при наличии частей отдаётся длительность попытки
    итогового задания (1563); сумма частей вместо наибольшей (1540);
    первая проверка части вместо последней (600); часть чужого check
    suite учтена (900).
    """
    assert hasattr(forge, "suite_job_seconds"), "функции ещё нет"
    attempt, runs = scene(kind)
    seconds, reason = forge.suite_job_seconds(attempt, runs)
    assert seconds == expected, reason
    assert reason == ""


@pytest.mark.parametrize("kind, phrase", [
    ("missing_part_3", "часть 3/4"),
    ("part_4_in_progress", ""),
    ("mixed_counts", ""),
    ("parts_only_in_other_suite", "части в другом check suite"),
])
def test_ac7_suite_job_seconds_refusals(kind, phrase):
    """Неполный или противоречивый набор частей — отказ `(None, причина)`, а не заниженная длительность.

    Сценарий: без части 3 — причина «часть 3/4»; часть 4 со статусом
    `in_progress` — отказ; части «1/4» и «2/3» вместе — отказ; части 1–4
    только в check suite 8, а итоговое задание перезапущено в suite 7 —
    причина «части в другом check suite».

    Ловит мутацию: недостающая часть пропущена и отдаётся наибольшая из
    оставшихся; незавершённая часть принята; разное число частей не
    замечено; при частях в чужом check suite отдаётся длительность
    итогового задания.
    """
    assert hasattr(forge, "suite_job_seconds"), "функции ещё нет"
    attempt, runs = scene(kind)
    seconds, reason = forge.suite_job_seconds(attempt, runs)
    assert seconds is None, (kind, seconds)
    assert reason.strip(), kind
    assert phrase in reason, reason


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
    parts = [part(1, 4, 11, 7, 300), part(2, 4, 12, 7, 480),
             part(3, 4, 13, 7, 410), part(4, 4, 14, 7, 350)]
    seconds, reason = forge.suite_job_seconds(attempt, [attempt, *parts])
    assert seconds is None, seconds
    assert "не завершена" in reason, reason
    seconds, reason = forge.suite_job_seconds(attempt, [attempt])
    assert seconds is None, seconds
    assert "не завершена" in reason, reason
