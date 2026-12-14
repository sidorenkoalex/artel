"""Чистое решение о форме изменения и доступности маршрута приложения PLAN."""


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
