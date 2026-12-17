"""Распознавание автоматического и ручного отказов настоящим циклом auto.

Группа: разовый
Красен до реализации: нет поверхности решения/события A2, первая проверка наличия даёт AssertionError.
"""
import sys
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import auto, config, plan_route, repo_context, runner, store
from orchestrator.advance_gates import refusal_classes, spec_audit
from tests.sandbox import patch_pult_sleep

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _a2 import check_refusal, decision, prepare, stand


@pytest.mark.parametrize("repair", [True, False])
def test_ac14_role_gets_one_repair_and_unchanged_reason_stops(repair):
    """Роль исправляет прямую зону либо меняет лишь текст того же отказа.

    Ловит мутацию: auto не узнаёт класс A2 или продолжает платить при том же
    классе с другим пояснением. Число шагов аналитика обязано быть одним.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    with stand() as s:
        task, text = prepare(s, "analyst_submit", zones="skills/spec-authoring.md")
        d = decision(s, task, "analyst_submit", text)
        assert d["owner"] == "чинит роль"
        returns = spec_audit.return_count(store.db(), task)
        limits = (config.AUTO_MAX_STEPS, config.AUTO_STALL_STEPS_LIMIT,
                  config.SPEC_AUDIT_FAIL_RETURNS)
        calls = []

        def role_step(tid, session_id=None):
            role = runner.step_role(s.row(tid))
            calls.append(role)
            assert calls.count("analyst") <= 1, "повторно оплачен неизменный отказ"
            if role == "analyst":
                changed = text.replace("skills/spec-authoring.md",
                                       "app/core.py" if repair else "templates/SPEC.md")
                s.commit_docs(task, {"SPEC.md": changed}, "результат шага аналитика")
            elif role == "spec_auditor":
                # Следующий штатный шаг остановлен заглушкой у гейта;
                # цель теста — ровно один исправляющий шаг аналитика.
                s.set_state(task, "spec_gate")
            else:
                raise AssertionError(f"неожиданная платная роль: {role}")
            store.journal(store.db(), task, role, "agent run finished", "rc=0")

        with mock.patch.object(runner, "cmd_run", side_effect=role_step), \
                patch_pult_sleep(lambda *_: None):
            output = s.run_cmd(auto.cmd_auto, task)
        assert calls.count("analyst") == 1, output
        assert calls == (["analyst", "spec_auditor"] if repair else ["analyst"])
        assert s.state(task) == ("spec_gate" if repair else "spec_writing")
        assert spec_audit.return_count(store.db(), task) == returns
        assert limits == (config.AUTO_MAX_STEPS, config.AUTO_STALL_STEPS_LIMIT,
                          config.SPEC_AUDIT_FAIL_RETURNS)
        refusals = [r for r in s.steps(task) if r["action"].startswith("переход отклонён")]
        assert refusals
        assert all(refusal_classes.refusal_class(r["action"]) == "чинит роль" for r in refusals)
        if not repair:
            assert len(refusals) == 2
            assert refusals[0]["action"] == refusals[1]["action"]


@pytest.mark.parametrize("case", ["tz_conflict", "mandate", "missing_profile", "manual"])
def test_ac14_operator_refusal_never_starts_paid_repair(case):
    """Конфликт ТЗ, недоступный маршрут/профиль и ручной отказ ждут Оператора.

    Ловит мутацию: любой отказ запускает оплачиваемый шаг; заглушка роли
    получает вызов вместо немедленной остановки.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    with stand() as s:
        stage = "spec_approve" if case == "manual" else "analyst_submit"
        task, text = prepare(s, stage, zones="skills/spec-authoring.md")
        if case in ("tz_conflict", "mandate"):
            tz = ("Зоны: skills/spec-authoring.md\n" if case == "tz_conflict"
                  else "Приложением: skills/spec-authoring.md\n")
            # Задание после решения Оператора; new здесь не предмет теста.
            s.commit_docs(task, {"TZ.md": tz}, "декларация Оператора")
        with mock.patch.object(runner, "cmd_run") as paid, \
                patch_pult_sleep(lambda *_: None):
            if case == "missing_profile":
                with mock.patch.object(repo_context, "resolve", return_value=None):
                    expected = decision(s, task, stage, text)
                    output = s.run_cmd(auto.cmd_auto, task)
            else:
                expected = decision(s, task, stage, text)
                if case == "manual":
                    event = check_refusal(s, task, stage, text)
                    assert event["action"] == "approve отклонён"
                output = s.run_cmd(auto.cmd_auto, task)
            assert expected["owner"] == "чинит Оператор"
            assert paid.call_count == 0, output
        assert s.state(task) == ("spec_gate" if case == "manual" else "spec_writing")
