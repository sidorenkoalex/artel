"""Гейт зон выхода из `in_dev` задачи внешнего проекта признаёт защищённым путь под записью-маской `no_paths` той же формулой, что `config.is_protected_path`.

Группа: долгоживущий
Красен до реализации: запись `ci/**` сверяется префиксом `ci/**` — путь `ci/dev/x` гейт зон защищённым не признаёт, отказа «переход отклонён: защищённый путь» нет. Состояние «дифф трогает только `cix/x`» держит действующее поведение и зелено с рождения.

Связка «команда пульта — FSM — база — git»: переход — `fsm.cmd_advance` в
настоящем git песочницы (фикстура `real_git`, `tests.sandbox.RealGitSandbox`):
клон артели с bare `origin`, клон внешнего проекта со своим bare `origin`
(`tests.sandbox.make_project_repo`), запись проекта в `targets.yaml`
песочницы несёт `no_paths: [ci/**]`. Задача — в `in_dev`, зоны `ci/` и
`cix/` в БД, код закоммичен в ветку задачи и отправлен в `origin` проекта,
PLAN.md `ready` и SPEC.md — в ссылке документов автокоммитом шага
(`checkpoint.commit_step_artifacts`). Наблюдаются новые записи журнала,
состояние задачи в БД, голова ветки задачи в `origin` проекта и ссылка
документов `refs/artifacts/<id>` клона проекта. Образец стенда —
`tests/test_01m45fk56dwmnbrka1vwm12h19_in_dev_gates.py`.

Содержимое файлов кода и имена — из `random`; зерно печатается и входит в
текст каждого провала.
"""
import contextlib
import io
import os
import random
from unittest import mock

import pytest

# `fsm` — первым: прямой импорт `checkpoint` первым в чистом интерпретаторе
# упирается в цикл `fixation` ↔ `artifact_branch` (не предмет задачи).
from orchestrator import fsm
from orchestrator import (checkpoint, config, github_adapter, idgen, store,
                          workspace)
from tests.sandbox import make_project_repo

pytestmark = pytest.mark.size("medium")

ARTEL = config.DEFAULT_TARGET
EXT = "vnesh"
NO_PATHS = ("ci/**",)
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
PROTECTED_ACTION = "переход отклонён: защищённый путь"

TARGET_ENTRY = """  {name}:
    forge: github
    url: {url}
    base: {base}
    token_slot: {name}-token
    no_paths: [{no_paths}]
    project_skills: []
    merge_gate: operator
"""

ARTEL_PROFILE = """    test_profile:
      command: [python3, -m, pytest]
      long_lived_dir: tests
      long_lived_name: test_<id>_<name>.py
      weakening_scope: [tests/**/*.py]
      mutation_claim_scope: [tests/test_*.py]
"""

PLAN_TEXT = """---
task: {task}
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: фикстура гейта зон

## Подход
Фикстура сценария.

## Шаги
1. Правка.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |

## Влияние на систему
Нет.
"""

SPEC_TEXT = """---
task: {task}
type: spec
author_role: analyst
status: ready
schema_version: 1
---

# SPEC: фикстура гейта зон

## Контекст

## Требования

## Критерии приёмки

## Не входит
"""


@pytest.fixture
def stand(real_git):
    """Песочница: клон артели и клон внешнего проекта с `no_paths: [ci/**]`."""
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    real_git.rng = random.Random(seed)
    real_git.seed = seed
    for patcher in (mock.patch.dict(os.environ, {config.ARTEL_ROLE_ENV: ""}),
                    mock.patch.object(github_adapter, "ensure_draft_mr",
                                      lambda conn, task_id, t: None)):
        patcher.start()
        real_git.addCleanup(patcher.stop)
    real_git.add_synced_origin()
    real_git.ext_clone = make_project_repo(EXT)
    real_git.ext_origin = config.PROJECTS / EXT / "origin.git"
    real_git.conn = store.db()
    text = "targets:\n" + TARGET_ENTRY.format(
        name=ARTEL, url="http://localhost/artel", base=config.MAIN_BRANCH,
        no_paths=", ".join(config.PROTECTED_PATHS))
    text += ARTEL_PROFILE
    text += TARGET_ENTRY.format(
        name=EXT, url=f"file:///nonexistent/{EXT}", base=config.MAIN_BRANCH,
        no_paths=", ".join(NO_PATHS))
    config.TARGETS.write_text(text, encoding="utf-8")
    return real_git


def word(rng: random.Random, size: int = 6) -> str:
    return "".join(rng.choice(ALPHABET) for _ in range(size))


