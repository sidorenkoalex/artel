"""Правило «предмет теста — настоящие файлы набора»: формы записи вне образцов критериев (`orchestrator.test_lint.suite_subject_findings`).

Исходники — строковые литералы, путь — `tests/test_probe.py`; сами тесты
каталог не обходят, чужих тестов не зовут и pytest не запускают. Входы
фиксированы.
"""
import pytest

from orchestrator import test_lint

pytestmark = pytest.mark.size("small")

REL = "tests/test_probe.py"

LISTDIR = '''import os


def test_x():
    assert os.listdir(os.path.dirname(__file__))
'''

GLOB_JOIN = '''import glob
import os


def test_x():
    assert glob.glob(os.path.join(os.path.dirname(__file__), "*.py"))
'''

PACKAGE_IMPORT = '''from tests import test_other as old


def test_x():
    old.test_y()
'''

INSTANCE_RUN = '''import tests.test_other as old


def test_x():
    old.ProbeTest("test_z").run()
'''

LOAD_NAMES = '''import unittest


def test_x():
    assert unittest.defaultTestLoader.loadTestsFromNames(["tests.test_other.ProbeTest"])
'''

DISCOVER = '''import unittest
from pathlib import Path


def test_x():
    assert unittest.defaultTestLoader.discover(str(Path(__file__).parent))
'''

COMMAND_NAME = '''import subprocess
import sys


def test_x():
    cmd = [sys.executable, "-m", "pytest", "tests/test_other.py"]
    subprocess.run(cmd)
'''

QUIET_ROOT_ORCHESTRATOR_JOIN = '''import os


def test_x():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    assert os.listdir(os.path.join(root, "orchestrator"))
'''

QUIET_CHILD_ARTEL = '''import subprocess
import sys


def test_x():
    subprocess.run([sys.executable, "orchestrator/artel.py", "suite-run", "tests/test_other.py"])
'''


@pytest.mark.parametrize("source, hit", [
    (LISTDIR, True),
    (GLOB_JOIN, True),
    (PACKAGE_IMPORT, True),
    (INSTANCE_RUN, True),
    (LOAD_NAMES, True),
    (DISCOVER, True),
    (COMMAND_NAME, True),
    (QUIET_ROOT_ORCHESTRATOR_JOIN, False),
    (QUIET_CHILD_ARTEL, False),
], ids=["listdir", "glob-join", "package-import", "instance-run",
        "load-names", "discover", "command-name", "quiet-orchestrator",
        "quiet-child-artel"])
def test_suite_subject_forms(source, hit):
    """Формы записи признаков: `os.listdir`, `glob.glob` с `os.path.join`, `from tests import <имя>`, `.run()` экземпляра чужого тестового класса, `loadTestsFromNames`, `discover` от `__file__`, список запуска в имени; путь `os.path` от корня к `orchestrator` и дочерний `artel.py` — без находки.

    Ловит мутацию: `WALK_FUNCTIONS` без `os.listdir`/`glob.glob`;
    `from tests import <имя>` не считается модулем набора; `.run()` у
    экземпляра не виден; загрузчик не смотрит в список имён или
    `discover` не судит путь от `__file__`; список запуска под именем не
    разворачивается; `os.path.dirname` дважды не даёт корня репозитория
    (находка у `orchestrator`); литерал `…artel.py` считается запуском
    pytest (параметр `pytest_only` не передан).
    """
    result = test_lint.suite_subject_findings(source, REL)
    assert bool(result) is hit, result
    if hit:
        assert set(result) == {f"{REL}::test_x"}, result
