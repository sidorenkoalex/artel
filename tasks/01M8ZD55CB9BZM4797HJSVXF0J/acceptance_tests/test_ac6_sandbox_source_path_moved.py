"""AC-6: `test_sandbox_source_path` перенесена в tests/test_test_lint.py без изменения утверждений и вариантов.

Группа: разовый
Красен до реализации: на базе файл tests/test_size_marks_sources.py ещё есть (удаляет его шаг in_dev) — первое утверждение падает AssertionError.

Предмет — текст файлов `tests/` рабочей копии (ADR-0033 пп.11, 13).
Исходная функция — литерал, снятый с базы d5052404
(`tests/test_size_marks_sources.py:67–83`). Сверка — `ast.dump`
декоратора и тела без докстринга.
Провалидировано стабом: временная копия рабочей копии с перенесённой
функцией и удалённым файлом (вне репозитория) — тест зелёный.
"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT  # noqa: E402

TESTS = Path(CODE_ROOT) / "tests"

ORIGINAL = '''
@pytest.mark.parametrize("rel, expected", [
    ("tests/sandbox.py", True),
    ("tests/outcome_gate_sandbox.py", True),
    ("tests/sandbox_helpers.py", False),
    ("tests/test_sandbox.py", True),
    ("tests/sub/sandbox.py", False),
    ("orchestrator/sandbox.py", False),
])
def test_sandbox_source_path(rel, expected):
    """Путь модуля песочниц — `tests/sandbox.py` и `tests/*_sandbox.py` без подкаталогов.

    Сценарий: каждый путь перечня сверяется `is_sandbox_source_path`.

    Ловит мутацию: шаблон пути принимает подкаталог `tests/`, иной корень
    или имя, лишь начинающееся с `sandbox`.
    """
    assert test_lint.is_sandbox_source_path(rel) is expected
'''

NAME = "test_sandbox_source_path"


def body_without_docstring(func: ast.FunctionDef) -> list:
    body = list(func.body)
    if (body and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)):
        body = body[1:]
    return body


def dump(nodes: list) -> list:
    return [ast.dump(node) for node in nodes]


def test_ac6_sandbox_source_path_moved_unchanged():
    """Файла tests/test_size_marks_sources.py нет, в tests/test_test_lint.py ровно одна такая функция с исходными декоратором и телом и строкой группы.

    Сценарий: проверяется отсутствие исходного файла в рабочей копии;
    `tests/test_test_lint.py` разбирается `ast`; среди функций верхнего
    уровня ищется `test_sandbox_source_path`; её `decorator_list`
    (имена параметров и шесть вариантов по порядку) и тело без докстринга
    сверяются по `ast.dump` с литералом исходной функции базы; докстринг
    несёт строку «Группа: долгоживущий».

    Ловит мутацию: переносимая функция изменила утверждения или варианты
    (вариант убран, переставлен или `expected` перевёрнут; `is` заменено
    на `==`); функция дописана дважды или вложена в класс; исходный файл
    не удалён; строка группы не добавлена.
    """
    assert not (TESTS / "test_size_marks_sources.py").exists(), \
        "tests/test_size_marks_sources.py ещё есть"
    tree = ast.parse((TESTS / "test_test_lint.py").read_text(encoding="utf-8"))
    found = [node for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name == NAME]
    assert len(found) == 1, f"функций {NAME} верхнего уровня: {len(found)}"
    moved = found[0]
    original = ast.parse(ORIGINAL).body[0]
    assert dump(moved.decorator_list) == dump(original.decorator_list), \
        "декоратор parametrize изменён"
    assert dump(body_without_docstring(moved)) == \
        dump(body_without_docstring(original)), "тело функции изменено"
    assert dump(moved.args.args) == dump(original.args.args), \
        "параметры функции изменены"
    doc = ast.get_docstring(moved) or ""
    assert "Группа: долгоживущий" in doc.splitlines(), \
        f"нет строки группы в докстринге: {doc!r}"
