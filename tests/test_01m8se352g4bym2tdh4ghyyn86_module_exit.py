"""Выход из `tests_writing` с функциями, дописанными в файл модуля из зон задачи: перечни, отказы, покрытие, проверки добавленной функции и предпроверка (ADR-0033 пп.7–8; AC-2 — AC-5, AC-9).

Группа: долгоживущий
Красен до реализации: выход принимает в кодовой ветке только новые файлы `tests/test_<id>_<имя>.py` — функции, дописанные в файл модуля из зон, не источник покрытия (отказ трассируемости AC-1) и не цели перечней и сухого сбора, а запись `M` по файлу модуля отклоняется прежним текстом «правка файла базы ветки»; функции `guard.appended_test_functions` нет (AttributeError); предпроверка файлы модуля не читает.

Стенд — песочница переходов на настоящем git задачи Т5
(`FunctionsSandbox` из
`tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py`: пульт со
ссылкой документов, bare `origin`, рабочая копия кодовой ветки, задача в
`tests_writing`). Её база здесь заменяется: в `main` лежат файл модуля
`tests/test_shared.py` (функции, помощник, функция другой задачи) и
`tests/test_classy.py` (класс со своим помощником и методом другой
задачи); оба названы в зонах задачи. Держит связку «дифф кодовой ветки —
гейты выхода `fsm.cmd_advance` — журнал — коммит лока в ссылке
документов». Гейты выхода не подменяются; в AC-2 подменён только
`acceptance.collect` — чтобы прочесть цели сухого сбора.

Имена дописанных функций, слова правок и значения помощника — от зерна
`random` (зерно печатается и входит в текст провала). Ожидаемый отказ
AC-3 — вывод `guard.appended_test_functions` на тех же байтах (функция
зовётся в теле теста); ожидаемые суммы — `guard.long_lived_function_digests`
и `guard.code_outside_tests_digest`.

Зелёны и до реализации контроли прежнего поведения: перечни и цели
сухого сбора задачи без файлов модуля в зонах (AC-2), прежние отказ и
подсказка задачи без файла модуля в зонах (AC-3). Провалидировано
временным стабом реализации (подмена функций guard, гейтов выхода,
отбора путей чекпоинта и предпроверки в процессе прогона; снят, не
закоммичен): все тесты файла зелёные.
"""
import hashlib

import pytest

from orchestrator import acceptance, config, idgen, preflight, store
from orchestrator.advance_gates import module_code, tests_writing
from orchestrator import project_profile
from scripts import guard
from tests.fixtures import _sandbox
from tests.test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries import (
    FILES_NAME, FUNCS_NAME, SPEC_TEXT, FunctionsSandbox, parse_lines, word)
from tests.test_long_lived_transitions import capture_call, plank_source

pytestmark = pytest.mark.size("medium")

SHARED = "tests/test_shared.py"
CLASSY = "tests/test_classy.py"
LONG_LIVED = tests_writing.LONG_LIVED_ACTION
TRACE_REFUSAL = "переход отклонён: трассируемость AC"
REFUSAL_PREFIX = "переход отклонён"
NOT_PARSED = "текст добавленной функции не разбирается"
NO_ADDED = "файл модуля изменён без добавленных тестовых функций: "
OLD_EDIT = ": правка файла базы ветки — существующие файлы не трогаются"

IMPORTS = '''import functools
import os
import string
import time
from subprocess import run

import pytest
'''

SHARED_BASE = '''"""Файл тестов модуля песочницы: функции и помощник."""
{imports}
# комментарий файла модуля вне функций


def helper():
    """Помощник файла модуля."""
    return {value}


def test_ac2_{other}(value=1):
    """Функция другой задачи."""
    assert helper() + value > 0
'''

CLASSY_BASE = '''"""Файл тестов модуля песочницы в классовом стиле."""
{imports}

class TestBox:
    """Класс файла модуля."""

    def helper(self):
        """Помощник класса."""
        return {value}

    def test_ac2_{other}(self, value=1):
        """Метод другой задачи."""
        assert self.helper() + value > 0
'''

# Планка, покрывающая AC-1 и AC-2 (случай «изменён только комментарий»:
# покрытие приходит не из файла модуля).
TWO_PLANK = '''"""Фикстура разового файла планки.

Группа: разовый
Зелёный с рождения: фикстура песочницы.
"""
import unittest


class FixturePlankTest(unittest.TestCase):

    def test_ac1_plank_fixture(self):
        """Фикстурный метод."""
        self.assertEqual(1 + 1, 2)

    def test_ac2_plank_fixture(self):
        """Фикстурный метод."""
        self.assertEqual(1 + 1, 2)
'''

