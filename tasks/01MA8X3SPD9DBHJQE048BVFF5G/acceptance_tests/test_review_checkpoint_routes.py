"""Подключения пересмотра к командам на временной БД.

Группа: разовый
Красен до реализации: публичная проекция сохранённых фактов ещё отсутствует.
"""

import sqlite3
from unittest import mock

import pytest

from orchestrator import config, fsm, runner, store


def prepare_reviews(sb):
    """Принять три вердикта штатным advance, не записывая новую схему БД."""
    sb.tdir.mkdir(parents=True, exist_ok=True)
    (sb.tdir / "SPEC.md").write_text(
        f"---\ntask: {sb.TASK}\ntype: spec\nauthor_role: analyst\n"
        "status: approved\nschema_version: 1\n---\n# SPEC\n")
    sb.write_plan_ready()
    for iteration in (1, 2, 3):
        sb.set_state("review")
        (sb.tdir / "REVIEW.md").write_text(
            f"---\ntask: {sb.TASK}\ntype: review\nauthor_role: reviewer\n"
            f"status: approved\niteration: {iteration}\nschema_version: 1\n---\n"
            "# REVIEW\n\n## Соответствие SPEC\n\n## Замечания\n\n"
            "## Вердикт\n\n## Проверено исполнением\n"
            "Проверен временный пример.\n")
        sb.capture(fsm.cmd_advance, sb.TASK)


def read_saved(task):
    """Новое соединение наблюдает только сохранённый результат."""
    with sqlite3.connect(config.DB) as conn:
        conn.row_factory = sqlite3.Row
        result = store.review_checkpoint_facts(conn, task)
        row = dict(store.get_task(conn, task))
    return result, row


@pytest.mark.parametrize("state,reason", [
    ("verifying", "нужна правка CI"),
    ("merge_gate", "нужна правка перед слиянием"),
])
def test_ac5_reject_saves_checkpoint_before_any_run(light_transition, state, reason):
    """Каждый самостоятельный reject сразу сохраняет возврат и блокировку.

    Ловит мутацию: защита есть в run, но reject оставляет in_dev без пересмотра.
    """
    assert hasattr(store, "review_checkpoint_facts"), "точки чтения ещё нет"
    from orchestrator import review_checkpoint as rule

    sb = light_transition
    prepare_reviews(sb)
    before, row = read_saved(sb.TASK)
    assert before["history"]["count"] == 3
    assert row["reviewed_iter"] == 3
    sb.set_state(state)
    before, row = read_saved(sb.TASK)
    facts = dict(before, code_sha="a" * 40, spec_sha="b" * 40, docs_sha="c" * 40,
                 blockers=[], answer=None, escalated_from=None, return_reason=None,
                 basis_current=True, spent_usd=row["spent_usd"], budget_usd=row["budget_usd"])
    expected = rule.decide(facts, dict(kind="reject", reason=reason))
    assert expected["review_required"] is True
    with mock.patch.object(runner, "spawn_agent") as spawn:
        sb.capture(fsm.cmd_reject, sb.TASK, reason)
        saved, after = read_saved(sb.TASK)
    assert saved["state"] == "escalated"
    assert saved["checkpoint"]["id"]
    assert reason in saved["checkpoint"]["reason"]
    assert saved["history"] == before["history"]
    for field in ("review_iters", "accept_rejects", "reviewed_iter", "spent_usd"):
        assert after[field] == row[field]
    assert spawn.call_count == 0
    reread, _ = read_saved(sb.TASK)
    assert reread["checkpoint"] == saved["checkpoint"]
