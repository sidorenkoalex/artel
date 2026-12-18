"""Факт согласованной замены трёх прежних эталонов и сохранения их строгости.

Группа: разовый
Красен до реализации: четыре исходных выражения трёх эталонов ещё требуют старую инструкцию; PLAN с результатами реализации отсутствует.
"""
import ast
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _baseline import SKELETONS, UNCHANGED, OLD_EXPRESSIONS
from _expected import artel_point
from _pult import CODE_ROOT, artifact_text, branch_diff, changed_paths
from _structure import P, H, A, R, L, expectation_nodes, skeleton_digest, string_value
from _targeted import run_targeted_checks


def test_ac4_three_independent_expectations_preserve_all_other_checks():
    """Меняются только согласованные выражения, прежние проверки исполняются.

    Для каждого из двух фиксированных ID вычисляются независимые строки
    P/H/A и сравниваются с полным эталоном SPEC. В P сохранено разделение
    вокруг пути документов и граница следующего пункта. Снимок AST базы
    маскирует только четыре разрешённых выражения: виды/число утверждений,
    генерация, внешние/developer/пустые варианты и все остальные помощники
    остаются неизменными. Старые выражения отдельно подтверждают конфликт.
    PLAN читается из ссылки документов; содержательную полноту письменного
    доказательства до/после сверяет ревьювер, тест сам воспроизводит конфликт
    и целевые прогоны и требует наличия непустого PLAN.

    Ловит мутацию: полное ожидание заменено словом «модуль» или вызовом
    реализации; удалена проверка хвоста, developer либо внешний вариант;
    сокращена генерация — сравнение строк или сигнатуры AST проваливается.
    """
    root = Path(CODE_ROOT)
    for path in (P, H, A):
        source = (root / path).read_text()
        nodes = expectation_nodes(ast.parse(source), path)
        for task_id in ("01MA4F0ZB0YPHW1PJ20HWF5V7E", "01M8W0W7ZGMHS3BRE00MXV9YXB"):
            values = dict(task_id=task_id, prefix=f"tests/test_{task_id.lower()}_",
                          directory="tests", TASKS_DIR="tasks", task_ref=f"tasks/{task_id}")
            expected = artel_point(task_id)
            if path == P:
                before, sep, after = expected.partition(f"tasks/{task_id}/ ")
                assert sep, "в эталоне утрачен путь документов"
                wanted = [before, after + "3) "]
            else:
                wanted = [expected]
            actual = [string_value(n, values) for n in nodes]
            assert actual == wanted, f"{path}: требуется полный независимый эталон"
            old = [string_value(ast.parse(expr, mode="eval").body, values)
                   for expr in OLD_EXPRESSIONS[path]]
            assert all(fragment not in expected + "3) " for fragment in old), (
                f"{path}: исходный конфликт не подтверждён")
        assert skeleton_digest(source, path) == SKELETONS[path], (
            f"{path}: изменён код вне согласованных выражений эталона")
    changed = set(changed_paths())
    assert {P, H, A} <= changed, "три замены ещё не записаны в дифф задачи"
    diff = branch_diff()
    for path in (P, H, A):
        assert f"diff --git a/{path} b/{path}" in diff
    for path in (R, L):
        assert path not in changed, f"read-only файл изменён: {path}"
        assert hashlib.sha256((root / path).read_bytes()).hexdigest() == UNCHANGED[path]
    plan = artifact_text("PLAN.md")
    assert plan and plan.strip(), "нет PLAN с доказательствами конфликтов и прогонов"
    code, output = run_targeted_checks(root)
    assert code == 0, output
    assert "passed" in output and "failed" not in output, output
