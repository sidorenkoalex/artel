"""Вердикт проверки на коммите линии main решает «завершена ли» общим
правилом `ci.check_finished`: check-run с `conclusion` и `completed_at`
завершён по `conclusion` при любом `status`.

Группа: долгоживущий

Красен до реализации: публичного `ci.main_check_verdict` ещё нет (атрибут не найден), а `ci.main_line_status` решает по одному `status` — `in_progress` с исходом и временем завершения читается «идёт», строки «считаю завершённой» в `note` нет, подписи упавших и идущих выбирают прогоны по `status`.

Свойство чистое: `ci.main_check_verdict` зовётся на словарях check-run'ов,
`ci.main_line_status` — с подменёнными публичными `ci.gh` (ответы
`…/commits/<sha>/check-runs` и `…/actions/runs?head_sha=…` по таблице
сценария, без сети) и `ci.first_parent_line` (линия main таблицей, без git).
Имена проверок, время завершения, число прочих зелёных проверок, id
прогонов и порядок прогонов выбираются случайно; зерно печатается и входит
в текст провала.
"""
import json
import random
from types import SimpleNamespace
from unittest import mock

import pytest

from orchestrator import ci

pytestmark = pytest.mark.size("small")


def stamp(rng: random.Random) -> str:
    return (f"2026-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}T"
            f"{rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}:00Z")


def answer(code: int, stdout: str, stderr: str = "") -> SimpleNamespace:
    """Ответ подставного `gh` — поля, которые читает `ci`."""
    return SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)


def run(name: str, status: str, conclusion=None, completed_at=None,
        suite=None) -> dict:
    """Check-run словарём, как его отдаёт GitHub."""
    check = {"name": name, "status": status, "conclusion": conclusion}
    if completed_at is not None:
        check["completed_at"] = completed_at
    if suite is not None:
        check["check_suite"] = {"id": suite}
    return check


class Line:
    """Линия main таблицей: `commits` от головы назад, `checks` — {sha:
    check-runs}, `workflow_runs` — {sha: прогоны коммита}."""

    def __init__(self, commits, checks, workflow_runs=None):
        self.commits = list(commits)
        self.checks = checks
        self.workflow_runs = workflow_runs or {}

    def first_parent_line(self, sha, limit, repo=None):
        start = self.commits.index(sha)
        return self.commits[start:start + limit]

    def gh(self, *args, timeout=None, repo=None):
        joined = " ".join(args)
        if "/check-runs" in joined:
            sha = joined.split("/commits/", 1)[1].split("/", 1)[0]
            page = "page=1" in joined
            runs = self.checks.get(sha, []) if page else []
            body = {"total_count": len(self.checks.get(sha, [])),
                    "check_runs": runs}
            return answer(0, json.dumps(body))
        if "/actions/runs" in joined and "head_sha=" in joined:
            sha = joined.split("head_sha=", 1)[1].split("&", 1)[0]
            body = {"workflow_runs": self.workflow_runs.get(sha, [])}
            return answer(0, json.dumps(body))
        return answer(1, "", "не в таблице")

    def status(self) -> "ci.MainLineStatus":
        with mock.patch.object(ci, "first_parent_line", self.first_parent_line), \
                mock.patch.object(ci, "gh", self.gh):
            return ci.main_line_status(self.commits[0])


def sha(n: int) -> str:
    return f"{n:040x}"


@pytest.fixture
def rng():
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    generator = random.Random(seed)
    generator.seed_value = seed
    return generator


def line_with_head(rng, head_checks: list, workflow_runs=None) -> Line:
    """Линия: голова с `head_checks`, глубже — 0–3 коммита с зелёными
    проверками тех же имён (до них обход дойти не должен)."""
    commits = [sha(i) for i in range(1, 2 + rng.randint(0, 3))]
    checks = {commits[0]: head_checks}
    for older in commits[1:]:
        checks[older] = [run(c["name"], "completed", "success")
                         for c in head_checks]
    return Line(commits, checks, workflow_runs)


def other_green(rng) -> list:
    return [run(f"зелёная {k} {rng.randrange(1000)}", "completed", "success")
            for k in range(rng.randint(1, 3))]


# --------------------------------------------------------------------- AC-1

@pytest.mark.parametrize("case, expected", [
    ("success_done", (ci.MAIN_GREEN, "")),
    ("failure_done", (ci.MAIN_RED, "failure")),
    ("skipped_done", None),
    ("no_completed_at", (ci.MAIN_RUNNING, "")),
    ("no_conclusion", (ci.MAIN_RUNNING, "")),
    ("one_of_two_done", (ci.MAIN_RUNNING, "")),
])
def test_ac1_main_check_verdict_uses_finished_rule(rng, case, expected):
    """Прогоны одной проверки `status=in_progress` в шести состояниях
    критерия; вердикт `ci.main_check_verdict` — по общему правилу «завершена».

    Исход и время завершения заданы оба — вердикт по `conclusion`
    (зелёный, красный с заключением, `skipped` — `None`); задано одно из
    двух — «идёт»; из двух прогонов завершён один — «идёт» (порядок
    прогонов случаен).

    Ловит мутацию: вердикт остался по одному `status` — `success_done`
    даёт «идёт» вместо зелёного, `failure_done` — «идёт» вместо красного;
    правило ослаблено до одного поля (`conclusion` или `completed_at`) —
    `no_completed_at` или `no_conclusion` даёт исход вместо «идёт»;
    вердикт по любому завершённому прогону — `one_of_two_done` зелёный.
    """
    name = f"проверка {rng.randrange(10000)}"
    at = stamp(rng)
    runs = {
        "success_done": [run(name, "in_progress", "success", at)],
        "failure_done": [run(name, "in_progress", "failure", at)],
        "skipped_done": [run(name, "in_progress", "skipped", at)],
        "no_completed_at": [run(name, "in_progress", "success")],
        "no_conclusion": [run(name, "in_progress", None, at)],
        "one_of_two_done": [run(name, "in_progress", "success", at),
                            run(name, "in_progress")],
    }[case]
    rng.shuffle(runs)

    verdict = ci.main_check_verdict(runs)

    assert verdict == expected, (
        f"зерно: {rng.seed_value}; {case}: {runs} -> {verdict}")


