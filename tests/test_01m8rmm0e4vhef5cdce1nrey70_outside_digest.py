"""Сумма кода вне тестовых функций `guard.code_outside_tests_digest` (AC-1).

Группа: долгоживущий
Красен до реализации: функции `guard.code_outside_tests_digest` ещё нет — каждый тест падает на `AttributeError` при обращении к ней.

Малые тесты без git и без песочницы: вход — байты фикстурного файла с
функциями модуля и двумя классами (`BASE`), правки — литералы
`parametrize` (каждый вид правки — отдельный случай со своей заявкой
мутации). Перестановка тестовых функций строится из `random`; зерно
печатается и входит в текст провала. Провалидировано временным стабом
реализации по требованию 1 SPEC (снят, не закоммичен): все тесты зелёные.
"""
import io
import random
import re
import tokenize
import ast

import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")

DIGEST = re.compile(r"[0-9a-f]{64}")

BASE = '''"""Докстринг модуля фикстуры."""
import os

import pytest


def helper():
    return 1


@pytest.fixture
def thing():
    return 2


def test_alpha():
    assert helper() == 1


# комментарий между функциями


def test_beta():
    assert os.sep


class FirstTest:
    value = 1

    def setUp(self):
        self.x = 1

    def other(self):
        return 3

    def test_one(self):
        assert self.value == 1

    def test_two(self):
        assert self.x == 1


class SecondTest(object):

    def test_three(self):
        assert True
'''

TEST_BETA = '''def test_beta():
    assert os.sep


'''

TEST_TWO = '''    def test_two(self):
        assert self.x == 1
'''


def digest(data: bytes) -> tuple:
    return guard.code_outside_tests_digest(data)


def edited(old: str | None, new: str) -> bytes:
    """`BASE` с правкой: `old is None` — `new` в начало файла, `old == ""`
    — `new` в конец, иначе единственная замена `old` на `new`."""
    if old is None:
        return (new + BASE).encode("utf-8")
    if old == "":
        return (BASE + new).encode("utf-8")
    assert BASE.count(old) == 1, f"фикстура: «{old}» в BASE не единственна"
    return BASE.replace(old, new).encode("utf-8")


@pytest.mark.parametrize("case, old, new, claim", [
    ("импорт", "import os\n", "import os\nimport sys\n",
     "вычитается любой импорт как «служебный»"),
    ("помощник", "def helper():\n    return 1", "def helper():\n    return 5",
     "вычитается всякая функция модуля, не только test_…"),
    ("фикстура", "def thing():\n    return 2", "def thing():\n    return 7",
     "вычитаются декорированные функции (фикстуры)"),
    ("pytestmark модуля", "import pytest\n",
     "import pytest\n\npytestmark = pytest.mark.size(\"small\")\n",
     "pytestmark исключён как «служебный»"),
    ("докстринг модуля", "Докстринг модуля фикстуры.", "Докстринг модуля правлен.",
     "докстринг модуля отброшен вместе с комментариями"),
    ("skip unittest над классом", "class FirstTest:",
     "@unittest.skip(\"пропуск\")\nclass FirstTest:",
     "уровень класса вычитается целиком — декоратор над классом не виден"),
    ("skip pytest над классом", "class FirstTest:",
     "@pytest.mark.skip(reason=\"пропуск\")\nclass FirstTest:",
     "декораторы класса отброшены"),
    ("базовый класс", "class SecondTest(object):", "class SecondTest(Exception):",
     "базовые классы отброшены"),
    ("атрибут класса", "    value = 1\n", "    value = 2\n",
     "вычитается тело класса целиком"),
    ("setUp", "        self.x = 1\n", "        self.x = 9\n",
     "вычитаются все методы класса, не только test_…"),
    ("нетестовый метод", "        return 3\n", "        return 4\n",
     "вычитаются все методы класса, не только test_…"),
    ("новый класс", "", "\n\nclass ExtraTest:\n    marker = 1\n",
     "классы целиком вне суммы"),
    ("переприсваивание имени на уровне модуля", "", "\n\ntest_alpha = None\n",
     "вычитается любой оператор с именем test_…, а не только def"),
    ("переприсваивание имени на уровне класса", "", "\n    test_three = None\n",
     "в теле класса вычитается любой оператор с именем test_…"),
    ("del имени тестовой функции", "", "\n\ndel test_beta\n",
     "вычитается любой оператор, называющий test_…"),
])
def test_ac1_code_outside_tests_change_changes_digest(case, old, new, claim):
    """Правка кода вне тестовых функций — другая сумма.

    Сценарий: сумма `BASE` и сумма `BASE` с одной правкой вида `case`
    (импорт, помощник, фикстура, `pytestmark`, докстринг модуля,
    декоратор пропуска unittest/pytest над классом, базовый класс,
    атрибут класса, `setUp`, нетестовый метод, новый класс,
    переприсваивание имени тестовой функции после её `def` на уровне
    модуля и класса, `del` имени). Обе суммы — 64 знака `[0-9a-f]` с
    пустой причиной; суммы различны.

    Ловит мутацию: заявка случая в `claim` — вычитание захватывает код
    вне тестовых функций, и сумма правленого файла равна сумме базы.
    """
    before = digest(BASE.encode("utf-8"))
    after = digest(edited(old, new))
    assert before[1] == "" and DIGEST.fullmatch(before[0] or ""), f"{case}: {before}"
    assert after[1] == "" and DIGEST.fullmatch(after[0] or ""), f"{case}: {after}"
    assert after[0] != before[0], f"{case}: сумма не изменилась — мутация «{claim}»"


