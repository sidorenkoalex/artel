"""Сумма текста тестовой функции и формат перечня функций задачи (ADR-0033 п.9): `guard.long_lived_function_digests`, `guard.render_long_lived_functions_manifest`, `guard.parse_long_lived_functions_manifest`.

Группа: долгоживущий
Красен до реализации: в `scripts/guard.py` ещё нет `long_lived_function_digests`, `render_long_lived_functions_manifest`, `parse_long_lived_functions_manifest` и `LONG_LIVED_FUNCTIONS_MANIFEST_NAME` — каждый тест падает на `AttributeError` атрибута guard.

Чистые функции разбора — без песочницы, без git и БД. Ожидаемая сумма
считается здесь же независимо от реализации: байты делятся по байту
`\\n` с сохранением концов строк, берутся строки от первого декоратора
(или строки `def`) по `end_lineno` узла включительно, подряд. Имена
путей и вставок — из `random`; зерно печатается и входит в текст
каждого провала. Провалидировано временным стабом реализации (снят, не
закоммичен): все тесты файла зелёные.
"""
import ast
import hashlib
import random
import string

import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")

SPEC_MANIFEST_NAME = "long_lived_functions.sha256.txt"

# Два класса и функция модуля: одноимённые методы `test_same`, декоратор,
# комментарий между операторами и после последнего оператора тела,
# вложенная функция, вложенный класс, фикстура и помощник без `test_`.
BASE_SOURCE = '''"""Фикстура разбора."""
import pytest

LEVEL = 1


@pytest.fixture
def box():
    return {"level": LEVEL}


def helper():
    return LEVEL + 1


class Alpha:

    @pytest.mark.parametrize("value", [1, 2])
    def test_same(self, value):
        first = value
        # комментарий между операторами
        assert first == value
        # комментарий после последнего оператора

    def test_other(self):
        def test_nested():
            return 1
        assert test_nested() == 1

    class Inner:

        def test_deep(self):
            assert True


class Beta:

    def test_same(self):
        assert helper() == 2


def test_module(box):
    assert box["level"] == LEVEL
'''

ALPHA_SAME = "Alpha::test_same"
ALPHA_OTHER = "Alpha::test_other"
BETA_SAME = "Beta::test_same"
MODULE_FUNC = "test_module"
EXPECTED_NAMES = {ALPHA_SAME, ALPHA_OTHER, BETA_SAME, MODULE_FUNC}

MODULE_FUNC_TEXT = '''def test_module(box):
    assert box["level"] == LEVEL
'''


def word(rng: random.Random, size: int = 8) -> str:
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(size))


def manual_digests(data: bytes) -> dict[str, str]:
    """{квалифицированное имя: sha256} по требованию 2, независимо от
    реализации: строки — сегменты по байту `\\n` со своим `\\n`."""
    chunks = data.split(b"\n")
    lines = [chunk + b"\n" for chunk in chunks[:-1]] + [chunks[-1]]
    digests = {}
    for name, node in guard.qualified_test_methods(data.decode("utf-8")).items():
        start = node.decorator_list[0].lineno if node.decorator_list else node.lineno
        body = b"".join(lines[start - 1:node.end_lineno])
        digests[name] = hashlib.sha256(body).hexdigest()
    return digests


def digests_by_name(path: str, text: str | bytes) -> dict[str, str]:
    """Ответ реализации с идентификаторами без префикса `<путь>::`."""
    data = text.encode("utf-8") if isinstance(text, str) else text
    found, reason = guard.long_lived_function_digests(path, data)
    assert found is not None, f"разбор отказал: {reason}"
    assert reason == ""
    prefix = f"{path}::"
    assert all(key.startswith(prefix) for key in found), sorted(found)
    return {key[len(prefix):]: digest for key, digest in found.items()}


def random_path(rng: random.Random) -> str:
    return f"tests/test_{word(rng)}_{word(rng, 4)}.py"


