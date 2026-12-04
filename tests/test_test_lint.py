"""Правило формы «предмет теста — настоящие файлы набора»: `orchestrator.test_lint.suite_subject_findings(source, rel, base)` на исходниках-литералах.

Группа: долгоживущий
Красен до реализации: функции test_lint.suite_subject_findings ещё нет — первая проверка каждого теста «функция есть» падает.

Малые тесты на функцию, без песочницы, git и БД пульта: исходник файла
тестов — строковый литерал, путь — `tests/test_probe.py`. Образцы обхода
каталога, вызова чужого теста и запуска pytest живут только внутри строк:
сами тесты этого файла каталог не обходят, чужих тестов не зовут и pytest
не запускают. Строка ожидаемой находки отмечена в исходнике комментарием
`# <-<метка>` (комментарий правило не судит), номер строки считается по
метке в тесте. Ключ находки — «<путь>::<функция>» либо
«<путь>::<Класс>::<метод>»; набор ключей вывода сверяется целиком, так что
находка не у той функции тоже краснит тест. Входы фиксированы (поправка
ADR-0033 02.12.2026, А1).

Провалидировано временным стабом правила (подменой атрибута модуля в
процессе pytest, вне репозитория; снят): все тесты файла зелёные.
"""
import pytest

from orchestrator import test_lint

pytestmark = pytest.mark.size("small")

REL = "tests/test_probe.py"
PHRASE = "предмет теста — настоящие файлы набора"
SUFFIX = "разовая проверка — в документы задачи (ADR-0033 п.11)"


def line_of(source: str, tag: str) -> int:
    """Номер строки исходника, оканчивающейся меткой `# <-<tag>`."""
    marker = f"# <-{tag}"
    lines = [n for n, text in enumerate(source.splitlines(), start=1)
             if text.rstrip().endswith(marker)]
    assert len(lines) == 1, f"образец: метка {marker} не одна: {lines}"
    return lines[0]


def check_findings(result: dict, source: str, expected: dict) -> None:
    """Ключи вывода — ровно ожидаемые функции; у каждой есть находка со
    строкой своей метки; каждая находка несёт слова правила и оканчивается
    подсказкой о разовой проверке."""
    keys = {f"{REL}::{name}": tag for name, tag in expected.items()}
    assert set(result) == set(keys), f"ключи: {sorted(result)}\n{source}"
    for key, tag in keys.items():
        line = line_of(source, tag)
        assert any(text.startswith(f"строка {line}:") for text in result[key]), \
            f"{key}: нет находки строки {line}: {result[key]}\n{source}"
    for key, texts in result.items():
        for text in texts:
            assert PHRASE in text, f"{key}: «{text}» без слов правила"
            assert text.endswith(SUFFIX), f"{key}: «{text}» без подсказки п.11"


# ---------------------------------------------------------------- AC-1

WALK_PARENT_GLOB = '''from pathlib import Path


def test_x():
    for path in Path(__file__).parent.glob("test_*.py"):  # <-hit
        assert path.name
'''

WALK_ROOT_TESTS = '''from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_x():
    files = list((ROOT / "tests").rglob("*.py"))  # <-hit
    assert files
'''

WALK_OS_WALK = '''import os


def test_x():
    for top, _dirs, _names in os.walk(os.path.dirname(__file__)):  # <-hit
        assert top
'''

WALK_LOOP_WITH_TESTS = '''from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parent.parent


def test_x():
    for rel in ("orchestrator", "tests"): found = list((CODE_ROOT / rel).rglob("*"))  # <-hit
    assert found
'''

WALK_PULT_DIRS_WITH_TESTS = '''from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PULT_DIRS = ("orchestrator", "tests")


def test_x():
    for d in PULT_DIRS: files = list((ROOT / d).rglob("*.py"))  # <-hit
    assert files
'''

WALK_SUBDIR = '''from pathlib import Path


def test_x():
    files = list((Path(__file__).parent / "sub").glob("*"))  # <-hit
    assert files
'''

