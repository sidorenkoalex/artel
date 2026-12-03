"""Правило «случайный вход без закреплённого зерна»: `orchestrator.test_lint.random_input_findings(source, rel, base)` на исходниках-литералах (AC-1 — AC-4).

Группа: долгоживущий
Красен до реализации: функции test_lint.random_input_findings ещё нет — первая проверка каждого теста «функция есть» падает.

Малые тесты на функцию, без песочницы: исходник файла тестов — литерал
`parametrize`, путь — `tests/test_sample.py`. Строка ожидаемой находки
отмечена в самом исходнике комментарием `# <-<метка>` (комментарий правило
не судит), номер строки считается по метке в тесте. Ключ находки —
«<путь>::<функция>» либо «<путь>::<Класс>::<метод>»; набор ключей вывода
сверяется целиком, так что находка не у той функции тоже краснит тест.

Провалидировано временным стабом реализации (правило в test_lint, подключение
в узле, условие повтора на рубеже; снят, не закоммичен): все тесты файла
зелёные; мутации «узел без базы» и «декораторы не обходятся» краснят тесты.
"""
import pytest

from orchestrator import test_lint

pytestmark = pytest.mark.size("small")

REL = "tests/test_sample.py"
PHRASE = "случайный вход без закреплённого зерна"


def line_of(source: str, tag: str) -> int:
    """Номер строки исходника, оканчивающейся меткой `# <-<tag>`."""
    marker = f"# <-{tag}"
    lines = [n for n, text in enumerate(source.splitlines(), start=1)
             if text.rstrip().endswith(marker)]
    assert len(lines) == 1, f"образец: метка {marker} не одна: {lines}"
    return lines[0]


def check_findings(result: dict, source: str, expected: dict) -> None:
    """Ключи вывода — ровно ожидаемые функции; у каждой есть находка со
    строкой своей метки; каждая находка несёт слова правила."""
    keys = {f"{REL}::{name}": tag for name, tag in expected.items()}
    assert set(result) == set(keys), f"ключи: {sorted(result)}\n{source}"
    for key, tag in keys.items():
        line = line_of(source, tag)
        assert any(text.startswith(f"строка {line}:") for text in result[key]), \
            f"{key}: нет находки строки {line}: {result[key]}\n{source}"
    for key, texts in result.items():
        for text in texts:
            assert PHRASE in text, f"{key}: «{text}» без слов правила"


# ---------------------------------------------------------------- AC-1

BODY_CALL = '''import random


def test_x():
    value = random.randrange(10)  # <-hit
    assert value >= 0
'''

RANDOM_NO_ARG = '''import random


def test_x():
    rng = random.Random()  # <-hit
    assert rng.random() < 1
'''

RANDOM_NAME_ARG = '''import random


def test_x():
    seed = 3
    rng = random.Random(seed)  # <-hit
    assert rng.random() < 1
'''

SYSTEM_RANDOM = '''import random


def test_x():
    rng = random.SystemRandom()  # <-hit
    assert rng.random() < 1
'''

SECRETS_CALL = '''import secrets


def test_x():
    token = secrets.token_hex(4)  # <-hit
    assert token
'''

MODULE_ALIAS = '''import random as rnd


def test_x():
    value = rnd.randrange(10)  # <-hit
    assert value >= 0
'''

FROM_IMPORT = '''from random import randrange


def test_x():
    value = randrange(10)  # <-hit
    assert value >= 0
'''

FROM_IMPORT_ALIAS = '''from random import choice as pick


def test_x():
    value = pick([1, 2])  # <-hit
    assert value in (1, 2)
'''

NESTED_FUNCTION = '''import random


def test_x():
    def inner():
        return random.randrange(10)  # <-hit
    assert inner() >= 0
'''

LAMBDA = '''import random


def test_x():
    draw = lambda: random.random()  # <-hit
    assert draw() < 1
'''

