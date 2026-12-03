"""Режим `full_suite: ci` при дереве гейта с приложениями PLAN, отличном от дерева головы: итог задания CI принимается по доказательству приложений, без доказательства — «не начат» с его причиной.

Группа: долгоживущий
Красен до реализации: `_ci_job_run` не передаёт проверку доказательства приложений в условия принятия итога CI — при различии деревьев итог всегда «не начат» с причиной о различии деревьев, подмена проверки не вызывается (AC-1 не зелёный, в AC-2 нет причины подмены); стаб с передачей проверки и базой записи зеленит файл.

Стенд — лёгкая песочница переходов (`light_transition`) с задачей
внешнего проекта: запись из одного компонента с `full_suite: ci` и
базовой веткой записи, отличной от `main` (выбирается зерном). Источники
условий принятия итога CI подменены публичными именами: голова ветки —
`ci.head_sha`, деревья гейта и головы — `acceptance.suite_tree_hash`
(дерево гейта — случайное, отличное от дерева головы), свежесть —
`is_ancestor` модуля git-команд, взятого через `acceptance`; итог
задания — `ci.job_full_suite`; проверка доказательства приложений —
`acceptance._appendix_ci_refusal` (подмена, названная SPEC), которая
записывает свои вызовы и возвращает ответ сценария. Локальный полный
прогон — шпион `acceptance.full_suite`.

Связка, которую держит файл: `acceptance.acceptance_suite` в режиме `ci`
над записью проекта стенда — узел итога приёмки, общий у `approve` и
автогейта.
"""
import random
from unittest import mock

import pytest

from orchestrator import acceptance, ci, config, store, workspace
from tests.sandbox import make_project_repo

PROJECT = "uchciappendix"
BASES = ("develop", "trunk", "stable", "release")
APPENDIX_BASIS = "для дерева с приложениями PLAN"


def write_entry(s) -> None:
    fields = {
        "command": "[python3, -m, pytest]",
        "report": "junit-xml",
        "long_lived_dir": "tests",
        "long_lived_name": "test_<id>_<name>.py",
        "weakening_scope": "[tests/**]",
        "mutation_claim_scope": "[tests/test_*.py]",
        "full_suite": "ci",
        "ci_job": s.job,
    }
    text = (f"  {PROJECT}:\n"
            "    forge: github\n"
            f"    url: https://localhost/artel-tests/{PROJECT}\n"
            f"    base: {s.base}\n"
            f"    token_slot: {PROJECT}-token\n"
            "    no_paths: []\n"
            "    project_skills: []\n"
            f"    merge_gate: {s.merge_gate}\n"
            "    components:\n"
            "      app:\n"
            + "".join(f"        {k}: {v}\n" for k, v in fields.items()))
    artel = config.TARGETS.read_text(encoding="utf-8")
    config.TARGETS.write_text(artel.rstrip("\n") + "\n" + text,
                              encoding="utf-8")


@pytest.fixture
def stand(light_transition, monkeypatch):
    """Задача внешнего проекта в режиме `ci`: дерево гейта отличается от
    дерева головы, голова свежа, задание CI зелёное; подмена проверки
    доказательства приложений пишет вызовы в `s.refusal_calls` и
    возвращает `s.refusal_answer`."""
    s = light_transition
    s.seed = random.randrange(1 << 32)
    print(f"зерно: {s.seed}")
    s.rng = random.Random(s.seed)
    s.base = s.rng.choice(BASES)
    s.merge_gate = s.rng.choice(("operator", "target-human"))
    s.sha = f"{s.rng.getrandbits(160):040x}"
    s.job = f"{s.rng.choice(('full-suite', 'pytest', 'tests'))}-{s.rng.randrange(1, 99)}"
    s.job_id = s.rng.randrange(1000, 99999)
    s.n = s.rng.randrange(3, 400)
    s.head_tree = f"{s.rng.getrandbits(160):040x}"
    s.gate_tree = f"{s.rng.getrandbits(160):040x}"
    s.refusal_calls = []
    s.refusal_answer = ""
    s.local = mock.Mock(side_effect=lambda *a, **kw: acceptance.FullSuiteRun(
        True, acceptance.FULL_SUITE_GREEN, "1 passed", None,
        "локальный полный набор компонента зелёный"))

    real_is_ancestor = acceptance.gitcmd.is_ancestor

    def is_ancestor(ancestor, descendant, repo=None):
        if "origin/" in ancestor:
            return descendant == s.sha
        return real_is_ancestor(ancestor, descendant, repo=repo)

    def head_sha(branch, repo=None):
        return s.sha, ""

    def tree_hash(*args, **kwargs):
        head = kwargs.get("ref") not in (None, "HEAD") or \
            kwargs.get("worktree") is False
        return s.head_tree if head else s.gate_tree

    def job_full_suite(target, sha, job):
        if sha != s.sha or job != s.job:
            return ci.JobSuite(ci.JOB_UNKNOWN, f"задания {job} у {sha} нет")
        return ci.JobSuite(ci.JOB_GREEN, "", s.job_id, s.n)

    def refusal(conn, task_id, repo, sha, base):
        s.refusal_calls.append((task_id, repo, sha, base))
        return s.refusal_answer

    s.wt_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(workspace, "path", lambda *a, **kw: s.wt_path)
    monkeypatch.setattr(ci, "head_sha", head_sha)
    monkeypatch.setattr(ci, "job_full_suite", job_full_suite)
    monkeypatch.setattr(acceptance.gitcmd, "is_ancestor", is_ancestor)
    monkeypatch.setattr(acceptance, "suite_tree_hash", tree_hash)
    monkeypatch.setattr(acceptance, "full_suite", s.local)
    monkeypatch.setattr(acceptance, "_appendix_ci_refusal", refusal)

    write_entry(s)
    make_project_repo(PROJECT, origin=False)
    store.update_task(store.db(), s.TASK, target=PROJECT)
    s.set_state("acceptance")
    return s


