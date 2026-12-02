"""AC-6: `prune.temp_root()` в обеих песочницах — каталог теста, не системный.

Группа: разовый
Красен до реализации: функции prune.temp_root ещё нет — первая проверка каждого теста `assert hasattr(prune, "temp_root")` падает провалом утверждения.

Песочницы — фикстуры `tmp_root` (`TmpRootTest`) и `real_git`
(`RealGitSandbox`) из `tests/fixtures.py`; изоляцию подключает требование
7 SPEC в их подготовке. `RealGitSandbox.setUp` не зовёт подготовку
`TmpRootTest`, поэтому каждая песочница проверяется отдельно.
"""
import tempfile
from pathlib import Path

from orchestrator import prune


def _system_temp() -> Path:
    return Path(tempfile.gettempdir()).resolve()


def test_ac6_temp_root_is_test_dir_in_tmp_root(tmp_root):
    """В `TmpRootTest` `prune.temp_root()` — существующий каталог теста, не системный.

    Ловит мутацию: изоляция не подключена к подготовке `TmpRootTest` —
    `temp_root()` равен `tempfile.gettempdir()` процесса.
    """
    assert hasattr(prune, "temp_root"), "функции prune.temp_root ещё нет"
    temp = Path(prune.temp_root()).resolve()
    assert temp != _system_temp(), f"prune видит системный временный каталог {temp}"
    assert temp.is_dir(), temp


def test_ac6_temp_root_is_test_dir_in_real_git(real_git):
    """В `RealGitSandbox` `prune.temp_root()` — существующий каталог теста, не системный.

    Ловит мутацию: изоляция подключена только к `TmpRootTest.setUp`, а
    `RealGitSandbox.setUp`, который её не наследует, остался без вызова —
    `temp_root()` равен `tempfile.gettempdir()` процесса.
    """
    assert hasattr(prune, "temp_root"), "функции prune.temp_root ещё нет"
    temp = Path(prune.temp_root()).resolve()
    assert temp != _system_temp(), f"prune видит системный временный каталог {temp}"
    assert temp.is_dir(), temp
