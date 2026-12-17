"""Чистое решение о форме изменения и доступности маршрута приложения PLAN."""

import hashlib

from scripts import guard

from . import yamlmini
from .advance_gates import refusal_classes


def evaluate(direct_zones: list[str], appendices: list[str],
             project_profile: dict[str, str | bool],
             route_available: bool) -> dict[str, str | None]:
    """Классифицирует объявленные зоны и непустые тела приложений.

    Общие зоны остаются прямыми: правила блокировок не определяют форму
    изменения. Профиль уже разрешён вызывающим; ресурсов проверка не читает.
    """
    if direct_zones:
        form = "mixed" if appendices else "direct"
    else:
        form = "appendix_only" if appendices else "unspecified"

    refusal = None
    if (form == "appendix_only" and not project_profile["canary"]
            and not route_available):
        refusal = (
            "new: форма «только приложением» — маршрут пока не поддержан, "
            "задача не заведена. Нельзя добавлять фиктивную прямую зону "
            "для обхода отказа."
        )
    return {"form": form, "refusal": refusal}


def spec_zone_decision(spec_text: str | None, project_profile: dict | None,
                       context: dict) -> dict:
    """Проверяет фактические зоны; входы уже прочитаны обвязкой команды.

    Явные декларации ТЗ определяют возможность исправления ролью, но не
    заменяют зоны SPEC. Ни ANSWER, ни прежний аудит не дают исключения из
    защиты прямых зон.
    """
    from .catalog import plan_route_input

    result = dict(form=None, refusal=None, reason_code=None, owner=None)

    def refuse(code, explanation, repairable=False):
        analyst = (context.get("command") == "advance"
                   and context.get("state") == "spec_writing"
                   and context.get("role") == "analyst")
        return dict(result, reason_code=code, refusal=explanation,
                    owner=(refusal_classes.ROLE_FIXES if analyst and repairable
                           else refusal_classes.OPERATOR_FIXES))

    if spec_text is None:
        return refuse("spec_unavailable", "текст SPEC недоступен — зоны не проверены")
    meta = yamlmini.frontmatter(spec_text) or {}
    zones = guard.zone_items(meta.get("zones"))
    tz_zones, appendices = plan_route_input(context.get("tz_text") or "")
    _spec_declared_zones, spec_appendices = plan_route_input(spec_text)
    # Даже при недоступном профиле форму можно установить по объявлениям.
    form = evaluate(zones, appendices + spec_appendices,
                    project_profile or {"canary": False},
                    bool(project_profile and project_profile["route_available"]))
    result["form"] = form["form"]
    if project_profile is None:
        return refuse("profile_unavailable", "профиль проекта недоступен — зоны SPEC не проверены")
    protected = project_profile["protected_paths"]
    tz_form = evaluate(tz_zones, appendices, project_profile,
                       project_profile["route_available"])
    tz_conflict = bool(guard.protected_zones(tz_zones, protected)
                       or tz_form["refusal"])
    version = meta.get("schema_version", 1)
    current_schema = isinstance(version, int) and version >= 5
    # У старых SPEC отсутствие зон не означает форму новой задачи
    # «только приложением»: поле ещё не было обязательным.
    if current_schema and form["refusal"]:
        return refuse("route_unavailable", "форма SPEC «только приложением» — маршрут пока не поддержан")
    if current_schema and not zones:
        return refuse("empty_zones", "SPEC schema_version 5 обязан нести непустые zones",
                      bool(tz_zones) and not tz_conflict)
    forbidden = guard.protected_zones(zones, protected)
    if forbidden:
        # При разрешённых прямых зонах ТЗ аналитик может убрать ошибочную
        # прямую запись. Конфликт самого ТЗ и отсутствие сведений о правах
        # не превращаются в такое исправление оформления.
        repairable = bool(tz_zones) and not tz_conflict
        return refuse("protected_direct", f"в zones SPEC {', '.join(forbidden)} — "
                      f"{guard.PROTECTED_ZONE_REFUSAL}", repairable)
    return result


def spec_zone_refusal_event(decision: dict, stage: str,
                            spec_text: str | None) -> dict:
    """Единственное диагностическое событие A2, до эффектов перехода."""
    if stage in ("analyst_submit", "operator_submit"):
        actor = "fsm"
        action = (refusal_classes.SPEC_ZONE_FORMAT_REFUSAL_ACTION
                  if decision["owner"] == refusal_classes.ROLE_FIXES
                  else refusal_classes.SPEC_ZONE_OPERATOR_REFUSAL_ACTION)
    else:
        actor = "operator"
        action = {"manual_audit": "spec-audit отклонён",
                  "audit_return": "approve возврата в аудит отклонён",
                  "spec_approve": "approve отклонён"}[stage]
    return dict(actor=actor, action=action, detail=dict(
        version=1, stage=stage, reason_code=decision["reason_code"],
        spec_sha=(hashlib.sha256(spec_text.encode("utf-8")).hexdigest()
                  if spec_text is not None else None),
        explanation=decision["refusal"]))
