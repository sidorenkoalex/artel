"""Согласованная публичная проекция сохранённых фактов.

Группа: разовый
Красен до реализации: status/show/watch ещё не показывают обязательный снимок review_checkpoint.
"""
import json
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _checkpoint_stand import (accepted_prefix, command, open_checkpoint,
                               process_double, projection, restored_state,
                               snapshot_state, stand, normalize_snapshot)
from orchestrator import catalog, config, runner, watch
from tests.sandbox import patch_sleep


def read_snapshot(output, task_id):
    values = []
    for line in output.splitlines():
        if "review_checkpoint=" not in line:
            continue
        value, _ = json.JSONDecoder().raw_decode(line.split("review_checkpoint=", 1)[1])
        if value.get("task_id") == task_id:
            values.append(value)
    assert len(values) == 1, f"Нет единственного снимка задачи {task_id}: {output}"
    return normalize_snapshot(values[0])


@pytest.mark.parametrize("numbers", [(1, 7), (3, 4)])
def test_ac13_status_show_watch_agree_on_count_and_last(numbers):
    """Пробы 23,24: разрыв номеров не становится числом событий в выводе команд.

    Ловит мутацию: status/watch берут reviewed_iter вместо подтверждённого count.
    """
    with stand() as case:
        accepted_prefix(case, numbers)
        expected = projection(case)
        assert expected["count"] == 2 and expected["last_iteration"] == numbers[-1]
        assert expected["uncertain"] is False and expected["opened"] is False
        assert expected["checkpoint_id"] is None and expected["route"] is None
        assert expected["reasons"] == []
        before = snapshot_state(case)
        _, output = command(catalog.cmd_status)
        assert read_snapshot(output, case.TASK) == expected
        with patch_sleep(watch, lambda _: (_ for _ in ()).throw(AssertionError("watch не завершился по --until"))):
            _, output = command(watch.cmd_watch, ["--tasks", case.TASK, "--until", "review"])
        assert read_snapshot(output, case.TASK) == expected
        assert snapshot_state(case) == before


@pytest.mark.parametrize("price", [0.0, None, 0.625])
def test_ac13_unknown_price_is_distinct_from_known_zero(price):
    """Подтверждённый ноль и отсутствие цены различаются независимо от state.

    Ловит мутацию: отсутствие списания интерпретируется как подтверждённый ноль.
    """
    with stand() as case:
        restored_state(case, "in_dev")
        with process_double(case, [(0, price)]) as (spawn, claim):
            _, output = command(runner.cmd_run, case.TASK)
            assert spawn.call_count == 1, output
        seen = projection(case)
        assert seen["spent_usd"] == (0 if price is None else price)
        assert seen["cost_uncertain"] is (price is None)
        assert type(seen["cost_uncertain"]) is bool
        _, output = command(catalog.cmd_status)
        assert read_snapshot(output, case.TASK) == seen


def test_ac13_opened_snapshot_is_stable_safe_and_has_all_coordinates():
    """Повтор наблюдения сохраняет ID и причины без публикации сырых вопросов.

    Ловит мутацию: чтение открывает второй пересмотр или теряет координату события.
    """
    with stand() as case:
        from orchestrator import fsm
        from tests.test_invariants import FAKE_SHA
        accepted_prefix(case)
        case.write_review("changes_requested", 3)
        private_question = "Секретный_маркер_вопроса_фикстуры"
        path = case.tdir / "REVIEW.md"
        path.write_text(path.read_text() + "\n## Эскалация\n\n" + private_question * 200 + "\n")
        command(fsm.cmd_advance, case.TASK)
        seen = projection(case)
        assert seen["opened"] is True
        assert private_question not in json.dumps(seen, ensure_ascii=False)
        assert seen["code_sha"] == FAKE_SHA
        assert seen["docs_sha"] == "d" * 40
        before = snapshot_state(case)
        required = {"task_id", "state", "count", "last_iteration", "uncertain", "opened",
                    "checkpoint_id", "route", "reasons", "verdict", "code_sha", "docs_sha",
                    "spec_sha", "answer_sha", "spent_usd", "cost_uncertain", "next"}
        assert required <= seen.keys()
        assert type(seen["count"]) is int and type(seen["last_iteration"]) is int
        assert type(seen["uncertain"]) is bool and type(seen["opened"]) is bool
        assert isinstance(seen["next"], str) and seen["next"]
        assert "approve" not in seen["next"]
        assert "changes_requested" in seen["reasons"]
        for key in ["code_sha", "docs_sha", "spec_sha", "answer_sha"]:
            assert seen[key] is None or (isinstance(seen[key], str) and len(seen[key]) == 40)
        for _ in [1, 2]:
            _, output = command(catalog.cmd_status)
            assert read_snapshot(output, case.TASK) == seen
            _, output = command(watch.cmd_watch, ["--tasks", case.TASK, "--until", "escalated"])
            assert read_snapshot(output, case.TASK) == seen
            assert projection(case) == seen
        assert snapshot_state(case) == before
