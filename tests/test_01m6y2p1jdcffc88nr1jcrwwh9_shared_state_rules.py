"""Правила guard о фикстурах: фикстура только уровня функции, файл планки с группой «долгоживущий» получает отказ переноса.

Группа: долгоживущий
Красен до реализации: `pytest_style_errors_from_files` не знает `scope=`, а `long_lived_errors_from_files` даёт «нет метки размера» файлам планки — отказа фикстуре шире функции нет, строка размера у файла планки есть.

Свойства чистые — разбор исходников строками в памяти публичными входами
`scripts.guard` (`pytest_style_errors_from_files`,
`long_lived_plank_errors`), песочница не нужна. Имена фикстур, функций, тестов и констант уровня берутся из
`random` при каждом запуске; зерно печатается и входит в текст провала.
"""
import random
import re

import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")


def seeded():
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    return seed, random.Random(seed)


def word(rng, length=7):
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz")
                   for _ in range(length))


def label_of(rng):
    return f"tests/test_{word(rng)}.py"


def style_errors(source, label, **kwargs):
    return guard.pytest_style_errors_from_files([(label, source)], **kwargs)


def having(errors, needle):
    return [line for line in errors if needle in line]


# ------------------------------------------------------------------ AC-1

def scope_source(rng, form, scope):
    """Исходник с фикстурой уровня `scope` (текст выражения или `None` —
    без аргумента) в форме `form`; отдаёт (исходник, имя фикстуры)."""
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
    return head + body + f"\n\ndef {test}({name}):\n    assert {name}\n", name


@pytest.mark.parametrize("form", ["decorator", "alias", "assign"])
@pytest.mark.parametrize("scope", ["module", "class", "package", "session"])
def test_ac1_wide_scope_literal_refused(form, scope):
    """Фикстура с литералом `scope=` шире функции получает отказ «запрещена — только уровня функции».

    Сценарий: `@pytest.fixture(scope="<scope>")`, тот же декоратор через
    псевдоним `import pytest as pt` и присваивание `x =
    pytest.fixture(scope="<scope>")(f)` без декоратора; имена случайны.
    Среди ошибок `pytest_style_errors_from_files` есть строка «фикстура
    уровня <scope> запрещена — только уровня функции».

    Ловит мутацию: `scope="module"` (или иной уровень из четырёх)
    пропускается; `scope=` читается только у `pytest.fixture`, без
    псевдонима модуля; проверяется только декоратор — присваивание
    `pytest.fixture(scope=…)(f)` пропускается: строки отказа нет.
    Ловит мутацию: ожидание сужено до подстроки — отказ с чужим уровнем
    вместо `<scope>` не находит полной строки.
    """
    seed, rng = seeded()
    source, _name = scope_source(rng, form, f'"{scope}"')
    errors = style_errors(source, label_of(rng))
    expected = f"фикстура уровня {scope} запрещена — только уровня функции"
    assert having(errors, expected), f"зерно {seed}\n{source}\n{errors}"


@pytest.mark.parametrize("form", ["decorator", "alias", "assign"])
def test_ac1_non_literal_scope_refused_with_expression(form):
    """`scope=` не литералом — отказ, называющий выражение scope.

    Сценарий: `scope=<ИМЯ>`, где имя — случайная константа модуля; формы —
    декоратор, декоратор через псевдоним, присваивание. Среди ошибок есть
    строка «фикстура уровня `<ИМЯ>` запрещена — только уровня функции»
    (обратные кавычки вокруг выражения допускаются).

    Ловит мутацию: отказ даётся только литералам из перечня — не литерал
    проходит без строки отказа; либо текст называет не выражение (пустое
    значение, `None`) — имени константы в строке нет.
    """
    seed, rng = seeded()
    level = f"LEVEL_{word(rng).upper()}"
    source, _name = scope_source(rng, form, level)
    errors = style_errors(source, label_of(rng))
    pattern = re.compile(rf"фикстура уровня `?{re.escape(level)}`? "
                         rf"запрещена — только уровня функции")
    assert any(pattern.search(line) for line in errors), \
        f"зерно {seed}\n{source}\n{errors}"