WALK_DOTDOT = '''from pathlib import Path


def test_x():
    files = list((Path(__file__).parent / ".." / "tests").glob("*"))  # <-hit
    assert files
'''

WALK_PARENTS0 = '''from pathlib import Path


def test_x():
    files = list(Path(__file__).parents[0].glob("test_*.py"))  # <-hit
    assert files
'''

WALK_TESTS_NAME = '''from pathlib import Path

TESTS = Path(__file__).resolve().parent.parent / "tests"


def test_x():
    files = list(TESTS.glob("*.py"))  # <-hit
    assert files
'''

QUIET_PACKAGE_NAME = '''from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "orchestrator"


def test_x():
    files = list(PACKAGE.rglob("*.py"))
    assert files
'''

QUIET_ROOT_ORCHESTRATOR = '''from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_x():
    files = list((ROOT / "orchestrator").rglob("*.py"))
    assert files
'''

QUIET_ROOT_PATTERN = '''from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_x():
    files = list(ROOT.glob("orchestrator/*.py"))
    assert files
'''

QUIET_PARENTS1 = '''from pathlib import Path


def test_x():
    files = list(Path(__file__).resolve().parents[1].glob("orchestrator/*.py"))
    assert files
'''

QUIET_PULT_DIRS = '''from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PULT_DIRS = ("orchestrator", "scripts")


def test_x():
    for d in PULT_DIRS: files = list((ROOT / d).rglob("*.py"))
    assert files
'''

QUIET_TMP_PATH = '''def test_x(tmp_path):
    files = list(tmp_path.rglob("*"))
    assert not files
'''

QUIET_CONFIG_ROOT = '''from orchestrator import config


def test_x():
    files = list((config.ROOT / "tests").glob("*.py"))
    assert not files
'''

QUIET_FOREIGN_MODULE_FILE = '''from pathlib import Path

import orchestrator


def test_x():
    files = list(Path(orchestrator.__file__).resolve().parent.rglob("*.py"))
    assert files
'''

QUIET_AST_WALK = '''import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_x():
    tree = ast.parse((ROOT / "orchestrator" / "x.py").read_text())
    nodes = list(ast.walk(tree))
    assert nodes
'''

WALK_SAMPLES = {
    "glob от каталога файла": WALK_PARENT_GLOB,
    "корень через имя модуля и литерал tests": WALK_ROOT_TESTS,
    "os.walk от dirname": WALK_OS_WALK,
    "цикл по литеральному перечню с tests": WALK_LOOP_WITH_TESTS,
    "цикл по перечню модуля с tests": WALK_PULT_DIRS_WITH_TESTS,
    "подкаталог под каталогом tests": WALK_SUBDIR,
    "сегмент .. в пути": WALK_DOTDOT,
    "parents[0] — каталог tests": WALK_PARENTS0,
    "имя модуля, привязанное к tests": WALK_TESTS_NAME,
    "имя модуля, привязанное к orchestrator": QUIET_PACKAGE_NAME,
    "литерал orchestrator под корнем": QUIET_ROOT_ORCHESTRATOR,
    "шаблон glob с orchestrator": QUIET_ROOT_PATTERN,
    "parents[1] с шаблоном orchestrator": QUIET_PARENTS1,
    "цикл по перечню без tests": QUIET_PULT_DIRS,
    "tmp_path": QUIET_TMP_PATH,
    "config.ROOT": QUIET_CONFIG_ROOT,
    "__file__ модуля вне tests": QUIET_FOREIGN_MODULE_FILE,
    "ast.walk разобранного файла пульта": QUIET_AST_WALK,
}