METHOD = '''import random


class TestX:
    def test_m(self):
        value = random.randrange(10)  # <-hit
        assert value >= 0
'''

DECORATOR = '''import random

import pytest


@pytest.mark.parametrize("x", [random.randrange(9)])  # <-hit
def test_x(x):
    assert x >= 0
'''

DEFAULT_PARAM = '''import random


def test_x(x=random.random()):  # <-hit
    assert x < 1
'''

KEY_WITHOUT_CALL = '''import random


def test_x():
    xs = [3, 1, 2]
    ordered = sorted(xs, key=random.random)  # <-hit
    assert len(ordered) == 3
'''

MAP_WITHOUT_CALL = '''import random


def test_x():
    xs = [[1, 2], [3, 4]]
    picked = list(map(random.choice, xs))  # <-hit
    assert len(picked) == 2
'''


UNSEEDED = {
    "вызов в теле": BODY_CALL,
    "Random без аргумента": RANDOM_NO_ARG,
    "Random с аргументом-именем": RANDOM_NAME_ARG,
    "SystemRandom": SYSTEM_RANDOM,
    "secrets": SECRETS_CALL,
    "псевдоним модуля": MODULE_ALIAS,
    "импорт из модуля": FROM_IMPORT,
    "импорт из модуля под псевдонимом": FROM_IMPORT_ALIAS,
    "вложенная функция": NESTED_FUNCTION,
    "лямбда": LAMBDA,
    "метод класса": METHOD,
    "декоратор parametrize": DECORATOR,
    "умолчание параметра": DEFAULT_PARAM,
    "обращение без вызова: key=": KEY_WITHOUT_CALL,
    "обращение без вызова: map": MAP_WITHOUT_CALL,
}


@pytest.mark.parametrize("case, qualname", [
    ("вызов в теле", "test_x"),
    ("Random без аргумента", "test_x"),
    ("Random с аргументом-именем", "test_x"),
    ("SystemRandom", "test_x"),
    ("secrets", "test_x"),
    ("псевдоним модуля", "test_x"),
    ("импорт из модуля", "test_x"),
    ("импорт из модуля под псевдонимом", "test_x"),
    ("вложенная функция", "test_x"),
    ("лямбда", "test_x"),
    ("метод класса", "TestX::test_m"),
    ("декоратор parametrize", "test_x"),
    ("умолчание параметра", "test_x"),
    ("обращение без вызова: key=", "test_x"),
    ("обращение без вызова: map", "test_x"),
])
def test_ac1_unseeded_input_is_finding(case, qualname):
    """Вызов либо обращение к функции `random`/`secrets` без закреплённого зерна в узле функции — находка с ключом функции верхнего уровня и номером строки.

    Сценарий: исходник без базы с одной функцией верхнего уровня (либо
    методом класса); вывод — ровно один ключ этой функции, у него находка
    со строкой отмеченного выражения, текст несёт слова правила.

    Ловит мутацию: распознаётся только запись через имя модуля (псевдоним и
    импортированное имя не дают находки); вложенная функция и лямбда не
    обходятся либо дают ключ внутренней функции; `Random` с аргументом-
    именем принят за закреплённое зерно; обходится только тело —
    декоратор и умолчание параметра пропущены; распознаётся только вызов —
    `key=random.random` и `map(random.choice, …)` без находки; ключ метода
    без имени класса.
    """
    assert hasattr(test_lint, "random_input_findings"), "функции ещё нет"
    source = UNSEEDED[case]
    result = test_lint.random_input_findings(source, REL, None)
    check_findings(result, source, {qualname: "hit"})


ANNOTATION_ONLY = '''import random


def test_x(rng: random.Random):
    assert rng is not None
'''


