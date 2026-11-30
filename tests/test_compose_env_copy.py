"""Копия шаблона в `compose_env_file` раннера `compose` не идёт по символьной ссылке (ANSWER-2 задачи 01M70S13QH8BAE8JET84DPZA7B, п. 1).

Дерево — временный git-репозиторий теста; проверки git полей записи
подменены пустым ответом — тест о самой копии, не о них.
"""
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator import acceptance

pytestmark = pytest.mark.size("medium")

TEMPLATE = "deploy/env.template"
ENV_FILE = "deploy/.env"


def make_tree(tmp_path: Path) -> Path:
    tree = tmp_path / "tree"
    (tree / "deploy").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(tree)], check=True, timeout=60)
    (tree / TEMPLATE).write_text("A=1\n")
    return tree


def prepare(tree: Path) -> str:
    profile = SimpleNamespace(compose_env_file=ENV_FILE,
                              compose_env_template=TEMPLATE)
    place = acceptance._ComposePlace(tree, ".", "/work")
    git = SimpleNamespace(file_refusal=lambda *_args: "")
    return acceptance._compose_prepare(profile, tree, place, git)


def test_symlink_in_place_of_env_file_is_replaced_not_followed(tmp_path):
    """Символьная ссылка на месте `compose_env_file` на файл вне дерева:
    копия шаблона ложится новым файлом на место ссылки, цель вне дерева не
    меняется.

    Ловит мутацию: копия идёт `shutil.copyfile` поверх пути (по ссылке) —
    цель вне дерева перезаписана шаблоном, на месте пути остаётся ссылка.
    """
    tree = make_tree(tmp_path)
    outside = tmp_path / "outside.txt"
    outside.write_text("чужое\n")
    (tree / ENV_FILE).symlink_to(outside)

    assert prepare(tree) == ""

    assert outside.read_text() == "чужое\n"
    copy = tree / ENV_FILE
    assert not copy.is_symlink()
    assert copy.read_text() == "A=1\n"


def test_plain_file_in_place_of_env_file_is_overwritten(tmp_path):
    """Прежний неотслеживаемый файл на месте `compose_env_file` заменяется
    копией шаблона.

    Ловит мутацию: запись копии исключительным созданием без удаления
    прежнего пути — отказ запуска вместо копии.
    """
    tree = make_tree(tmp_path)
    (tree / ENV_FILE).write_text("старое\n")

    assert prepare(tree) == ""

    assert (tree / ENV_FILE).read_text() == "A=1\n"