def new_task(sb, code: dict) -> tuple[str, str]:
    """(id, ветка) задачи внешнего проекта в `in_dev` с зонами `ci/`, `cix/`,
    кодом `code` в ветке (отправленной в `origin` проекта) и PLAN/SPEC в
    ссылке документов."""
    task_id = idgen.new_task_id()
    branch = f"task/{task_id.lower()}-{word(sb.rng)}"
    store.insert_task(sb.conn, task_id, f"Фикстура {word(sb.rng)}", "in_dev",
                      branch, EXT, config.DEFAULT_BUDGET_USD)
    store.update_task(sb.conn, task_id, zones="ci/, cix/")
    wt, error = workspace.ensure(task_id, branch)
    assert error is None, f"зерно: {sb.seed}; рабочая копия: {error}"
    for rel in code:
        path = wt / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{word(sb.rng)} = {sb.rng.randint(0, 99)}\n",
                        encoding="utf-8")
    sb.git("-C", str(wt), "add", "-A")
    sb.git("-C", str(wt), "commit", "-q", "-m", f"{task_id}: код задачи")
    sb.git("-C", str(wt), "push", "-q", "origin", branch)
    docs = config.PROJECTS / EXT / "tasks" / task_id
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "PLAN.md").write_text(PLAN_TEXT.format(task=task_id), encoding="utf-8")
    (docs / "SPEC.md").write_text(SPEC_TEXT.format(task=task_id), encoding="utf-8")
    checkpoint.commit_step_artifacts(sb.conn, task_id, "developer")
    return task_id, branch


def git_heads(sb, task_id: str, branch: str) -> tuple[str, str]:
    """(голова ветки задачи в `origin` проекта, ссылка документов задачи)."""
    origin_head = sb.git("-C", str(sb.ext_origin), "rev-parse",
                         f"refs/heads/{branch}").strip()
    docs_ref = sb.git("-C", str(sb.ext_clone), "rev-parse",
                      f"refs/artifacts/{task_id}").strip()
    return origin_head, docs_ref


def advance(sb, task_id: str) -> tuple[list, str]:
    """(новые записи журнала задачи, вывод `advance`)."""
    rows = store.task_steps(sb.conn, task_id)
    before = rows[-1]["id"] if rows else 0
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            fsm.cmd_advance(task_id)
        except SystemExit as exc:
            if exc.code not in (None, 0):
                buf.write(f"\n{exc.code}")
    new_rows = [dict(r) for r in store.task_steps(sb.conn, task_id)
                if r["id"] > before]
    return new_rows, buf.getvalue()


def journal_text(rows: list, out: str) -> str:
    return "\n".join(f"{r['action']} | {r['detail'] or ''}"
                     for r in rows) + "\n--- вывод:\n" + out


@pytest.mark.parametrize("paths, refused", [
    (["ci/dev/x", "cix/x"], True),
    (["cix/x"], False),
])
def test_ac6_zone_gate_uses_mask_formula(stand, paths, refused):
    """Гейт зон отказывает пути под `ci/**` и только ему; при отказе ничего не сдвинуто.

    Сценарий: задача внешнего проекта с `no_paths: [ci/**]` и зонами `ci/`,
    `cix/`; дифф ветки меняет пути состояния. (1) `ci/dev/x` и `cix/x` —
    `fsm.cmd_advance` даёт отказ «переход отклонён: защищённый путь»; пути
    диффа, названные отказом, — ровно те, на которых
    `config.is_protected_path(путь, ("ci/**",))` отвечает `True` (`ci/dev/x`
    назван, `cix/x` нет); задача остаётся в `in_dev`, голова ветки задачи в
    `origin` проекта и ссылка документов `refs/artifacts/<id>` — те же, что
    до вызова (указание Оператора на гейте SPEC, замечание D2). (2) только
    `cix/x` — отказа о защищённом пути нет.

    Ловит мутацию: гейт зон сверяет `no_paths` своим префиксом, а не
    формулой `config.is_protected_path` (или формула не раскрывает `**`) —
    в состоянии (1) отказа нет; хвостовой `**` переведён в префикс `ci` без
    косой черты — отказ называет и `cix/x`, а в состоянии (2) отказ есть;
    отказ двигает задачу из `in_dev` или коммитит в ссылку документов /
    отправляет ветку — состояние или головы git изменились.
    """
    sb = stand
    task_id, branch = new_task(sb, {p: "" for p in paths})
    heads_before = git_heads(sb, task_id, branch)
    rows, out = advance(sb, task_id)
    refusals = [r for r in rows if r["action"] == PROTECTED_ACTION]
    note = f"зерно: {sb.seed}; {paths}: {journal_text(rows, out)}"
    if not refused:
        assert refusals == [], note
        return
    assert refusals, note
    detail = refusals[0]["detail"] or ""
    named = {p for p in paths if p in detail}
    expected = {p for p in paths if config.is_protected_path(p, NO_PATHS)}
    assert named == expected, note
    assert "ci/dev/x" in named and "cix/x" not in named, note
    assert store.get_task(sb.conn, task_id)["state"] == "in_dev", note
    assert git_heads(sb, task_id, branch) == heads_before, note
