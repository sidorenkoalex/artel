"""Чистая поверхность зон SPEC и события отказа.

Группа: долгоживущий
Красен до реализации: в plan_route отсутствуют spec_zone_decision и spec_zone_refusal_event; проверки наличия завершаются AssertionError.
"""
import hashlib

import pytest

from orchestrator import catalog, plan_route
from orchestrator.advance_gates import refusal_classes


@pytest.mark.parametrize("command,state,next_state,role", [
    ("advance", "spec_writing", "spec_audit", "analyst"),
    ("advance", "spec_writing", "spec_gate", None),
    ("spec-audit", "spec_gate", "spec_audit", None),
    ("approve", "escalated", "spec_audit", None),
    ("approve", "spec_gate", "tests_writing", None),
])
@pytest.mark.parametrize("zones,appendix,allowed,form", [
    (None, False, False, "unspecified"),
    ("", False, False, "unspecified"),
    ("", True, False, "appendix_only"),
    ("app/core.py", False, True, "direct"),
    ("app/core.py", True, True, "mixed"),
    ("skills/spec-authoring.md", False, False, "direct"),
    ("templates/SPEC.md", False, False, "direct"),
    ("tests/test_invariants.py", False, False, "direct"),
    ("app/core.py, skills/spec-authoring.md", False, False, "direct"),
    ("skills/spec-authoring.md, app/core.py", False, False, "direct"),
    ("app/core.py, templates/SPEC.md", False, False, "direct"),
    ("templates/SPEC.md, app/core.py", False, False, "direct"),
    ("app/core.py, tests/test_invariants.py", False, False, "direct"),
    ("tests/test_invariants.py, app/core.py", False, False, "direct"),
    ("app/core.py, skills/spec-authoring.md", True, False, "mixed"),
    ("skills/spec-authoring.md, app/core.py", True, False, "mixed"),
    ("private/deep/policy.txt", False, False, "direct"),
    ("app/nested/conftest.py", False, False, "direct"),
])
def test_ac1_form_and_actual_zones(command, state, next_state, role,
                                   zones, appendix, allowed, form):
    """Все входы судят по фактическим зонам, не по предварительной зоне ТЗ.

    PLAN не передаётся: объявление приложения доступно в явном ТЗ.
    Ловит мутацию: проверяется только первая зона или приложение разрешает
    защищённую прямую запись; отказ либо форма расходятся с таблицей.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    zone_line = "" if zones is None else f"zones: {zones}\n"
    spec = f"---\nschema_version: 5\n{zone_line}---\n# SPEC\n"
    tz = "Зоны: app/previous.py\n"
    if appendix:
        tz += "Приложением: skills/spec-authoring.md\n"
    profile = {"target": "artel", "canary": False, "route_available": False,
               "protected_paths": ["skills/spec-authoring.md", "templates/SPEC.md",
                                   "tests/test_invariants.py", "private/", "**/conftest.py"]}
    context = dict(command=command, state=state, next_state=next_state,
                   role=role, tz_text=tz)
    decision = plan_route.spec_zone_decision(spec, profile, context)
    assert decision["form"] == form
    assert (decision["refusal"] is None) == allowed, decision
    if allowed:
        assert decision["reason_code"] is None
        assert decision["owner"] is None
    else:
        assert isinstance(decision["refusal"], str) and decision["refusal"]
        assert isinstance(decision["reason_code"], str) and decision["reason_code"]
    # A1 получает те же сведения о форме; предварительные зоны ТЗ здесь
    # намеренно заменены фактическими, как требует сопоставление этапов.
    common = f"Зоны: {zones or ''}\n"
    if appendix:
        common += "Приложением: skills/spec-authoring.md\n"
    direct, appendices = catalog.plan_route_input(common)
    assert decision["form"] == plan_route.evaluate(
        direct, appendices, profile, profile["route_available"])["form"]


@pytest.mark.parametrize("command,state,next_state,role", [
    ("advance", "spec_writing", "spec_audit", "analyst"),
    ("advance", "spec_writing", "spec_gate", None),
    ("spec-audit", "spec_gate", "spec_audit", None),
    ("approve", "escalated", "spec_audit", None),
    ("approve", "spec_gate", "tests_writing", None),
])
def test_ac1_profile_and_text_availability(command, state, next_state, role):
    """Один SPEC проверяется заново с двумя профилями внешнего проекта.

    Ловит мутацию: кешируется разрешение либо неизвестный профиль заменяется
    профилем артели; пропавший текст не отличается от доступного пустого.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    context = dict(command=command, state=state, next_state=next_state,
                   role=role, tz_text="Зоны: app/core.py\n")
    spec = "---\nschema_version: 5\nzones: private/deep/policy.txt\n---\n"
    profile = dict(target="external", canary=False, route_available=False,
                   protected_paths=[])
    allowed = plan_route.spec_zone_decision(spec, profile, context)
    assert allowed["refusal"] is None
    forbidden = plan_route.spec_zone_decision(
        spec, dict(profile, protected_paths=["private/"]), context)
    assert forbidden["refusal"]
    assert plan_route.spec_zone_decision(spec, profile, context) == allowed
    missing_profile = plan_route.spec_zone_decision(spec, None, context)
    assert missing_profile["refusal"]
    assert missing_profile["owner"] == "чинит Оператор"
    missing = plan_route.spec_zone_decision(None, profile, context)
    empty = plan_route.spec_zone_decision("", profile, context)
    assert missing["form"] is None
    assert missing["refusal"]
    assert missing != empty
    assert empty["form"] == "unspecified"


