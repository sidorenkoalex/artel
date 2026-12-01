"""Проверка формы тестов на маршруте гейта мержа: место вызова в теле гейта
и сквозной `approve` ветки, получившей паузу в `tests/` уже после перехода
`in_dev -> verifying`.

Группа: долгоживущий
Красен до реализации: в теле гейта мержа нет вызова `_test_form_diff_gate(conn` — сверка места падает на его отсутствии, а сквозной `approve` ветки с добавленной функцией `time.sleep(1)` в `tests/` сливает её в `main` (задача `done`, `main` в `origin` сдвинут) вместо эскалации.

Место вызова читается из исходного текста модуля гейта мержа
(`inspect.getsource`) деревом разбора: номер строки первого вызова каждого
шага в теле `_cmd_approve_merge_gate` и наличие вызова в теле
`_approve_for_project_people`.

Сквозной сценарий держит связку «команда `approve` — FSM — база — git»:
песочница с настоящим git (`real_git`, корень — клон артели с bare
`origin`), запись артели с профилем тестов в `targets.yaml` песочницы,
задача на `merge_gate`, ветка заведена рабочей копией (`workspace.ensure`),
PLAN.md и SPEC.md — в ссылке документов автокоммитом шага
(`checkpoint.commit_step_artifacts`). Ветка несёт два коммита: чистый файл
тестов (как к переходу `in_dev -> verifying`) и следом коммит, добавивший в
него функцию с паузой. Подменены только внешние проверки, которых в
песочнице нет: цвет CI ветки и `main`, Draft MR форджа и полный прогон
набора. Имена — от зерна; зерно печатается и входит в текст провала.
"""
import ast
import contextlib
import inspect
import io
import os
import random
from unittest import mock

import pytest

from orchestrator import (acceptance, catalog, checkpoint, ci, config, fsm,
                          fsm_merge_gate, github_adapter, idgen, store,
                          workspace)
from tests.sandbox import artel_target_entry, capture

pytestmark = pytest.mark.size("medium")

ALPHABET = "abcdefghijklmnopqrstuvwxyz"
GATE_BODY = "_cmd_approve_merge_gate"
PEOPLE_BODY = "_approve_for_project_people"
NEW_CHECK = "_test_form_diff_gate"
# Публичное имя той же проверки (решение Оператора, вариант «В»): закрытое
# имя остаётся ссылкой на него или заменяется его вызовами.
NEW_CHECK_NAMES = (NEW_CHECK, "test_form_diff_gate")

PLAN_TEXT = """---
task: {task}
type: plan
author_role: developer
status: ready
schema_version: 2
---

# PLAN: фикстура гейта мержа

## Подход

Фикстура.
"""

SPEC_TEXT = """---
task: {task}
type: spec
author_role: analyst
status: ready
schema_version: 1
---

# SPEC: фикстура гейта мержа

## Контекст

## Требования

## Критерии приёмки

## Не входит
"""

CLEAN_TEST = """import time


def test_{name}():
    assert time.monotonic() > 0
"""

SLOW_TEST = """

def test_{name}():
    time.sleep(1)
"""


def function_node(tree: ast.Module, name: str) -> ast.FunctionDef:
    found = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name == name]
    return found[0] if found else None


def first_call_line(fn: ast.FunctionDef, *callees: str):
    """Номер строки первого вызова любого из `callees(...)` в теле `fn`;
    нет — `None`."""
    lines = [node.lineno for node in ast.walk(fn)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id in callees]
    return min(lines) if lines else None


def first_arg_is_conn(fn: ast.FunctionDef, *callees: str) -> bool:
    return any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
               and node.func.id in callees and node.args
               and isinstance(node.args[0], ast.Name)
               and node.args[0].id == "conn"
               for node in ast.walk(fn))


def test_ac6_call_sits_after_integrity_and_before_publish_and_merge():
    """В теле гейта мержа вызов новой проверки — после гейта неослабления, до публикации головы и слияния; в маршруте людей проекта его нет.

    Сценарий: дерево разбора исходного текста модуля гейта мержа. В
    `_cmd_approve_merge_gate` есть вызов `_test_form_diff_gate(conn, …)`
    (или его публичного имени `test_form_diff_gate`), и
    его строка больше строки `_test_integrity_diff_gate(conn, …)` и меньше
    строк `_ensure_branch_head_published(…)` и `_perform_carpentry_merge(…)`.
    В `_approve_for_project_people` вызова нет.

    Ловит мутацию: проверка не подключена к маршруту мержа; вызвана после
    публикации головы или после слияния (ветка уже в `main`, когда находка
    эскалирует); вызвана до гейта неослабления (порядок прежних гейтов
    сменился); добавлена и в маршрут людей проекта, который задача не
    меняет.
    """
    tree = ast.parse(inspect.getsource(fsm_merge_gate))
    body = function_node(tree, GATE_BODY)
    people = function_node(tree, PEOPLE_BODY)
    assert body is not None and people is not None, "тела гейта мержа нет"
    lines = {name: first_call_line(body, name) for name in (
        "_test_integrity_diff_gate", "_ensure_branch_head_published",
        "_perform_carpentry_merge")}
    lines[NEW_CHECK] = first_call_line(body, *NEW_CHECK_NAMES)
    assert lines[NEW_CHECK] is not None, f"вызова {NEW_CHECK} нет: {lines}"
    assert first_arg_is_conn(body, *NEW_CHECK_NAMES), \
        f"{NEW_CHECK} вызван не с conn"
    assert lines["_test_integrity_diff_gate"] < lines[NEW_CHECK], lines
    assert lines[NEW_CHECK] < lines["_ensure_branch_head_published"], lines
    assert lines[NEW_CHECK] < lines["_perform_carpentry_merge"], lines
    assert first_call_line(people, *NEW_CHECK_NAMES) is None, \
        f"{NEW_CHECK} вызван в {PEOPLE_BODY}"


