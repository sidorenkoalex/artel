"""Состав сохранённого комплекта регламента и инструкций.

Группа: разовый
Красен до реализации: в сохранённом диффе нет правки регламента, а в ссылке документов нет PLAN с тремя правками инструкций.

Ручной эталон AC-1–AC-6: manual_reference.txt рядом с этим файлом.
Эта проверка состава не оценивает смысл инструкций. Читаются только
HEAD относительно базы и ревизия документов, заданная при выкладке.
Несохранённые правки не являются входом; после сохранения нужна новая
выкладка. Ошибки источников намеренно не перехватываются.
"""

import re
import sys
from pathlib import Path

import pytest

from scripts import guard

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _pult


# AC-1: manual — нужен человеческий вердикт о выполнимости сверки лока каждой ролью и подтверждённости её доступа; поиск слов этого не доказывает.
# AC-2: manual — нужен смысловой вердикт о единственном ответственном и доступности передачи контрпримера; текстовое совпадение не доказывает маршрут.
# AC-3: manual — нужен смысловой вердикт о совместном соблюдении ограничений после фиксации; наличие слов о зонах и стиле не доказывает отсутствие обхода.
# AC-4: manual — нужна содержательная оценка матрицы сохранения полезных проверок и полномочий С2.1; автоматический поиск разделов не доказывает сохранение свойств.
# AC-5: manual — нужно сопоставить смысл синтетических примеров с исходниками проверенного SHA и обеими частями комплекта; наличие строк таблицы не доказывает верность выводов.
# AC-6: manual — нужен человеческий вердикт об обоснованности пользы предупреждения и границах доступных сведений; наличие оценки не доказывает её истинность.


def changed_hunk_paths(diff):
    """Пути с добавлением/удалением внутри полного unified-хунка.

    Заголовки файлов и проза не считаются изменёнными строками. Счётчики
    хунка не позволяют строке после его конца стать фиктивной правкой.
    Неверный/оборванный хунк отклоняется утверждением, не даёт успеха.
    """
    paths = set()
    path = None
    old_left = new_left = 0
    hunk = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?:.*)$")
    for line in diff.splitlines():
        if old_left or new_left:
            if line == "\\ No newline at end of file":
                continue
            prefix = line[:1]
            assert prefix in {" ", "+", "-"}, f"Некорректный хунк: {path}"
            old_left -= prefix in {" ", "-"}
            new_left -= prefix in {" ", "+"}
            assert old_left >= 0 and new_left >= 0, f"Неверный размер хунка: {path}"
            if prefix in {"+", "-"} and path is not None:
                paths.add(path)
            continue
        if line.startswith("diff --git "):
            match = re.fullmatch(r"diff --git a/(\S+) b/(\S+)", line)
            path = match.group(2) if match else None
        elif line.startswith("@@"):
            match = hunk.fullmatch(line)
            assert match is not None, f"Некорректный заголовок хунка: {path}"
            old_left = int(match.group(2) or "1")
            new_left = int(match.group(4) or "1")
    assert old_left == new_left == 0, f"Оборванный хунк: {path}"
    return paths


def test_ac7_saved_regulation_has_nonempty_change():
    """Сохранённый дифф содержит правку самого регламента.

    Ловит мутацию: регламент оставили без правки при готовых приложениях;
    проверка падает с именем docs/operator-session.md. Заголовок или
    контекст без добавления/удаления не подтверждает поставку.
    """
    path = "docs/operator-session.md"
    assert path in changed_hunk_paths(_pult.branch_diff()), (
        f"Нет непустой сохранённой правки {path} в branch_diff()"
    )


@pytest.mark.parametrize("path", [
    "skills/coding-standards.md",
    "skills/test-authoring.md",
    "skills/review-checklist.md",
])
def test_ac7_saved_plan_changes_each_instruction(path):
    """Каждая инструкция изменена в одном из приложений сохранённого PLAN.

    Ловит мутацию: из полного комплекта убрали правку одной инструкции,
    оставив её имя в прозе, заголовке или контексте; соответствующий
    вариант падает с недостающим путём. Все блоки всех приложений
    учитываются независимо от порядка и распределения файлов.
    """
    plan = _pult.artifact_text("PLAN.md")
    assert plan is not None, f"Нет сохранённого PLAN.md: не подтверждена правка {path}"
    appendices, errors = guard.plan_appendices(plan)
    assert not errors, f"Ошибка разбора приложений PLAN.md для {path}: {errors}"
    assert appendices, f"Нет приложений в сохранённом PLAN.md: {path}"
    changed = set()
    for appendix in appendices:
        changed.update(changed_hunk_paths(appendix.diff))
    assert path in changed, f"Нет непустой правки {path} в приложениях сохранённого PLAN.md"
