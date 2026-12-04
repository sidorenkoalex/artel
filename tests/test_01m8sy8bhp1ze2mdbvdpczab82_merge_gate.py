"""Гейт мержа и `pin-update` судят о CI main выводом настоящего
`ci.main_line_status`: check-run `in_progress` с `conclusion` и
`completed_at` — завершённый по `conclusion`.

Группа: долгоживущий

Красен до реализации: `ci.main_line_status` читает такую проверку «идёт» — гейт мержа уходит в цикл ожидания CI main (подставная пауза бросает «ожидание CI main») и при зелёном, и при красном исходе, а `pin-update` отказывает «CI не подтверждён».

Случай (в) — проверка без `completed_at` — зелёный и до реализации: он
держит прежнее «идёт — ждать».

Песочница — настоящий git (`real_git`, `tests/fixtures.py`): главная копия
пульта с копией `orchestrator/` и `scripts/` репозитория (гейт мержа зовёт
`scripts/guard.py` дерева мержа), bare `origin`. Связка «команда approve /
pin-update — `ci.main_line_status` — git линии main»: `ci.main_line_status`
настоящий, подменены только публичный `ci.gh` (ответ check-runs коммитов
таблицей сценария, без сети) и `ci.branch_status` (CI ветки зелёный).
Пауза модулей пульта (`patch_pult_sleep`) первым же вызовом бросает
исключение «ожидание CI main» — настоящих пауз и опроса нет. Команды
зовутся диспетчером `artel.main()` тем же argv, что набирает Оператор.

Имя проверки, время завершения и число прочих зелёных проверок
выбираются случайно; зерно печатается и входит в текст провала.
"""
import contextlib
import io
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import artel, catalog, ci, config, manual_check, store
from tests.sandbox import ARTEL_TEST_PROFILE, capture, patch_pult_sleep

pytestmark = pytest.mark.size("medium")

REPO = Path(__file__).resolve().parent.parent
MAIN_CHECK_ACTION = "сверка CI main"


class MainCiWait(Exception):
    """Пауза цикла ожидания вызвана."""