@pytest.mark.parametrize("case, expected", [
    ("glob от каталога файла", {"test_x": "hit"}),
    ("корень через имя модуля и литерал tests", {"test_x": "hit"}),
    ("os.walk от dirname", {"test_x": "hit"}),
    ("цикл по литеральному перечню с tests", {"test_x": "hit"}),
    ("цикл по перечню модуля с tests", {"test_x": "hit"}),
    ("подкаталог под каталогом tests", {"test_x": "hit"}),
    ("сегмент .. в пути", {"test_x": "hit"}),
    ("parents[0] — каталог tests", {"test_x": "hit"}),
    ("имя модуля, привязанное к tests", {"test_x": "hit"}),
    ("имя модуля, привязанное к orchestrator", {}),
    ("литерал orchestrator под корнем", {}),
    ("шаблон glob с orchestrator", {}),
    ("parents[1] с шаблоном orchestrator", {}),
    ("цикл по перечню без tests", {}),
    ("tmp_path", {}),
    ("config.ROOT", {}),
    ("__file__ модуля вне tests", {}),
    ("ast.walk разобранного файла пульта", {}),
])
def test_ac1_suite_directory_walk(case, expected):
    """Обход каталога `tests/` от `__file__` — находка у функции со строкой вызова обхода; обход каталогов пульта вне `tests/`, временного каталога, корня config и `ast.walk` — нет находки.

    Сценарий: однофункциональный исходник на каждый образец критерия;
    корень пути — прямо от `__file__`, через имя модуля, через `parents[k]`,
    через переменную цикла по перечню каталогов; без аргумента `base`.

    Ловит мутацию: признак обхода снят либо не видит корня через имя модуля
    (нет находки у `ROOT / "tests"`); литерал каталога вне `tests/` не
    освобождает путь (находка у `ROOT / "orchestrator"`); литерал под
    корнем уровня `tests/` или сегмент `..` освобождает путь; шаблон `glob`
    не учитывается (находка у `ROOT.glob("orchestrator/*.py")`);
    `parents[1]` даёт ложную находку; `parents[0]` принят за корень
    репозитория; цикл по перечню вне `tests` даёт находку, перечень с
    `tests` освобождается; `__file__` модуля `orchestrator` принят за каталог
    `tests/`; `ast.walk` даёт находку; литерал привязки имени корня не
    учитывается (ложная находка у `PACKAGE`); привязка с литералом `tests`
    освобождает путь (нет находки у `TESTS`).
    """
    assert hasattr(test_lint, "suite_subject_findings"), "функции ещё нет"
    source = WALK_SAMPLES[case]
    result = test_lint.suite_subject_findings(source, REL)
    check_findings(result, source, expected)


# ---------------------------------------------------------------- AC-2

CALL_FROM_IMPORT = '''from tests.test_other import test_x


def test_probe():
    test_x(None)  # <-hit
'''

CALL_MODULE_ALIAS = '''import tests.test_other as old


def test_probe():
    old.test_y(1)  # <-hit
'''

CALL_CLASS_CONSTRUCTOR = '''import tests.test_other as old


def test_probe():
    case = old.ProbeTest("test_z")  # <-hit
    assert case
'''

CALL_CLASS_METHOD = '''import tests.test_other as old


class LocalTest:
    def test_m(self):
        old.ProbeTest.test_x(self)  # <-hit
'''

CALL_INNER_IMPORT = '''def test_probe():
    from tests.test_other import test_x
    test_x()  # <-hit
'''

QUIET_FIXTURE_IMPORT = '''from tests.test_other import gh_spy


def test_probe(gh_spy):
    assert gh_spy is not None
'''

QUIET_MODULE_HELPER = '''import tests.test_other


def test_probe():
    assert tests.test_other.gh_spy() is not None
'''

QUIET_BASE_SETUP = '''from tests.test_git_fixation import RealPultGitTest


class ProbeTest(RealPultGitTest):
    def setUp(self):
        RealPultGitTest.setUp(self)
'''

QUIET_SANDBOX_HELPER = '''from tests.sandbox import wait_processes_gone


def test_probe():
    wait_processes_gone([])
'''

QUIET_SANDBOX_CLASS = '''from tests.sandbox import TmpRootTest


def test_probe():
    case = TmpRootTest()
    assert case


class ProbeTest(TmpRootTest):
    def setUp(self):
        TmpRootTest.setUp(self)
'''

QUIET_OWN_FILE = '''from tests.test_probe import test_x


def test_probe():
    test_x()
'''

