"""Дочерний прогон pytest в рабочей копии кода с плагином `_probe_plugin`
и разбор синтаксических деревьев файлов `tests/` (общий код AC-17, AC-21,
AC-22).

Дочерний процесс — в своей группе процессов с пределом времени; по пределу
снимается вся группа. Текст базы файла — `git show <база диффа>:<путь>`
рабочей копии кода (база — `DIFF_BASE` помощника пульта), голова — файл
рабочей копии.
"""
import ast
import glob
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from _pult import CODE_ROOT, DIFF_BASE  # noqa: E402

# Зерно стенда `DocsSandbox`, при котором `test_ac2_…` строит планку с
# `manual >= 1` (сам прогон удостоверяет это по записи `plank_text`).
CLOSING_SEED = 8


class Run:
    def __init__(self, returncode, output, outcomes, calls, plank):
        self.returncode = returncode
        self.output = output
        self.outcomes = outcomes
        self.calls = calls
        self.plank = plank

    def tail(self, limit: int = 6000) -> str:
        return self.output[-limit:]


def run_pytest(nodes, *, seed: int | None = None, limit: int = 250,
               shards: int = 1) -> Run:
    """Прогон узлов `nodes` pytest-ом в `CODE_ROOT` с плагином планки.

    `shards` — число одновременных процессов pytest; узлы раздаются им по
    кругу (явные узлы, не xdist: сторож роли отказывает воркеру без
    аргументов как полному прогону). Процессы идут одновременно; ожидание
    каждого ограничено `limit`, по пределу снимается его группа."""
    tmp = tempfile.mkdtemp(prefix="artel-probe-")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in (str(HERE), env.get("PYTHONPATH", "")) if p)
    env["ARTEL_PROBE_OUT"] = os.path.join(tmp, "probe")
    env.pop("ARTEL_PROBE_SEED", None)
    if seed is not None:
        env["ARTEL_PROBE_SEED"] = str(seed)
    nodes = list(nodes)
    groups = [nodes[i::shards] for i in range(shards) if nodes[i::shards]]
    procs = []
    for group in groups:
        cmd = [sys.executable, "-m", "pytest", *group, "-p", "no:cacheprovider",
               "-p", "timeout", "-o", "timeout=200", "-p", "_probe_plugin",
               "-q", "-rfE"]
        procs.append(subprocess.Popen(
            cmd, cwd=str(CODE_ROOT), env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, start_new_session=True))
    outputs, returncode = [], 0
    for proc in procs:
        try:
            output, _ = proc.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            output, _ = proc.communicate()
            output = f"{output}\n[предел времени {limit} с истёк]"
        outputs.append(output)
        returncode = returncode or proc.returncode
    output = "\n".join(outputs)
    outcomes, calls, plank = {}, [], []
    for path in sorted(glob.glob(os.path.join(tmp, "probe.*.json"))):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        for node, outcome in data["outcomes"].items():
            if outcomes.get(node) != "failed":
                outcomes[node] = outcome
        calls += data["calls"]
        plank += data["plank"]
    return Run(returncode, output, outcomes, calls, plank)


def base_text(path: str) -> str | None:
    """Текст файла `path` на базе диффа задачи; `None` — файла там нет."""
    res = subprocess.run(["git", "-C", str(CODE_ROOT), "show",
                          f"{DIFF_BASE}:{path}"],
                         capture_output=True, text=True, timeout=60)
    return res.stdout if res.returncode == 0 else None


def head_text(path: str) -> str | None:
    target = Path(CODE_ROOT) / path
    return target.read_text(encoding="utf-8") if target.is_file() else None


def find_class(tree: ast.Module, name: str) -> ast.ClassDef | None:
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == name:
            return node
    return None


