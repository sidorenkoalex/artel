"""Подключение правила «случайный вход без закреплённого зерна» к узлу гейта формы `test_form.form_findings` и к гейту `test_form.form_gate` (AC-5, AC-6).

Группа: долгоживущий
Красен до реализации: функции test_lint.random_input_findings ещё нет — первая проверка каждого теста «функция есть» падает.

AC-5 — малый тест на узел без песочницы. Прежние находки узла считаются
в тесте прежним составом узла — линт детерминизма guard (кроме модуля
помощников песочницы) и стиль pytest guard с базой тройки; ожидаемые
находки правила — вывод `random_input_findings` на тех же тексте, пути и
базе, строками «<ключ>: <нарушение>». Вывод узла сверяется как
мультимножество.

AC-6 — тест на `form_gate` по образцу
`tests/test_01m8q27wa37fw8m8v5b8pprdkk_form_gate.py`: git не запускается,
`orchestrator.gitcmd.diff_base`, `diff_name_status` и `show` подменены;
строка задачи — из временной БД песочницы `tmp_root`.

Входы — литералы: правило задачи соблюдают и её тесты.

Провалидировано временным стабом реализации (правило в test_lint, подключение
в узле, условие повтора на рубеже; снят, не закоммичен): все тесты файла
зелёные; мутации «узел без базы» и «декораторы не обходятся» краснят тесты.
"""
import contextlib
from collections import Counter
from unittest import mock

import pytest

from orchestrator import config, idgen, store, test_lint
from orchestrator.advance_gates import test_form
from scripts import guard

pytestmark = pytest.mark.size("small")

FORM_ACTION = "переход отклонён: форма тестов"
BASE_REV = "zbase0000rev"
HEAD_REV = "zhead0000rev"
SANDBOX_HELPERS = "tests/sandbox.py"

HEAD = '''import random
import time


def test_a():
    assert random.randrange(10) >= 0


def test_b():
    time.sleep(1)


def test_c():
    assert random.choice([1, 2]) in (1, 2)
'''

BASE_C_CHANGED = '''import random
import time


def test_a():
    assert random.randrange(10) >= 0


def test_b():
    time.sleep(1)


def test_c():
    assert 1 in (1, 2)
'''

HEAD_NO_RANDOM = '''import time


def test_b():
    time.sleep(1)


def test_d():
    assert 2 > 1
'''


def rule_lines(head: str, path: str, base) -> list[str]:
    """Строки «<ключ>: <нарушение>» вывода правила на тройке."""
    return [f"{key}: {text}"
            for key, texts in test_lint.random_input_findings(head, path, base).items()
            for text in texts]


def prior_findings(path: str, base, head: str) -> list[str]:
    """Прежний состав узла: линт детерминизма (кроме модуля помощников
    песочницы) и стиль pytest guard с базой тройки."""
    lint_base = None if base is None else {path: base}
    found: list[str] = []
    if path != SANDBOX_HELPERS:
        found += guard.lint_errors_from_files([(path, head)], lint_base=lint_base)
    found += guard.pytest_style_errors_from_files([(path, head)], lint_base=lint_base)
    return found


# ---------------------------------------------------------------- AC-5

TRIPLE_SIDES = {
    "без базы": (HEAD, None),
    "база равна голове": (HEAD, HEAD),
    "в базе изменена одна функция": (HEAD, BASE_C_CHANGED),
    "без случайного входа": (HEAD_NO_RANDOM, None),
}


@pytest.mark.parametrize("path", ["tests/test_sample.py",
                                  "tests/sub/test_sample.py",
                                  SANDBOX_HELPERS])