CALL_SAMPLES = {
    "from-импорт тестовой функции": CALL_FROM_IMPORT,
    "атрибут модуля под псевдонимом": CALL_MODULE_ALIAS,
    "конструктор тестового класса": CALL_CLASS_CONSTRUCTOR,
    "тестовый метод импортированного класса": CALL_CLASS_METHOD,
    "импорт внутри функции": CALL_INNER_IMPORT,
    "импорт фикстуры": QUIET_FIXTURE_IMPORT,
    "помощник модуля tests.<имя>": QUIET_MODULE_HELPER,
    "setUp базового класса": QUIET_BASE_SETUP,
    "помощник модуля песочниц": QUIET_SANDBOX_HELPER,
    "класс модуля песочниц": QUIET_SANDBOX_CLASS,
    "тестовая функция своего файла": QUIET_OWN_FILE,
}


@pytest.mark.parametrize("case, expected", [
    ("from-импорт тестовой функции", {"test_probe": "hit"}),
    ("атрибут модуля под псевдонимом", {"test_probe": "hit"}),
    ("конструктор тестового класса", {"test_probe": "hit"}),
    ("тестовый метод импортированного класса", {"LocalTest::test_m": "hit"}),
    ("импорт внутри функции", {"test_probe": "hit"}),
    ("импорт фикстуры", {}),
    ("помощник модуля tests.<имя>", {}),
    ("setUp базового класса", {}),
    ("помощник модуля песочниц", {}),
    ("класс модуля песочниц", {}),
    ("тестовая функция своего файла", {}),
])
def test_ac2_foreign_test_call(case, expected):
    """Вызов тестовой функции, тестового класса или его тестового метода из другого файла `tests/` — находка; фикстура, помощник, `setUp` базового класса, модуль песочниц и свой файл — нет.

    Сценарий: исходник файла `tests/test_probe.py` с импортом из
    `tests.<имя>` (`from … import`, `import … as`, импорт внутри функции) и
    вызовом; без аргумента `base`.

    Ловит мутацию: признак смотрит только `from … import` или только атрибут
    модуля (нет находки у `old.test_y` либо у `test_x`); импорт внутри
    функции не виден; сегменты пути модуля считаются тестовым именем
    (находка у `tests.test_other.gh_spy()`); тестовое имя судится по первому
    сегменту после модуля (находка у `RealPultGitTest.setUp`); вызов
    тестового метода импортированного класса не виден; модуль песочниц даёт
    находку (`TmpRootTest()`); вызов тестовой функции своего файла через
    импорт даёт находку.
    """
    assert hasattr(test_lint, "suite_subject_findings"), "функции ещё нет"
    source = CALL_SAMPLES[case]
    result = test_lint.suite_subject_findings(source, REL)
    check_findings(result, source, expected)


# ---------------------------------------------------------------- AC-3

RUN_SUBPROCESS = '''import subprocess
import sys


def test_x():
    subprocess.run([sys.executable, "-m", "pytest", "tests/test_other.py"])  # <-hit
'''

RUN_STARRED_NAMES = '''import subprocess
import sys
from pathlib import Path


def test_x():
    head = [sys.executable, "-m", "pytest"]
    files = [f"{Path(__file__).resolve().parent.name}/test_other.py"]
    subprocess.run([*head, *files])  # <-hit
'''

RUN_PYTEST_MAIN = '''from pathlib import Path

import pytest


def test_x():
    pytest.main([str(Path(__file__).parent / "test_other.py")])  # <-hit
'''

RUN_LOAD_MODULE = '''import importlib
import unittest

MODULE = "tests.test_other"


def test_x():
    suite = unittest.defaultTestLoader.loadTestsFromModule(importlib.import_module(MODULE))  # <-hit
    assert suite
'''

RUN_LOAD_CASE = '''import unittest

from tests.test_other import ProbeTest


def test_x():
    suite = unittest.TestLoader().loadTestsFromTestCase(ProbeTest)  # <-hit
    assert suite
'''