def find_function(tree: ast.Module, cls: str | None, name: str):
    """(узел функции, классы от класса узла к классу определения) —
    метод ищется в классе узла и в его базах того же модуля."""
    if cls is None:
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                    and node.name == name:
                return node, []
        return None, []
    chain, pending, seen = [], [cls], set()
    while pending:
        current = pending.pop(0)
        if current in seen:
            continue
        seen.add(current)
        klass = find_class(tree, current)
        if klass is None:
            continue
        chain.append(klass)
        for node in klass.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                    and node.name == name:
                return node, chain
        pending += [b.id for b in klass.bases if isinstance(b, ast.Name)]
    return None, chain


def dotted(node) -> str:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def is_assertion(node) -> bool:
    if isinstance(node, ast.Assert):
        return True
    if isinstance(node, ast.Call):
        name = dotted(node.func).rsplit(".", 1)[-1]
        return name.startswith("assert")
    return False


def assertions(func) -> list[str]:
    """`ast.dump` утверждений функции (операторы `assert`, вызовы
    `assert*`) по порядку обхода, без номеров строк."""
    return [ast.dump(n) for n in ast.walk(func) if is_assertion(n)]


def _mentions_approve(call: ast.Call) -> bool:
    name = dotted(call.func)
    last = name.rsplit(".", 1)[-1]
    if last in ("cmd_approve", "approve"):
        return True
    for sub in ast.walk(call):
        if isinstance(sub, ast.Constant) and sub.value == "approve":
            return True
    return False


def approve_calls(func) -> list[str]:
    """`ast.dump` вызовов `approve` функции: `fsm.cmd_approve`, помощник
    `approve` песочницы и вызовы с литералом `"approve"` в аргументах
    (argv диспетчера `artel.main`)."""
    found = []
    for node in ast.walk(func):
        if isinstance(node, ast.Call) and _mentions_approve(node):
            found.append(ast.dump(node))
    return found


SKIP_NAMES = ("skip", "skipif", "xfail", "skipIf", "skipUnless",
              "expectedFailure")


def skip_marks(nodes) -> list[str]:
    """`ast.dump` декораторов пропуска узлов `nodes` и вызовов пропуска в их
    телах (`pytest.skip`, `self.skipTest`, `unittest.skip*`)."""
    found = []
    for node in nodes:
        for deco in getattr(node, "decorator_list", []):
            target = deco.func if isinstance(deco, ast.Call) else deco
            if dotted(target).rsplit(".", 1)[-1] in SKIP_NAMES:
                found.append(ast.dump(deco))
    return found


def body_skips(func) -> list[str]:
    found = []
    for node in ast.walk(func):
        if isinstance(node, ast.Call):
            last = dotted(node.func).rsplit(".", 1)[-1]
            if last in ("skip", "skipTest", "xfail"):
                found.append(ast.dump(node))
    return found


def patches_approve_refuses(deco) -> bool:
    """Декоратор — подмена `manual_check.approve_refuses`
    (`mock.patch.object(<…manual_check>, "approve_refuses", …)` либо
    `mock.patch("…manual_check.approve_refuses", …)`)."""
    if not isinstance(deco, ast.Call):
        return False
    name = dotted(deco.func)
    args = deco.args
    if name.endswith("patch.object") and len(args) >= 2:
        return isinstance(args[1], ast.Constant) and args[1].value == "approve_refuses"
    if name.endswith("patch") and args:
        return (isinstance(args[0], ast.Constant) and isinstance(args[0].value, str)
                and args[0].value.endswith("manual_check.approve_refuses"))
    return False


def mentions_name(node, name: str) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str) \
                and name in sub.value:
            return True
        if isinstance(sub, ast.Attribute) and sub.attr == name:
            return True
        if isinstance(sub, ast.Name) and sub.id == name:
            return True
    return False


def iter_test_functions(tree: ast.Module):
    """(«Класс::функция» либо «функция», узел) тестовых функций модуля."""
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and node.name.startswith("test"):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                        and sub.name.startswith("test"):
                    yield f"{node.name}::{sub.name}", sub