def suite(s):
    """Итог `acceptance_suite`, как его зовёт `approve`."""
    return acceptance.acceptance_suite(
        store.db(), s.wt_path, s.TASK, s.branch, workspace.task_repo(s.TASK),
        actor="operator")


def test_ac1_ci_mode_accepts_proven_appendix_tree(stand):
    """Режим `ci`, дерево гейта отличается от дерева головы, CI доказал приложения — итог задания CI принят с основанием приложений.

    Сценарий: запись проекта с базой не `main` (выбирается зерном),
    `merge_gate` — тоже от зерна; подмена проверки доказательства
    возвращает пустую строку, `ci.job_full_suite` — зелёный итог для
    головы стенда. Наблюдается исход `acceptance_suite`, текст записи и
    аргументы единственного вызова проверки доказательства.

    Ловит мутацию: `_ci_job_run` зовёт `_ci_result_conditions` без
    `appendix_refusal` — итог «не начат» с причиной о различии деревьев,
    подмена не вызвана; либо проверка доказательства зовётся с базой
    `config.MAIN_BRANCH` вместо базы записи, с чужим `repo`, не с головой
    ветки или не с id задачи — кортеж аргументов вызова не совпал.
    """
    s = stand
    assert s.gate_tree != s.head_tree, f"зерно: {s.seed}"
    assert s.base != config.MAIN_BRANCH, f"зерно: {s.seed}"
    run = suite(s)
    where = f"{run.outcome} {run.detail!r}; зерно: {s.seed}"
    assert run.green, where
    assert run.outcome == acceptance.FULL_SUITE_GREEN, where
    assert APPENDIX_BASIS in run.detail, where
    calls = s.refusal_calls
    assert len(calls) == 1, f"вызовы проверки: {calls!r}; зерно: {s.seed}"
    task_id, repo, sha, base = calls[0]
    assert (task_id, sha, base) == (s.TASK, s.sha, s.base), \
        f"вызов проверки: {calls[0]!r}; зерно: {s.seed}"
    assert str(repo) == str(workspace.task_repo(s.TASK)), \
        f"repo проверки: {repo!r}; зерно: {s.seed}"
    s.local.assert_not_called()


def test_ac2_ci_mode_unproven_appendix_tree_keeps_reason(stand):
    """Режим `ci`, дерево гейта отличается от дерева головы, доказательства нет — исход «не начат», причина проверки в тексте дословно.

    Сценарий: тот же стенд, что у AC-1; подмена проверки доказательства
    возвращает непустую причину одной строкой без повторных пробелов,
    отличную от прежней причины о различии деревьев (номер в ней — от
    зерна); `ci.job_full_suite` — зелёный итог. Наблюдается исход
    `acceptance_suite` и текст итога.

    Ловит мутацию: дерево с приложениями принимается без доказательства
    (непустая причина проверки не останавливает приём) — итог зелёный;
    либо причина проверки потеряна или заменена прежней «дерево гейта
    отличается от дерева головного коммита» — текста причины в итоге нет.
    """
    s = stand
    s.refusal_answer = (f"приложения: CI не доказал наложение "
                        f"{s.rng.randrange(2, 1000)}")
    run = suite(s)
    where = f"{run.outcome} {run.detail!r}; зерно: {s.seed}"
    assert not run.green, where
    assert run.outcome == acceptance.FULL_SUITE_NOT_STARTED, where
    assert s.refusal_answer in run.detail, where
    assert acceptance.TREE_DIFFERS not in run.detail, where
    s.local.assert_not_called()
