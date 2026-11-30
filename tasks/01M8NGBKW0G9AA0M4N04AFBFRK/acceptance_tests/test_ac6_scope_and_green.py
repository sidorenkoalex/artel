"""AC-6: оба файла целиком зелёные; дифф `tests/` задачи — только два метода; утверждения и «Ловит мутацию» прежние.

Группа: разовый
Зелёный с рождения: критерий держит границу правки — пустой дифф базы ей удовлетворяет, и оба файла базы обычно зелёные (их нестабильность — предмет AC-1 и AC-3); краснеет правка шире двух методов или с переписанными утверждениями.

Сверка охвата — по синтаксическому дереву: файл кода задачи (рабочая
копия) против того же файла базы задачи (`_pult.DIFF_BASE`).
"""
import ast
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _child import (DIVISION_FILE, DIVISION_METHOD, PYCACHE_FILE,  # noqa: E402
                    PYCACHE_METHOD, base_text, code_root, run_pytest)
from _pult import changed_paths  # noqa: E402

pytestmark = pytest.mark.size("large")

CHANGED = {PYCACHE_FILE: PYCACHE_METHOD, DIVISION_FILE: DIVISION_METHOD}
MUTATION = "Ловит мутацию"
FUNCS = (ast.FunctionDef, ast.AsyncFunctionDef)


def split(tree: ast.Module) -> tuple[dict, list[str]]:
    funcs = {n.name: n for n in tree.body if isinstance(n, FUNCS)}
    rest = [ast.dump(n) for n in tree.body if not isinstance(n, FUNCS)]
    return funcs, rest


def asserts(fn) -> Counter:
    return Counter(ast.dump(n) for n in ast.walk(fn) if isinstance(n, ast.Assert))


def mutation_paragraph(fn) -> str | None:
    doc = ast.get_docstring(fn) or ""
    return doc[doc.index(MUTATION):] if MUTATION in doc else None


def test_ac6_both_files_fully_green(tmp_path):
    """Оба файла целиком, без подмен, дочерним pytest на коде задачи: код выхода 0.

    Ловит мутацию: правка одного метода задела соседний (например,
    `divide_parent` переписан под распаковку четырёх значений) — соседний
    метод файла красный, код выхода не 0.
    """
    code, output, _ = run_pytest(code_root(), [PYCACHE_FILE, DIVISION_FILE],
                                 [], tmp_path, probe=False)
    assert code == 0, output


def test_ac6_diff_touches_only_two_methods():
    """Пути `tests/` диффа задачи — не шире двух файлов; в них от базы изменены только два метода, утверждения и абзацы «Ловит мутацию» прежние.

    Ловит мутацию: правка помощника `divide` или `unique_prefix` (или
    иного метода файла) вместо смены порядка в методе — дамп функции
    отличается от базы; утверждение метода удалено или переписано —
    его нет среди утверждений кода задачи; переписан абзац «Ловит
    мутацию» — текст отличается от базы.
    """
    touched = [p for p in changed_paths() if p.startswith("tests/")]
    assert set(touched) <= set(CHANGED), touched

    for rel, method in CHANGED.items():
        base_funcs, base_rest = split(ast.parse(base_text(rel)))
        head_funcs, head_rest = split(ast.parse(
            (code_root() / rel).read_text(encoding="utf-8")))
        assert head_rest == base_rest, f"{rel}: изменён код вне функций"
        assert sorted(head_funcs) == sorted(base_funcs), rel
        for name, base_fn in base_funcs.items():
            head_fn = head_funcs[name]
            if name != method:
                assert ast.dump(head_fn) == ast.dump(base_fn), f"{rel}::{name}"
                continue
            missing = asserts(base_fn) - asserts(head_fn)
            assert not missing, f"{rel}::{name}: {list(missing)}"
            assert mutation_paragraph(head_fn) == mutation_paragraph(base_fn), (
                f"{rel}::{name}")
