"""Свидетельство готового изменения и совместимость его состава.

Группа: разовый
Красен до реализации: PLAN разработчика и реализация explain ещё отсутствуют; это факт готового изменения, не требование красноты базы.

Содержательную оценку доказательств PLAN выполняет ревьювер по AC-3.
Тест проверяет наличие названных адресов, вызов D4, импорты, чтение
обоих видов записи и разрешённый состав правок тестов по диффу задачи.
"""
import ast
import contextlib
import io
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import artifact_text, branch_diff, CODE_ROOT


def test_ac3_change_evidence(initialized_tmp_root):
    """Готовый PLAN сопровождается воспроизводимыми проверками совместимости.

    Ловит мутацию: обход публичного D4 не вызывает зависимость; импорт
    report при загрузке rounds виден в чистом процессе; старый detail
    перестаёт удерживать однократность; дифф меняет старую фикстуру или
    добавляет третье тело вместо двух разрешённых.
    """
    from orchestrator import config, report, rounds, store

    plan = artifact_text("PLAN.md")
    assert plan is not None, "нет свидетельства разработчика в PLAN.md"
    for name in ["spec_decision_labels", "test_ac1_return_explanation_snapshot",
                 "test_ac2_rounds_explanation_precedes_next_role"]:
        assert name in plan, f"PLAN не называет {name}"
    assert "orchestrator/rounds.py" in plan, "нет адреса изменения"
    assert callable(getattr(rounds, "explain", None)), "нет поверхности explain"
    # Каждая новая строка тестов принадлежит разрешённому телу; удалений
    # старых строк нет. Изменения производственного кода оценивает ревью.
    allowed = {
        "tests/test_rounds.py": "test_ac1_return_explanation_snapshot",
        "tests/test_auto.py": "test_ac2_rounds_explanation_precedes_next_role",
    }
    added = {path: [] for path in allowed}
    current = None
    line_number = 0
    for line in branch_diff().splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("@@"):
            match = re.search(r"\+(\d+)(?:,\d+)? @@", line)
            assert match, line
            line_number = int(match[1])
        elif line.startswith("+") and not line.startswith("+++"):
            if current in allowed and line[1:].strip():
                added[current].append(line_number)
            elif current and current.startswith("tests/"):
                assert current in allowed, f"новая проверка вне двух тел: {current}"
            line_number += 1
        elif line.startswith("-") and not line.startswith("---"):
            assert not (current and current.startswith("tests/")), "изменён старый код тестов"
        elif line.startswith(" "):
            line_number += 1
    for path, name in allowed.items():
        tree = ast.parse((Path(CODE_ROOT) / path).read_text(encoding="utf-8"))
        definitions = [node for node in ast.walk(tree)
                       if isinstance(node, ast.FunctionDef) and node.name == name]
        assert len(definitions) == 1
        node = definitions[0]
        first = min([node.lineno] + [d.lineno for d in node.decorator_list])
        assert added[path], f"в диффе нет нового тела {path}::{name}"
        assert all(first <= n <= node.end_lineno for n in added[path])

    # Чистый процесс проверяет обе последовательности без БД/моделей/сети.
    for source in [
        "import sys; import orchestrator.rounds; assert 'orchestrator.report' not in sys.modules; import orchestrator.report",
        "import orchestrator.report; import orchestrator.rounds",
    ]:
        process = subprocess.Popen([sys.executable, "-c", source], cwd=CODE_ROOT,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                   text=True, start_new_session=True)
        try:
            stdout, stderr = process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            raise AssertionError("проверка импортов зависла") from None
        assert process.returncode == 0, stdout + stderr

    decision = ("# Решение Оператора на гейте SPEC\n\n## Решения\n"
                "\n### Решение 1\nТекст: проза [spec:scope] проверка\n"
                "Утверждения о коде и поведении: нет\n"
                "Чем проверяется: AC-3; временный дублёр\n"
                "Существующие тесты: нет\nПрежние решения: первое решение\n"
                "Зоны: выполнимо в зонах SPEC\n")
    row = dict(id=51, task_id="R031", actor="operator",
               action="state -> spec_writing", detail="возврат из spec_gate: " + decision)
    with mock.patch.object(report, "spec_decision_labels", wraps=report.spec_decision_labels) as d4:
        explanation = rounds.explain("R031", [row], 51)
    assert d4.called, "публичный разбор D4 не использован"
    assert "spec/scope" not in explanation
    conn = store.db()
    for task, suffix in [("R031", ""), ("R032", "\n" + explanation)]:
        store.insert_task(conn, task, "Совместимость", "spec_gate",
                          f"task/{task.lower()}-compat", config.DEFAULT_TARGET, 25.0)
        for _ in range(config.ROUNDS_ALERT_SPEC_AUDITS):
            store.journal(conn, task, "fsm", "state -> spec_audit", "")
        snapshot = store.task_steps(conn, task)
        original = rounds.alert_text(task, rounds.count(snapshot, 0))
        store.journal(conn, task, "fsm", "круги до кода: оповещение", original + suffix)
        before = [dict(r) for r in store.task_steps(conn, task)]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            assert rounds.raise_once(conn, task) is False
        assert output.getvalue() == ""
        assert [dict(r) for r in store.task_steps(conn, task)] == before
