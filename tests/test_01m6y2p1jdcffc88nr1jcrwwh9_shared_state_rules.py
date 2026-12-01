"""Правила guard о фикстурах и размере: фикстура только уровня функции, правила размера не трогают файлы планки.

Группа: долгоживущий
Красен до реализации: `pytest_style_errors_from_files` не знает `scope=`, а `long_lived_errors_from_files` даёт «нет метки размера» файлам планки — отказа фикстуре шире функции нет, строка размера у файла планки есть.

Свойства чистые — разбор исходников строками в памяти публичными входами
`scripts.guard` (`pytest_style_errors_from_files`,
`long_lived_errors_from_files`, `long_lived_plank_errors`), песочница не
нужна. Имена фикстур, функций, тестов и констант уровня берутся из
`random` при каждом запуске; зерно печатается и входит в текст провала.
"""
import random
import re

import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")

NO_SIZE_MARK = "размер — нет метки размера"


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


def random_task_id(rng):
    return "01" + "".join(rng.choice("0123456789ABCDEFGHJKMNPQRSTVWXYZ")
                          for _ in range(24))


def plank_label(rng, task_id, kind):
    name = f"test_{word(rng)}.py"
    if kind == "relative":
        return f"acceptance_tests/{name}"
    return "/".join(("tasks", task_id, "acceptance_tests", name))


@pytest.mark.parametrize("kind", ["relative", "snapshot"])
def test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal(kind):
    """Файл планки с «Группа: долгоживущий» без метки размера строки «размер — нет метки размера» не получает, отказ «перенеси файл» остаётся.

    Сценарий: метка файла `acceptance_tests/test_<…>.py` или
    `<каталог задач>/<id>/acceptance_tests/test_<…>.py` (метка снимка
    `amend-tests`, id задачи случаен), текст —
    долгоживущий образец без `pytestmark`. В ошибках
    `long_lived_errors_from_files(…, size_marks=True)` нет «размер — нет
    метки размера»; `long_lived_plank_errors` на том же входе даёт «перенеси
    файл в tests/…».

    Ловит мутацию: правила размера применяются к файлам планки (строка
    размера у файла планки) либо фильтр узнаёт только одну из двух форм
    метки — строка есть.
    """
    seed, rng = seeded()
    task_id = random_task_id(rng)
    files = [(plank_label(rng, task_id, kind), LONG_LIVED_SAMPLE)]
    errors = guard.long_lived_errors_from_files(files, task_id, size_marks=True)
    assert not having(errors, NO_SIZE_MARK), f"зерно {seed}: {files[0][0]}\n{errors}"
    moved = guard.long_lived_plank_errors(files, task_id)
    assert having(moved, "перенеси файл в tests/"), f"зерно {seed}: {moved}"


def test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size():
    """Долгоживущий файл `tests/acceptance_tests/test_<id>_<имя>.py` без метки размера получает «размер — нет метки размера».

    Сценарий: та же долгоживущая заготовка без `pytestmark`, метка — путь
    с сегментом `acceptance_tests` в середине; id задачи и имя случайны.
    Среди ошибок `long_lived_errors_from_files(…, size_marks=True)` есть
    строка «размер — нет метки размера».

    Ловит мутацию: размер снят с любого пути с сегментом `acceptance_tests`
    (поиск подстроки вместо привязки к началу метки) — строки нет.
    """
    seed, rng = seeded()
    task_id = random_task_id(rng)
    label = f"tests/acceptance_tests/test_{task_id.lower()}_{word(rng)}.py"
    errors = guard.long_lived_errors_from_files(
        [(label, LONG_LIVED_SAMPLE)], task_id, size_marks=True)
    assert having(errors, NO_SIZE_MARK), f"зерно {seed}: {label}\n{errors}"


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


def size_line(rng, label_of_task):
    task_id = random_task_id(rng)
    label = label_of_task(task_id)
    errors = guard.long_lived_errors_from_files(
        [(label, LONG_LIVED_SAMPLE)], task_id, size_marks=True)
    return bool(having(errors, NO_SIZE_MARK))


def pair_plank_size(rng):
    plank = size_line(rng, lambda tid: plank_label(rng, tid, "relative"))
    long_lived = size_line(
        rng, lambda tid: f"tests/test_{tid.lower()}_{word(rng)}.py")
    return long_lived, plank


def pair_inner_segment(rng):
    inner = size_line(rng, lambda tid: (f"tests/acceptance_tests/"
                                        f"test_{tid.lower()}_{word(rng)}.py"))
    plank = size_line(rng, lambda tid: plank_label(rng, tid, "snapshot"))
    return inner, plank


# Мутация AC-7 -> парная проверка: (исход на входе, где мутация снимает
# правило; исход на входе-двойнике без нарушения) — ожидается (True, False).
MUTATION_PAIRS = {
    "scope_module_skipped": pair_scope_module,
    "size_line_on_plank_file": pair_plank_size,
    "fixture_scope_assignment_skipped": pair_scope_assign,
    "inner_acceptance_tests_segment_loses_size": pair_inner_segment,
}


@pytest.mark.parametrize("mutation", list(MUTATION_PAIRS))
def test_ac7_each_named_mutation_flips_a_pair(mutation):
    """Каждая статическая мутация AC-7 меняет исход парной проверки: нарушение замечено, двойник без нарушения чист.

    Сценарий: для мутации — два входа, различающиеся ровно условием,
    которое мутация снимает: `scope="module"` против `"function"`;
    присваивание `pytest.fixture(scope="module")(f)` против вызова без
    `scope`; размер у долгоживущего файла `tests/` против файла планки и у
    `tests/acceptance_tests/…` против метки снимка
    `<каталог задач>/<id>/acceptance_tests/…`. Исход — (True, False).

    Ловит мутацию: каждую из названных в AC-7 статических — первый вход
    перестаёт давать отказ (изменение), исход (False, False); правило,
    срабатывающее без разбора условия, — исход (True, True).
    """
    seed, rng = seeded()
    outcome = MUTATION_PAIRS[mutation](rng)
    assert outcome == (True, False), f"зерно {seed}; {mutation}: {outcome}"
