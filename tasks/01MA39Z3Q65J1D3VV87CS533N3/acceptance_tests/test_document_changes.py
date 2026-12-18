"""Прямая поставка трёх документов в сохранённом диффе задачи.

Группа: разовый
Красен до реализации: в сохранённом диффе базы нет изменённых строк README.md, docs/design.md и docs/multi-operator.md; AC-5 падает утверждением с пропущенными путями.

Смысл документов проверяется вручную по manual_reference.txt (AC-1–AC-4).
Файлы рабочего дерева и наличие пути в changed_paths не заменяют строки
сохранённого диффа. Прогон реализации имеет смысл после автокоммита.
"""

import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _pult


def test_ac5_each_document_has_committed_line_changes():
    """Сохранённая поставка содержит текстовые изменения каждого документа.

    Ловит мутацию: изменение любого из трёх документов пропущено в коммите;
    утверждение называет отсутствующий путь, даже если его имя упомянуто
    в другом документе или на диске есть незакоммиченная правка.
    Заголовок diff без изменённых строк внутри текстового хунка не проходит.
    """
    required = {"README.md", "docs/design.md", "docs/multi-operator.md"}
    changed = set()
    for block in re.split(r"(?m)^diff --git ", _pult.branch_diff())[1:]:
        header, _, body = block.partition("\n")
        paths = shlex.split(header)
        if len(paths) != 2 or not paths[1].startswith("b/"):
            continue
        path = paths[1][2:]
        if path not in required:
            continue
        in_hunk = False
        for line in body.splitlines():
            if re.match(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@", line):
                in_hunk = True
            elif in_hunk and line.startswith(("+", "-")):
                changed.add(path)
                break
    missing = sorted(required - changed)
    assert not missing, (
        "AC-5: в сохранённом диффе нет изменённых строк: " + ", ".join(missing)
    )
