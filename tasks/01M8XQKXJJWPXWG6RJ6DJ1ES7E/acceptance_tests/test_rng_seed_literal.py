"""Зерно фикстуры `rng` закреплено литералом в двух файлах `tests/` задач 01M8W8RH и 01M8W8RT; прочее в файлах не изменилось.

Группа: разовый
Красен до реализации: на базе фикстура `rng` обоих файлов берёт зерно `random.randrange(1 << 30)` — `random_input_findings` даёт находку `<путь>::rng` (AC-1), а строки о закреплённом зерне в конце докстринга модуля нет (AC-2).

Текст головы файла читается из рабочей копии кода (`CODE_ROOT` помощника
пульта), текст коммита d77fa07c — `git show <sha>:<путь>` из неё же, только
чтение. Входы — литералы: два пути `parametrize`. Настоящая база пульта и
сеть не читаются.
"""
import ast
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT  # noqa: E402

from orchestrator import test_lint  # noqa: E402

PATHS = (
    "tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py",
    "tests/test_01m8w8rt0k7wchn46fjc6wqemt_green_rules.py",
)
BASE_SHA = "d77fa07c0aab2ffbe30f7f6fe45c18db1b0572d3"
SEED_LINE = ("Зерно закреплено литералом в фикстуре `rng` (правило А5 "
             "поправки ADR-0033).\n")


def head_text(rel: str) -> str:
    return (Path(CODE_ROOT) / rel).read_text(encoding="utf-8")


def base_text(rel: str) -> str:
    proc = subprocess.run(
        ["git", "-C", CODE_ROOT, "show", f"{BASE_SHA}:{rel}"],
        capture_output=True, text=True, timeout=60, start_new_session=True)
    assert proc.returncode == 0, f"git show {BASE_SHA}:{rel}: {proc.stderr}"
    return proc.stdout


def is_int_literal(node) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, int) \
        and not isinstance(node.value, bool)


def rng_function(tree) -> ast.FunctionDef:
    found = [node for node in tree.body
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
             and node.name == "rng"]
    assert len(found) == 1, f"функций верхнего уровня rng: {len(found)}"
    return found[0]


def body_nodes(func) -> list:
    return [node for stmt in func.body for node in ast.walk(stmt)]


def rng_problems(source: str, rel: str) -> list:
    """Расхождения текста файла с AC-1; пустой список — критерий выполнен."""
    problems = []
    findings = test_lint.random_input_findings(source, rel, None)
    if f"{rel}::rng" in findings:
        problems.append(f"находка правила: {findings[f'{rel}::rng']}")
    nodes = body_nodes(rng_function(ast.parse(source)))
    random_calls = [
        node for node in nodes
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "random"]
    if len(random_calls) != 1:
        problems.append("вызовов функций модуля random в теле rng: "
                        f"{[ast.unparse(c) for c in random_calls]}")
        return problems
    call = random_calls[0]
    if not (call.func.attr == "Random" and len(call.args) == 1
            and not call.keywords and is_int_literal(call.args[0])):
        problems.append(f"не random.Random(<литерал int>): {ast.unparse(call)}")
        return problems
    seed = call.args[0].value
    reseeds = [ast.unparse(node) for node in nodes
               if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute)
               and node.func.attr == "seed"]
    if reseeds:
        problems.append(f"пересев в теле rng: {reseeds}")
    seed_values = [
        node.value for node in nodes if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Attribute) and t.attr == "seed_value"
                and isinstance(t.value, ast.Name) for t in node.targets)]
    if not seed_values:
        problems.append("присваивания <имя>.seed_value в теле rng нет")
    for value in seed_values:
        if not (is_int_literal(value) and value.value == seed):
            problems.append(f"seed_value = {ast.unparse(value)}, "
                            f"а random.Random({seed})")
    prints = [node for node in nodes if isinstance(node, ast.Call)
              and isinstance(node.func, ast.Name) and node.func.id == "print"]

    def shows_seed(call_node) -> bool:
        for arg in (*call_node.args, *call_node.keywords):
            for sub in ast.walk(arg):
                if is_int_literal(sub) and sub.value == seed:
                    return True
                if isinstance(sub, ast.Attribute) and sub.attr == "seed_value" \
                        and isinstance(sub.ctx, ast.Load):
                    return True
        return False

    if not any(shows_seed(p) for p in prints):
        problems.append("print зерна в теле rng нет")
    return problems


