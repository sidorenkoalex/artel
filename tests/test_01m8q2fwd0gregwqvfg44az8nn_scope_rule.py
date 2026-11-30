"""Правило guard о фикстуре с `scope=` шире функции: отказ с текстом «фикстура уровня <scope> запрещена — только уровня функции».

Группа: долгоживущий
Красен до реализации: правило `scope=` сейчас пишет «фикстура уровня <scope> — только через …» — строки «… запрещена — только уровня функции» среди ошибок нет (отрицательный тест уровня функции зелёный и сейчас: неизменной части нет ни в одной строке).

Свойство чистое — разбор исходника строкой в памяти публичным входом
`scripts.guard.pytest_style_errors_from_files`, песочница не нужна. Имена
фикстур, функций, тестов и констант уровня берутся из `random` при каждом
запуске; зерно печатается и входит в текст провала.
"""
import random
import re

import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")

FIXED_PART = "запрещена — только уровня функции"


def seeded():
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    return seed, random.Random(seed)


def word(rng, length=7):
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz")
                   for _ in range(length))


def fixture_source(rng, form, scope):
    """Исходник с фикстурой: `scope` — текст выражения аргумента или
    `None` (вызов без `scope`); форма — декоратор, декоратор через
    псевдоним `import pytest as pt`, присваивание `pytest.fixture(…)(f)`."""
    name, test = f"fx_{word(rng)}", f"test_{word(rng)}"
    arg = "" if scope is None else f"scope={scope}"
    prefix = "pt" if form == "alias" else "pytest"
    head = "import pytest as pt\n" if form == "alias" else "import pytest\n"
    if scope is not None and re.fullmatch(r"[A-Z_]+", scope):
        head += f"\n{scope} = \"module\"\n"
    if form == "assign":
        raw = f"raw_{word(rng)}"
        body = (f"\n\ndef {raw}():\n    return {rng.randrange(1000)}\n\n\n"
                f"{name} = {prefix}.fixture({arg})({raw})\n")
    else:
        body = (f"\n\n@{prefix}.fixture({arg})\ndef {name}():\n"
                f"    return {rng.randrange(1000)}\n")
    return head + body + f"\n\ndef {test}({name}):\n    assert {name}\n"


def errors_of(rng, source):
    label = f"tests/test_{word(rng)}.py"
    return guard.pytest_style_errors_from_files([(label, source)])


@pytest.mark.parametrize("form", ["decorator", "alias", "assign"])
@pytest.mark.parametrize("scope", ["module", "class", "package", "session"])
def test_ac3_wide_scope_literal_refused_with_full_text(form, scope):
    """Литерал `scope=` шире функции — среди ошибок полная строка отказа с этим уровнем.

    Сценарий: `@pytest.fixture(scope="<уровень>")`, тот же декоратор через
    `import pytest as pt` и присваивание `x = pytest.fixture(scope=…)(f)`;
    уровни `module`, `class`, `package`, `session`. Среди ошибок
    `pytest_style_errors_from_files` есть строка, содержащая «фикстура
    уровня <уровень> запрещена — только уровня функции» целиком.

    Ловит мутацию: ожидание сужено до подстроки — тест, ищущий только «запрещена», пропустил бы отказ с чужим уровнем; здесь уровень входит в искомую строку, и отказ «фикстура уровня function …» вместо «… module …» краснеет.
    Ловит мутацию: правило `scope=` снято или оставлен старый текст со
    ссылкой на ADR — строки нет; уровень пропущен у псевдонима модуля или у
    присваивания — строки нет в этой форме.
    """
    seed, rng = seeded()
    source = fixture_source(rng, form, f'"{scope}"')
    errors = errors_of(rng, source)
    expected = f"фикстура уровня {scope} запрещена — только уровня функции"
    assert any(expected in line for line in errors), \
        f"зерно {seed}\n{source}\n{errors}"


@pytest.mark.parametrize("form", ["decorator", "alias", "assign"])
def test_ac3_non_literal_scope_refused_with_expression(form):
    """`scope=` не литералом — полная строка отказа с текстом выражения на месте уровня.

    Сценарий: `scope=<ИМЯ>`, где имя — случайная константа модуля; формы —
    декоратор, псевдоним, присваивание. Среди ошибок есть строка «фикстура
    уровня <ИМЯ> запрещена — только уровня функции» (обратные кавычки
    вокруг выражения допускаются).

    Ловит мутацию: отказ только литералам из перечня — не литерал проходит
    без строки; либо на месте уровня не текст выражения (пусто, `None`,
    значение константы) — имени в строке нет.
    """
    seed, rng = seeded()
    level = f"LEVEL_{word(rng).upper()}"
    source = fixture_source(rng, form, level)
    errors = errors_of(rng, source)
    pattern = re.compile(rf"фикстура уровня `?{re.escape(level)}`? "
                         rf"запрещена — только уровня функции")
    assert any(pattern.search(line) for line in errors), \
        f"зерно {seed}\n{source}\n{errors}"


@pytest.mark.parametrize("form", ["decorator", "alias", "assign"])
@pytest.mark.parametrize("scope", ['"function"', "None", None])
def test_ac3_function_scope_not_refused(form, scope):
    """`scope="function"`, `scope=None` и вызов без `scope` отказа не получают.

    Сценарий: те же три формы с уровнем функции, `None` или без аргумента.
    Ни одна строка ошибок не содержит неизменной части «запрещена — только
    уровня функции».

    Ловит мутацию: отказ на любой `scope=`, в том числе `function`, `None` и вызов без `scope` — строка с неизменной частью появляется при любом написании значения.
    """
    seed, rng = seeded()
    source = fixture_source(rng, form, scope)
    errors = errors_of(rng, source)
    assert not [line for line in errors if FIXED_PART in line], \
        f"зерно {seed}\n{source}\n{errors}"
