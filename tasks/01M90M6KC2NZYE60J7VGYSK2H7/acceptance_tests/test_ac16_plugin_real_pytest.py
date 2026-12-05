"""Плагин замера `orchestrator/measure_plug.py` в настоящем процессе pytest: отбор, записи этапов и карта на игрушечном каталоге.

Группа: разовый
Красен до реализации: файла `orchestrator/measure_plug.py` в рабочей копии нет — первая проверка теста «файл плагина есть» падает утверждением.

Дочерний процесс — интерпретатор теста с `-m pytest` на игрушечном каталоге
во временном каталоге теста; плагин подан ключом `-p` из отдельного
каталога с единственной копией файла плагина рабочей копии. Без git, базы
задач и песочницы пульта.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT  # noqa: E402

TOY_MODULE = """\
def one(x):
    return x + 1


def two(x):
    return x * 2
"""

TOY_TESTS = """\
import subprocess
import sys

import pytest

from orchestrator import toy


@pytest.mark.parametrize("v", ["a b"])
def test_first(v):
    assert toy.one(1) == 2


def test_second():
    assert toy.two(2) == 5


def test_third():
    subprocess.run([sys.executable, "-c", "pass"], check=True)
    assert toy.one(0) == 1


def test_fourth():
    assert toy.two(1) == 2
"""

FIRST = "tests/test_toy.py::test_first[a b]"
SECOND = "tests/test_toy.py::test_second"
THIRD = "tests/test_toy.py::test_third"
FOURTH = "tests/test_toy.py::test_fourth"


def test_ac16_plugin_in_real_pytest(tmp_path):
    """Три теста из перечня исполнены с записями начала, этапов и карты; четвёртый снят.

    Игрушечный каталог: `orchestrator/toy.py` с функциями `one` и `two`,
    `tests/test_toy.py` с четырьмя тестами (пробел в id варианта первого,
    второй падает провалом проверки, третий запускает дочерний python,
    четвёртый вне перечня), пустой `pytest.ini`. Заданы перечень id, зерно,
    файл записей и переменная карты. Ожидается: исходы тела `passed`,
    `failed`, `passed`; в карте каждого теста — вызванные им функции
    `orchestrator/toy.py` и только пути `orchestrator/`; процессов python у
    третьего — 1, у первых двух — 0.

    Ловит мутацию: отбор не снимает элемент вне перечня (у четвёртого есть
    записи); id с пробелом обрезан (у первого нет записей); карта пишет
    функции `tests/` либо имена `<…>`; счёт процессов не сбрасывается между
    тестами либо не видит `subprocess.run` (число процессов python иное);
    обработчики не связаны с pytest (нет записей этапов либо карты).
    """
    plugin_src = Path(CODE_ROOT) / "orchestrator" / "measure_plug.py"
    assert plugin_src.is_file(), "файла orchestrator/measure_plug.py ещё нет"

    toy = tmp_path / "toy"
    (toy / "orchestrator").mkdir(parents=True)
    (toy / "tests").mkdir()
    (toy / "orchestrator" / "__init__.py").write_text("", encoding="utf-8")
    (toy / "orchestrator" / "toy.py").write_text(TOY_MODULE, encoding="utf-8")
    (toy / "tests" / "test_toy.py").write_text(TOY_TESTS, encoding="utf-8")
    (toy / "pytest.ini").write_text("", encoding="utf-8")

    plugin_dir = tmp_path / "plugin"
    plugin_dir.mkdir()
    shutil.copyfile(plugin_src, plugin_dir / "measure_plug.py")

    ids = tmp_path / "ids.txt"
    ids.write_text("\n".join([FIRST, SECOND, THIRD]) + "\n", encoding="utf-8")
    records = tmp_path / "records.jsonl"

    env = {k: v for k, v in os.environ.items()
           if not k.startswith("ARTEL_MEASURE_")}
    env["PYTHONPATH"] = str(plugin_dir)
    env["ARTEL_MEASURE_IDS"] = str(ids)
    env["ARTEL_MEASURE_SEED"] = "20261205"
    env["ARTEL_MEASURE_RECORDS"] = str(records)
    env["ARTEL_MEASURE_MAP"] = "1"

    cmd = [sys.executable, "-m", "pytest", "tests/test_toy.py",
           "-p", "no:xdist", "-p", "no:cacheprovider", "-p", "measure_plug",
           "--rootdir", str(toy)]
    try:
        proc = subprocess.run(cmd, cwd=toy, env=env, capture_output=True,
                              text=True, timeout=300, start_new_session=True)
    except subprocess.TimeoutExpired:
        pytest.fail("дочерний pytest не уложился в 300 с")
    assert records.is_file(), proc.stdout + proc.stderr

    entries = [json.loads(line) for line in
               records.read_text(encoding="utf-8").splitlines()]
    tests = [e for e in entries if e["kind"] in ("start", "stage", "map")]
    assert {e["id"] for e in tests} == {FIRST, SECOND, THIRD}, (
        proc.stdout + proc.stderr)

    for tid in (FIRST, SECOND, THIRD):
        mine = [e for e in tests if e["id"] == tid]
        assert [e for e in mine if e["kind"] == "start"], tid
        assert sorted(e["stage"] for e in mine if e["kind"] == "stage") == [
            "call", "setup", "teardown"], tid
        assert len([e for e in mine if e["kind"] == "map"]) == 1, tid

    def call_outcome(tid):
        return [e["outcome"] for e in tests if e["id"] == tid
                and e["kind"] == "stage" and e["stage"] == "call"]

    assert call_outcome(FIRST) == ["passed"]
    assert call_outcome(SECOND) == ["failed"]
    assert call_outcome(THIRD) == ["passed"]

    maps = {e["id"]: e for e in tests if e["kind"] == "map"}
    expected_toy = {FIRST: ["one"], SECOND: ["two"], THIRD: ["one"]}
    expected_python = {FIRST: 0, SECOND: 0, THIRD: 1}
    for tid, entry in maps.items():
        pairs = entry["functions"]
        assert all(path.startswith("orchestrator/") for path, _ in pairs), (
            tid, pairs)
        assert sorted(name for path, name in pairs
                      if path == "orchestrator/toy.py") == expected_toy[tid]
        assert entry["python_processes"] == expected_python[tid], (tid, entry)