def rest_problems(head: str, base: str) -> list:
    """Расхождения головы с текстом коммита d77fa07c по AC-2."""
    problems = []

    def rest(tree) -> list:
        body = list(tree.body)
        if body and isinstance(body[0], ast.Expr) and \
                isinstance(body[0].value, ast.Constant) and \
                isinstance(body[0].value.value, str):
            body = body[1:]
        return [ast.dump(node) for node in body
                if not (isinstance(node, (ast.FunctionDef,
                                          ast.AsyncFunctionDef))
                        and node.name == "rng")]

    head_tree, base_tree = ast.parse(head), ast.parse(base)
    head_rest, base_rest = rest(head_tree), rest(base_tree)
    if head_rest != base_rest:
        problems.append(f"узлы верхнего уровня кроме rng и докстринга "
                        f"разошлись: {len(head_rest)} против {len(base_rest)}, "
                        f"первое расхождение — № "
                        f"{next((i for i, (a, b) in enumerate(zip(head_rest, base_rest)) if a != b), min(len(head_rest), len(base_rest)))}")
    head_doc = ast.get_docstring(head_tree, clean=False) or ""
    base_doc = ast.get_docstring(base_tree, clean=False) or ""
    if not head_doc.endswith(SEED_LINE):
        problems.append(f"докстринг модуля не оканчивается строкой "
                        f"{SEED_LINE!r}: хвост {head_doc[-120:]!r}")
    elif head_doc[:-len(SEED_LINE)] != base_doc:
        problems.append("докстринг модуля без последней строки не равен "
                        "докстрингу коммита d77fa07c")
    return problems


@pytest.mark.parametrize("rel", PATHS)
def test_ac1_rng_seed_is_literal(rel):
    """Фикстура `rng` файла строит генератор от литерала и печатает его.

    Правило `random_input_findings` без базы не даёт находки `<путь>::rng`;
    в теле `rng` ровно один вызов модуля `random` — `random.Random(<int>)`,
    пересева `.seed(...)` нет, `seed_value` равен тому же литералу, `print`
    показывает литерал либо `seed_value`.
    Ловит мутацию: фикстура по-прежнему зовёт `random.randrange` (находка
    правила и два вызова модуля `random`), зерно передано именем
    (`random.Random(seed)`), `generator.seed(time.time_ns())` после
    литерального конструктора, `seed_value = 0` при `random.Random(4242)`,
    удалён `print` зерна — в каждом случае список расхождений не пуст.
    """
    problems = rng_problems(head_text(rel), rel)
    assert not problems, f"{rel}: {problems}"


@pytest.mark.parametrize("rel", PATHS)
def test_ac2_rest_unchanged_and_docstring_line(rel):
    """Кроме `rng` и докстринга модуль равен коммиту d77fa07c; докстринг дописан одной строкой.

    Узлы верхнего уровня, кроме функции `rng` и докстринга, совпадают по
    `ast.dump` без номеров строк с файлом коммита d77fa07c; сырой докстринг
    оканчивается строкой о закреплённом зерне с переводом строки и без неё
    равен докстрингу коммита.
    Ловит мутацию: изменено утверждение или имя теста, правлен `parametrize`,
    удалён тест (дампы узлов разошлись); изменён иной текст докстринга либо
    строка о закреплённом зерне не дописана (проверка докстринга падает).
    """
    problems = rest_problems(head_text(rel), base_text(rel))
    assert not problems, f"{rel}: {problems}"
