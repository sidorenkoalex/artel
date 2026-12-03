"""Режим `full_suite: ci` при дереве гейта, равном дереву головы: итог задания CI принимается без основания приложений, проверка доказательства приложений не вызывается.

Группа: долгоживущий
Зелёный с рождения: на базе `_ci_job_run` вообще не передаёт проверку доказательства приложений в условия принятия итога CI — при равных деревьях зелёный итог `ci.job_full_suite` принимается без основания «для дерева с приложениями PLAN», подмена проверки не вызывается; файл держит это поведение после правки.

Стенд — лёгкая песочница переходов (`light_transition`) с задачей
внешнего проекта: запись из одного компонента с `full_suite: ci` и
базовой веткой записи, отличной от `main` (выбирается зерном). Источники
условий принятия итога CI подменены публичными именами: голова ветки —
`ci.head_sha`, деревья гейта и головы — `acceptance.suite_tree_hash`
(оба дерева равны), свежесть — `is_ancestor` модуля git-команд, взятого
через `acceptance`; итог задания — `ci.job_full_suite`; проверка
доказательства приложений — `acceptance._appendix_ci_refusal` (подмена,
названная SPEC), записывающая свои вызовы. Локальный полный прогон —
шпион `acceptance.full_suite`.

Связка, которую держит файл: `acceptance.acceptance_suite` в режиме `ci`
над записью проекта стенда — узел итога приёмки, общий у `approve` и
автогейта.
"""
import random
from unittest import mock

import pytest

from orchestrator import acceptance, ci, config, store, workspace
from tests.sandbox import make_project_repo

PROJECT = "uchcieqtree"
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
    """Задача внешнего проекта в режиме `ci`: деревья гейта и головы
    равны, голова свежа, задание CI зелёное; подмена проверки
    доказательства приложений пишет вызовы в `s.refusal_calls`."""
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
    s.tree = f"{s.rng.getrandbits(160):040x}"
    s.refusal_calls = []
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
        return s.tree

    def job_full_suite(target, sha, job):
        if sha != s.sha or job != s.job:
            return ci.JobSuite(ci.JOB_UNKNOWN, f"задания {job} у {sha} нет")
        return ci.JobSuite(ci.JOB_GREEN, "", s.job_id, s.n)

    def refusal(conn, task_id, repo, sha, base):
        s.refusal_calls.append((task_id, repo, sha, base))
        return ""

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


def test_ac3_equal_trees_accept_ci_without_appendix_proof(stand):
    """Дерево гейта равно дереву головы, задание CI зелёное — итог зелёный, без основания приложений, проверка доказательства не вызвана.

    Сценарий: запись проекта с `full_suite: ci` и базой не `main`,
    `merge_gate` выбирается зерном; `acceptance_suite` зовётся как у
    `approve`. Наблюдается исход, текст итога и новые записи журнала, а
    также журнал вызовов подменённой проверки доказательства приложений.

    Ловит мутацию: `_ci_job_run` (или `_ci_result_conditions`) зовёт
    проверку доказательства приложений при любом дереве, а не только при
    дереве гейта, отличном от дерева головы, — подмена записала вызов,
    и/или в записи итога появилось основание «для дерева с приложениями
    PLAN».
    """
    s = stand
    conn = store.db()
    before = len(store.task_steps(conn, s.TASK))
    run = acceptance.acceptance_suite(
        conn, s.wt_path, s.TASK, s.branch, workspace.task_repo(s.TASK),
        actor="operator")
    added = "\n".join(f"{r['action']}: {r['detail'] or ''}"
                      for r in store.task_steps(store.db(), s.TASK)[before:])
    where = f"{run.outcome} {run.detail!r}; зерно: {s.seed}"
    assert run.green, where
    assert run.outcome == acceptance.FULL_SUITE_GREEN, where
    assert APPENDIX_BASIS not in run.detail, where
    assert APPENDIX_BASIS not in added, f"{added!r}; зерно: {s.seed}"
    assert s.refusal_calls == [], \
        f"проверка доказательства вызвана: {s.refusal_calls!r}; зерно: {s.seed}"
    s.local.assert_not_called()