RUN_CWD_FROM_FILE = '''import subprocess
import sys
from pathlib import Path


def test_x():
    subprocess.run([sys.executable, "-m", "pytest", "tests/test_probe.py"], cwd=str(Path(__file__).parent))  # <-hit
'''

RUN_OWN_WRAPPER = '''import sys


def run_tool(args):
    return list(args)


def test_x():
    run_tool([sys.executable, "-m", "pytest", "tests/test_other.py"])  # <-hit
'''

QUIET_TMP_PATH_FILE = '''import subprocess
import sys


def test_x(tmp_path):
    subprocess.run([sys.executable, "-m", "pytest", str(tmp_path / "test_probe.py")])
'''

QUIET_TMP_PATH_FILE_CWD = '''import subprocess
import sys
from pathlib import Path


def test_x(tmp_path):
    subprocess.run([sys.executable, "-m", "pytest", str(tmp_path / "test_probe.py")], cwd=str(Path(__file__).parent))
'''

QUIET_CWD_TMP_PATH = '''import subprocess
import sys


def test_x(tmp_path):
    subprocess.run([sys.executable, "-m", "pytest", "tests/test_probe.py"], cwd=tmp_path)
'''

QUIET_WITH_TEMPDIR = '''import subprocess
import sys
import tempfile
from pathlib import Path


def test_x():
    with tempfile.TemporaryDirectory() as raw:
        holder = str(Path(raw).resolve())
        subprocess.run([sys.executable, "-m", "pytest", "tests"], cwd=holder)
'''

QUIET_MKDTEMP = '''import subprocess
import sys
import tempfile
from pathlib import Path


def test_x():
    tmp = Path(tempfile.mkdtemp())
    subprocess.run([sys.executable, "-m", "pytest", "tests/test_x.py"], cwd=tmp)
'''

QUIET_VALUE_CHOICE = '''def test_x(rng):
    assert rng.choice(("full-suite", "pytest", "tests"))
'''

QUIET_SPEC_FROM_FILE = '''import importlib.util
import unittest


def test_x(tmp_path):
    path = tmp_path / "test_probe.py"
    path.write_text("x = 1")
    spec = importlib.util.spec_from_file_location("probe", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    assert suite is not None
'''

QUIET_LABEL = '''from orchestrator.advance_gates.test_form import form_findings

SOURCE = "x = 1"


def test_x():
    assert form_findings([("tests/test_probe.py", None, SOURCE)]) == []
'''

RUN_SAMPLES = {
    "subprocess с -m pytest и файлом набора": RUN_SUBPROCESS,
    "раскрытые имена списков": RUN_STARRED_NAMES,
    "pytest.main по пути от __file__": RUN_PYTEST_MAIN,
    "loadTestsFromModule от import_module": RUN_LOAD_MODULE,
    "loadTestsFromTestCase чужого класса": RUN_LOAD_CASE,
    "cwd от __file__ при относительном литерале": RUN_CWD_FROM_FILE,
    "своя обёртка с -m pytest": RUN_OWN_WRAPPER,
    "файл под tmp_path": QUIET_TMP_PATH_FILE,
    "файл под tmp_path и cwd от __file__": QUIET_TMP_PATH_FILE_CWD,
    "cwd=tmp_path": QUIET_CWD_TMP_PATH,
    "цель with от tempfile и имя от неё": QUIET_WITH_TEMPDIR,
    "имя от tempfile.mkdtemp": QUIET_MKDTEMP,
    "перечень значений со словом pytest": QUIET_VALUE_CHOICE,
    "модуль из spec_from_file_location": QUIET_SPEC_FROM_FILE,
    "метка-строка в функции пульта": QUIET_LABEL,
}