# --------------------------------------------------------------------- AC-2

def test_ac2_finished_in_progress_check_greens_line_with_reread_line(rng):
    """Голова линии: одна проверка `in_progress` с `conclusion=success` и
    `completed_at`, прочие 1–3 завершены зелёными.

    Исход — `MAIN_GREEN`; первая строка `note` — итог, на одной из
    следующих строк — «считаю завершённой» с именем этой проверки.

    Ловит мутацию: `main_line_status` решает по одному `status` — исход
    «идёт»; строка журнала `check_finished` потеряна — нет строки «считаю
    завершённой» после итога; строка приклеена к итогу, а не отдельной
    строкой — её нет среди строк после первой.
    """
    name = f"тесты кода {rng.randrange(10000)}"
    head = [run(name, "in_progress", "success", stamp(rng)), *other_green(rng)]
    rng.shuffle(head)
    line = line_with_head(rng, head)

    status = line.status()

    msg = f"зерно: {rng.seed_value}; {status}"
    assert status.kind == ci.MAIN_GREEN, msg
    lines = status.note.split("\n")
    assert "считаю завершённой" not in lines[0], msg
    assert any("считаю завершённой" in ln and name in ln
               for ln in lines[1:]), msg


def test_ac2_reread_line_kept_on_red_line(rng):
    """Голова линии: проверка A `in_progress` с `conclusion=success` и
    `completed_at`, проверка B завершена с `conclusion=failure`.

    Исход — `MAIN_RED`; строка «считаю завершённой» с именем A — на одной
    из строк `note` после первой.

    Ловит мутацию: строки «считаю завершённой» дописываются только к
    зелёному итогу — у красного `note` их нет.
    """
    reread = f"валидация {rng.randrange(10000)}"
    failed = f"тесты кода {rng.randrange(10000)}"
    head = [run(reread, "in_progress", "success", stamp(rng)),
            run(failed, "completed", "failure")]
    rng.shuffle(head)
    line = line_with_head(rng, head)

    status = line.status()

    msg = f"зерно: {rng.seed_value}; {status}"
    assert status.kind == ci.MAIN_RED, msg
    lines = status.note.split("\n")
    assert any("считаю завершённой" in ln and reread in ln
               for ln in lines[1:]), msg


# --------------------------------------------------------------------- AC-3

def test_ac3_failed_label_names_run_of_finished_in_progress_check(rng):
    """Голова линии: проверка `in_progress` с `conclusion=failure` и
    `completed_at`, связанная `check_suite.id` с прогоном коммита
    (ответ `actions/runs?head_sha=…` подделан); прочие проверки зелёные.

    Исход — `MAIN_RED`; подпись упавшей проверки в `note` — «<событие>,
    прогон <id>» этого прогона.

    Ловит мутацию: подписи упавших выбирают прогоны по `status ==
    completed` — для такой проверки прогон не выбран, подпись «событие не
    определено» вместо «<событие>, прогон <id>».
    """
    name = f"тесты кода {rng.randrange(10000)}"
    suite, run_id = rng.randrange(1, 10 ** 6), rng.randrange(10 ** 6, 10 ** 7)
    event = rng.choice(("push", "pull_request"))
    head = [run(name, "in_progress", "failure", stamp(rng), suite=suite),
            *other_green(rng)]
    rng.shuffle(head)
    line = line_with_head(rng, head)
    line.workflow_runs[line.commits[0]] = [
        {"id": run_id, "check_suite_id": suite, "event": event,
         "head_branch": "main"}]

    status = line.status()

    msg = f"зерно: {rng.seed_value}; {status}"
    assert status.kind == ci.MAIN_RED, msg
    assert f"{event}, прогон {run_id}" in status.note, msg


def test_ac3_running_label_names_only_unfinished_run(rng):
    """У проверки на голове два прогона, оба `in_progress`: у первого
    заданы `conclusion=success` и `completed_at`, у второго нет; каждый
    связан со своим прогоном коммита.

    Исход — `MAIN_RUNNING`; в подписи идущей проверки в `note` — только
    второй (незавершённый) прогон.

    Ловит мутацию: подписи идущих выбирают прогоны по `status !=
    completed` — в подписи и завершённый прогон; вердикт по любому
    завершённому прогону — исход зелёный вместо «идёт».
    """
    name = f"тесты кода {rng.randrange(10000)}"
    done_suite, open_suite = rng.sample(range(1, 10 ** 6), 2)
    done_run, open_run = rng.sample(range(10 ** 6, 10 ** 7), 2)
    head = [run(name, "in_progress", "success", stamp(rng), suite=done_suite),
            run(name, "in_progress", suite=open_suite), *other_green(rng)]
    rng.shuffle(head)
    line = line_with_head(rng, head)
    line.workflow_runs[line.commits[0]] = [
        {"id": done_run, "check_suite_id": done_suite, "event": "push",
         "head_branch": "main"},
        {"id": open_run, "check_suite_id": open_suite, "event": "push",
         "head_branch": "main"}]

    status = line.status()

    msg = f"зерно: {rng.seed_value}; {status}"
    assert status.kind == ci.MAIN_RUNNING, msg
    assert f"прогон {open_run}" in status.note, msg
    assert f"прогон {done_run}" not in status.note, msg
