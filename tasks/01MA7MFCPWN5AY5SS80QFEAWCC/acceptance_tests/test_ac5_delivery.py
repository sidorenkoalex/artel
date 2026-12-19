"""Комплектность сохранённых двух частей документальной поставки.

Группа: разовый
Красен до реализации: в закоммиченном diff базы нет изменённых строк docs/operator-gates.md и в сохранённых документах нет приложения PLAN к skills/test-authoring.md.

Проверка состава не оценивает смысл текста и применимость приложения:
эти части AC-5 остаются ручными. Источники — штатный помощник выкладки;
несохранённые изменения и другая ревизия PLAN не заменяют поставку.
"""
import re
import sys
from pathlib import Path

from scripts import guard

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import artifact_text, branch_diff


def _has_changed_lines(diff, path):
    """Ищет добавление/удаление в теле хунка именно указанного файла."""
    target = False
    old_left = new_left = 0
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            target = line == f"diff --git a/{path} b/{path}"
            old_left = new_left = 0
            continue
        hunk = re.match(r"^@@ -[0-9]+(?:,([0-9]+))? \+[0-9]+(?:,([0-9]+))? @@", line)
        if hunk:
            old_left = int(hunk.group(1) or "1")
            new_left = int(hunk.group(2) or "1")
            continue
        if line.startswith("-") and old_left:
            if target:
                return True
            old_left -= 1
        elif line.startswith("+") and new_left:
            if target:
                return True
            new_left -= 1
        elif line.startswith(" "):
            old_left = max(0, old_left - 1)
            new_left = max(0, new_left - 1)
        elif not line.startswith("\\ No newline at end of file"):
            old_left = new_left = 0
    return False


def test_ac5_delivery():
    """Сохранённый регламент и единственное приложение образуют комплект.

    Обе части несут строки изменения собственного целевого пути; имя
    файла, заголовки и контекст не подтверждают поставку. Разбор приложения
    использует штатный формат PLAN, без требования конкретных слов правки.
    Ловит мутацию: поставлена только одна часть либо вместо тела правки
    оставлены заголовки/чужой путь — утверждение отвергает такой комплект;
    два приложения также отвергаются, полный комплект проходит.
    """
    assert _has_changed_lines(branch_diff(), "docs/operator-gates.md"), (
        "Нет сохранённых изменённых строк docs/operator-gates.md"
    )
    plan = artifact_text("PLAN.md")
    assert plan is not None, "Нет сохранённого PLAN.md с приложением"
    appendices, errors = guard.plan_appendices(plan)
    assert not errors, f"Приложение PLAN не разобрано: {errors}"
    assert len(appendices) == 1, "Нужно единственное diff-приложение PLAN"
    assert _has_changed_lines(appendices[0].diff, "skills/test-authoring.md"), (
        "В приложении нет изменённых строк skills/test-authoring.md"
    )
