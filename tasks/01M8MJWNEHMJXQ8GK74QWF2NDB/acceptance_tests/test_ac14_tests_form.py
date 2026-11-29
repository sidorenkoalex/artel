"""AC-14: форма тестов задачи — долгоживущие файлы задачи несут случаи AC-1–AC-13 и AC-15–AC-17 с заявкой мутации, а из существующих тестов изменены только три метода мандата ANSWER-1 и только в объёме раздела SPEC «Правка существующих тестов».

Группа: разовый

Зелёный с рождения: долгоживущие файлы задачи написаны на шаге тестов, а существующие тесты до разработки не тронуты — тест краснеет, когда разработчик правит иные части существующих тестов, чем три метода мандата, переименовывает их или убирает оставляемые утверждения.

Дифф задачи — помощник пульта (`changed_paths`, база `DIFF_BASE`);
прежний текст файла — `git show <база>:<путь>`, нынешний — `git show
HEAD:<путь>` (существующие файлы) или файл рабочей копии (новые
долгоживущие файлы, до чекпоинта ещё не закоммиченные).
"""
import ast
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, DIFF_BASE, TASK_ID, changed_paths  # noqa: E402

LONG_LIVED_PREFIX = f"tests/test_{TASK_ID.lower()}_"
CRITERIA = [n for n in range(1, 18) if n != 14]
SYNC = "tests/test_artifact_ref_sync.py"
PROJECT = "tests/test_01m409ynswacnfknje2x263zsd_project_docs_ref.py"
MANDATE = {
    SYNC: {("KillDocsRefTest", "test_unsynced_ref_refuses_kill_and_keeps_state")},
    PROJECT: {("KillReadsProjectTest", "test_ac7_project_ref_unsynced_refuses_kill"),
              ("ArtelOutcomesKeptTest",
               "test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor")},
}
# Утверждения, которые раздел SPEC «Правка существующих тестов» оставляет:
# (вызов, его первые аргументы).
KEPT_CALLS = {
    "test_unsynced_ref_refuses_kill_and_keeps_state": [
        ("self.assertIn", ["self.ref", "out"]),
        ("self.assertEqual", ["self.local_head()", "head"]),
    ],
    "test_ac7_project_ref_unsynced_refuses_kill": [
        ("self.assertIn", ["self.ref(self.EXT)", "out"]),
        ("self.assertEqual", ["self.project_ref(self.EXT)", "head"]),
    ],
}
KILL_UNSYNCED = "cleanup.KILL_UNSYNCED_JOURNAL_ACTION"


def git_show(rev: str, path: str) -> str | None:
    res = subprocess.run(["git", "-C", str(CODE_ROOT), "show", f"{rev}:{path}"],
                         capture_output=True, text=True, encoding="utf-8")
    return res.stdout if res.returncode == 0 else None


def methods(tree: ast.Module) -> dict:
    """{(класс, метод): узел} методов классов модуля."""
    found = {}
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef):
            for node in cls.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    found[(cls.name, node.name)] = node
    return found


def without(tree: ast.Module, names: set) -> str:
    """`ast.dump` модуля, из классов которого убраны методы `names`."""
    for cls in tree.body:
        if isinstance(cls, ast.ClassDef):
            cls.body = [n for n in cls.body
                        if (cls.name, getattr(n, "name", None)) not in names]
    return ast.dump(tree)


def has_call(node: ast.AST, func: str, first_args: list) -> bool:
    for call in ast.walk(node):
        if (isinstance(call, ast.Call) and ast.unparse(call.func) == func
                and [ast.unparse(a) for a in call.args[:len(first_args)]]
                == first_args):
            return True
    return False


def body_without_docstring(fn) -> list:
    body = list(fn.body)
    if (body and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)):
        body = body[1:]
    return body


