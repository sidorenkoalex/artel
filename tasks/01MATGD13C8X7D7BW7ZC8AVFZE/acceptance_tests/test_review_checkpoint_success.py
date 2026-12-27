"""Бесплатное завершение после третьего approved.

Группа: разовый
Зелёный с рождения: существующая FSM после двух возвратов и approved №3 проходит приёмку и модельное слияние без новой платной выдачи.
"""
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _checkpoint_stand import command, stand, steps
from orchestrator import fsm, runner, zone_lock


def test_ac2_third_approval_completes_without_new_paid_work():
    """Два возврата проходят до ревью №3, затем приёмка и модельный done.

    Ловит мутацию: безусловная остановка третьего вердикта оставляет
    approved в escalated вместо бесплатного завершения.
    """
    with stand() as case:
        with mock.patch.object(runner, "spawn_agent") as spawn, \
                mock.patch.object(zone_lock, "claim", wraps=zone_lock.claim) as claim:
            for iteration in [1, 2]:
                case.write_review("changes_requested", iteration)
                _, out = command(fsm.cmd_advance, case.TASK)
                assert case.state() == "in_dev", out
                _, out = command(fsm.cmd_advance, case.TASK)
                assert case.state() == "verifying", out
                _, out = command(fsm.cmd_advance, case.TASK)
                assert case.state() == "review", out
            before_spent = case.task_row()["spent_usd"]
            before_steps = steps(case)
            before_claims = claim.call_count
            case.write_review("approved", 3)
            _, out = command(fsm.cmd_advance, case.TASK)
            assert case.state() == "acceptance", out
            _, out = command(fsm.cmd_approve, case.TASK)
            assert case.state() == "merge_gate", out
            _, out = command(fsm.cmd_approve, case.TASK)
            assert case.state() == "done", out
            _, out = command(fsm.cmd_advance, case.TASK)
            assert case.state() == "done", out
            assert case.task_row()["spent_usd"] == before_spent
            assert claim.call_count == before_claims
            assert spawn.call_count == 0
            new_steps = steps(case)[len(before_steps):]
            assert not [s for s in new_steps if "пересмотр" in s["action"].lower()
                        or "разрешение платного" in s["action"].lower()]
