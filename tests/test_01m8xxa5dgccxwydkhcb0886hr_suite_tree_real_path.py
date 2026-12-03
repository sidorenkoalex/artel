"""Временное дерево прогона ветки (`appendix_tree.suite_tree`) — по
настоящему пути, когда каталог `tempfile.mkdtemp` идёт через символьную
ссылку (macOS: `/var` -> `/private/var`).

Группа: долгоживущий
Красен до реализации: `suite_tree` берёт держатель прямо из `tempfile.mkdtemp`, не приводя его к настоящему пути, — корень дерева идёт через ссылку (AC-1), pytest на нём даёт `classname` не `tests.<модуль>` (AC-2), а `shutil.rmtree` по ссылке оставляет настоящий держатель (AC-3); каждый тест падает своим `assert`.

Стенд: рабочая копия — настоящий git песочницы `real_git` (`root`, ветка
main с файлом `marker.txt`); разбор PLAN и контекст проекта подменены
публичными именами (одно приложение — правка `marker.txt`);
`tempfile.mkdtemp` с префиксом дерева прогона создаёт настоящий каталог
`tmp_path/real-…`, а возвращает каталог-ссылку `tmp_path/link-…` на него.
Имя пары каталогов случайно, зерно печатается.
"""
import os
import random
import signal
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from orchestrator import appendix_tree
from scripts import guard

SUITE_PREFIX = "artel-appendix-suite-"

MARKER_APPENDIX = guard.PlanAppendix(("marker.txt",), (
    "diff --git a/marker.txt b/marker.txt\n"
    "--- a/marker.txt\n"
    "+++ b/marker.txt\n"
    "@@ -1 +1,2 @@\n"
    " main\n"
    "+appendix\n"))


def symlinked_stand(monkeypatch, tmp_path: Path) -> tuple[list, int]:
    """Подмены стенда; возвращает (список выданных держателей, зерно).

    Держатель дерева прогона — настоящий каталог `tmp_path/real-…`;
    `mkdtemp` выдаёт вместо него каталог-ссылку `tmp_path/link-…` на него.
    Прочие вызовы `mkdtemp` — как были."""
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    issued: list = []
    original = tempfile.mkdtemp

    def mkdtemp(suffix=None, prefix=None, dir=None):
        if prefix != SUITE_PREFIX or dir is not None:
            return original(suffix, prefix, dir)
        name = "".join(rng.choice("abcdefghij0123456789") for _ in range(8))
        real = tmp_path / f"real-{prefix}{name}"
        real.mkdir()
        holder = tmp_path / f"link-{prefix}{name}"
        holder.symlink_to(real, target_is_directory=True)
        issued.append(holder)
        return str(holder)

    monkeypatch.setattr(tempfile, "mkdtemp", mkdtemp)
    monkeypatch.setattr(appendix_tree.workspace, "task_target",
                        lambda task_id: "artel")
    monkeypatch.setattr(appendix_tree.repo_context, "resolve",
                        lambda target: object())
    monkeypatch.setattr(appendix_tree.repo_context, "is_artel",
                        lambda ctx: True)
    monkeypatch.setattr(appendix_tree.repo_context, "protected_paths",
                        lambda ctx: ())
    monkeypatch.setattr(appendix_tree, "read_plan",
                        lambda conn, task_id, protected:
                        ([MARKER_APPENDIX], [], ""))
    return issued, seed


@pytest.mark.parametrize("branch", [None, "main"])
def test_ac1_suite_tree_root_is_real_path(real_git, monkeypatch, tmp_path,
                                          branch):
    """Каталог `mkdtemp` идёт через ссылку — корень дерева прогона всё равно
    настоящий путь.

    Дерево строится и от HEAD рабочей копии (`suite-run`), и от головы
    ветки (автогейт, approve); в обоих случаях `SuiteTree.root` не `None`,
    лежит под выданным держателем и равен своему `resolve()`.

    Ловит мутацию: корень дерева — `Path(mkdtemp(...)) / "tree"` без
    `resolve()` — `root` идёт через каталог-ссылку `link-…` и не равен
    `root.resolve()`.
    """
    issued, seed = symlinked_stand(monkeypatch, tmp_path)

    with appendix_tree.suite_tree(None, "T1", real_git.root, branch,
                                  not_run="планка не запускалась") as tree:
        assert tree.root is not None, (seed, tree.refusal)
        root = Path(tree.root)
        assert issued, f"зерно {seed}: держатель дерева не выдавался"
        assert root.is_dir(), (seed, root)
        assert root == root.resolve(), (
            f"зерно {seed}: корень дерева не настоящий путь: {root}")
        assert str(root).startswith(str(issued[0].resolve())), (seed, root)