@pytest.mark.parametrize("command,state,next_state,role,stage", [
    ("advance", "spec_writing", "spec_audit", "analyst", "analyst_submit"),
    ("advance", "spec_writing", "spec_gate", None, "operator_submit"),
    ("spec-audit", "spec_gate", "spec_audit", None, "manual_audit"),
    ("approve", "escalated", "spec_audit", None, "audit_return"),
    ("approve", "spec_gate", "tests_writing", None, "spec_approve"),
])
@pytest.mark.parametrize("zones,tz,profile_available,role_can_fix", [
    ("", "Зоны: app/core.py\n", True, True),
    ("", "Приложением: skills/spec-authoring.md\n", True, False),
    ("skills/spec-authoring.md", "Зоны: app/core.py\nПриложением: skills/spec-authoring.md\n", True, True),
    ("skills/spec-authoring.md", "Зоны: skills/spec-authoring.md\n", True, False),
    ("app/core.py", "Зоны: app/core.py\n", False, False),
])
def test_ac2_refusal_owner_and_auto_class(command, state, next_state, role,
                                          stage, zones, tz, profile_available,
                                          role_can_fix):
    """Одинаковое оформление имеет разных владельцев при разных мандатах ТЗ.

    Ловит мутацию: конфликт исходного ТЗ отправляется аналитику или ручной
    отказ получает класс платного повтора вместо Оператора.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    assert hasattr(plan_route, "spec_zone_refusal_event"), "функции события ещё нет"
    profile = dict(target="artel", canary=False, route_available=False,
                   protected_paths=["skills/spec-authoring.md"])
    if not profile_available:
        profile = None
    context = dict(command=command, state=state, next_state=next_state,
                   role=role, tz_text=tz)
    spec = f"---\nschema_version: 5\nzones: {zones}\n---\n"
    decision = plan_route.spec_zone_decision(spec, profile, context)
    expected = ("чинит роль" if role_can_fix and role == "analyst"
                and command == "advance" else "чинит Оператор")
    assert decision["refusal"]
    assert decision["owner"] == expected
    event = plan_route.spec_zone_refusal_event(decision, stage, spec)
    assert refusal_classes.refusal_class(event["action"]) == expected


@pytest.mark.parametrize("stage,owner", [
    ("analyst_submit", "чинит роль"),
    ("analyst_submit", "чинит Оператор"),
    ("operator_submit", "чинит Оператор"),
    ("manual_audit", "чинит Оператор"),
    ("audit_return", "чинит Оператор"),
    ("spec_approve", "чинит Оператор"),
])
@pytest.mark.parametrize("spec_text", [None, "", "SPEC: первая редакция\n", "SPEC: вторая редакция\n"])
def test_ac3_event_identity_and_stability(stage, spec_text, owner):
    """Пять стадий сохраняют идентичность точного текста, включая пустой.

    Ловит мутацию: None хешируется как пустой текст, manual получает actor
    fsm или пояснение попадает в action и ломает стабильность класса.
    """
    assert hasattr(plan_route, "spec_zone_refusal_event"), "функции события ещё нет"
    # Событие принимает уже вычисленное решение; код синтетический, но
    # стабильный, чтобы проверять перенос кода, а не выдумывать имя причины A2.
    decision = dict(form="direct", refusal="Запрещён путь alpha/policy.py",
                    reason_code="fixture_protected", owner=owner)
    event = plan_route.spec_zone_refusal_event(decision, stage, spec_text)
    assert event == plan_route.spec_zone_refusal_event(decision, stage, spec_text)
    detail = event["detail"]
    assert isinstance(detail, dict)
    assert detail["version"] == 1
    assert detail["stage"] == stage
    assert detail["reason_code"] == decision["reason_code"]
    assert detail["explanation"] == decision["refusal"]
    assert detail["spec_sha"] == (None if spec_text is None else
                                  hashlib.sha256(spec_text.encode("utf-8")).hexdigest())
    if stage in ("analyst_submit", "operator_submit"):
        assert event["actor"] == "fsm"
        assert event["action"].startswith("переход отклонён")
    else:
        assert not event["action"].startswith("переход отклонён")
        if stage == "spec_approve":
            assert event["actor"] == "operator"
            assert event["action"] == "approve отклонён"
        elif stage == "manual_audit":
            assert "spec-audit" in event["action"]
        else:
            assert "approve" in event["action"]
    changed = dict(decision, refusal="Другой путь beta/private.md")
    second = plan_route.spec_zone_refusal_event(changed, stage, "Иной SPEC\n")
    assert second["actor"] == event["actor"]
    assert second["action"] == event["action"]
    assert second["detail"]["reason_code"] == detail["reason_code"]
    assert second["detail"]["spec_sha"] != detail["spec_sha"]
    assert second["detail"]["explanation"] == changed["refusal"]