def edited(kind: str, token: str) -> tuple[str, set]:
    """(текст после правки `kind`, имена, чья сумма обязана смениться)."""
    if kind == "тело":
        return (BASE_SOURCE.replace("        first = value\n",
                                    f"        first = value  # {token}\n"),
                {ALPHA_SAME})
    if kind == "комментарий между операторами":
        return (BASE_SOURCE.replace("# комментарий между операторами",
                                    f"# комментарий {token}"), {ALPHA_SAME})
    if kind == "декоратор":
        return (BASE_SOURCE.replace('parametrize("value", [1, 2])',
                                    f'parametrize("value", [1, 2, 3])  # {token}'),
                {ALPHA_SAME})
    if kind == "другая функция":
        return (BASE_SOURCE.replace("        assert test_nested() == 1\n",
                                    f"        assert test_nested() == 1  # {token}\n"),
                {ALPHA_OTHER})
    if kind == "код уровня модуля":
        return (BASE_SOURCE.replace("LEVEL = 1\n", f"LEVEL = 1  # {token}\n")
                .replace("    return LEVEL + 1\n", f"    return LEVEL + 1  # {token}\n"),
                set())
    if kind == "комментарий после последнего оператора":
        return (BASE_SOURCE.replace("# комментарий после последнего оператора",
                                    f"# хвост {token}"), set())
    if kind == "перенос функции":
        moved = BASE_SOURCE.replace("\n\n" + MODULE_FUNC_TEXT, "\n")
        moved = moved.replace("\n\nclass Alpha:", f"\n\n{MODULE_FUNC_TEXT}\n\nclass Alpha:")
        return moved, set()
    raise AssertionError(kind)


@pytest.mark.parametrize("kind", [
    "тело",
    "комментарий между операторами",
    "декоратор",
    "другая функция",
    "код уровня модуля",
    "комментарий после последнего оператора",
    "перенос функции",
])
def test_ac1_edit_changes_only_own_function_digest(kind):
    """Правка одного места текста меняет сумму ровно тех функций, которые она задела.

    Сценарий: текст из двух классов и функции модуля; правка тела,
    комментария между операторами или декоратора одной функции меняет
    только её сумму; правка другой функции — только той;
    правка кода уровня модуля, комментария после последнего оператора
    тела и перенос `test_module` в другое место файла не меняют ни одной
    суммы. Вставка — случайное слово.

    Ловит мутацию: сумма считается от всего файла или от дампа
    синтаксического дерева (правка кода модуля или комментария меняет
    суммы / правка комментария между операторами не меняет); декораторы
    не входят в диапазон (правка декоратора не меняет сумму); диапазон —
    до начала следующего узла (комментарий после тела меняет сумму).
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    path = random_path(rng)
    text, changed = edited(kind, word(rng))
    assert text != BASE_SOURCE, f"зерно: {seed}: фикстура правки {kind} не сработала"
    before = digests_by_name(path, BASE_SOURCE)
    after = digests_by_name(path, text)
    assert set(before) == EXPECTED_NAMES, f"зерно: {seed}: {sorted(before)}"
    assert set(after) == EXPECTED_NAMES, f"зерно: {seed}: {sorted(after)}"
    differ = {name for name in EXPECTED_NAMES if before[name] != after[name]}
    assert differ == changed, f"зерно: {seed}, правка {kind}: сменились {sorted(differ)}"


def test_ac1_digest_equals_manual_bytes_lf_crlf_and_no_final_newline():
    """Сумма — SHA-256 байтов строк функции без перекодировки концов строк.

    Сценарий: тот же текст в LF, в CRLF и с последней функцией без
    завершающего перевода строки; каждый ответ равен сумме, посчитанной
    здесь вручную по байтам строк (`manual_digests`); суммы CRLF и LF у
    каждой функции различны; у функции последней строкой файла без `\\n`
    сумма — от байтов без него.

    Ловит мутацию: текст перекодирован (CRLF -> LF) перед суммой —
    суммы CRLF и LF совпадают; к последней строке дописывается перевод
    строки — сумма функции в конце файла без `\\n` расходится с ручной.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    path = random_path(rng)
    lf = BASE_SOURCE.encode("utf-8")
    crlf = BASE_SOURCE.replace("\n", "\r\n").encode("utf-8")
    tail = BASE_SOURCE.rstrip("\n").encode("utf-8")
    for label, data in (("LF", lf), ("CRLF", crlf), ("без \\n в конце", tail)):
        assert digests_by_name(path, data) == manual_digests(data), \
            f"зерно: {seed}: {label}"
    lf_digests, crlf_digests = digests_by_name(path, lf), digests_by_name(path, crlf)
    for name in EXPECTED_NAMES:
        assert lf_digests[name] != crlf_digests[name], f"зерно: {seed}: {name}"
    last = digests_by_name(path, tail)[MODULE_FUNC]
    assert last == hashlib.sha256(MODULE_FUNC_TEXT.rstrip("\n").encode("utf-8")).hexdigest(), \
        f"зерно: {seed}"


