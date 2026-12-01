"""Правило файла модуля задачи `guard.module_test_files` (ADR-0033 п.7; AC-6).

Группа: долгоживущий
Красен до реализации: функции `guard.module_test_files` нет — тесты падают на `AttributeError`.

Малые тесты без git, БД и процессов: чистая функция над списком зон.
Перечень вариантов из критерия перебирается литералами `parametrize`;
набор имён вокруг них строится от зерна `random` (зерно печатается и
входит в текст провала). Провалидировано временным стабом реализации
(снят, не закоммичен): все тесты файла зелёные.
"""
import random
import string

import pytest

from orchestrator import config, idgen
from scripts import guard

pytestmark = pytest.mark.size("small")

LOWER = string.ascii_lowercase + string.digits


def word(rng: random.Random, size: int = 7) -> str:
    """Слово из строчных латинских букв: начало с буквы, длина много меньше
    26 — с идентификатором задачи не совпадает."""
    return rng.choice(string.ascii_lowercase) + "".join(
        rng.choice(LOWER) for _ in range(size - 1))


@pytest.mark.parametrize("zone, expected", [
    ("tests/test_amend.py", ["tests/test_amend.py"]),
    ("tests/", []),
    ("tests", []),
    ("tests/test_*.py", []),
    ("tests/sub/test_x.py", []),
    ("tests/sandbox.py", []),
    ("tests/test_invariants.py", []),
])
def test_ac6_module_file_rule_literals(zone, expected):
    """Литеральные варианты критерия: файл модуля, каталог, маска, вложенный файл, не `test_`, защищённый файл.

    Сценарий: зона из одного элемента. `tests/test_amend.py` — файл
    модуля; каталог `tests/`, маска `tests/test_*.py`, файл во вложенном
    каталоге, `tests/sandbox.py` и защищённый `tests/test_invariants.py`
    — нет.

    Ловит мутацию: файл модуля признаётся по каталогу зоны (`tests/`
    отдаёт себя или файлы под собой); маска принята за путь файла;
    защищённый путь (`config.is_protected_path`) признан файлом модуля.
    """
    assert config.is_protected_path("tests/test_invariants.py"), \
        "фикстура: tests/test_invariants.py обязан быть защищённым"
    assert sorted(guard.module_test_files([zone])) == expected


def test_ac6_module_file_rule_random_zones():
    """Смешанный список зон от зерна: в ответе ровно файлы модуля, без старых файлов задач и прочих путей.

    Сценарий: зона несёт 2–4 случайных `tests/test_<слово>.py` (файлы
    модуля), файлы `tests/test_<26 знаков id>_<слово>.py` (id — от
    генератора идентификаторов, в нижнем регистре), каталоги, маски,
    вложенные файлы, файлы без `test_`, имена с заглавной буквой и
    дефисом, пути вне `tests/` и защищённый файл — всё перемешано.
    `module_test_files` отдаёт ровно файлы модуля.

    Ловит мутацию: старый долгоживущий файл задачи
    (`tests/test_<id>_<имя>.py`) признан файлом модуля; имя проверяется
    не по `[a-z0-9_]+` (заглавные или дефис проходят); каталог зоны
    раскрывается в файлы.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    modules = sorted({f"tests/test_{word(rng)}_{word(rng, 4)}.py"
                      for _ in range(rng.randint(2, 4))})
    others = [
        "tests/",
        f"tests/test_{word(rng)}*.py",
        f"tests/{word(rng)}/test_{word(rng)}.py",
        f"tests/{word(rng)}.py",
        f"tests/test_{word(rng).upper()}.py",
        f"tests/test_{word(rng)}-{word(rng)}.py",
        f"orchestrator/{word(rng)}.py",
        f"scripts/test_{word(rng)}.py",
        "tests/test_invariants.py",
        "tests/sandbox.py",
    ]
    others += [f"tests/test_{idgen.new_task_id().lower()}_{word(rng)}.py"
               for _ in range(rng.randint(1, 3))]
    zones = modules + others
    rng.shuffle(zones)

    got = guard.module_test_files(zones)

    assert sorted(got) == modules, f"зерно: {seed}; зоны {zones}; ответ {got}"