class Env:
    """Песочница сценария поверх экземпляра `RealGitSandbox`."""

    def __init__(self, sb):
        self.sb = sb
        self.seed = random.randrange(1 << 32)
        print(f"зерно: {self.seed}")
        self.rng = random.Random(self.seed)
        self.checks: dict[str, list] = {}
        self.default: list = []
        self.sleeps: list[float] = []

    def setup(self) -> None:
        sb = self.sb
        for name in ("orchestrator", "scripts"):
            shutil.copytree(REPO / name, sb.root / name,
                            ignore=shutil.ignore_patterns("__pycache__"))
        config.TARGETS.write_text(
            "targets:\n"
            "  artel:\n"
            "    forge: github\n"
            "    url: http://localhost/artel\n"
            f"    base: {config.MAIN_BRANCH}\n"
            "    token_slot: artel-token\n"
            "    no_paths: []\n"
            "    project_skills: []\n"
            "    merge_gate: operator\n"
            + ARTEL_TEST_PROFILE, encoding="utf-8")
        sb.git("add", "-A")
        sb.git("commit", "-q", "-m", "код пульта")
        self.base_sha = sb.git("rev-parse", "HEAD").strip()
        self.origin = sb.add_synced_origin()
        capture(catalog.cmd_init)
        self.conn = store.db()
        patchers = [
            mock.patch.object(ci, "gh", side_effect=self.gh),
            mock.patch.object(ci, "branch_status", side_effect=self.branch_status),
            # Отметки manual-критериев (SPEC 01M8Y1F3H4E1WSP8RGMMP0NA8V) —
            # не предмет стенда: SPEC.md и планки в ссылке документов нет.
            mock.patch.object(manual_check, "approve_refuses", return_value=False),
        ]
        for patcher in patchers:
            patcher.start()
            sb.addCleanup(patcher.stop)
        sb.addCleanup(patch_pult_sleep(self.fake_sleep).close)

    def fake_sleep(self, seconds) -> None:
        self.sleeps.append(float(seconds))
        raise MainCiWait("ожидание CI main")

    # ------------------------------------------------------------- CI

    def gh(self, *args, timeout=None, repo=None):
        joined = " ".join(args)
        if args[:1] == ("api",) and "/check-runs" in joined:
            sha = joined.split("/commits/", 1)[1].split("/", 1)[0]
            runs = next((v for k, v in self.checks.items()
                         if k.startswith(sha) or sha.startswith(k)),
                        self.default)
            page_runs = runs if "page=1" in joined else []
            body = {"total_count": len(runs), "check_runs": page_runs}
            return subprocess.CompletedProcess(list(args), 0, json.dumps(body), "")
        if args[:2] == ("run", "list"):
            return subprocess.CompletedProcess(list(args), 0, "[]", "")
        return subprocess.CompletedProcess(
            list(args), 1, "", f"gh песочницы: вызов не поддержан: {joined}")

    def branch_status(self, branch, repo=None):
        return True, "CI ветки: все проверки прошли"

    def head_runs(self, state: str) -> list:
        """Проверки головы main: одна проверка в состоянии `state`, прочие
        1–3 завершены зелёными."""
        name = f"тесты кода {self.rng.randrange(10000)}"
        at = (f"2026-{self.rng.randint(1, 12):02d}-"
              f"{self.rng.randint(1, 28):02d}T10:00:00Z")
        check = {"name": name, "status": "in_progress", "conclusion": None}
        if state == "finished_success":
            check.update(conclusion="success", completed_at=at)
        elif state == "finished_failure":
            check.update(conclusion="failure", completed_at=at)
        runs = [check] + [
            {"name": f"зелёная {k}", "status": "completed",
             "conclusion": "success"}
            for k in range(self.rng.randint(1, 3))]
        self.rng.shuffle(runs)
        return runs

    # ------------------------------------------------------------- git

    def head(self) -> str:
        return self.sb.git("rev-parse", "HEAD").strip()

    def make_task(self) -> dict:
        """Задача на `merge_gate`: кодовая ветка от origin/main, опубликована,
        и ссылка документов (строка паспорта перехода)."""
        sb = self.sb
        task = f"01T{self.rng.randrange(1 << 100):022X}"[:26]
        branch = f"task/{task.lower()}-x"
        sb.git("fetch", "-q", "origin")
        sb.git("checkout", "-q", "-b", branch, f"origin/{config.MAIN_BRANCH}")
        code = f"zadacha_{task.lower()}.py"
        (sb.root / code).write_text("VALUE = 1\n", encoding="utf-8")
        sb.git("add", code)
        sb.git("commit", "-q", "-m", f"{task}: код")
        sb.git("push", "-q", "-u", "origin", branch)
        sb.git("checkout", "-q", config.MAIN_BRANCH)
        store.insert_task(self.conn, task, f"Задача {task}", "merge_gate",
                          branch, config.DEFAULT_TARGET,
                          config.DEFAULT_BUDGET_USD)
        # Переход `merge_gate -> merge_gate`: строка паспорта — первый
        # коммит ссылки документов, узел записи сразу отправляет её в origin.
        capture(lambda: store.set_state(self.conn, task, "merge_gate",
                                        "песочница",
                                        expected_state="merge_gate"))
        return {"id": task, "branch": branch}

    def push_foreign_commit(self) -> str:
        """Чужой коммит в origin/main из вспомогательного клона; главная
        копия его фетчит, пин не двигается."""
        helper = Path(tempfile.mkdtemp())
        self.sb.addCleanup(shutil.rmtree, helper, ignore_errors=True)
        clone = helper / "clone"
        self.sb.git("clone", "-q", str(self.origin), str(clone))
        self.sb.git("-C", str(clone), "config", "user.email",
                    "chuzhoy@example.invalid")
        self.sb.git("-C", str(clone), "config", "user.name", "chuzhoy pult")
        (clone / "chuzhoy_kod.py").write_text("X = 1\n", encoding="utf-8")
        self.sb.git("-C", str(clone), "add", "chuzhoy_kod.py")
        self.sb.git("-C", str(clone), "commit", "-q", "-m", "чужая правка")
        sha = self.sb.git("-C", str(clone), "rev-parse", "HEAD").strip()
        self.sb.git("-C", str(clone), "push", "-q", "origin",
                    f"HEAD:{config.MAIN_BRANCH}")
        self.sb.git("fetch", "-q", "origin")
        return sha

    # ---------------------------------------------------------- команды

    def cli(self, *argv: str) -> tuple[bool, str, str, bool]:
        """(успех, stdout, текст отказа, пауза ожидания вызвана) команды
        `artel.py <argv>`."""
        out = io.StringIO()
        ok, refusal, waited = True, "", False
        with mock.patch.object(sys, "argv", ["artel.py", *argv]), \
                contextlib.redirect_stdout(out):
            try:
                artel.main()
            except SystemExit as exc:
                if exc.code not in (0, None):
                    ok, refusal = False, str(exc.code)
            except MainCiWait:
                ok, waited = False, True
        return ok, out.getvalue(), refusal, waited

    def journal(self, task: dict) -> list:
        return [(row["action"], row["detail"] or "")
                for row in store.task_steps(self.conn, task["id"])]

    def msg(self, text: str) -> str:
        return f"зерно: {self.seed}; {text}"