@pytest.mark.parametrize("form", ["decorator", "alias", "assign"])
@pytest.mark.parametrize("scope", ['"function"', "None", None])
def test_ac1_function_scope_not_refused(form, scope):
    """`scope="function"`, `scope=None` и вызов без `scope` отказа не дают.

    Сценарий: те же три формы (декоратор, псевдоним, присваивание) с
    уровнем функции, `None` или без аргумента. Ни одна ошибка
    `pytest_style_errors_from_files` не содержит неизменной части отказа
    «запрещена — только уровня функции».

    Ловит мутацию: отказ на любой `scope=`, в том числе `function`, `None` и вызов без `scope` (с любым написанием значения в тексте отказа) — появляется строка с неизменной частью отказа.
    """
    seed, rng = seeded()
    source, _name = scope_source(rng, form, scope)
    errors = style_errors(source, label_of(rng))
    assert not having(errors, "запрещена — только уровня функции"), \
        f"зерно {seed}\n{source}\n{errors}"


# ------------------------------------------------------------------ AC-6

LONG_LIVED_SAMPLE = '''"""Образец долгоживущего файла.

Группа: долгоживущий
"""


def test_sample():
    """Образец.

    Ловит мутацию: образец.
    """
    assert len("abc") == 3
'''


@pytest.mark.parametrize("kind", ["relative", "snapshot"])
def test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal(kind):
    """Файл планки с «Группа: долгоживущий» получает отказ «перенеси файл в tests/».

    Сценарий: метка файла `acceptance_tests/test_probe.py` или
    `<каталог задач>/<id>/acceptance_tests/test_probe.py` (метка снимка
    `amend-tests`, id задачи вымышленный), текст — долгоживущий образец.
    `long_lived_plank_errors` на этом входе даёт «перенеси файл в tests/…».

    Ловит мутацию: отказ переноса снят с файлов планки либо фильтр узнаёт
    только одну из двух форм метки — строки «перенеси файл в tests/» нет.
    """
    task_id = "01AAAAAAAAAAAAAAAAAAAAAAAA"
    name = "test_probe.py"
    label = (f"acceptance_tests/{name}" if kind == "relative"
             else "/".join(("tasks", task_id, "acceptance_tests", name)))
    files = [(label, LONG_LIVED_SAMPLE)]
    moved = guard.long_lived_plank_errors(files, task_id)
    assert having(moved, "перенеси файл в tests/"), f"{label}: {moved}"


# ------------------------------------------------------------------ AC-7

def pair_scope_module(rng):
    refused = style_errors(scope_source(rng, "decorator", '"module"')[0],
                           label_of(rng))
    allowed = style_errors(scope_source(rng, "decorator", '"function"')[0],
                           label_of(rng))
    return (bool(having(refused, "фикстура уровня module запрещена — "
                                 "только уровня функции")),
            bool(having(allowed, "запрещена — только уровня функции")))


def pair_scope_assign(rng):
    refused = style_errors(scope_source(rng, "assign", '"module"')[0],
                           label_of(rng))
    allowed = style_errors(scope_source(rng, "assign", None)[0], label_of(rng))
    return (bool(having(refused, "фикстура уровня module запрещена — "
                                 "только уровня функции")),
            bool(having(allowed, "запрещена — только уровня функции")))


# Мутация AC-7 -> парная проверка: (исход на входе, где мутация снимает
# правило; исход на входе-двойнике без нарушения) — ожидается (True, False).
MUTATION_PAIRS = {
    "scope_module_skipped": pair_scope_module,
    "fixture_scope_assignment_skipped": pair_scope_assign,
}


@pytest.mark.parametrize("mutation", list(MUTATION_PAIRS))
def test_ac7_each_named_mutation_flips_a_pair(mutation):
    """Каждая статическая мутация AC-7 меняет исход парной проверки: нарушение замечено, двойник без нарушения чист.

    Сценарий: для мутации — два входа, различающиеся ровно условием,
    которое мутация снимает: `scope="module"` против `"function"`;
    присваивание `pytest.fixture(scope="module")(f)` против вызова без
    `scope`; имена — из фиксированного зерна. Исход — (True, False).

    Ловит мутацию: каждую из названных в AC-7 статических — первый вход
    перестаёт давать отказ (изменение), исход (False, False); правило,
    срабатывающее без разбора условия, — исход (True, True).
    """
    rng = random.Random(20261204)
    outcome = MUTATION_PAIRS[mutation](rng)
    assert outcome == (True, False), f"{mutation}: {outcome}"
