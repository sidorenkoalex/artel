"""AC-1: два сбора файла байткода во времени дают один перечень вариантов.

Группа: разовый
Красен до реализации: на базе второй вариант параметризации — `str(int(time.time()) + 10 ** 8)`, его идентификатор сдвигается вместе с часами сбора, и второй сбор кода задачи даёт другой перечень.

Пауза между сборами — сдвиг часов `time.time()` дочернего процесса до
сбора (режим `clock_shift` модуля `_probe.py`), без ожидания по реальному
времени: второй сбор видит часы на 5 с позже первого.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _child import (PYCACHE_FILE, base_root, code_root,  # noqa: E402
                    collected_ids, run_pytest)

pytestmark = pytest.mark.size("large")

PAUSE_SEC = 5


def two_collections(root: Path, tmp: Path) -> tuple[list[str], list[str]]:
    lists = []
    for shift in (0, PAUSE_SEC):
        code, output, _ = run_pytest(
            root, ["--collect-only", "-q", PYCACHE_FILE],
            [f"clock_shift={shift}"], tmp)
        assert code == 0, output
        ids = collected_ids(output)
        assert ids, output
        lists.append(ids)
    return lists[0], lists[1]


def test_ac1_two_collections_give_same_ids_and_base_differs(tmp_path):
    """Два сбора `--collect-only -q` файла байткода с паузой 5 с: у кода задачи перечни равны, у базы задачи — различаются.

    Сбор базы — контроль самого приёма: тот же сдвиг часов на дереве базы
    обязан развести перечни, иначе равенство у кода задачи ничего не
    доказывает.

    Ловит мутацию: второй вариант остаётся вычисленным от часов сбора
    (`str(int(time.time()) + 10 ** 8)` или иное слагаемое к `time.time()`)
    — идентификатор варианта у второго сбора другой, перечни не равны.
    """
    first, second = two_collections(code_root(), tmp_path)
    assert first == second, (first, second)

    base_first, base_second = two_collections(base_root(tmp_path), tmp_path)
    assert base_first != base_second, (base_first, base_second)