@pytest.fixture
def env(real_git):
    """Песочница: главная копия, bare origin, подставные `gh` и CI ветки."""
    e = Env(real_git)
    e.setup()
    return e


# --------------------------------------------------------------------- AC-4

@pytest.mark.parametrize("state, expected_kind", [
    ("finished_success", ci.MAIN_GREEN),
    ("finished_failure", ci.MAIN_RED),
    ("unfinished", ci.MAIN_RUNNING),
])
def test_ac4_merge_gate_follows_main_line_status(env, state, expected_kind):
    """Голова origin/main: проверка `in_progress` (а) с `conclusion=success`
    и `completed_at`, (б) с `conclusion=failure` и `completed_at`, (в) без
    `completed_at`; `approve` задачи на `merge_gate`.

    Исход гейта — по выводу `ci.main_line_status` на тех же check-run'ах:
    (а) пауза не вызвана, в журнале задачи — запись «сверка CI main» с
    `note` этого вывода (зелёный по голове main), отказа по CI main нет;
    (б) отказ «main красный …» сразу, без паузы, текст отказа несёт `note`
    вывода, задача на `merge_gate`; (в) пауза ожидания вызвана.

    Ловит мутацию: правило «завершён» исправлено в отдельной функции, мимо
    пути `main_line_status` к гейту, — в (а) и (б) пауза вызвана (гейт ждёт
    проверку с исходом и временем завершения); гейт выходит раньше сверки
    CI main — в (а) записи «сверка CI main» нет; гейт судит своим разбором
    статуса — запись или отказ не несут `note` вывода `main_line_status`.
    """
    env.checks[env.base_sha] = env.head_runs(state)
    env.default = env.checks[env.base_sha]
    task = env.make_task()
    expected = ci.main_line_status(env.base_sha, repo=config.ROOT)

    ok, out, refusal, waited = env.cli("approve", task["id"])

    report = env.msg(f"{state}: вывод main_line_status {expected}; "
                     f"паузы {env.sleeps}; {out}\n{refusal}")
    assert expected.kind == expected_kind, report
    if state == "unfinished":
        assert waited and env.sleeps, report
        return
    assert not waited and env.sleeps == [], report
    if state == "finished_success":
        records = [d for a, d in env.journal(task) if a == MAIN_CHECK_ACTION]
        assert expected.note in records, env.msg(
            f"записи «{MAIN_CHECK_ACTION}»: {records}; {report}")
        assert "main красный" not in refusal, report
        assert "CI main" not in refusal, report
    else:
        assert not ok, report
        assert "main красный" in refusal, report
        assert expected.note in refusal, report
        assert store.get_task(env.conn, task["id"])["state"] == "merge_gate", report


def test_ac4_pin_update_passes_finished_in_progress_check(env):
    """Чужой коммит в origin/main, его проверка `in_progress` с
    `conclusion=success` и `completed_at`, канарейка на нём зелёная;
    `pin-update <sha>` без `--wait-ci`.

    Вывод `ci.main_line_status` на том же коммите — зелёный; пин проходит:
    без отказа «CI не подтверждён», HEAD главной копии — на этом коммите.

    Ловит мутацию: `pin-update` судит своим разбором статуса либо правило
    не дошло до `main_line_status` — отказ «CI не подтверждён», пин не
    сдвинут.
    """
    target = env.push_foreign_commit()
    env.checks[target] = env.head_runs("finished_success")
    store.insert_canary_run(
        env.conn, "20261201T000000Z", "t", "01AAA", steps=1,
        cost_usd=0.1, review_iterations=0, escalations=0,
        outcome="killed", expected_escalation=None,
        actual_escalation=False, marker_mismatch=False,
        main_sha=target, verdict="green")
    expected = ci.main_line_status(target, repo=config.ROOT)

    ok, out, refusal, waited = env.cli("pin-update", target)

    report = env.msg(f"{expected}; {out}\n{refusal}")
    assert expected.kind == ci.MAIN_GREEN, report
    assert "CI не подтверждён" not in refusal, report
    assert ok and not waited, report
    assert env.head() == target, report