@pytest.mark.parametrize("case, expected", [
    ("subprocess с -m pytest и файлом набора", {"test_x": "hit"}),
    ("раскрытые имена списков", {"test_x": "hit"}),
    ("pytest.main по пути от __file__", {"test_x": "hit"}),
    ("loadTestsFromModule от import_module", {"test_x": "hit"}),
    ("loadTestsFromTestCase чужого класса", {"test_x": "hit"}),
    ("cwd от __file__ при относительном литерале", {"test_x": "hit"}),
    ("своя обёртка с -m pytest", {"test_x": "hit"}),
    ("файл под tmp_path", {}),
    ("файл под tmp_path и cwd от __file__", {}),
    ("cwd=tmp_path", {}),
    ("цель with от tempfile и имя от неё", {}),
    ("имя от tempfile.mkdtemp", {}),
    ("перечень значений со словом pytest", {}),
    ("модуль из spec_from_file_location", {}),
    ("метка-строка в функции пульта", {}),
])
def test_ac3_pytest_or_loader_run(case, expected):
    """Запуск pytest или загрузчика unittest по настоящему файлу набора — находка, оканчивающаяся подсказкой о разовой проверке; запуск по файлу временного каталога, `cwd=` от временного каталога, перечень значений и метка-строка — нет находки.

    Сценарий: исходник с вызовом `subprocess.run`, `pytest.main`, своей
    обёртки, загрузчика unittest; список запуска — литералом, именами и
    раскрытием `*имя`; `cwd=` — от `__file__`, `tmp_path`, цели `with` от
    `tempfile` и имени от `tempfile.mkdtemp`; без аргумента `base`.

    Ловит мутацию: признак требует литерал `"pytest"` прямо в вызове (нет
    находки у `[*head, *files]`); вызов `import_module` в аргументе
    загрузчика не виден; `loadTestsFromTestCase` с классом чужого файла не
    даёт находки; `cwd=` с путём от `__file__` при списке без пути набора
    даёт находку; `cwd=` от временного каталога не снимает признак
    относительного литерала; признак снимает любой `cwd=` (нет находки у
    `cwd=str(Path(__file__).parent)`); цель `with … as` от `tempfile` и имя
    от неё не снимают признак; имя, прямо присвоенное выражению с вызовом
    `tempfile`, не снимает признак; перечень значений со словом `pytest`
    даёт находку; обёртка с `-m pytest` не видна; метка-строка `tests/…`
    вне аргументов pytest даёт находку; подсказка о п.11 потеряна.
    """
    assert hasattr(test_lint, "suite_subject_findings"), "функции ещё нет"
    source = RUN_SAMPLES[case]
    result = test_lint.suite_subject_findings(source, REL)
    check_findings(result, source, expected)


# ---------------------------------------------------------------- AC-4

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

HEAD_WALK_INTO_PLAIN = '''from pathlib import Path

import tests.test_other as old


def test_walk():
    files = list(Path(__file__).parent.glob("test_*.py"))
    assert files


def test_plain():
    assert old is not None
    assert list(Path(__file__).parent.glob("*.py"))
'''

HEAD_SHIFTED = '''from pathlib import Path

import tests.test_other as old


def test_first():
    assert True


def test_walk():
    files = list(Path(__file__).parent.glob("test_*.py"))
    assert files


def test_plain():
    assert old is not None
'''

BROKEN_BASE = '''def test_walk(:
    pass
'''

PAIRS = {
    "добавлена функция с вызовом чужого теста": (HEAD_CALL_ADDED, BASE_WALK),
    "в функцию добавлен обход": (HEAD_WALK_INTO_PLAIN, BASE_WALK),
    "функции только сдвинуты вниз": (HEAD_SHIFTED, BASE_WALK),
    "база не разбирается": (HEAD_CALL_ADDED, BROKEN_BASE),
}


