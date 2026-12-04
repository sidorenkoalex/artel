"""Место и подключение правила «предмет теста — настоящие файлы набора» в гейте формы: `orchestrator.advance_gates.test_form.form_findings(triples)` и `form_gate(conn, task_id, t)`.

Группа: долгоживущий
Красен до реализации: form_findings ещё не зовёт test_lint.suite_subject_findings — первая проверка каждого теста (находка нового правила в выводе form_findings либо отказ form_gate) падает.

Тройки (путь головы, текст базы, текст головы) — строковые литералы:
база уже содержит функцию с обходом `tests/` от `__file__`, голова
добавляет функцию с вызовом тестовой функции другого файла набора. Образцы
живут только внутри строк: сами тесты каталог не обходят, чужих тестов не
зовут и pytest не запускают. В тесте гейта git не запускается:
`orchestrator.gitcmd.diff_base`, `diff_name_status` и `show` подменены
строкой `mock.patch`; строка задачи — из временной БД песочницы `tmp_root`
(не БД пульта). Ожидаемые находки — вывод `test_form.form_findings` на тех
же тройках в самом тесте. Входы фиксированы (поправка ADR-0033 02.12.2026,
А1).

Провалидировано временным стабом (подменой атрибутов модулей в процессе
pytest, вне репозитория; снят): все тесты файла зелёные.
"""
import contextlib
from unittest import mock

import pytest

from orchestrator import config, idgen, store
from orchestrator.advance_gates import test_form
from scripts import guard

pytestmark = pytest.mark.size("small")

FORM_ACTION = "переход отклонён: форма тестов"
PHRASE = "предмет теста — настоящие файлы набора"
SUFFIX = "разовая проверка — в документы задачи (ADR-0033 п.11)"
BASE_REV = "zbase0000rev"
PROBE = "tests/test_probe.py"

BASE_WALK = '''from pathlib import Path

import tests.test_other as old


def test_walk():
    files = list(Path(__file__).parent.glob("test_*.py"))
    assert files


def test_plain():
    assert old is not None
'''

HEAD_CALL_ADDED = BASE_WALK + '''

def test_call():
    old.test_y(1)
'''


class Git:
    """Подмены `gitcmd`: база — `BASE_REV`, тексты сторон — словари путей."""

    def __init__(self, entries, head: dict, base: dict):
        self.entries = entries
        self.head = head
        self.base = base

    def diff_base(self, branch, repo=None):
        return BASE_REV

    def diff_name_status(self, *args, **kwargs):
        return list(self.entries)

    def show(self, rev, rel, *, repo=None):
        side = self.base if rev == BASE_REV else self.head
        if rel in side:
            return side[rel], ""
        return None, "git не ответил"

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
    store.insert_task(conn, task_id, "Задача гейта формы", "in_dev",
                      f"task/{task_id.lower()}-form", config.DEFAULT_TARGET,
                      25.0)
    return conn, task_id


def rule_findings(findings: list) -> list:
    """Находки нового правила среди находок гейта формы."""
    return [text for text in findings if PHRASE in text]


# ---------------------------------------------------------------- AC-4


@pytest.mark.parametrize("path", [PROBE, "tests/sandbox.py"])
def test_ac4_form_findings_judge_added_function_only(path):
    """В `form_findings` правило судит только добавленную функцию — ровно одна находка нового правила, у `test_call`, и для файла тестов, и для `tests/sandbox.py`; `guard.lint_errors_from_files` на той же тройке находок нового правила не содержит.

    Сценарий: тройка (путь, база с обходом `tests/` в `test_walk`, голова
    с добавленной `test_call`, зовущей `old.test_y(1)` модуля
    `tests.test_other`).

    Ловит мутацию: `form_findings` не передаёт правилу базу файла (вторая
    находка — у неизменённой `test_walk`); правило вызвано только для путей
    вне `tests/sandbox.py` (нет находки у помощников песочницы); правило
    добавлено в `test_lint.findings` или `lint_errors_from_files` (находка
    нового правила в выводе guard; а в `form_findings` — дважды).
    """
    findings = test_form.form_findings([(path, BASE_WALK, HEAD_CALL_ADDED)])
    found = rule_findings(findings)
    assert found, f"{path}: нет находки нового правила: {findings}"
    assert len(found) == 1, f"{path}: находок нового правила не одна: {found}"
    assert found[0].startswith(f"{path}::test_call: "), found
    lint = guard.lint_errors_from_files([(path, HEAD_CALL_ADDED)],
                                        lint_base={path: BASE_WALK})
    assert not rule_findings(lint), f"{path}: правило в линте guard: {lint}"


# ---------------------------------------------------------------- AC-5


def test_ac5_form_gate_refuses_foreign_test_call(task):
    """Ветка артели дописала в существующий файл `tests/` функцию с вызовом `old.test_y(...)` — `form_gate` отказывает «форма тестов», деталь — находки `form_findings` на тех же тройках, подсказка называет разовую проверку.

    Сценарий: дифф — одна запись `M` файла `tests/test_probe.py`; база
    файла — `BASE_WALK`, голова — та же база с добавленной `test_call`.
    Подмены `gitcmd` отдают стороны; ожидаемая деталь — «нарушения формы
    tests/ (N): » с находками `form_findings` через «; ».

    Ловит мутацию: `form_findings` не зовёт новое правило (нет отказа);
    гейт строит деталь мимо `form_findings` (деталь не равна ожидаемой);
    подсказка `_hint` не дополнена фразой о разовой проверке.
    """
    conn, task_id = task
    git = Git([("M", PROBE, None)], {PROBE: HEAD_CALL_ADDED},
              {PROBE: BASE_WALK})
    with git.patched():
        refusal = test_form.form_gate(conn, task_id,
                                      store.get_task(conn, task_id))
    assert refusal is not None, "вызов чужого теста без отказа"
    assert refusal.action == FORM_ACTION, refusal
    expected = test_form.form_findings([(PROBE, BASE_WALK, HEAD_CALL_ADDED)])
    assert refusal.detail == (f"нарушения формы tests/ ({len(expected)}): "
                              + "; ".join(expected)), refusal.detail
    assert any(text.startswith(f"{PROBE}::test_call: ")
               for text in rule_findings(expected)), expected
    assert SUFFIX in refusal.hint, refusal.hint