def test_ac14_long_lived_files_cover_criteria_with_mutation_claims():
    """Долгоживущие файлы задачи (`tests/test_<id>_*.py`) несут метод `test_ac<n>_…` на каждый AC-1–AC-13 и AC-15–AC-17, и у каждого метода есть «Ловит мутацию: …».

    Ловит мутацию: долгоживущий файл задачи удалён или из него убран
    случай критерия — метода `test_ac<n>_…` нет; у метода снята строка
    «Ловит мутацию».
    """
    files = [p for p in changed_paths()
             if p.startswith(LONG_LIVED_PREFIX) and p.endswith(".py")]
    assert files, f"нет долгоживущих файлов {LONG_LIVED_PREFIX}*.py"
    names, missing_claim = [], []
    for rel in files:
        tree = ast.parse((Path(CODE_ROOT) / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name.startswith("test_")):
                names.append(node.name)
                if "Ловит мутацию:" not in (ast.get_docstring(node) or ""):
                    missing_claim.append(f"{rel}::{node.name}")
    uncovered = [n for n in CRITERIA
                 if not any(name.startswith(f"test_ac{n}_") for name in names)]
    assert uncovered == [], f"нет случаев AC: {uncovered}"
    assert missing_claim == [], f"без «Ловит мутацию»: {missing_claim}"


def test_ac14_existing_tests_changed_only_in_mandated_methods():
    """Из существующих файлов `tests/` изменены только два файла мандата и в них — только три метода мандата, под прежними именами.

    Ловит мутацию: разработчик правит соседний метод (например
    `test_ac7_pult_ref_state_does_not_decide_kill` или
    `MergeGateDocsRefTest`), добавляет метод в файл мандата, трогает иной
    существующий тест или переименовывает мандатный метод.
    """
    if not DIFF_BASE:
        pytest.fail("база диффа задачи не определена при выкладке")
    problems = []
    for rel in changed_paths():
        if not rel.startswith("tests/") or rel.startswith(LONG_LIVED_PREFIX):
            continue
        base = git_show(DIFF_BASE, rel)
        if base is None:
            continue  # новый файл — не существующий тест
        head = git_show("HEAD", rel)
        if rel not in MANDATE:
            problems.append(f"{rel}: изменён существующий файл вне мандата")
            continue
        if head is None:
            problems.append(f"{rel}: файл мандата удалён")
            continue
        names = MANDATE[rel]
        head_tree = ast.parse(head)
        absent = names - set(methods(head_tree))
        if absent:
            problems.append(f"{rel}: нет методов мандата {sorted(absent)}")
        if without(ast.parse(base), names) != without(head_tree, names):
            problems.append(f"{rel}: изменено что-то кроме методов мандата")
    assert problems == [], "\n".join(problems)


@pytest.mark.parametrize("rel,cls,name", [
    (SYNC, "KillDocsRefTest", "test_unsynced_ref_refuses_kill_and_keeps_state"),
    (PROJECT, "KillReadsProjectTest", "test_ac7_project_ref_unsynced_refuses_kill"),
])
def test_ac14_mandated_kill_methods_keep_listed_assertions(rel, cls, name):
    """Методы мандата о `kill` сохраняют имя и утверждения, которые SPEC оставляет: ссылка в выводе, прежняя голова, действие журнала `KILL_UNSYNCED_JOURNAL_ACTION`.

    Ловит мутацию: при переписывании ожидания на закрытие из метода
    выпало `assertIn(<ссылка>, out)`, сверка прежней головы ссылки или
    проверка действия журнала.
    """
    head = git_show("HEAD", rel)
    assert head is not None, f"{rel} не прочитан из HEAD"
    fn = methods(ast.parse(head)).get((cls, name))
    assert fn is not None, f"нет метода {rel}::{cls}::{name}"
    for func, first_args in KEPT_CALLS[name]:
        assert has_call(fn, func, first_args), (
            f"{name}: нет {func}({', '.join(first_args)}, …)")
    assert KILL_UNSYNCED in ast.unparse(fn), f"{name}: нет {KILL_UNSYNCED}"


def test_ac14_ac9_method_unchanged_before_kill():
    """В `test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor` части о `doctor` и гейте мержа — всё до вызова `cleanup.cmd_kill` — не изменены, вызов `kill` в методе есть.

    Ловит мутацию: правка части после `kill` задела утверждения о
    `doctor` (`problems_about`), о `MERGE_UNSYNCED_JOURNAL_ACTION` после
    `fsm.cmd_approve` или о состоянии `merge_gate`.
    """
    key = ("ArtelOutcomesKeptTest",
           "test_ac9_artel_unsynced_ref_refused_by_merge_gate_kill_and_doctor")
    base_text, head_text = git_show(DIFF_BASE, PROJECT), git_show("HEAD", PROJECT)
    assert base_text is not None and head_text is not None, PROJECT
    base_fn = methods(ast.parse(base_text)).get(key)
    head_fn = methods(ast.parse(head_text)).get(key)
    assert base_fn is not None and head_fn is not None, f"нет метода {key}"

    def before_kill(fn) -> list | None:
        body = body_without_docstring(fn)
        for i, stmt in enumerate(body):
            if "cleanup.cmd_kill" in ast.unparse(stmt):
                return [ast.dump(s) for s in body[:i]]
        return None

    base_part, head_part = before_kill(base_fn), before_kill(head_fn)
    assert base_part is not None, "в прежнем методе нет вызова cleanup.cmd_kill"
    assert head_part is not None, "в методе нет вызова cleanup.cmd_kill"
    assert head_part == base_part, "часть метода до cleanup.cmd_kill изменена"