@pytest.mark.parametrize("case, rule_empty", [
    ("без базы", False),
    ("база равна голове", True),
    ("в базе изменена одна функция", False),
    ("без случайного входа", True),
])
def test_ac5_node_adds_rule_findings(path, case, rule_empty):
    """Вывод узла на тройке — прежние находки плюс строки «<ключ>: <нарушение>» правила с базой этой тройки, ровно по разу; при пустом выводе правила — прежний вывод.

    Сценарий: тройка (путь, база, голова) — путь файла `tests/`, путь во
    вложенном каталоге и модуль помощников песочницы `tests/sandbox.py`;
    голова несёт два случайных входа и паузу (прежняя находка у путей вне
    помощников). Случаи: без базы, база равна голове, в базе изменена одна
    функция, голова без случайного входа.

    Ловит мутацию: правило к узлу не подключено (строк правила в выводе
    нет); подключено без базы — при базе, равной голове, и у неизменённой
    `test_a` появляются находки; путь модуля помощников песочницы пропущен
    правилом; находка правила задвоена; прежние находки потеряны или
    изменены.
    """
    assert hasattr(test_lint, "random_input_findings"), "функции ещё нет"
    head, base = TRIPLE_SIDES[case]
    rule = rule_lines(head, path, base)
    assert (rule == []) == rule_empty, f"образец {case}: {rule}"
    expected = prior_findings(path, base, head) + rule
    found = test_form.form_findings([(path, base, head)])
    assert Counter(found) == Counter(expected), \
        f"{case}, {path}:\nузел: {found}\nожидалось: {expected}"


# ---------------------------------------------------------------- AC-6

SHARED = "tests/test_shared_rng.py"

SHARED_BASE = '''import random


def test_old():
    assert random.randrange(10) >= 0
'''

SHARED_HEAD = SHARED_BASE + '''

def test_new():
    assert random.randrange(10) >= 0
'''


class Git:
    """Подмены `gitcmd`: база — `BASE_REV`, дифф — одна запись `M`
    общего файла, тексты сторон — по ревизии."""

    def __init__(self, head: str, base: str):
        self.head = head
        self.base = base

    def diff_base(self, branch, repo=None):
        return BASE_REV

    def diff_name_status(self, *args, **kwargs):
        return [("M", SHARED, None)]

    def show(self, rev, rel, *, repo=None):
        if rel != SHARED:
            return None, "git не ответил"
        return (self.base if rev == BASE_REV else self.head), ""

    def patched(self) -> contextlib.ExitStack:
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch("orchestrator.gitcmd.diff_base",
                                       self.diff_base))
        stack.enter_context(mock.patch("orchestrator.gitcmd.diff_name_status",
                                       self.diff_name_status))
        stack.enter_context(mock.patch("orchestrator.gitcmd.show", self.show))
        return stack


@pytest.fixture
def task(tmp_root):
    """(соединение временной БД, id задачи артели в `in_dev`)."""
    store.create_schema(store.db())
    conn = store.db()
    task_id = idgen.new_task_id()
    store.insert_task(conn, task_id, "Задача правила случайного входа",
                      "in_dev", f"task/{task_id.lower()}-rng",
                      config.DEFAULT_TARGET, 25.0)
    return conn, task_id


def test_ac6_form_gate_refuses_with_added_function_finding_only(task):
    """Ветка дописала в файл `tests/` функцию с `random.randrange(10)` рядом с неизменённой такой же — отказ «форма тестов», деталь ровно раз несёт находку добавленной функции и не несёт находки соседней.

    Сценарий: задача артели в `in_dev`, дифф — `M` общего файла; база — с
    `test_old`, голова — та же плюс `test_new`. Ожидаемая строка —
    «<ключ>: <нарушение>» вывода `random_input_findings` на голове с базой;
    строки соседней функции — из вывода без базы.

    Ловит мутацию: гейт собирает находки мимо узла — правило в отказ не
    попадает (отказа нет либо деталь без находки); база файла в правило не
    передана — деталь несёт находку неизменённой `test_old`; находка
    задвоена в детали.
    """
    assert hasattr(test_lint, "random_input_findings"), "функции ещё нет"
    conn, task_id = task
    added = [line for line in rule_lines(SHARED_HEAD, SHARED, SHARED_BASE)
             if line.startswith(f"{SHARED}::test_new: ")]
    neighbour = [line for line in rule_lines(SHARED_HEAD, SHARED, None)
                 if line.startswith(f"{SHARED}::test_old: ")]
    assert added and neighbour, f"образец: {added}, {neighbour}"
    with Git(SHARED_HEAD, SHARED_BASE).patched():
        refusal = test_form.form_gate(conn, task_id, store.get_task(conn, task_id))
    assert refusal is not None, "случайный вход добавленной функции без отказа"
    assert refusal.action == FORM_ACTION, refusal
    for line in added:
        assert refusal.detail.count(line) == 1, \
            f"«{line}» в детали {refusal.detail.count(line)} раз: {refusal.detail}"
    for line in neighbour:
        assert line not in refusal.detail, f"находка соседней функции: {refusal.detail}"
