"""Сценарий деления `scripts/ci_suite_parts.py` против настоящего pytest и на случайных наборах путей.

Группа: разовый
Красен до реализации: модуля `scripts.ci_suite_parts` нет — первая проверка каждого теста `importlib.util.find_spec(...) is not None` падает утверждением.

AC-9 — сквозная проверка совместимости с внешним инструментом: вложенный
pytest во временном каталоге (дочерний процесс с пределом времени, в своей
группе процессов). AC-10 — случайные входы от зерна, зерно печатается и
входит в текст провала.
"""
import importlib.util
import os
import random
import signal
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

MODULE = "scripts.ci_suite_parts"
PARTS = 3
NESTED_TIMEOUT_SEC = 90

# Три файла, по одному в каждой из трёх частей по sha256 пути:
# tests/test_alpha.py → 1, tests/sub/test_gamma.py → 2, tests/test_delta.py → 3.
FILES = {
    "tests/test_alpha.py": (
        "import pytest\n\n\n"
        "def test_pass():\n    assert True\n\n\n"
        "def test_fail():\n    assert 1 == 2\n\n\n"
        "class TestGroup:\n"
        "    def test_in_class(self):\n        assert True\n"),
    "tests/sub/test_gamma.py": (
        "import pytest\n\n\n"
        "@pytest.mark.skip(reason='пропуск')\n"
        "def test_skipped():\n    assert True\n\n\n"
        "@pytest.mark.parametrize('x', [1, 2])\n"
        "def test_param(x):\n    assert x\n"),
    "tests/test_delta.py": (
        "import pytest\n\n\n"
        "@pytest.fixture\n"
        "def broken():\n    raise RuntimeError('фикстура')\n\n\n"
        "def test_error(broken):\n    assert broken\n\n\n"
        "def test_ok():\n    assert True\n"),
}

INI = "[pytest]\ntestpaths = tests\npython_files = test_*.py\n"


def run_pytest(root: Path, args: list[str]) -> None:
    """Вложенный pytest в `root` с пределом времени; по пределу снимается
    вся группа процессов."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PYTEST_") and k != "PYTHONPATH"}
    proc = subprocess.Popen(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q",
         *args], cwd=root, env=env, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, start_new_session=True)
    try:
        proc.communicate(timeout=NESTED_TIMEOUT_SEC)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise


def outcomes(xml: bytes) -> dict[str, str]:
    """«`<classname>::<name>` → исход» отчёта junit."""
    result = {}
    for case in ElementTree.fromstring(xml).iter("testcase"):
        tags = {child.tag for child in case}
        outcome = next((t for t in ("failure", "error", "skipped")
                        if t in tags), "success")
        result[f"{case.get('classname')}::{case.get('name')}"] = outcome
    return result


def test_ac9_parts_with_merge_match_whole_directory_run(tmp_path):
    """Прогон по каталогу и прогон частей по файлам `select` со склейкой `merge` дают одинаковые ключи и исходы.

    Сценарий: во временном каталоге три тестовых файла (успех, провал,
    класс, пропуск, параметризация, ошибка фикстуры) и `pytest.ini`.
    Прогон `pytest tests --junitxml` — эталон; затем для каждой из трёх
    частей `main(["select", …])` пишет файл аргументов, `pytest @файл
    --junitxml=junit-part-<k>-1/junit.xml`, и `main(["merge", …])`
    склеивает отчёты. Множество ключей `<classname>::<name>` и исход
    каждого ключа совпадают.

    Ловит мутацию: прогон по списку файлов меняет `classname` (пути
    `select` не от корня репозитория или не через `/`) — ключи склеенного
    отчёта расходятся с эталоном; склейка теряет вложенные элементы —
    исходы расходятся.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    root = tmp_path / "repo"
    for rel, text in FILES.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (root / "pytest.ini").write_text(INI, encoding="utf-8")

    whole = tmp_path / "whole.xml"
    run_pytest(root, ["tests", f"--junitxml={whole}"])
    expected = outcomes(whole.read_bytes())
    assert len(expected) == 8, expected

    artifacts = tmp_path / "artifacts"
    for k in range(1, PARTS + 1):
        listing = tmp_path / f"part-{k}.txt"
        code = ci_suite_parts.main(["select", "--part", str(k), "--parts",
                                    str(PARTS), "--root", str(root),
                                    "--out", str(listing)])
        assert code == 0, f"часть {k} пуста"
        report = artifacts / f"junit-part-{k}-1" / "junit.xml"
        report.parent.mkdir(parents=True)
        run_pytest(root, [f"@{listing}", f"--junitxml={report}"])
        assert report.exists(), f"отчёт части {k} не записан"
    merged = tmp_path / "merged.xml"
    code = ci_suite_parts.main(["merge", "--parts", str(PARTS), "--dir",
                                str(artifacts), "--out", str(merged)])
    assert code == 0
    assert outcomes(merged.read_bytes()) == expected


def test_ac10_select_partition_on_random_paths(tmp_path):
    """На случайных наборах путей части покрывают набор без пересечений и не зависят от порядка создания файлов.

    Сценарий: от зерна строится несколько наборов путей `tests/**/test_*.py`
    (глубина до двух подкаталогов) и случайное число частей 1–6; один и
    тот же набор создаётся в двух каталогах в разном порядке. Объединение
    `select` всех частей равно набору, части попарно не пересекаются,
    повторный вызов и вызов на втором каталоге дают тот же ответ.

    Ловит мутацию: порядок части — порядок обхода файловой системы, а не
    сортировка (ответы двух каталогов расходятся); часть зависит от
    абсолютного пути `root`, а не от пути от корня (наборы двух каталогов
    делятся по-разному); файлы во вложенных каталогах теряются.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    seed = random.randrange(2 ** 32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    letters = "abcdefghijklmnopqrstuvwxyz"
    for round_no in range(5):
        names = set()
        size = rng.randint(5, 40)
        while len(names) < size:
            dirs = [rng.choice(["sub", "deep", "x" + rng.choice(letters)])
                    for _ in range(rng.randint(0, 2))]
            stem = "".join(rng.choice(letters) for _ in range(rng.randint(1, 8)))
            names.add("/".join(["tests", *dirs, f"test_{stem}.py"]))
        paths = sorted(names)
        parts = rng.randint(1, 6)
        roots = []
        for copy in range(2):
            root = tmp_path / f"r{round_no}-{copy}"
            order = paths[:]
            rng.shuffle(order)
            for rel in order:
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("", encoding="utf-8")
            roots.append(root)
        first = [ci_suite_parts.select(roots[0], k, parts)
                 for k in range(1, parts + 1)]
        union = [p for part in first for p in part]
        assert sorted(union) == paths, f"зерно {seed}, круг {round_no}"
        assert len(union) == len(set(union)), \
            f"зерно {seed}, круг {round_no}: части пересекаются"
        again = [ci_suite_parts.select(roots[0], k, parts)
                 for k in range(1, parts + 1)]
        other = [ci_suite_parts.select(roots[1], k, parts)
                 for k in range(1, parts + 1)]
        assert again == first, f"зерно {seed}, круг {round_no}"
        assert other == first, f"зерно {seed}, круг {round_no}"