NEW_MODULE = '''"""Новый файл модуля задачи.

Группа: долгоживущий
"""
import random

import pytest

pytestmark = pytest.mark.size("small")


def test_ac1_{first}():
    """Первая функция нового файла.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    seed = random.Random(20261203).randrange(1 << 30)
    print(f"зерно: {{seed}}")
    assert seed + 1 > seed


def test_ac1_{second}():
    """Вторая функция нового файла.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    seed = random.Random(20261203).randrange(1 << 30)
    print(f"зерно: {{seed}}")
    assert seed * 2 >= seed
'''

OWN_FILE = '''"""Долгоживущий файл задачи по прежнему шаблону имени.

Группа: долгоживущий
"""
import random

import pytest

pytestmark = pytest.mark.size("small")


def test_ac1_{name}():
    """Функция файла задачи.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    seed = random.Random(20261203).randrange(1 << 30)
    print(f"зерно: {{seed}}")
    assert seed + 1 > seed
'''


def function_text(name: str, *, decorators=(), params=(), group="долгоживущий",
                  claim=True, body=("assert 1 > 0",)) -> str:
    """Текст тестовой функции модуля по частям сценария."""
    lines = list(decorators) + [f"def {name}({', '.join(params)}):",
                                '    """Дописанная функция песочницы.', ""]
    if group is not None:
        lines.append(f"    Группа: {group}")
    if claim:
        lines.append("    Ловит мутацию: фикстура песочницы.")
    lines.append('    """')
    lines += [f"    {line}" for line in body]
    return "\n".join(lines) + "\n"


def method_text(name: str, *, params=(), **parts) -> str:
    """Тот же текст методом класса: `self` первым параметром, отступ в
    четыре пробела."""
    text = function_text(name, params=("self", *params), **parts)
    return "".join(f"    {line}" if line.strip() else line
                   for line in text.splitlines(keepends=True))


