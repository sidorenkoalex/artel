"""Дифф ветки не трогает запрещённые файлы, файл тестов модуля — только дописан, функции ТА1а — прежние (AC-10).

Группа: разовый
Красен до реализации: функции scenario_limit.scenario_gate ещё нет — первое утверждение каждого теста (hasattr) падает провалом проверки.

Дифф задачи — помощником пульта `_pult.py` (`changed_paths`, база
`DIFF_BASE` — точка расхождения с `origin`); тексты стороны базы и головы
— `git show <ревизия>:<путь>` в рабочей копии `CODE_ROOT` с пределом
времени.
"""
import ast
import difflib
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator.advance_gates import scenario_limit  # noqa: E402
from _pult import CODE_ROOT, DIFF_BASE, changed_paths  # noqa: E402

FORBIDDEN = ("scripts/guard.py", "orchestrator/targets.py",
             "orchestrator/test_lint.py",
             "orchestrator/advance_gates/test_form.py",
             "orchestrator/advance_gates/test_integrity.py",
             "orchestrator/advance_gates/tests_writing.py")
TESTS_MODULE = "tests/test_scenario_limit.py"
SOURCE_MODULE = "orchestrator/advance_gates/scenario_limit.py"
PARSE_ITEMS = "_parse_items"
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)


def revision_text(revision: str, rel: str) -> str:
    """Текст `rel` ревизии `revision` рабочей копии кода."""
    res = subprocess.run(["git", "-C", CODE_ROOT, "show", f"{revision}:{rel}"],
                         capture_output=True, text=True, timeout=60,
                         start_new_session=True)
    assert res.returncode == 0, f"{revision}:{rel}: {res.stderr}"
    return res.stdout


def test_ac10_forbidden_files_and_tests_scope():
    """Запрещённые файлы не в диффе, из `tests/` в нём только `tests/test_scenario_limit.py`.

    Ловит мутацию: правка `scripts/guard.py`, `orchestrator/targets.py`,
    `test_lint.py`, `test_form.py`, `test_integrity.py`, `tests_writing.py`
    либо иного файла `tests/` — путь появляется в диффе задачи.
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    paths = changed_paths()
    for rel in FORBIDDEN:
        assert rel not in paths, rel
    touched = {p for p in paths if p.startswith("tests/")}
    assert touched <= {TESTS_MODULE}, sorted(touched)


def test_ac10_tests_module_only_gains_test_functions():
    """В `tests/test_scenario_limit.py` головы — все узлы уровня модуля базы без изменений, добавлены только тестовые функции.

    Сравнение по дереву разбора: из узлов головы убираются функции
    `test_*`, которых нет в базе; остаток равен узлам базы по порядку.

    Ловит мутацию: правка кода уровня модуля, импортов или функции ТА1а в
    файле тестов — остаток головы расходится с базой.
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    base = ast.parse(revision_text(DIFF_BASE, TESTS_MODULE))
    head = ast.parse(revision_text("HEAD", TESTS_MODULE))
    base_names = {node.name for node in base.body
                  if isinstance(node, DEFINITIONS)}
    rest = [node for node in head.body
            if not (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name.startswith("test_")
                    and node.name not in base_names)]
    assert [ast.dump(node) for node in rest] == [
        ast.dump(node) for node in base.body]


def test_ac10_ta1a_functions_unchanged_except_number_line():
    """Функции и классы ТА1а модуля `scenario_limit` прежние; в `_parse_items` изменены только строки, вычисляющие `number` из `token`.

    Определения базы сверяются по дереву разбора с одноимёнными в голове
    (кроме `_parse_items`). У `_parse_items` — построчное сравнение
    текста: не больше одного изменённого участка, на стороне базы — только
    строка `number = … token …`, на стороне головы — строки, называющие
    `number` либо `token`, и комментарии.

    Ловит мутацию: правка любой иной функции ТА1а либо иной строки
    `_parse_items` (условие предела, текст ошибки) сверх места
    требования 10.
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    base_text = revision_text(DIFF_BASE, SOURCE_MODULE)
    head_text = revision_text("HEAD", SOURCE_MODULE)
    base = {node.name: node for node in ast.parse(base_text).body
            if isinstance(node, DEFINITIONS)}
    head = {node.name: node for node in ast.parse(head_text).body
            if isinstance(node, DEFINITIONS)}
    for name, node in base.items():
        assert name in head, name
        if name != PARSE_ITEMS:
            assert ast.dump(node) == ast.dump(head[name]), name

    base_lines = ast.get_source_segment(base_text, base[PARSE_ITEMS]).splitlines()
    head_lines = ast.get_source_segment(head_text, head[PARSE_ITEMS]).splitlines()
    changes = [op for op in difflib.SequenceMatcher(
        a=base_lines, b=head_lines, autojunk=False).get_opcodes()
        if op[0] != "equal"]
    assert len(changes) <= 1, changes
    for _tag, i1, i2, j1, j2 in changes:
        for line in base_lines[i1:i2]:
            assert "number" in line and "token" in line, line
        for line in head_lines[j1:j2]:
            text = line.strip()
            assert (not text or text.startswith("#") or "number" in text
                    or "token" in text), line