def test_ac1_identifiers_follow_qualified_test_methods():
    """Идентификаторы — `<путь>::<функция>` и `<путь>::<Класс>::<метод>` по `qualified_test_methods`.

    Сценарий: в тексте одноимённые методы `test_same` двух классов,
    функция модуля, фикстура `box`, помощник `helper`, вложенная функция
    `test_nested` и метод вложенного класса `test_deep`. Ответ — четыре
    идентификатора с префиксом случайного пути; набор имён без префикса
    равен ключам `guard.qualified_test_methods` на том же тексте;
    одноимённые методы — два разных идентификатора.

    Ловит мутацию: свой отбор тестовых функций вместо
    `qualified_test_methods` (обход `ast.walk` берёт вложенные
    `test_nested`/`test_deep`, или ключ без класса склеивает два
    `test_same` в один).
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    path = random_path(rng)
    found, reason = guard.long_lived_function_digests(path, BASE_SOURCE.encode("utf-8"))
    assert reason == "", f"зерно: {seed}: {reason}"
    assert set(found) == {f"{path}::{name}" for name in EXPECTED_NAMES}, \
        f"зерно: {seed}: {sorted(found)}"
    assert {key[len(path) + 2:] for key in found} == \
        set(guard.qualified_test_methods(BASE_SOURCE)), f"зерно: {seed}"
    assert found[f"{path}::{ALPHA_SAME}"] != found[f"{path}::{BETA_SAME}"], f"зерно: {seed}"


@pytest.mark.parametrize("label, data", [
    ("SyntaxError", b"def test_broken(:\n    pass\n"),
    ("одиночный \\r в комментарии", b"def test_one():\n    assert True  # a\r# b\n"),
    ("одиночный \\r вне функций", b"X = 1\r\n# c\r# d\n\n\ndef test_one():\n    assert True\n"),
])
def test_ac1_unparsable_text_refused_with_path(label, data):
    """Текст, который не разбирается, и текст с одиночным `\\r` вне перевода строки — (None, причина с путём).

    Сценарий: текст с синтаксической ошибкой; текст с `\\r`, за которым
    нет `\\n` (в теле функции и вне функций, рядом с законным CRLF).
    Ответ — `None` и непустая причина, называющая путь.

    Ловит мутацию: неразбираемый текст принят за «тестов нет» (`({}, "")`)
    — сверка молча пропускает испорченный файл; одиночный `\\r` не
    проверяется — `ast` считает его переводом строки, и номера строк
    расходятся с делением по байту `\\n`.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    path = random_path(random.Random(seed))
    found, reason = guard.long_lived_function_digests(path, data)
    assert found is None, f"зерно: {seed}, {label}: {found}"
    assert path in reason, f"зерно: {seed}, {label}: {reason!r}"