class ModuleSandbox(FunctionsSandbox):
    """`FunctionsSandbox`, у которого база ветки несёт файлы модуля
    `SHARED` и `CLASSY`, зоны задачи называют их, SPEC — AC-1 и AC-2,
    планка покрывает только AC-2."""

    CRITERIA = "AC-1. Первый критерий песочницы.\n\nAC-2. Второй критерий песочницы."

    def setUp(self):
        super().setUp()
        self.value = self.rng.randint(2, 999)
        self.other = word(self.rng)
        self.base_texts = {
            SHARED: SHARED_BASE.format(imports=IMPORTS, value=self.value,
                                       other=self.other),
            CLASSY: CLASSY_BASE.format(imports=IMPORTS, value=self.value,
                                       other=self.other)}
        self.put_in_base(self.base_texts)
        self.artifact_commit({"acceptance_tests/test_ac1_plank.py":
                              plank_source("test_ac2_plank_fixture")},
                             "планка покрывает AC-2")
        self.set_row(zones=f"{SHARED}, {CLASSY}, orchestrator/fsm.py")

    def put_in_base(self, files: dict) -> None:
        """Файлы — коммит в `main` и `origin`, ветка задачи перемотана на
        него; база ветки — этот коммит."""
        for rel, text in files.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            self.git("add", rel)
        self.git("commit", "-q", "-m", "база: файлы модуля")
        self.git("push", "-q", "origin",
                 f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
        self.wt_git("merge", "-q", "--ff-only", config.MAIN_BRANCH)
        self.base_sha = self.wt_git("rev-parse", "HEAD").strip()

    def append(self, rel: str, text: str) -> str:
        """Голова файла модуля: база с дописанным в конец текстом."""
        return self.base_texts[rel] + ("\n\n" if rel == SHARED else "\n") + text

    def head_bytes(self, rel: str) -> bytes:
        return (self.wt / rel).read_bytes()

    def refusals(self, before: int) -> list[tuple[str, str]]:
        """(действие, деталь) записей отказа журнала после `before`."""
        return [(row["action"], row["detail"] or "")
                for row in store.task_steps(store.db(), self.TASK)
                if row["id"] > before and row["action"].startswith(REFUSAL_PREFIX)]

    def old_hint(self) -> str:
        profile = project_profile.for_task(store.db(), self.TASK).profile
        return (f"test_author только добавляет файлы "
                f"{profile.long_lived_example(self.TASK)} со строкой "
                f"«Группа: {guard.GROUP_LONG_LIVED}»; верни прочее к базе "
                f"ветки и повтори artel.py advance {self.TASK}")


@pytest.fixture
def box():
    """Стенд ModuleSandbox после setUp."""
    yield from _sandbox(ModuleSandbox)


def split_detail(detail: str) -> tuple[str, str]:
    """(текст нарушения, подсказка) детали отказа гейта."""
    violation, _sep, hint = detail.partition("\nдальше: ")
    return violation, hint


# ---------------------------------------------------------------- AC-2

class CollectSpy:
    """Подмена `acceptance.collect`: запоминает `extra`, сбор успешен."""

    def __init__(self):
        self.extras = []

    def __call__(self, *args, extra=(), **kwargs):
        self.extras.append(list(extra))
        return True, ""


def lock_text(box, name: str) -> str | None:
    """Текст файла каталога планки в дереве коммита лока; `None` — нет."""
    return box.tree_text(box.row()["tests_locked_sha"], box.plank_rel(name))


def module_code_name(box) -> str:
    return module_code.module_code_manifest_rel(box.TASK).rsplit("/", 1)[1]


@pytest.mark.parametrize("with_new_module", [False, True])
def test_ac2_exit_writes_function_manifest_for_appended_function(box, monkeypatch, with_new_module):
    """Ветка дописывает в `tests/test_shared.py` функцию `test_ac1_…` (и, во втором варианте, добавляет новый файл модуля из зон) — выход в `in_dev` с перечнями лока и целями сухого сбора по узлам.

    Сценарий: после выхода в дереве `tests_locked_sha` перечень файлов не
    называет `tests/test_shared.py`; перечень функций — строка
    идентификатора дописанной функции с её суммой, функции другой задачи
    в нём нет; без нового файла перечня кода вне функций нет; с новым
    файлом модуля — все его функции в перечне функций и строка перечня
    кода вне функций «<сумма головы> -  <путь>». Подменённый
    `acceptance.collect` получает в `extra` узел
    `tests/test_shared.py::test_ac1_…` (и путь нового файла), но не путь
    `tests/test_shared.py`.

    Ловит мутацию: файл модуля попадает в перечень файлов; в перечень
    функций попадают функции других задач; строка перечня кода вне функций
    у существующего файла; строка нового файла без знака отсутствия базы;
    файл модуля целиком в `extra` сухого сбора.
    """
    name = f"test_ac1_{word(box.rng)}"
    files = {SHARED: box.append(SHARED, function_text(name))}
    new_rel = f"tests/test_{word(box.rng)}.py"
    if with_new_module:
        files[new_rel] = NEW_MODULE.format(first=word(box.rng), second=word(box.rng))
        box.set_row(zones=f"{SHARED}, {CLASSY}, {new_rel}")
    box.wt_commit(files)
    spy = CollectSpy()
    monkeypatch.setattr(acceptance, "collect", spy)

    out = box.exit_tests_writing()

    assert box.state() == "in_dev", box.note(out)
    listed = parse_lines(lock_text(box, FILES_NAME) or "")
    assert SHARED not in listed, box.note(f"{listed}\n{out}")
    functions = parse_lines(lock_text(box, FUNCS_NAME) or "")
    shared_digests, reason = guard.long_lived_function_digests(SHARED, box.head_bytes(SHARED))
    assert shared_digests is not None, box.note(reason)
    ident = f"{SHARED}::{name}"
    assert functions.get(ident) == shared_digests[ident], box.note(f"{functions}")
    assert f"{SHARED}::test_ac2_{box.other}" not in functions, box.note(f"{functions}")
    module_lines = lock_text(box, module_code_name(box))
    assert spy.extras, box.note(out)
    extra = spy.extras[-1]
    assert ident in extra and SHARED not in extra, box.note(f"{extra}")
    if not with_new_module:
        assert set(functions) == {ident}, box.note(f"{functions}")
        assert module_lines is None, box.note(f"{module_lines}")
        return
    new_digests, reason = guard.long_lived_function_digests(new_rel, box.head_bytes(new_rel))
    assert new_digests, box.note(reason)
    for new_ident, digest in new_digests.items():
        assert functions.get(new_ident) == digest, box.note(f"{new_ident}: {functions}")
    head_code, reason = guard.code_outside_tests_digest(box.head_bytes(new_rel))
    assert head_code is not None, box.note(reason)
    assert module_lines is not None, box.note(out)
    assert f"{head_code} -  {new_rel}" in module_lines.splitlines(), box.note(module_lines)
    assert SHARED not in module_lines, box.note(module_lines)
    assert new_rel in extra, box.note(f"{extra}")


def test_ac2_task_without_module_zone_keeps_old_manifests_and_targets(box, monkeypatch):
    """Задача без файлов модуля в зонах, ветка с новым файлом `tests/test_<id>_<имя>.py` — перечни и цели сухого сбора прежние.

    Сценарий: зоны — только `tests/`; ветка добавляет файл по прежнему
    шаблону имени. После выхода: `extra` сухого сбора — ровно `[<путь>]`,
    перечень файлов — строка суммы байтов файла, перечень функций — его
    функция с суммой, перечня кода вне функций нет.

    Ловит мутацию: ответ `_tests_writing_code_diff` изменился у задачи без
    файлов модуля (ключи-узлы вместо ключа-пути) — `extra` несёт узлы,
    перечень файлов пуст.
    """
    box.set_row(zones="tests/")
    text = OWN_FILE.format(name=word(box.rng))
    box.wt_commit({box.own: text})
    spy = CollectSpy()
    monkeypatch.setattr(acceptance, "collect", spy)

    out = box.exit_tests_writing()

    assert box.state() == "in_dev", box.note(out)
    assert spy.extras and spy.extras[-1] == [box.own], box.note(f"{spy.extras}")
    data = box.head_bytes(box.own)
    assert lock_text(box, FILES_NAME) == guard.render_long_lived_manifest(
        {box.own: hashlib.sha256(data).hexdigest()}), box.note(out)
    digests, _reason = guard.long_lived_function_digests(box.own, data)
    assert lock_text(box, FUNCS_NAME) == guard.render_long_lived_functions_manifest(digests)
    assert lock_text(box, module_code_name(box)) is None, box.note(out)


# ---------------------------------------------------------------- AC-3

def ac3_head(box, case: str, name: str) -> str:
    """Голова `tests/test_shared.py` случая AC-3; в каждой — дописанная
    функция `test_ac1_…` (метка критерия задачи)."""
    base, value = box.base_texts[SHARED], box.value
    appended = function_text(name, group=None if "без строки группы" in case
                             else "долгоживущий")
    if case.startswith("правка помощника"):
        head = base.replace(f"    return {value}\n", f"    return {value + 1}\n")
    elif case == "объявление utf-7":
        head = ("# -*- coding: utf-7 -*-\n"
                + base.replace("\n\ndef helper", "# +AAo-helper = None\n\n\ndef helper"))
    elif case == "правка функции другой задачи":
        head = base.replace("assert helper() + value > 0", "assert helper() + value >= 0")
    else:
        raise ValueError(case)
    if head == base:
        raise ValueError(f"фикстура {case} не изменила базу")
    return head + "\n\n" + appended


@pytest.mark.parametrize("case", ["правка помощника", "объявление utf-7",
                                  "правка функции другой задачи",
                                  "правка помощника и функция без строки группы"])
def test_ac3_exit_refusal_equals_rule_errors(box, case):
    """Запись `M` файла модуля с ошибками правила — один отказ `LONG_LIVED_ACTION`, текст нарушения равен ошибкам `guard.appended_test_functions` на байтах блобов, соединённым «; ».

    Сценарий: голова `tests/test_shared.py` несёт дописанную функцию
    `test_ac1_…` (метка критерия задачи) и правку: помощника; объявления
    `utf-7` со строкой `# +AAo-<оператор>`; функции другой задачи;
    помощника вместе с функцией без строки группы. Тест зовёт
    `guard.appended_test_functions(путь, байты базы, байты головы)`,
    соединяет ошибки «; » и сравнивает равенством с текстом до
    «дальше:». Задача остаётся в `tests_writing`; строка задачи в БД не
    меняется; запись отказа ровно одна — долгоживущего гейта, отказа
    трассируемости нет; головы кодовой ветки и ссылки документов не
    сдвинуты; подсказка отличается от прежней и говорит о тестовых
    функциях (файл модуля в зонах задачи).

    Ловит мутацию: отказ не равен ошибкам `appended_test_functions`,
    соединённым «; »; при ошибке правила в отказ попадают находки
    требования 5 («нет строки группы»); по файлу с ошибками правила канал
    не отдаёт текста — первым срабатывает отказ трассируемости; выход
    читает текст вместо байтов блоба (utf-7 проходит); при отказе
    записаны перечни или сдвинута ссылка документов; подсказка о файле
    модуля не выдаётся задаче с файлом модуля в зонах.
    """
    name = f"test_ac1_{word(box.rng)}"
    box.wt_commit({SHARED: ac3_head(box, case, name)})
    added, errors = guard.appended_test_functions(
        SHARED, box.base_texts[SHARED].encode("utf-8"), box.head_bytes(SHARED))
    assert errors, box.note(f"фикстура {case}: правило не нашло ошибок")
    row_before = dict(box.row())
    head_before = box.wt_git("rev-parse", "HEAD").strip()
    docs_before = box.docs_head()
    before = box.last_step_id()

    out = box.exit_tests_writing()

    assert box.state() == "tests_writing", box.note(out)
    refusals = box.refusals(before)
    assert [action for action, _detail in refusals] == [LONG_LIVED], box.note(f"{refusals}\n{out}")
    violation, hint = split_detail(refusals[0][1])
    assert violation == "; ".join(errors), box.note(f"{case}: {violation!r} != {errors!r}")
    assert dict(box.row()) == row_before, box.note(out)
    assert box.wt_git("rev-parse", "HEAD").strip() == head_before
    assert box.docs_head() == docs_before, box.note(out)
    assert hint != box.old_hint() and "функци" in hint, box.note(hint)


def test_ac3_comment_only_edit_refused_without_added_functions(box):
    """В файле модуля изменён только комментарий вне функций — правило отдаёт пустые ошибки и пустой список, выход отказывает `LONG_LIVED_ACTION` текстом «файл модуля изменён без добавленных тестовых функций: tests/test_shared.py».

    Сценарий: планка покрывает AC-1 и AC-2 (покрытие не зависит от файла
    модуля); ветка меняет слово комментария вне функций.

    Ловит мутацию: правка файла модуля без добавленных функций проходит
    выход (запись `M` без ошибок правила признана законной).
    """
    box.artifact_commit({"acceptance_tests/test_ac1_plank.py": TWO_PLANK},
                        "планка покрывает AC-1 и AC-2")
    head = box.base_texts[SHARED].replace(
        "# комментарий файла модуля вне функций",
        f"# комментарий файла модуля {word(box.rng)}")
    box.wt_commit({SHARED: head})
    rule = guard.appended_test_functions(
        SHARED, box.base_texts[SHARED].encode("utf-8"), box.head_bytes(SHARED))
    assert rule == ([], []), box.note(f"{rule}")
    before = box.last_step_id()

    out = box.exit_tests_writing()

    assert box.state() == "tests_writing", box.note(out)
    refusals = box.refusals(before)
    assert [action for action, _detail in refusals] == [LONG_LIVED], box.note(f"{refusals}")
    assert split_detail(refusals[0][1])[0] == f"{NO_ADDED}{SHARED}", box.note(refusals[0][1])


@pytest.mark.parametrize("zone", ["tests/", "старый файл другой задачи",
                                  "tests/test_invariants.py"])
def test_ac3_task_without_module_file_keeps_old_refusal(box, zone):
    """Правка файла, не признанного файлом модуля, — прежний отказ «правка файла базы ветки» с прежней подсказкой слово в слово.

    Сценарий: зона — только `tests/` (правится `tests/test_shared.py`);
    зона — старый файл с номером другой задачи или
    `tests/test_invariants.py` (файл лежит в базе, правится он сам
    дописанной функцией). Планка покрывает оба критерия — покрытие от
    файла не зависит. Деталь отказа — «<путь>: правка файла базы ветки
    — существующие файлы не трогаются» и прежняя подсказка.

    Ловит мутацию: право дописывать по каталогу `tests/`; защищённый или
    старый файл с номером задачи признан файлом модуля; подсказка о файле
    модуля выдана задаче без файла модуля в зонах.
    """
    if zone == "tests/":
        rel = SHARED
    else:
        rel = (f"tests/test_{idgen.new_task_id().lower()}_{word(box.rng)}.py"
               if zone == "старый файл другой задачи" else zone)
        box.base_texts[rel] = box.base_texts[SHARED]
        box.put_in_base({rel: box.base_texts[rel]})
    box.set_row(zones=zone if zone == "tests/" else rel)
    box.artifact_commit({"acceptance_tests/test_ac1_plank.py": TWO_PLANK},
                        "планка покрывает AC-1 и AC-2")
    box.wt_commit({rel: box.base_texts[rel] + "\n\n"
                   + function_text(f"test_ac1_{word(box.rng)}")})
    before = box.last_step_id()

    out = box.exit_tests_writing()

    assert box.state() == "tests_writing", box.note(out)
    details = [d for action, d in box.refusals(before) if action == LONG_LIVED]
    assert details == [f"{rel}{OLD_EDIT}\nдальше: {box.old_hint()}"], box.note(f"{details}\n{out}")


# ---------------------------------------------------------------- AC-4

def test_ac4_coverage_counts_only_appended_functions(box):
    """В `tests/test_shared.py` базы — функция `test_ac2_…` другой задачи; задача с AC-1 — AC-3 дописывает только `test_ac1_…` — отказ трассируемости по AC-2.

    Сценарий: SPEC — AC-1, AC-2, AC-3, планка покрывает AC-3; ветка
    дописывает в файл модуля одну законную функцию `test_ac1_…`. Выход
    оставляет задачу в `tests_writing` с отказом трассируемости,
    называющим AC-2 и не называющим AC-1.

    Ловит мутацию: покрытие по всему тексту файла модуля — функция другой
    задачи покрывает AC-2, и задача уходит в `in_dev`.
    """
    criteria = ("AC-1. Первый критерий.\n\nAC-2. Второй критерий.\n\n"
                "AC-3. Третий критерий.")
    box.artifact_commit({"SPEC.md": SPEC_TEXT.format(task=box.TASK, criteria=criteria),
                         "acceptance_tests/test_ac1_plank.py":
                         plank_source("test_ac3_plank_fixture")},
                        "SPEC из трёх критериев, планка покрывает AC-3")
    box.wt_commit({SHARED: box.append(SHARED, function_text(f"test_ac1_{word(box.rng)}"))})
    before = box.last_step_id()

    out = box.exit_tests_writing()

    assert box.state() == "tests_writing", box.note(out)
    traces = [d for action, d in box.refusals(before) if action == TRACE_REFUSAL]
    assert traces, box.note(out)
    assert "AC-2" in traces[0] and "AC-1" not in traces[0], box.note(traces[0])


# ---------------------------------------------------------------- AC-5

REFUSED_CASES = {
    "без строки группы": ({"group": None}, ("нет строки группы",)),
    "Группа: разовый": ({"group": "разовый"}, ()),
    "закрытое имя пульта": (
        {"body": ("from orchestrator import store", "assert store._sandbox_mark is None")}, ()),
    "без Ловит мутацию": ({"claim": False}, ()),
    "time.sleep(1)": ({"body": ("time.sleep(1)", "assert True")}, ()),
    "декоратор не pytest.mark": (
        {"decorators": ("@functools.lru_cache(maxsize=None)",)}, ("декоратор не",)),
    "значение по умолчанию": (
        {"params": ("value=os.getpid()",), "body": ("assert value",)},
        ("значение по умолчанию у аргумента value",)),
    "autouse-фикстура с именем теста": (
        {"decorators": ("@pytest.fixture(autouse=True)",), "body": ("yield",)},
        ("фикстура с именем теста",)),
    "global": ({"body": ("global SANDBOX_STATE", "SANDBOX_STATE = 1",
                         "assert SANDBOX_STATE")}, ("global",)),
    "присваивание атрибуту импортированного модуля": (
        {"body": ("string.SANDBOX_MARK = 1", "assert string.SANDBOX_MARK")},
        ("присваивание атрибуту внешнего имени string",)),
    "setattr": ({"body": ('setattr(string, "SANDBOX_MARK", 1)', "assert True")},
                ("вызов setattr",)),
    "git-вызов через импорт модуля": (
        {"body": ('run(["git", "status"], check=False)', "assert True")},
        (guard.SIGN_GIT_CALL,)),
}


def appended_case(box, form: str, name: str, parts: dict) -> tuple[str, str, str]:
    """(путь файла модуля, его голова, идентификатор) — функция в
    `tests/test_shared.py` или метод в конце класса `tests/test_classy.py`."""
    if form == "функция":
        return SHARED, box.append(SHARED, function_text(name, **parts)), f"{SHARED}::{name}"
    return (CLASSY, box.append(CLASSY, method_text(name, **parts)),
            f"{CLASSY}::TestBox::{name}")


def long_lived_details(box, before: int) -> list[str]:
    return [d for action, d in box.refusals(before) if action == LONG_LIVED]


@pytest.mark.parametrize("form", ["функция", "метод"])
@pytest.mark.parametrize("case", list(REFUSED_CASES))
def test_ac5_exit_refuses_appended_violation_with_identifier(box, case, form):
    """Добавленная записью `M` функция модуля или метод существующего класса с нарушением требования 5 — отказ выхода с идентификатором (и причиной у пунктов формы).

    Сценарий: без строки группы; «Группа: разовый»; закрытое имя пульта;
    без «Ловит мутацию»; `time.sleep(1)`; декоратор не `pytest.mark`;
    значение по умолчанию с побочным действием; `autouse`-фикстура с
    именем теста; `global`; присваивание атрибуту импортированного модуля;
    `setattr`; `run(["git", …])` при `from subprocess import run` модуля.
    Неизменённая функция базы несёт те же нарушения (значение по
    умолчанию, нет строки группы и заявки) — отказ называет только
    добавленную.

    Ловит мутацию: проверки не применяются к записи `M`; общий отступ
    метода не снимается — нарушение в добавленном методе проходит;
    признаки считаются по тексту функции без импортов модуля — git-вызов
    через импорт под другим именем проходит; проверки по всему файлу —
    отказ называет функцию базы.
    """
    name = f"test_ac1_{word(box.rng)}"
    parts, needles = REFUSED_CASES[case]
    rel, head, ident = appended_case(box, form, name, parts)
    box.wt_commit({rel: head})
    before = box.last_step_id()

    out = box.exit_tests_writing()

    assert box.state() == "tests_writing", box.note(out)
    details = long_lived_details(box, before)
    assert details, box.note(f"{case}/{form}: нет отказа {LONG_LIVED}\n{out}")
    violation = split_detail(details[0])[0]
    assert ident in violation and all(n in violation for n in needles), \
        box.note(f"{case}/{form}: {violation}")
    assert f"::test_ac2_{box.other}" not in violation, box.note(violation)


def test_ac5_exit_refuses_unparsable_method_text(box):
    """Добавленный метод, текст которого после снятия общего отступа не разбирается (многострочная строка с колонки 0), — отказ с узлом и причиной «текст добавленной функции не разбирается».

    Ловит мутацию: неразбираемый текст метода даёт пустой список находок
    (`long_lived_sign_hits` молча отдаёт `[]`) и проходит выход.
    """
    name = f"test_ac1_{word(box.rng)}"
    method = (f"    def {name}(self):\n"
              f'        """Метод.\n\n        Группа: долгоживущий\n'
              f'        Ловит мутацию: фикстура песочницы.\n        """\n'
              f'        text = """\nстрока с колонки 0 {word(box.rng)}\n"""\n'
              f"        assert text\n")
    box.wt_commit({CLASSY: box.append(CLASSY, method)})
    before = box.last_step_id()

    out = box.exit_tests_writing()

    assert box.state() == "tests_writing", box.note(out)
    details = long_lived_details(box, before)
    ident = f"{CLASSY}::TestBox::{name}"
    assert details and ident in details[0] and NOT_PARSED in details[0], \
        box.note(f"{details}\n{out}")


ACCEPTED_CASES = {
    ("pytest.mark.parametrize с литералами", "функция"): {
        "decorators": ('@pytest.mark.parametrize("value", [1, 2])',),
        "params": ("value",), "body": ("assert value > 0",)},
    ("monkeypatch.setattr через параметр", "функция"): {
        "params": ("monkeypatch",),
        "body": ('monkeypatch.setattr(string, "SANDBOX_MARK", 1, raising=False)',
                 "assert string.SANDBOX_MARK == 1")},
    ("self.x = 1", "метод"): {"body": ("self.x = 1", "assert self.x == 1")},
    ("os._exit через импорт модуля", "функция"): {
        "body": ("if os.getpid() < 0:", "    os._exit(1)", "assert True")},
}


@pytest.mark.parametrize("case, form", list(ACCEPTED_CASES))
def test_ac5_exit_accepts_allowed_appended_forms(box, case, form):
    """Добавленная функция со строкой «Группа: долгоживущий» в докстринге и разрешённой формой — выход в `in_dev`.

    Сценарий: `@pytest.mark.parametrize` с аргументами-литералами;
    `monkeypatch.setattr(…)` через параметр-фикстуру; метод с
    `self.x = 1`; `os._exit` при `import os` модуля (закрытый атрибут
    стандартной библиотеки по привязке импорта). Функция базы с теми же
    нарушениями, что в отказах, не мешает.

    Ловит мутацию: строка группы функции читается `plank_file_group` по
    тексту функции — всегда «нет строки группы»; любой декоратор —
    нарушение; корень цели присваивания не сверяется с параметрами;
    признаки считаются без импортов модуля — `os._exit` даёт ложную
    находку; неизменённая функция базы проверяется.
    """
    name = f"test_ac1_{word(box.rng)}"
    rel, head, _ident = appended_case(box, form, name, ACCEPTED_CASES[(case, form)])
    box.wt_commit({rel: head})

    out = box.exit_tests_writing()

    assert box.state() == "in_dev", box.note(f"{case}/{form}\n{out}")


# ---------------------------------------------------------------- AC-9

def test_ac9_preflight_shows_exit_findings_for_module_file(box):
    """Предпроверка на рабочей копии с правкой помощника файла модуля и непокрытым критерием печатает те же находки, что отказы выхода.

    Сценарий: SPEC — AC-1 … AC-3, планка покрывает AC-2; рабочая копия:
    правка помощника `tests/test_shared.py` и дописанная `test_ac1_…`.
    `preflight.cmd_preflight` до выхода; затем выход — отказ
    трассируемости (AC-3): каждая его ошибка есть в выводе предпроверки;
    планка покрывает и AC-3 — выход отказывает долгоживущим гейтом:
    каждая ошибка его текста нарушения есть в выводе предпроверки, как и
    ошибки `guard.appended_test_functions` на тех же байтах.

    Ловит мутацию: предпроверка не видит файлы модуля — ошибки правила в
    её выводе отсутствуют.
    """
    criteria = ("AC-1. Первый критерий.\n\nAC-2. Второй критерий.\n\n"
                "AC-3. Третий критерий.")
    spec = SPEC_TEXT.format(task=box.TASK, criteria=criteria)
    plank = plank_source("test_ac2_plank_fixture")
    box.artifact_commit({"SPEC.md": spec, "acceptance_tests/test_ac1_plank.py": plank},
                        "SPEC из трёх критериев")
    docs = config.PROJECTS / (box.row()["target"] or config.DEFAULT_TARGET) / "tasks" / box.TASK
    (docs / "acceptance_tests").mkdir(parents=True, exist_ok=True)
    (docs / "SPEC.md").write_text(spec, encoding="utf-8")
    (docs / "acceptance_tests" / "test_ac1_plank.py").write_text(plank, encoding="utf-8")
    head = ac3_head(box, "правка помощника", f"test_ac1_{word(box.rng)}")
    (box.wt / SHARED).write_text(head, encoding="utf-8")
    _added, rule_errors = guard.appended_test_functions(
        SHARED, box.base_texts[SHARED].encode("utf-8"), head.encode("utf-8"))
    assert rule_errors, box.note("фикстура: правило не нашло ошибок")

    shown = capture_call(preflight.cmd_preflight, box.TASK)

    for error in rule_errors:
        assert error in shown, box.note(f"нет «{error}» в предпроверке:\n{shown}")
    box.wt_commit({SHARED: head})
    before = box.last_step_id()
    out = box.exit_tests_writing()
    traces = [d for action, d in box.refusals(before) if action == TRACE_REFUSAL]
    assert traces, box.note(out)
    for error in traces[0].split("; "):
        assert error in shown, box.note(f"нет «{error}» в предпроверке:\n{shown}")
    box.artifact_commit({"acceptance_tests/test_ac1_plank.py":
                         TWO_PLANK.replace("test_ac1_plank_fixture", "test_ac3_plank_fixture")},
                        "планка покрывает AC-2 и AC-3")
    before = box.last_step_id()
    out = box.exit_tests_writing()
    details = long_lived_details(box, before)
    assert details, box.note(out)
    for error in split_detail(details[0])[0].split("; "):
        assert error in shown, box.note(f"нет «{error}» в предпроверке:\n{shown}")