@pytest.mark.parametrize("case, expected, count", [
    ("добавлена функция с вызовом чужого теста", ["test_call"], 1),
    ("в функцию добавлен обход", ["test_plain"], 1),
    ("функции только сдвинуты вниз", [], 0),
    ("база не разбирается", ["test_walk", "test_call"], 2),
])
def test_ac4_base_spares_unchanged_functions(case, expected, count):
    """С базой находки дают только добавленные и изменённые функции; сдвиг строк изменением не считается; база, которая не разбирается, — судятся все функции.

    Сценарий: база уже содержит функцию с обходом `tests/` от `__file__`;
    голова добавляет функцию с вызовом чужого теста, либо добавляет обход в
    другую функцию, либо только сдвигает функции вниз новой функцией без
    признака; ключи вывода и общее число находок сверяются целиком.

    Ловит мутацию: правило проверяет неизменённые функции (находка у
    `test_walk` при разбираемой базе — существующие файлы получили бы
    отказ); база освобождает файл целиком (нет находки у `test_call` или
    `test_plain`); сравнение чувствительно к номерам строк (находка у
    сдвинутой `test_walk`); неразбираемая база снимает все находки или
    поднимает исключение.
    """
    assert hasattr(test_lint, "suite_subject_findings"), "функции ещё нет"
    head, base = PAIRS[case]
    result = test_lint.suite_subject_findings(head, REL, base)
    assert set(result) == {f"{REL}::{name}" for name in expected}, \
        f"{case}: {sorted(result)}"
    assert sum(len(texts) for texts in result.values()) == count, \
        f"{case}: {result}"
    for key, texts in result.items():
        assert all(PHRASE in text for text in texts), f"{key}: {texts}"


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

    Группа: долгоживущий

    Сценарий: каждый путь перечня сверяется `is_sandbox_source_path`.

    Ловит мутацию: шаблон пути принимает подкаталог `tests/`, иной корень
    или имя, лишь начинающееся с `sandbox`.
    """
    assert test_lint.is_sandbox_source_path(rel) is expected


def test_ac4_pytest_alias_main_found():
    """Запуск `pt.main` по файлу набора при `import pytest as pt` — находка с именем вызова `pt.main`.

    Группа: долгоживущий

    Сценарий: исходник импортирует pytest под псевдонимом `pt` и в
    `test_x` зовёт `pt.main(["tests/test_other.py"])`; без аргумента
    `base`. Ключи вывода — ровно `test_x`, находка на строке вызова несёт
    слова правила, называет `pt.main` и оканчивается подсказкой о разовой
    проверке.

    Ловит мутацию: `_mark_name` перестаёт разворачивать псевдоним `pt` в
    `pytest` — вызов не сравнивается с `pytest.main`, находки у `test_x`
    нет.
    """
    source = ("import pytest as pt\n\n\n"
              "def test_x():\n"
              '    pt.main(["tests/test_other.py"])  # <-hit\n')
    result = test_lint.suite_subject_findings(source, REL)
    check_findings(result, source, {"test_x": "hit"})
    texts = result[f"{REL}::test_x"]
    assert any("запуск pytest или загрузчика unittest по файлу набора" in text
               and "pt.main" in text for text in texts), texts


@pytest.mark.parametrize("call", ["run", "Popen", "call", "check_call",
                                  "check_output"])
def test_ac5_every_subprocess_call_name_found(call):
    """Запуск `uv run pytest` по файлу набора любым вызовом `subprocess` перечня — находка с именем этого вызова.

    Группа: долгоживущий

    Сценарий: исходник в `test_x` зовёт `subprocess.<имя>` со списком
    `["uv", "run", "pytest", "tests/test_other.py"]` (`"pytest"` не первым
    и не после `"-m"` — виден только по имени вызова); пять вариантов —
    `run`, `Popen`, `call`, `check_call`, `check_output`. Ключи вывода —
    ровно `test_x`, находка на строке вызова называет `subprocess.<имя>` и
    оканчивается подсказкой о разовой проверке.

    Ловит мутацию: из перечня `SUBPROCESS_CALLS` выпало любое имя (или
    `_subprocess_calls` его не учитывает) — у варианта этого имени находки
    нет.
    """
    source = ("import subprocess\n\n\n"
              "def test_x():\n"
              f'    subprocess.{call}(["uv", "run", "pytest", '
              '"tests/test_other.py"])  # <-hit\n')
    result = test_lint.suite_subject_findings(source, REL)
    check_findings(result, source, {"test_x": "hit"})
    texts = result[f"{REL}::test_x"]
    assert any("запуск pytest или загрузчика unittest по файлу набора" in text
               and f"subprocess.{call}" in text for text in texts), texts