def test_ac1_annotation_is_not_finding():
    """Аннотация параметра `rng: random.Random` без иных обращений к модулю находки не даёт — вывод пуст.

    Ловит мутацию: аннотация `random.Random` считается обращением к модулю
    без вызова и даёт находку функции `test_x`.
    """
    assert hasattr(test_lint, "random_input_findings"), "функции ещё нет"
    result = test_lint.random_input_findings(ANNOTATION_ONLY, REL, None)
    assert result == {}, f"аннотация дала находку: {result}"


# ---------------------------------------------------------------- AC-2

SEEDED_INT = '''import random


def test_x():
    rng = random.Random(7)
    xs = [1, 2, 3]
    rng.shuffle(xs)
    assert rng.randrange(10) >= 0 and rng.choice(xs) in xs
'''

SEEDED_STR = '''import random


def test_x():
    rng = random.Random("зерно")
    assert rng.random() < 1 and rng.randint(1, 9) >= 1
'''

IMPORT_ONLY = '''import random
import secrets


def test_x():
    assert 1 + 1 == 2
'''

WORD_IN_TEXT = '''import random


def test_x():
    """Без random.randrange(10) и random.choice(xs) — только слова."""
    # random.random() в комментарии
    text = "random.Random() и secrets.token_hex(4)"
    assert "random" in text
'''

OWN_CHOICE = '''import random


def choice(xs):
    return xs[0]


def test_x():
    assert choice([1, 2]) == 1
'''


CLEAN = {
    "Random(7) и методы объекта": SEEDED_INT,
    "Random(\"зерно\") и методы объекта": SEEDED_STR,
    "импорт без вызова": IMPORT_ONLY,
    "слово в строке, докстринге, комментарии": WORD_IN_TEXT,
    "своя функция choice": OWN_CHOICE,
}


@pytest.mark.parametrize("case", [
    "Random(7) и методы объекта",
    "Random(\"зерно\") и методы объекта",
    "импорт без вызова",
    "слово в строке, докстринге, комментарии",
    "своя функция choice",
])
def test_ac2_clean_samples_give_no_findings(case):
    """Закреплённое литералом зерно с методами объекта, импорт без вызова, слово random в тексте и своя функция `choice` — вывод пуст.

    Ловит мутацию: находкой считается сам импорт `random`/`secrets`; поиск
    подстроки вместо разбора (слово в строке, докстринге, комментарии даёт
    находку); конструктор `Random` с литералом считается находкой; вызов
    метода объекта с закреплённым зерном считается вызовом функции модуля;
    своя функция `choice` принята за `random.choice`.
    """
    assert hasattr(test_lint, "random_input_findings"), "функции ещё нет"
    result = test_lint.random_input_findings(CLEAN[case], REL, None)
    assert result == {}, f"{case}: {result}"


# ---------------------------------------------------------------- AC-3

MODULE_NAMES = '''import random

SEED = random.randrange(100)
RNG = random.Random(SEED)


def test_reads_rng():
    assert RNG.random() < 1  # <-rng


def test_reads_seed():
    assert SEED >= 0  # <-seed


def test_reads_nothing():
    assert 1 + 1 == 2
'''

MODULE_CASES = '''import random

import pytest

CASES = [random.randrange(9)]


@pytest.mark.parametrize("x", CASES)  # <-cases
def test_cases(x):
    assert x >= 0
'''

MODULE_PICK = '''import random

PICK = random.choice


def test_pick():
    assert PICK([1, 2]) in (1, 2)  # <-pick
'''

MODULE_FIXED = '''import random

RNG = random.Random(5)


def test_fixed():
    assert RNG.random() < 1
'''


MODULE_SOURCES = {
    "SEED и RNG от SEED": MODULE_NAMES,
    "имя в декораторе": MODULE_CASES,
    "функция модуля без вызова": MODULE_PICK,
    "закреплённое зерно": MODULE_FIXED,
}