def test_ac1_text_without_test_functions_is_empty_not_error():
    """Разбираемый текст без тестовых функций — ({}, "").

    Сценарий: модуль с фикстурой, помощником и классом без методов
    `test_*`. Ответ — пустой словарь и пустая причина, не отказ.

    Ловит мутацию: «нет тестовых функций» и «не разбирается» — один ответ
    (`None`) — законный файл без тестов отклоняет выход и сверку.
    """
    text = ('import pytest\n\n\n@pytest.fixture\ndef box():\n    return 1\n\n\n'
            'class Helper:\n\n    def check(self):\n        return 2\n')
    assert ast.parse(text)
    assert guard.long_lived_function_digests("tests/test_x_y.py",
                                             text.encode("utf-8")) == ({}, "")


def random_identifiers(rng: random.Random) -> dict[str, str]:
    digests = {}
    for _ in range(rng.randint(1, 8)):
        path = random_path(rng)
        if rng.random() < 0.5:
            ident = f"{path}::test_{word(rng)}"
        else:
            ident = f"{path}::{word(rng).capitalize()}::test_{word(rng)}"
        digests[ident] = hashlib.sha256(word(rng, 16).encode()).hexdigest()
    return digests


def test_ac2_render_sorted_and_parses_back():
    """Запись перечня функций упорядочена по идентификатору и разбирается в тот же словарь.

    Сценарий: случайный набор идентификаторов обеих форм; каждая строка
    записи — `<sha256>␣␣<идентификатор>`, строки по возрастанию
    идентификатора, разбор записи возвращает исходный словарь и пустую
    причину; пустой набор — пустой текст, разбор пустого текста — `({},
    "")`. Имя файла перечня — `long_lived_functions.sha256.txt`.

    Ловит мутацию: строки пишутся в порядке словаря, а не по
    идентификатору; разделитель — один пробел; разбор теряет класс в
    идентификаторе `<путь>::<Класс>::<метод>`.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    digests = random_identifiers(rng)
    text = guard.render_long_lived_functions_manifest(digests)
    lines = text.splitlines()
    assert lines == [f"{digests[i]}  {i}" for i in sorted(digests)], f"зерно: {seed}"
    assert guard.parse_long_lived_functions_manifest(text) == (digests, ""), f"зерно: {seed}"
    assert guard.render_long_lived_functions_manifest({}) == ""
    assert guard.parse_long_lived_functions_manifest("") == ({}, "")
    assert guard.LONG_LIVED_FUNCTIONS_MANIFEST_NAME == SPEC_MANIFEST_NAME


@pytest.mark.parametrize("label, line", [
    ("один пробел", "{sha} tests/test_a_b.py::test_x"),
    ("без ::", "{sha}  tests/test_a_b.py"),
    ("короткая сумма", "abc123  tests/test_a_b.py::test_x"),
    ("комментарий", "# комментарий"),
    ("пустой сегмент имени", "{sha}  tests/test_a_b.py::"),
    ("три сегмента имени", "{sha}  tests/test_a_b.py::A::B::C"),
])
def test_ac2_malformed_line_refused(label, line):
    """Строка не вида `<64 знака sha256>␣␣<путь>::<имя>[::<имя>]` — разбор отвечает (None, причина).

    Сценарий: годная строка случайного идентификатора, к ней — одна
    испорченная строка (один пробел, нет `::`, короткая сумма,
    комментарий, пустой сегмент имени, три сегмента имени). Разбор всего
    текста — `None` и непустая причина.

    Ловит мутацию: нестрогий разбор пропускает порчу (строка игнорируется
    или принимается) — перечень читается как «функций меньше», и сверка
    молча слабеет; разбор принимает пустое имя или три сегмента.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    good = guard.render_long_lived_functions_manifest(random_identifiers(rng))
    sha = hashlib.sha256(word(rng).encode()).hexdigest()
    text = good + line.format(sha=sha) + "\n"
    parsed, reason = guard.parse_long_lived_functions_manifest(text)
    assert parsed is None, f"зерно: {seed}, {label}: {parsed}"
    assert reason, f"зерно: {seed}, {label}"
