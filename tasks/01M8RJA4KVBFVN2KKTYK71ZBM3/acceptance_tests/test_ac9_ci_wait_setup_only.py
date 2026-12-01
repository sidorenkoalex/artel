"""AC-9: тесты требования 6 зелёные вместе с новой проверкой, их дифф против
базы — только разрешённые мандатом места.

Группа: разовый
Красен до реализации: ветка ещё не добавила подмену `(fsm_merge_gate, "_test_form_diff_gate", False)` в перечень подмен `test_fresh_flag_reaches_appendix_suite_through_cycle` — сверка диффа `tests/test_full_suite_reuse.py` не находит её; остальные проверки (зелёные прогоны, тела методов как в базе) зелёны и до кода.

Тексты сторон: голова — файл рабочей копии кода, база — `git show
<DIFF_BASE>:<путь>` (база сравнения из помощника пульта). Сверка — по
дереву разбора (`ast.dump`), не по строкам: перенос строк и отступы
разработчика не меняют вердикт, меняет только смысл. Прогон — дочерний
`python3 -m pytest` в рабочей копии (помощник `_run.py`).

Провалидировано временной правкой рабочей копии (не закоммичена,
откатана): подмена добавлена в перечень — все методы зелёные; правка
утверждения тестового метода или подмена новой проверки в
`tests/test_merge_gate_ci_wait.py` — краснеют свои методы.
"""
import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _run import base_text, head_text, run_pytest  # noqa: E402

pytestmark = pytest.mark.size("large")

CI_WAIT = "tests/test_merge_gate_ci_wait.py"
FULL_SUITE = "tests/test_full_suite_reuse.py"
SETUP_CLASSES = ("MovedMainRetryInCycleTest", "FreshPathDefersToWaitLoopTest")
NEW_CHECK = "_test_form_diff_gate"
FRESH_TEST = "test_fresh_flag_reaches_appendix_suite_through_cycle"


def dump(node) -> str:
    return ast.dump(node, include_attributes=False)


def is_new_check_patch(node) -> bool:
    """Узел — кортеж `(fsm_merge_gate, "_test_form_diff_gate", False)`."""
    return (isinstance(node, ast.Tuple) and len(node.elts) == 3
            and isinstance(node.elts[0], ast.Name)
            and node.elts[0].id == "fsm_merge_gate"
            and isinstance(node.elts[1], ast.Constant)
            and node.elts[1].value == NEW_CHECK
            and isinstance(node.elts[2], ast.Constant)
            and node.elts[2].value is False)


def without_setup(cls: ast.ClassDef) -> str:
    """Дерево класса без метода `setUp`."""
    clone = ast.parse(ast.unparse(cls)).body[0]
    clone.body = [n for n in clone.body
                  if not (isinstance(n, ast.FunctionDef) and n.name == "setUp")]
    return dump(clone)


@pytest.mark.parametrize("rel", [CI_WAIT, FULL_SUITE])
def test_ac9_files_green_with_new_check(rel):
    """Файл требования 6 целиком зелёный на ветке с новой проверкой.

    Ловит мутацию: `setUp` девяти тестов не готовит рабочий git (коммит
    `main` и ветку задачи в клоне) — новая проверка отказывает «git не
    ответил», и тесты пути «main сдвинулся» видят `("stopped",)`; новая
    проверка не подменена в цикле теста свежести — `store.get_task(object(),
    …)` падает `AttributeError`.
    """
    code, out = run_pytest(rel)
    assert code == 0, f"{rel}: код {code}\n{out[-4000:]}"


