"""AC-3: автопроход гейта SPEC канарейкой пишет деталь `spec_gate_detail`.

Группа: разовый

Красен до реализации: функции `canary.spec_gate_detail` ещё нет — первая проверка каждого теста «функция есть» падает утверждением.

Сценарий в песочнице `RealGitSandbox` (фикстура `real_git`): временная БД
и временный git-репозиторий, SPEC задачи закоммичен в её артефактную
ветку, как в `tests/test_canary.py::SpecGateArtifactSourceTest`. Задача
стоит в `spec_gate`, `_pass_spec_gate` переводит её дальше; проверяется
деталь записи перехода в журнале и — для `tests_writing` — что опора гейта
«честный FAIL_TO_PASS» (`_spec_anchor`) её находит. Опора на закрытые имена
допустима: файл разовый, критерий — подключение функции к записи перехода.
"""
from orchestrator import artifact_branch, canary, config, store
from orchestrator.advance_gates import tests_writing

TASK = "T951"
CODE_BRANCH = "task/t951-canary-detail"

SPEC_WITH_AC = """---
task: {task}
type: spec
author_role: analyst
status: ready
schema_version: 2
---

# SPEC: канареечная задача с AC-разметкой

## Критерии приёмки
AC-1. Критерий.
"""

SPEC_WITHOUT_AC = """---
task: {task}
type: spec
author_role: analyst
status: ready
schema_version: 2
skip_tests: причина пропуска стадии тестов
---

# SPEC: канареечная задача без AC-разметки

## Критерии приёмки
AC-1. Критерий.
"""


def _seed_spec_gate_task(sandbox, template: str):
    """Задача-канарейка в `spec_gate`, SPEC — в её артефактной ветке."""
    conn = store.db()
    store.insert_task(conn, TASK, "Канареечная задача", "spec_gate",
                      CODE_BRANCH, config.DEFAULT_TARGET, 50.0, is_canary=True)
    sandbox.checkout(artifact_branch.branch_name(TASK), create=True)
    d = sandbox.root / "tasks" / TASK
    d.mkdir(parents=True, exist_ok=True)
    (d / "SPEC.md").write_text(template.format(task=TASK), encoding="utf-8")
    sandbox.git("add", f"tasks/{TASK}")
    sandbox.git("commit", "-q", "-m", "SPEC задачи")
    sandbox.checkout(config.MAIN_BRANCH)
    return conn


def _transition_details(conn, state: str) -> list[str]:
    """Детали записей перехода в `state` по журналу задачи."""
    return [row["detail"] or "" for row in store.task_steps(conn, TASK)
            if row["action"] == f"state -> {state}"]


def test_ac3_spec_with_ac_markup_writes_anchor_detail(real_git):
    """SPEC с AC-разметкой: переход в `tests_writing` с деталью функции.

    `_pass_spec_gate` из `spec_gate` ведёт задачу в `tests_writing`; деталь
    записи перехода равна `canary.spec_gate_detail("tests_writing")`, и
    `_spec_anchor` находит опору (непустой sha, пустая причина).

    Ловит мутацию: `spec_gate_detail` есть, а `_pass_spec_gate` по-прежнему
    пишет свой литерал «canary: гейт SPEC пройден автоматически…» — деталь
    записи перехода не равна выводу функции, `_spec_anchor` возвращает
    причину «в журнале нет записи … с деталью …».
    """
    assert hasattr(canary, "spec_gate_detail"), "функции ещё нет"
    conn = _seed_spec_gate_task(real_git, SPEC_WITH_AC)

    canary._pass_spec_gate(conn, TASK)

    assert store.get_task(conn, TASK)["state"] == "tests_writing"
    details = _transition_details(conn, "tests_writing")
    assert details, "в журнале нет записи перехода в tests_writing"
    assert details[-1] == canary.spec_gate_detail("tests_writing"), details
    sha, reason = tests_writing._spec_anchor(conn, TASK)
    assert reason == "", reason
    assert sha, "опора гейта «честный FAIL_TO_PASS» не найдена"


def test_ac3_spec_without_ac_markup_writes_canary_detail(real_git):
    """SPEC без AC-разметки: переход в `in_dev` без опорной детали гейта.

    `_pass_spec_gate` из `spec_gate` ведёт задачу в `in_dev`; деталь записи
    перехода равна `canary.spec_gate_detail("in_dev")` и не равна
    `SPEC_GATE_PASSED_DETAIL`.

    Ловит мутацию: `_pass_spec_gate` пишет опорную деталь
    `SPEC_GATE_PASSED_DETAIL` при любом `next_state` (например, зовёт
    `spec_gate_detail("tests_writing")` вместо `spec_gate_detail(next_state)`)
    — деталь перехода в `in_dev` станет текстом константы гейта.
    """
    assert hasattr(canary, "spec_gate_detail"), "функции ещё нет"
    conn = _seed_spec_gate_task(real_git, SPEC_WITHOUT_AC)

    canary._pass_spec_gate(conn, TASK)

    assert store.get_task(conn, TASK)["state"] == "in_dev"
    details = _transition_details(conn, "in_dev")
    assert details, "в журнале нет записи перехода в in_dev"
    assert details[-1] == canary.spec_gate_detail("in_dev"), details
    assert details[-1] != tests_writing.SPEC_GATE_PASSED_DETAIL, details