@pytest.mark.parametrize("case, expected", [
    ("SEED и RNG от SEED", {"test_reads_rng": "rng", "test_reads_seed": "seed"}),
    ("имя в декораторе", {"test_cases": "cases"}),
    ("функция модуля без вызова", {"test_pick": "pick"}),
    ("закреплённое зерно", {}),
])
def test_ac3_module_level_names(case, expected):
    """Чтение имени уровня модуля со случайным значением — находка читающей функции на строке чтения; функция, не читающая таких имён, и имя с закреплённым зерном находки не дают.

    Ловит мутацию: присваивания уровня модуля не отслеживаются (`SEED`,
    `CASES`, `PICK` без находки); цепочка через второе имя не
    отслеживается (`RNG = random.Random(SEED)` без находки); имя с
    закреплённым зерном `RNG = random.Random(5)` считается находкой; имя,
    прочитанное в декораторе, не отслеживается; имя, которому присвоена
    функция модуля без вызова, не отслеживается; находку получает функция,
    которая этих имён не читает.
    """
    assert hasattr(test_lint, "random_input_findings"), "функции ещё нет"
    source = MODULE_SOURCES[case]
    result = test_lint.random_input_findings(source, REL, None)
    check_findings(result, source, expected)


# ---------------------------------------------------------------- AC-4

BASE_TWO = '''import random


def test_a():
    assert random.randrange(10) >= 0


def test_b():
    assert random.randrange(10) >= 0
'''

HEAD_B_CHANGED = '''import random


def test_a():
    assert random.randrange(10) >= 0


def test_b():
    assert random.randrange(10) < 10
'''

HEAD_C_ABOVE = '''import random


def test_c():
    assert random.randrange(10) != 10


def test_a():
    assert random.randrange(10) >= 0


def test_b():
    assert random.randrange(10) >= 0
'''

HEAD_A_RENAMED = '''import random


def test_z():
    assert random.randrange(10) >= 0


def test_b():
    assert random.randrange(10) >= 0
'''

BROKEN_BASE = '''import random


def test_a(:
    assert random.randrange(10) >= 0
'''


PAIRS = {
    "база равна голове": (BASE_TWO, BASE_TWO),
    "изменено тело одной функции": (HEAD_B_CHANGED, BASE_TWO),
    "добавлена функция выше обеих": (HEAD_C_ABOVE, BASE_TWO),
    "функция переименована": (HEAD_A_RENAMED, BASE_TWO),
    "база не разбирается": (BASE_TWO, BROKEN_BASE),
}


@pytest.mark.parametrize("case, expected", [
    ("база равна голове", []),
    ("изменено тело одной функции", ["test_b"]),
    ("добавлена функция выше обеих", ["test_c"]),
    ("функция переименована", ["test_z"]),
    ("база не разбирается", ["test_a", "test_b"]),
])
def test_ac4_base_spares_unchanged_functions(case, expected):
    """С базой находки дают только функции, которых нет в базе под тем же именем либо чей узел изменён; сдвиг номеров строк изменением не считается; неразбираемая база — все функции судятся.

    Сценарий: файл из двух функций с вызовом `random.randrange(10)` и
    варианты головы против базы; набор ключей вывода сверяется целиком.

    Ловит мутацию: база не учитывается (находки у неизменённых функций);
    наличие базы освобождает файл целиком (нет находки у изменённой,
    добавленной, переименованной); функции сравниваются только по имени
    (изменённое тело без находки); сравнение чувствительно к номерам строк
    (добавленная выше функция даёт находки `test_a` и `test_b`);
    неразбираемая база освобождает файл либо поднимает исключение.
    """
    assert hasattr(test_lint, "random_input_findings"), "функции ещё нет"
    head, base = PAIRS[case]
    result = test_lint.random_input_findings(head, REL, base)
    assert set(result) == {f"{REL}::{name}" for name in expected}, \
        f"{case}: {sorted(result)}"
    for key, texts in result.items():
        assert texts and all(PHRASE in text for text in texts), f"{key}: {texts}"