def test_ac9_ci_wait_diff_only_in_setup_and_helper():
    """Дифф `tests/test_merge_gate_ci_wait.py` против базы — только `setUp` двух классов и помощник модуля.

    Сценарий: деревья разбора базы и головы. Каждый узел верхнего уровня
    базы есть в голове в том же порядке; у классов `MovedMainRetryInCycleTest`
    и `FreshPathDefersToWaitLoopTest` сравнение — без метода `setUp`,
    остальные узлы — целиком. Новые узлы головы — только импорты и
    определения функций или классов без методов `test_*` (помощник).
    Отдельно: каждый тестовый метод базы есть в голове и совпадает с базой,
    и ни один текст файла не называет новую проверку `_test_form_diff_gate`.

    Ловит мутацию: новая проверка в девяти тестах подменена
    (`mock.patch.object(fsm_merge_gate, "_test_form_diff_gate", …)`) вместо
    рабочего git; изменено утверждение или тело тестового метода; изменён
    общий `setUp` `MergeGateCiWaitUnitTest` или подмена прежнего шага гейта.
    """
    base = ast.parse(base_text(CI_WAIT))
    head_source = head_text(CI_WAIT)
    head = ast.parse(head_source)
    assert NEW_CHECK not in head_source, "новая проверка названа (подменена) в файле"

    def key(node):
        if isinstance(node, ast.ClassDef) and node.name in SETUP_CLASSES:
            return without_setup(node)
        return dump(node)

    head_keys = [key(n) for n in head.body]
    position = 0
    for node in base.body:
        expected = key(node)
        assert expected in head_keys[position:], (
            f"узел базы изменён или удалён: {ast.unparse(node)[:300]}")
        found = head_keys.index(expected, position)
        for extra in head.body[position:found]:
            assert_helper(extra)
        position = found + 1
    for extra in head.body[position:]:
        assert_helper(extra)

    def methods(tree):
        return {(cls.name, fn.name): dump(fn)
                for cls in tree.body if isinstance(cls, ast.ClassDef)
                for fn in cls.body
                if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test")}

    base_methods, head_methods = methods(base), methods(head)
    for name, body in base_methods.items():
        assert head_methods.get(name) == body, f"тело метода {name} не как в базе"


def assert_helper(node) -> None:
    """Новый узел головы — импорт или помощник без тестовых методов."""
    if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
        if isinstance(node, ast.FunctionDef):
            assert not node.name.startswith("test"), f"новый тест {node.name}"
        return
    assert isinstance(node, ast.ClassDef), (
        f"новый узел вне помощника: {ast.unparse(node)[:300]}")
    assert not any(isinstance(n, ast.FunctionDef) and n.name.startswith("test")
                   for n in node.body), f"новый тестовый класс {node.name}"


def test_ac9_full_suite_reuse_diff_only_new_patch():
    """Дифф `tests/test_full_suite_reuse.py` против базы — только подмена `(fsm_merge_gate, "_test_form_diff_gate", False)` в перечне подмен теста свежести.

    Сценарий: в дереве головы ищется ровно один такой кортеж — элемент
    кортежа или списка внутри метода `test_fresh_flag_reaches_appendix_
    suite_through_cycle`; после его изъятия дерево головы совпадает с
    деревом базы.

    Ловит мутацию: новая проверка не подменена в цикле гейта мержа (тест
    свежести краснеет); подменена с иным значением (`True` — цикл
    останавливается до прогона приложений); вместе с подменой изменены
    тело или утверждения теста.
    """
    base = ast.parse(base_text(FULL_SUITE))
    head = ast.parse(head_text(FULL_SUITE))
    fresh = [fn for fn in ast.walk(head)
             if isinstance(fn, ast.FunctionDef) and fn.name == FRESH_TEST]
    assert len(fresh) == 1, f"метод {FRESH_TEST} не найден однозначно"
    holders = [(node, elt) for node in ast.walk(fresh[0])
               if isinstance(node, (ast.Tuple, ast.List))
               for elt in node.elts if is_new_check_patch(elt)]
    total = [node for node in ast.walk(head) if is_new_check_patch(node)]
    assert len(holders) == 1 and len(total) == 1, (
        f"подмена (fsm_merge_gate, {NEW_CHECK!r}, False) в перечне подмен "
        f"{FRESH_TEST}: найдено {len(holders)} (в файле {len(total)})")
    holder, elt = holders[0]
    holder.elts.remove(elt)
    assert dump(head) == dump(base), "кроме подмены новой проверки файл изменён"