MOVED_BETA = BASE.replace(TEST_BETA, "") + "\n\n" + TEST_BETA.rstrip("\n") + "\n"


@pytest.mark.parametrize("case, data, claim", [
    ("добавлена тестовая функция",
     (BASE + "\n\ndef test_gamma():\n    assert 2\n").encode("utf-8"),
     "сумма от всего файла"),
    ("правлена тестовая функция",
     BASE.replace("assert helper() == 1", "assert helper() == 1, 'правка'").encode("utf-8"),
     "тестовые функции модуля не вычитаются"),
    ("удалена тестовая функция",
     BASE.replace(TEST_BETA, "").encode("utf-8"),
     "сумма от всего файла"),
    ("перенесена тестовая функция", MOVED_BETA.encode("utf-8"),
     "в сумму попадает порядок тестовых функций"),
    ("добавлен тестовый метод",
     BASE.replace("    def test_one(self):",
                  "    def test_new(self):\n        assert 0\n\n    def test_one(self):"
                  ).encode("utf-8"),
     "тестовые методы классов не вычитаются"),
    ("правлен тестовый метод",
     BASE.replace("assert self.value == 1", "assert self.value == 1, 'метод'").encode("utf-8"),
     "тестовые методы классов не вычитаются"),
    ("удалён тестовый метод",
     BASE.replace("\n" + TEST_TWO, "").encode("utf-8"),
     "тестовые методы классов не вычитаются"),
    ("перенесён тестовый метод",
     BASE.replace("\n" + TEST_TWO, "").replace(
         "    def test_one(self):", TEST_TWO + "\n    def test_one(self):").encode("utf-8"),
     "в сумму попадает порядок методов класса"),
    ("правлен комментарий",
     BASE.replace("# комментарий между функциями", "# другой комментарий").encode("utf-8"),
     "сумма от текста, а не от дерева"),
    ("пустые строки",
     BASE.replace("\n\ndef helper", "\n\n\n\n\ndef helper").replace(
         "    value = 1\n", "    value = 1\n\n\n").encode("utf-8"),
     "номера строк в дампе"),
    ("объявление utf-8",
     ("# -*- coding: utf-8 -*-\n" + BASE).encode("utf-8"),
     "сумма от текста или номера строк в дампе"),
    ("метка порядка байтов UTF-8",
     b"\xef\xbb\xbf" + BASE.encode("utf-8"),
     "сумма от байтов файла или метка порядка байтов не принята"),
])
def test_ac1_tests_comments_and_encoding_mark_keep_digest(case, data, claim):
    """Правка тестовых функций, комментариев, пустых строк и метки кодировки utf-8 — та же сумма.

    Сценарий: `BASE` и его вариант `case` — добавлена, правлена,
    удалена, перенесена тестовая функция модуля или тестовый метод
    класса, правлен комментарий, добавлены пустые строки, объявление
    `# -*- coding: utf-8 -*-` или метка порядка байтов UTF-8. Сумма
    варианта равна сумме `BASE`, причина пустая.

    Ловит мутацию: заявка случая в `claim` — сумма варианта расходится с
    суммой базы.
    """
    expected = digest(BASE.encode("utf-8"))
    got = digest(data)
    assert expected[1] == "" and DIGEST.fullmatch(expected[0] or ""), f"{expected}"
    assert got == expected, f"{case}: {got} != {expected} — мутация «{claim}»"


@pytest.mark.parametrize("with_dups, without_dups", [
    ("X = 1\n\n\ndef test_dup():\n    return 1\n\n\nY = 2\n\n\ndef test_dup():\n    return 2\n",
     "X = 1\n\n\nY = 2\n"),
    ("class DupTest:\n    attr = 1\n\n    def test_dup(self):\n        return 1\n\n"
     "    def test_dup(self):\n        return 2\n",
     "class DupTest:\n    attr = 1\n"),
])
def test_ac1_both_same_name_definitions_subtracted(with_dups, without_dups):
    """Два одноимённых определения тестовой функции (модуля или метода класса) вычитаются оба.

    Сценарий: файл с двумя `def test_dup` с разными телами и тот же
    файл без обоих определений — суммы равны.

    Ловит мутацию: вычитание по словарю отбора
    (`_collect_qualified_test_functions` хранит последнее одноимённое
    определение) — первое определение остаётся в дереве, сумма другая.
    """
    assert digest(with_dups.encode("utf-8")) == digest(without_dups.encode("utf-8"))
    assert DIGEST.fullmatch(digest(without_dups.encode("utf-8"))[0] or "")