@pytest.fixture
def gate(real_git):
    """Песочница настоящего git: клон артели с `origin`, запись артели с
    профилем тестов, подмены внешних проверок; (песочница, соединение,
    генератор случайных имён)."""
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    green_main = ci.MainLineStatus(ci.MAIN_GREEN, "", [], [], "",
                                   "зелёный (тест)")
    for patcher in (
            mock.patch.dict(os.environ, {config.ARTEL_ROLE_ENV: ""}),
            mock.patch.object(acceptance, "run_full_suite",
                              lambda root, *a, **k: (True, "1 passed (тест)")),
            mock.patch.object(ci, "branch_status",
                              lambda branch, repo=None: (True, "зелёный (тест)")),
            mock.patch.object(ci, "main_line_status",
                              lambda sha, repo=None: green_main),
            mock.patch.object(github_adapter, "ensure_draft_mr",
                              lambda conn, task_id, t: None),
            mock.patch.object(github_adapter, "undraft_mr",
                              lambda conn, task_id, t: None)):
        patcher.start()
        real_git.addCleanup(patcher.stop)
    origin = real_git.add_synced_origin()
    config.TARGETS.write_text("targets:\n" + artel_target_entry(
        url="http://localhost/artel"), encoding="utf-8")
    capture(catalog.cmd_init)
    return real_git, store.db(), origin, random.Random(seed), seed


def word(rng: random.Random) -> str:
    return "".join(rng.choice(ALPHABET) for _ in range(7))


def test_ac6_approve_escalates_branch_with_sleep_added_after_verifying(gate):
    """Сквозной `approve`: пауза, добавленная в `tests/` коммитом после перехода, эскалирует задачу, `main` в `origin` не сдвигается.

    Сценарий: задача артели на `merge_gate`; первый коммит ветки — файл
    `tests/test_<имя>.py` с чистой функцией, второй — добавленная в тот же
    файл функция с `time.sleep(1)`. `fsm.cmd_approve` — задача в
    `escalated`, голова `main` в `origin` та же, что до `approve`.

    Ловит мутацию: проверка формы не подключена к телу гейта мержа (ветка
    в обход перехода `in_dev -> verifying` сливается в `main` с паузой);
    проверка стоит после слияния и `push` (`main` уже сдвинут, когда
    задача эскалирована); находка докладывается без эскалации.
    """
    sb, conn, origin, rng, seed = gate
    task_id = idgen.new_task_id()
    branch = f"task/{task_id.lower()}-merge"
    store.insert_task(conn, task_id, f"Фикстура {word(rng)}", "merge_gate",
                      branch, config.DEFAULT_TARGET, config.DEFAULT_BUDGET_USD)
    wt, error = workspace.ensure(task_id, branch)
    assert error is None, f"зерно: {seed}; рабочая копия не заведена: {error}"
    rel = f"tests/test_{word(rng)}.py"
    path = wt / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(CLEAN_TEST.format(name=word(rng)), encoding="utf-8")
    sb.git("-C", str(wt), "add", "-A")
    sb.git("-C", str(wt), "commit", "-q", "-m", "код задачи")
    with path.open("a", encoding="utf-8") as fh:
        fh.write(SLOW_TEST.format(name=word(rng)))
    sb.git("-C", str(wt), "commit", "-q", "-am", "пауза после verifying")
    docs = config.PROJECTS / config.DEFAULT_TARGET / "tasks" / task_id
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "PLAN.md").write_text(PLAN_TEXT.format(task=task_id), encoding="utf-8")
    (docs / "SPEC.md").write_text(SPEC_TEXT.format(task=task_id), encoding="utf-8")
    capture(checkpoint.commit_step_artifacts, conn, task_id, "developer")
    main_ref = f"refs/heads/{config.MAIN_BRANCH}"
    before = sb.git("--git-dir", str(origin), "rev-parse", main_ref).strip()

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            fsm.cmd_approve(task_id)
        except SystemExit as exc:
            if exc.code not in (None, 0):
                buf.write(f"\n{exc.code}")
    journal = "\n".join(f"{r['action']} | {r['detail'] or ''}"
                        for r in store.task_steps(conn, task_id))
    context = f"зерно: {seed}\n{journal}\n--- вывод approve:\n{buf.getvalue()}"
    after = sb.git("--git-dir", str(origin), "rev-parse", main_ref).strip()
    assert store.get_task(conn, task_id)["state"] == "escalated", context
    assert after == before, f"main в origin сдвинулся\n{context}"
