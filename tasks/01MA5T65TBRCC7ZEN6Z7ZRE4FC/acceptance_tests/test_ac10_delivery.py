"""Разовая проверка состава сохранённой документной поставки.

Группа: разовый
Красен до реализации: в сохранённых источниках ещё нет правки регламента и приложения PLAN для трёх защищённых документов; assert называет недостающие пути.

Смысл документов проверяется по ручному эталону markers.py (AC-1–AC-9,
AC-11). Здесь проверяется только наличие изменённых строк. Применимость
приложения и доказательство итогового дерева относятся к AC-11.
"""

import re
import sys
from pathlib import Path

import pytest

from scripts import guard

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _pult


DIRECT = "docs/operator-gates.md"
PROTECTED = (
    "skills/spec-authoring.md",
    "templates/SPEC.md",
    "skills/spec-audit.md",
)


def changed_line_paths(diff):
    """Пути с добавлением/удалением строки внутри полного unified-хунка.

    Заголовки, упоминания и контекст не являются изменением. Счётчики
    хунка не дают принять плюс в произвольном тексте после его конца.
    """
    changed = set()
    chunks = re.split(r"(?m)^diff --git ", diff)[1:]
    for chunk in chunks:
        lines = chunk.splitlines()
        header = re.fullmatch(r"a/(\S+) b/(\S+)", lines[0])
        if not header or header[1] != header[2]:
            continue
        path = header[1]
        if f"--- a/{path}" not in lines or f"+++ b/{path}" not in lines:
            continue
        index = 1
        while index < len(lines):
            hunk = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", lines[index])
            index += 1
            if not hunk:
                continue
            old_left = int(hunk[2]) if hunk[2] is not None else 1
            new_left = int(hunk[4]) if hunk[4] is not None else 1
            edited = False
            while index < len(lines) and (old_left or new_left):
                line = lines[index]
                if line.startswith("\\ No newline at end of file"):
                    index += 1
                    continue
                if line.startswith(" "):
                    old_left -= 1
                    new_left -= 1
                elif line.startswith("-"):
                    old_left -= 1
                    edited = True
                elif line.startswith("+"):
                    new_left -= 1
                    edited = True
                else:
                    break
                index += 1
                if old_left < 0 or new_left < 0:
                    break
            if edited and old_left == 0 and new_left == 0:
                changed.add(path)
    return changed


def assert_delivery(direct_diff, plan):
    """Сверяет две части по разным источникам и перечисляет пропуски."""
    appendices, errors = guard.plan_appendices(plan or "")
    protected_changes = set()
    for appendix in appendices:
        protected_changes.update(changed_line_paths(appendix.diff))
    missing = []
    if DIRECT not in changed_line_paths(direct_diff):
        missing.append(DIRECT)
    missing.extend(path for path in PROTECTED if path not in protected_changes)
    assert not missing, "Нет изменения строк: " + ", ".join(missing)
    assert not errors, "Приложение PLAN не разобрано: " + "; ".join(errors)


def sample_diff(path, kind="replace"):
    """Синтетические входы различают строки изменения и оформление."""
    header = f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"
    bodies = {
        "replace": "@@ -1 +1 @@\n-Прежнее правило\n+Согласованное правило\n",
        "add": "@@ -1,0 +2 @@\n+Согласованное правило\n",
        "delete": "@@ -2 +1,0 @@\n-Прежнее правило\n",
        "absent": "",
        "mention": f"Документ {path} будет изменён.\n",
        "header": header,
        "context": header + "@@ -1 +1 @@\n Прежнее правило\n",
    }
    return header + bodies[kind] if kind in ("replace", "add", "delete") else bodies[kind]


def sample_plan(patches):
    """Один многофайловый блок в действующем формате приложения PLAN."""
    return "# PLAN\n\n## Приложение: согласование документов\n\n```diff\n" + "".join(patches) + "```\n"


def test_ac10_saved_delivery_requires_changed_lines_for_every_path():
    """Полный комплект принят, каждое неполное сочетание различимо отвергнуто.

    Сначала синтетические входы проверяют чувствительность той же проверки:
    удаление, упоминание, голый заголовок и контекст вместо изменения каждого
    пути. Затем без подмен читаются сохранённые источники поставки.
    Ловит мутацию: поставка пропустила изменение одного из четырёх документов
    либо оставила лишь его упоминание — проверка состава отказывает с путём.
    """
    for kind in ("replace", "add", "delete"):
        assert_delivery(sample_diff(DIRECT, kind), sample_plan([
            sample_diff(path, kind) for path in PROTECTED
        ]))

    for omitted in (DIRECT, *PROTECTED):
        for kind in ("absent", "mention", "header", "context"):
            direct = sample_diff(DIRECT, kind if omitted == DIRECT else "replace")
            plan = sample_plan([
                sample_diff(path, kind if omitted == path else "replace")
                for path in PROTECTED
            ])
            with pytest.raises(AssertionError) as refusal:
                assert_delivery(direct, plan)
            assert str(refusal.value).splitlines()[0] == "Нет изменения строк: " + omitted

    with pytest.raises(AssertionError) as refusal:
        assert_delivery("", None)
    for path in (DIRECT, *PROTECTED):
        assert path in str(refusal.value)

    # Правка защищённых файлов в прямом диффе не заменяет приложение;
    # упоминание регламента внутри PLAN не заменяет закоммиченную правку.
    with pytest.raises(AssertionError) as refusal:
        assert_delivery("".join(sample_diff(p) for p in (DIRECT, *PROTECTED)), None)
    for path in PROTECTED:
        assert path in str(refusal.value)

    # Эти вызовы остаются настоящими при штатном прогоне планки.
    assert_delivery(_pult.branch_diff(), _pult.artifact_text("PLAN.md"))
