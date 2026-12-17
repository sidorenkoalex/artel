"""Состав документной поставки по AC-6.

Группа: разовый
Красен до реализации: в диффе базы нет правки регламента, а в ссылке документов нет PLAN с обязательным приложением аналитика.

Проверяется только наличие содержательных изменений двух обязательных
частей. Смысл документов сверяется вручную по AC-1–AC-5 и эталону
manual_reference.txt. Источник PLAN — ссылка документов через _pult.
"""
import re
import sys
from pathlib import Path

import pytest
from scripts import guard

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import artifact_text, branch_diff


def has_content_change(diff, path):
    """Отличает изменение строк нужного файла от заголовка или смены режима."""
    active = False
    in_hunk = False
    before, after = [], []
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            active = line == f"diff --git a/{path} b/{path}"
            in_hunk = False
        elif active and re.match(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@", line):
            in_hunk = True
        elif active and in_hunk:
            if line.startswith("-"):
                before.append(line[1:])
            elif line.startswith("+"):
                after.append(line[1:])
    return before != after


@pytest.mark.parametrize("part", ["direct", "appendix"])
def test_ac6_both_delivery_parts_have_content_changes(part):
    """Поставка включает правку регламента в ветке и инструкцию в приложении.

    Два входа проверяются независимо: отсутствие первой части не скрывает
    диагностику второй. Разбираются все приложения штатным разборщиком;
    имя нужного файла в тексте PLAN или один заголовок диффа недостаточны.
    Ловит мутацию: поставили только прямую правку либо только приложение —
    отсутствующая часть даёт AssertionError; пустой патч аналитика также
    не принимается как вторая часть поставки.
    """
    if part == "direct":
        assert has_content_change(branch_diff(), "docs/operator-session.md"), (
            "Нет непустой прямой правки docs/operator-session.md в диффе ветки"
        )
    else:
        plan = artifact_text("PLAN.md")
        assert plan, "В ссылке документов нет непустого PLAN.md"
        appendices, errors = guard.plan_appendices(plan)
        assert any(
            has_content_change(appendix.diff, "skills/spec-authoring.md")
            for appendix in appendices
        ), ("Нет непустого приложения PLAN с правкой skills/spec-authoring.md; "
            f"диагностика разбора: {errors}")