def test_ac1_random_permutation_of_test_functions_keeps_digest():
    """Случайная перестановка тестовых функций и методов — та же сумма.

    Сценарий: модуль из помощника, 3–7 тестовых функций со случайными
    телами и класса с атрибутом и 2–5 тестовыми методами; тестовые
    функции модуля и методы класса переставлены случайно (код вне них —
    на месте). Суммы исходного и переставленного файла равны; зерно —
    в тексте провала.

    Ловит мутацию: в сумму попадает порядок или положение тестовых
    функций (вычитаются не узлы, а строки диапазона, сдвинутые
    перестановкой).
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    functions = [f"def test_f{n}():\n    assert {rng.randint(0, 999)} >= 0\n\n\n"
                 for n in range(rng.randint(3, 7))]
    methods = [f"    def test_m{n}(self):\n        assert {rng.randint(0, 999)} >= 0\n\n"
               for n in range(rng.randint(2, 5))]

    def source(funcs, meths) -> bytes:
        return ("import os\n\n\ndef helper():\n    return os.sep\n\n\n" + "".join(funcs)
                + "class PermTest:\n    attr = 1\n\n" + "".join(meths)).encode("utf-8")

    shuffled_f, shuffled_m = functions[:], methods[:]
    rng.shuffle(shuffled_f)
    rng.shuffle(shuffled_m)
    original = digest(source(functions, methods))
    assert original[1] == "" and DIGEST.fullmatch(original[0] or ""), f"зерно: {seed}; {original}"
    assert digest(source(shuffled_f, shuffled_m)) == original, f"зерно: {seed}"


@pytest.mark.parametrize("case, data, needle, claim", [
    ("utf-7 с кодом в комментарии",
     b"# -*- coding: utf-7 -*-\n# +AAo-X = 2\nX = 1\n",
     "объявление кодировки utf-7",
     "разбор декодированного как UTF-8 текста вместо байтов — код за +AAo- не виден"),
    ("latin-1", b"# -*- coding: latin-1 -*-\nX = 1\n", "",
     "объявление кодировки, отличное от utf-8, принято"),
    ("недекодируемый байт в комментарии", b"X = 1\n# \xff\n", "",
     "байты не декодируются целиком перед разбором"),
    ("неразбираемые байты", b"def broken(:\n    pass\n", "",
     "ошибка разбора выходит исключением или даёт сумму"),
])
def test_ac1_refused_encoding_or_unparsable_bytes(case, data, needle, claim):
    """Объявление кодировки не utf-8, недекодируемые и неразбираемые байты — (None, причина).

    Сценарий: `utf-7` с комментарием `# +AAo-<оператор>` — причина несёт
    «объявление кодировки utf-7»; `latin-1`, байт `\\xff` внутри
    комментария, текст, который не разбирается, — (None, непустая
    причина); исключение из функции не выходит.

    Ловит мутацию: заявка случая в `claim`.
    """
    got = digest(data)
    assert got[0] is None, f"{case}: сумма вместо отказа — мутация «{claim}»"
    assert got[1], f"{case}: пустая причина"
    assert needle in got[1], f"{case}: нет «{needle}» в «{got[1]}»"


def _exception_text(data: bytes) -> str:
    """Текст исключения, которым интерпретатор отвергает `data` — по шагам
    требования 1: `tokenize.detect_encoding`, затем `ast.parse`."""
    try:
        tokenize.detect_encoding(io.BytesIO(data).readline)
        ast.parse(data)
    except (SyntaxError, ValueError) as exc:
        return str(exc)
    raise AssertionError("фикстура: вход разбирается без исключения")


@pytest.mark.parametrize("case, data", [
    ("неизвестная кодировка", b"# coding: foobar\nX = 1\n"),
    ("метка порядка байтов с latin-1", b"\xef\xbb\xbf# coding: latin-1\nX = 1\n"),
    ("нулевой байт", b"X = 1\n\x00\n"),
])
def test_ac1_parse_failures_return_reason_without_exception(case, data):
    """Три сбоя разбора (решение Оператора 2) — (None, причина с текстом исключения), исключение не выходит.

    Сценарий: `# coding: foobar` и метка порядка байтов UTF-8 вместе с
    `# coding: latin-1` (`SyntaxError` из `tokenize.detect_encoding`),
    нулевой байт в тексте (`ValueError` или `SyntaxError` разбора).
    Функция возвращает пару, причина содержит текст исключения, которым
    интерпретатор отвергает эти байты.

    Ловит мутацию: сбой кодировки или нулевой байт роняет advance
    трейсбеком — исключение выходит из функции, тест падает на вызове.
    """
    expected = _exception_text(data)
    got = digest(data)
    assert got[0] is None, f"{case}: {got}"
    assert expected in got[1], f"{case}: нет текста исключения «{expected}» в «{got[1]}»"