def test_ac2_pytest_classname_on_tree_root(real_git, monkeypatch, tmp_path):
    """pytest на дереве прогона даёт `classname` записи `tests.<модуль>`.

    В ветке — `pytest.ini` с разделом `[pytest]`, каталог `tests/` с одним
    тестом и каталог-планка `plank/`. Вложенный pytest с `cwd` — корень
    дерева, аргументы — абсолютный путь `plank/` внутри корня и
    относительная цель `tests/<файл>::<функция>`; отчёт JUnit — в
    `tmp_path`. Запись теста несёт `classname`, РАВНЫЙ `tests.<модуль>`.

    Ловит мутацию: корень дерева — путь через ссылку — pytest берёт корень
    по настоящему пути, абсолютный аргумент по ссылке, и `classname` записи
    пуст либо несёт префикс временного каталога.
    """
    issued, seed = symlinked_stand(monkeypatch, tmp_path)
    module = f"test_probe_{random.Random(seed).randrange(10 ** 6)}"
    root_wt = real_git.root
    (root_wt / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (root_wt / "tests").mkdir()
    (root_wt / "tests" / f"{module}.py").write_text(
        "def test_probe():\n    assert True\n", encoding="utf-8")
    (root_wt / "plank").mkdir()
    (root_wt / "plank" / "test_plank_probe.py").write_text(
        "def test_plank():\n    assert True\n", encoding="utf-8")
    real_git.git("add", "-A")
    real_git.git("commit", "-q", "-m", "стенд pytest")
    report = tmp_path / "report.xml"

    with appendix_tree.suite_tree(None, "T1", real_git.root, "main",
                                  not_run="планка не запускалась") as tree:
        assert tree.root is not None, (seed, tree.refusal)
        root = Path(tree.root)
        proc = subprocess.Popen(
            [sys.executable, "-m", "pytest", "-p", "no:cacheprovider",
             "-q", f"--junitxml={report}", str(root / "plank"),
             f"tests/{module}.py::test_probe"],
            cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, start_new_session=True)
        try:
            output, _ = proc.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise

    assert report.exists(), (seed, output)
    cases = ET.parse(report).getroot().iter("testcase")
    probe = [case for case in cases if case.get("name") == "test_probe"]
    assert probe, (seed, output)
    assert probe[0].get("classname") == f"tests.{module}", (
        f"зерно {seed}: classname {probe[0].get('classname')!r}; {output}")


@pytest.mark.parametrize("branch", [None, "main"])
def test_ac3_cleanup_removes_real_holder_and_worktree(real_git, monkeypatch,
                                                      tmp_path, branch):
    """После выхода из `with` нет ни дерева, ни настоящего держателя, ни
    записи рабочей копии дерева в `git worktree list`.

    Ловит мутацию: `resolve()` применён только к `SuiteTree.root`, а
    `shutil.rmtree` идёт по держателю через ссылку — на ссылке он молча
    ничего не удаляет, и настоящий каталог `holder.resolve()` остаётся на
    диске.
    """
    issued, seed = symlinked_stand(monkeypatch, tmp_path)

    with appendix_tree.suite_tree(None, "T1", real_git.root, branch,
                                  not_run="планка не запускалась") as tree:
        assert tree.root is not None, (seed, tree.refusal)
        root = Path(tree.root)
        real_root = root.resolve()
        assert issued, f"зерно {seed}: держатель дерева не выдавался"

    real_holder = issued[0].resolve()
    assert not real_root.exists(), (seed, real_root)
    assert not real_holder.exists(), (
        f"зерно {seed}: настоящий держатель остался: {real_holder}")
    listed = real_git.git("worktree", "list", "--porcelain")
    assert str(real_holder) not in listed, (seed, listed)
    assert issued[0].name not in listed, (seed, listed)
