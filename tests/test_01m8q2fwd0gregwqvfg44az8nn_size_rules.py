"""Правила размера `long_lived_errors_from_files`: файл планки строки размера не получает, долгоживущий файл `tests/` — получает и с сегментом `acceptance_tests/` внутри пути.

Группа: долгоживущий
Зелёный с рождения: правила размера уже действуют, задача обязана сохранить их поведение (требование 5), снимая соседний механизм общей фикстуры.

Свойство чистое — разбор исходника строкой в памяти публичным входом
`scripts.guard.long_lived_errors_from_files`, песочница не нужна. Id задачи
и имена файлов берутся из `random` при каждом запуске; зерно печатается и
входит в текст провала.
"""
import random

import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")

NO_SIZE_MARK = "размер — нет метки размера"

SAMPLE = '''"""Образец долгоживущего файла.

Группа: долгоживущий
"""


def test_sample():
    """Образец.

    Ловит мутацию: образец.
    """
    assert len("abc") == 3
'''

ULID_CHARS = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def seeded():
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    return seed, random.Random(seed)


def word(rng, length=7):
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz")
                   for _ in range(length))


def size_lines(label, task_id):
    errors = guard.long_lived_errors_from_files(
        [(label, SAMPLE)], task_id, size_marks=True)
    return [line for line in errors if NO_SIZE_MARK in line]


@pytest.mark.parametrize("kind", ["relative", "snapshot"])
def test_ac4_plank_label_gets_no_size_line(kind):
    """Файл планки без метки размера строки «размер — нет метки размера» не получает.

    Сценарий: долгоживущий образец без `pytestmark` под меткой
    `acceptance_tests/test_<…>.py` либо меткой снимка
    `<каталог задач>/<id>/acceptance_tests/test_<…>.py`; id и имя случайны.

    Ловит мутацию: правила размера применяются к файлам планки (фильтр
    планки снят или узнаёт одну из двух форм метки) — строка размера есть.
    """
    seed, rng = seeded()
    task_id = "01" + "".join(rng.choice(ULID_CHARS) for _ in range(24))
    name = f"test_{word(rng)}.py"
    label = (f"acceptance_tests/{name}" if kind == "relative" else
             "/".join(("tasks", task_id, "acceptance_tests", name)))
    assert size_lines(label, task_id) == [], f"зерно {seed}: {label}"


@pytest.mark.parametrize("inner", ["", "acceptance_tests/"])
def test_ac4_long_lived_label_keeps_size_line(inner):
    """Долгоживущий файл `tests/` без метки размера получает строку размера, в том числе с сегментом `acceptance_tests/` внутри пути.

    Сценарий: тот же образец под меткой `tests/test_<id>_<имя>.py` и
    `tests/acceptance_tests/test_<id>_<имя>.py`; id и имя случайны.

    Ловит мутацию: путь с сегментом `acceptance_tests/` теряет размер (поиск
    подстроки вместо привязки к началу метки) — у второй метки строки нет;
    правило размера снято целиком — строки нет у обеих.
    """
    seed, rng = seeded()
    task_id = "01" + "".join(rng.choice(ULID_CHARS) for _ in range(24))
    label = f"tests/{inner}test_{task_id.lower()}_{word(rng)}.py"
    assert size_lines(label, task_id), f"зерно {seed}: {label}"
