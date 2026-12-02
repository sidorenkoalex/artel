"""Правило «только добавление тестовых функций» в файл модуля и проверки добавленной функции — поверхности guard (ADR-0033 пп.7–8; AC-1, AC-5 — поверхности, AC-8).

Группа: долгоживущий
Красен до реализации: функций `guard.appended_test_functions`, `guard.function_plank_group` и `guard.appended_function_shape_errors` ещё нет (AttributeError на обращении к ним в теле теста), а у `guard.test_function_occurrences` нет атрибута `__test__ = False` — импорт её по имени даёт pytest второй собранный тест.

Малые тесты без git, БД пульта и процессов: вход — байты и тексты,
собранные здесь же. Имена дописанных функций, значения помощника и
порядок блоков — от зерна `random` (зерно печатается и входит в текст
провала). Модуль guard импортируется целиком, к новым функциям тест
обращается в теле: сухой сбор до кода не падает.
Провалидировано временным стабом реализации (подмена функций guard в
процессе прогона; снят, не закоммичен): все тесты файла зелёные.
"""
import random
import string
import textwrap

import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")

PATH = "tests/test_shared.py"
OUTSIDE_CHANGED = "код вне тестовых функций изменён"
NOT_PARSED = "текст добавленной функции не разбирается"

BASE = '''"""Файл тестов модуля: функции, помощник и класс."""
import pytest

pytestmark = pytest.mark.size("small")


def helper():
    """Помощник файла модуля."""
    return {value}


@pytest.mark.parametrize("value", [{value}])
def test_base_first(value):
    """Функция базы."""
    # комментарий внутри функции базы
    assert helper() == value


@pytest.mark.filterwarnings("ignore")
class TestBox:
    """Класс базы."""

    def setUp(self):
        self.value = {value}

    def test_inside(self):
        """Метод базы."""
        assert helper() == {value}
'''

FIRST = f"{PATH}::test_base_first"
INSIDE = f"{PATH}::TestBox::test_inside"

APPENDED = '''

def {name}():
    """Дописанная функция.

    Группа: долгоживущий
    Ловит мутацию: фикстура правила.
    """
    assert helper() == {value}
'''

APPENDED_METHOD = '''
    def {name}(self):
        """Дописанный метод.

        Группа: долгоживущий
        Ловит мутацию: фикстура правила.
        """
        assert helper() == {value}
'''


def seeded() -> tuple[int, random.Random]:
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    return seed, random.Random(seed)


def word(rng: random.Random, size: int = 8) -> str:
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(size))


def scene(rng: random.Random) -> dict:
    """Текст базы и составные части правок от одного генератора."""
    value = rng.randint(2, 999)
    return {"value": value, "base": BASE.format(value=value),
            "name": f"test_ac1_{word(rng)}"}


def appended(name: str, value: int) -> str:
    return APPENDED.format(name=name, value=value)


def with_method(base: str, name: str, value: int) -> str:
    """База с методом, дописанным в конец класса `TestBox`."""
    return base + APPENDED_METHOD.format(name=name, value=value)


def edits(s: dict) -> dict:
    """{случай: (текст головы, ожидаемая подстрока ошибки)} — правки базы,
    каждую правило обязано отклонить."""
    base, value, name = s["base"], s["value"], s["name"]
    first_def = '@pytest.mark.parametrize("value", [' + str(value) + '])\ndef test_base_first(value):'
    first_block = base[base.index(first_def):base.index("\n\n\n@pytest.mark.filterwarnings")]
    dup = ('\n\ndef test_base_first():\n    """Повтор имени функции базы."""\n'
           '    assert True\n')
    return {
        "правка тела функции базы": (
            base.replace("    assert helper() == value\n",
                         "    assert helper() >= value\n"), f"{FIRST} изменена"),
        "правка декоратора функции базы": (
            base.replace(f'[{value}])\ndef test_base_first',
                         f'[{value}, {value}])\ndef test_base_first'),
            f"{FIRST} изменена"),
        "правка комментария внутри функции базы": (
            base.replace("# комментарий внутри функции базы",
                         f"# комментарий {word(random.Random(value))}"),
            f"{FIRST} изменена"),
        "переименование функции базы": (
            base.replace("def test_base_first(", f"def {name}("), f"{FIRST} удалена"),
        "удаление функции базы": (
            base.replace(first_block, "# функция убрана"), f"{FIRST} удалена"),
        "правка помощника": (
            base.replace(f"    return {value}\n", f"    return {value + 1}\n"),
            OUTSIDE_CHANGED),
        "правка импорта": (
            base.replace("import pytest\n", "import os\nimport pytest\n"),
            OUTSIDE_CHANGED),
        "правка pytestmark": (
            base.replace('pytest.mark.size("small")', 'pytest.mark.size("medium")'),
            OUTSIDE_CHANGED),
        "правка декоратора класса": (
            base.replace('filterwarnings("ignore")', 'filterwarnings("default")'),
            OUTSIDE_CHANGED),
        "правка setUp": (
            base.replace(f"        self.value = {value}\n",
                         f"        self.value = {value + 1}\n"), OUTSIDE_CHANGED),
        "новый класс": (
            base + f'\n\nclass TestNew:\n    """Новый класс."""\n\n'
                   f'    def {name}(self):\n        """Метод."""\n'
                   f'        assert True\n', OUTSIDE_CHANGED),
        "функция с именем функции базы до неё": (
            base.replace(first_def, dup.strip("\n") + "\n\n\n" + first_def),
            f"{FIRST} определён дважды"),
        "функция с именем функции базы после неё": (
            base + dup, f"{FIRST} определён дважды"),
    }


@pytest.mark.parametrize("case", ["функция", "метод", "перенос функции базы и дописка"])
def test_ac1_appended_function_and_method_listed_without_errors(case):
    """Дописанная функция модуля, дописанный метод существующего класса и перенос функции базы — ошибок нет, в ответе ровно дописанные.

    Сценарий: к базе (функция, помощник, класс с `setUp` и методом)
    дописана функция модуля со случайным именем; отдельно — метод в конец
    `TestBox`; отдельно — та же дописанная функция при функции базы,
    перенесённой за класс. Ответ — `([<путь>::<имя>], [])`,
    у метода — `[<путь>::TestBox::<имя>]`.

    Ловит мутацию: сравнение файла целиком (любая дописка — ошибка);
    перенос функции принят за правку (у переноса ошибка «изменена» или
    «удалена»); метод класса принят за новый класс.
    """
    seed, rng = seeded()
    s = scene(rng)
    base, name, value = s["base"], s["name"], s["value"]
    first = base[base.index('@pytest.mark.parametrize("value"'):
                 base.index("\n\n\n@pytest.mark.filterwarnings")]
    moved = base.replace(first + "\n\n\n", "") + "\n\n" + first + "\n"
    cases = {
        "функция": (base + appended(name, value), [f"{PATH}::{name}"]),
        "метод": (with_method(base, name, value), [f"{PATH}::TestBox::{name}"]),
        "перенос функции базы и дописка": (moved + appended(name, value),
                                           [f"{PATH}::{name}"]),
    }
    head, expected = cases[case]
    result = guard.appended_test_functions(PATH, base.encode("utf-8"), head.encode("utf-8"))
    assert result == (expected, []), f"зерно: {seed}; {case}: {result}"


@pytest.mark.parametrize("case", [
    "правка тела функции базы", "правка декоратора функции базы",
    "правка комментария внутри функции базы", "переименование функции базы",
    "удаление функции базы", "правка помощника", "правка импорта",
    "правка pytestmark", "правка декоратора класса", "правка setUp", "новый класс",
    "функция с именем функции базы до неё", "функция с именем функции базы после неё",
])
def test_ac1_edits_of_base_refused_with_identifier_or_reason(case):
    """Правки базы — правило отдаёт ошибку с идентификатором функции или причиной.

    Сценарий: тело, декоратор и комментарий внутри функции базы, её
    переименование и удаление (ошибки «<идентификатор> изменена» /
    «удалена»); помощник, импорт, `pytestmark`, декоратор класса,
    `setUp`, новый класс («код вне тестовых функций изменён»); функция с
    именем функции базы до и после неё («<идентификатор> определён
    дважды»). Во всех случаях к голове дописана ещё и законная функция —
    ошибка не тонет в добавлении.

    Ловит мутацию: дубликат имени не замечен (словарь по имени вытесняет
    повтор); новый класс пропущен (из суммы убираются классы целиком);
    правка комментария внутри функции не видна (сумма функции по дереву,
    а не по строкам); удаление функции базы не проверяется.
    """
    seed, rng = seeded()
    s = scene(rng)
    extra = appended(f"test_ac1_{word(rng)}", s["value"])
    head, needle = edits(s)[case]
    assert head != s["base"], f"зерно: {seed}; фикстура {case} не изменила базу"
    _added, errors = guard.appended_test_functions(
        PATH, s["base"].encode("utf-8"), (head + extra).encode("utf-8"))
    assert any(needle in error for error in errors), \
        f"зерно: {seed}; {case}: нет «{needle}» в {errors}"
    if needle == OUTSIDE_CHANGED:
        assert f"{PATH}: {OUTSIDE_CHANGED}" in errors, f"зерно: {seed}; {case}: {errors}"


def test_ac1_unparsable_head_and_base_refused():
    """Голова или база не разбирается — ошибка «<путь>: …», у базы — «<путь>: база не разбирается: …».

    Сценарий: к базе дописана функция с синтаксической ошибкой (голова
    не разбирается); отдельно — база с синтаксической ошибкой при
    законной голове.

    Ловит мутацию: неразбираемый текст трактуется как «нет функций» —
    ошибок нет; ошибка базы без пометки «база не разбирается».
    """
    seed, rng = seeded()
    s = scene(rng)
    broken_head = s["base"] + "\n\ndef test_ac1_broken(:\n    pass\n"
    _added, errors = guard.appended_test_functions(
        PATH, s["base"].encode("utf-8"), broken_head.encode("utf-8"))
    assert errors and all(e.startswith(f"{PATH}: ") for e in errors), \
        f"зерно: {seed}; голова: {errors}"
    broken_base = s["base"] + "\n\ndef helper2(:\n    pass\n"
    _added, errors = guard.appended_test_functions(
        PATH, broken_base.encode("utf-8"),
        (s["base"] + appended(s["name"], s["value"])).encode("utf-8"))
    assert any(e.startswith(f"{PATH}: база не разбирается: ") for e in errors), \
        f"зерно: {seed}; база: {errors}"


@pytest.mark.parametrize("with_base", [True, False])
def test_ac1_utf7_declaration_refused(with_base):
    """Дописанная функция с объявлением `utf-7` и строкой `# +AAo-<оператор>` вне функций — ошибка «объявление кодировки» с базой и без неё.

    Сценарий: голова — объявление `# -*- coding: utf-7 -*-` первой
    строкой, база, комментарий `# +AAo-helper = None` вне функций (в
    utf-7 — перевод строки и оператор, подменяющий помощник) и дописанная
    функция; правило зовётся с байтами базы и с `None`.

    Ловит мутацию: разбор текста, заранее декодированного как UTF-8, а не
    байтов (код, спрятанный объявлением utf-7 в комментарии, проходит);
    объявление кодировки не проверяется при отсутствии базы.
    """
    seed, rng = seeded()
    s = scene(rng)
    head = ("# -*- coding: utf-7 -*-\n" + s["base"] + "# +AAo-helper = None\n"
            + appended(s["name"], s["value"]))
    base = s["base"].encode("utf-8") if with_base else None
    added, errors = guard.appended_test_functions(PATH, base, head.encode("utf-8"))
    assert any(e.startswith(f"{PATH}: ") and "объявление кодировки" in e
               for e in errors), f"зерно: {seed}; {errors}"


def test_ac1_no_base_lists_all_head_functions():
    """Базы нет — все тестовые функции головы добавлены, ошибок нет.

    Сценарий: голова — база с дописанной функцией и методом (имена
    случайные); правило зовётся с `base=None`.

    Ловит мутацию: без базы отдаются только функции модуля (методы
    класса пропущены) или пустой список.
    """
    seed, rng = seeded()
    s = scene(rng)
    method = f"test_ac1_{word(rng)}"
    head = with_method(s["base"], method, s["value"]) + appended(s["name"], s["value"])
    added, errors = guard.appended_test_functions(PATH, None, head.encode("utf-8"))
    expected = [FIRST, INSIDE, f"{PATH}::TestBox::{method}", f"{PATH}::{s['name']}"]
    assert (sorted(added), errors) == (sorted(expected), []), \
        f"зерно: {seed}; {added} {errors}"


def digest_reason(path: str, data: bytes) -> str:
    """Причина `guard.long_lived_function_digests` без префикса пути."""
    found, reason = guard.long_lived_function_digests(path, data)
    if found is not None:
        raise ValueError(f"фикстура: суммы функций посчитаны на {data[:40]!r}")
    return reason.removeprefix(f"{path}: ")


@pytest.mark.parametrize("case", ["BOM головы с базой", "BOM головы без базы",
                                  "BOM базы", "одиночный \\r головы"])
def test_ac1_bom_and_lone_cr_refused_with_digest_reason(case):
    """BOM и одиночный `\\r` — ошибка с причиной `long_lived_function_digests` на тех же байтах, без «код вне тестовых функций изменён».

    Сценарий: голова — база с дописанной функцией; BOM ставится в начало
    головы (с базой и без неё) или базы; одиночный `\\r` — в
    комментарий вне функций головы. Ожидаемая причина берётся вызовом
    `guard.long_lived_function_digests` на тех же байтах здесь же; у базы
    ошибка начинается с «<путь>: база не разбирается: ».

    Ловит мутацию: на BOM сумма кода вне функций считается, а суммы
    функций — нет, и ошибки нет; при ошибке сумм функций дополнительно
    сравнивается код вне функций — лишняя ошибка «код вне тестовых
    функций изменён».
    """
    seed, rng = seeded()
    s = scene(rng)
    base = s["base"].encode("utf-8")
    head = (s["base"] + appended(s["name"], s["value"])).encode("utf-8")
    bom = b"\xef\xbb\xbf"
    if case == "BOM головы с базой":
        args, broken, prefix = (base, bom + head), bom + head, f"{PATH}: "
    elif case == "BOM головы без базы":
        args, broken, prefix = (None, bom + head), bom + head, f"{PATH}: "
    elif case == "BOM базы":
        args, broken, prefix = (bom + base, head), bom + base, \
            f"{PATH}: база не разбирается: "
    else:
        lone = head.replace(b"\n\n\ndef helper", b"\n# note\r# more\n\n\ndef helper", 1)
        args, broken, prefix = (base, lone), lone, f"{PATH}: "
    reason = digest_reason(PATH, broken)
    _added, errors = guard.appended_test_functions(PATH, *args)
    assert any(e.startswith(prefix) and e.endswith(reason) for e in errors), \
        f"зерно: {seed}; {case}: нет «{prefix}…{reason}» в {errors}"
    assert not any(OUTSIDE_CHANGED in e for e in errors), \
        f"зерно: {seed}; {case}: {errors}"


# ---------------------------------------------------------------- AC-5

FUNCTION_WITH_GROUP = '''def {name}():
    """Функция.

    Группа: {group}
    Ловит мутацию: фикстура.
    """
    assert True
'''

FUNCTION_WITHOUT_GROUP = '''def {name}():
    """Функция без строки группы.

    Ловит мутацию: фикстура.
    """
    assert True
'''


@pytest.mark.parametrize("indent", ["", "    "])
def test_ac5_function_plank_group_reads_function_docstring(indent):
    """`guard.function_plank_group` на тексте функции и метода (с общим отступом) читает строку группы докстринга самой функции.

    Сценарий: текст со строкой «Группа: долгоживущий» — `("долгоживущий",
    None)`; со строкой «Группа: разовый» — `("разовый", None)`; без
    строки — `(None, ошибка)` с «нет строки группы». Метод — тот же
    текст с отступом в четыре пробела.

    Ловит мутацию: строка группы функции читается `plank_file_group` по
    тексту функции (докстринг модуля пуст) — всегда «нет строки группы»;
    общий отступ метода не снимается — текст метода не разбирается.
    """
    seed, rng = seeded()
    name = f"test_ac5_{word(rng)}"
    for group in guard.GROUP_VALUES:
        text = textwrap.indent(FUNCTION_WITH_GROUP.format(name=name, group=group), indent)
        assert guard.function_plank_group(text) == (group, None), \
            f"зерно: {seed}; {group!r} {indent!r}"
    text = textwrap.indent(FUNCTION_WITHOUT_GROUP.format(name=name), indent)
    group, error = guard.function_plank_group(text)
    assert group is None and error is not None and "нет строки группы" in error, \
        f"зерно: {seed}; {indent!r}: {(group, error)}"


SHAPE_VIOLATIONS = {
    "декоратор не pytest.mark": (
        '@contextlib.contextmanager\ndef {name}():\n    yield\n',
        ("декоратор не", "pytest.mark")),
    "pytest.mark с вызовом в аргументе": (
        '@pytest.mark.parametrize("value", make_values())\ndef {name}(value):\n'
        '    assert value\n', ("декоратор не", "pytest.mark")),
    "значение по умолчанию": (
        'def {name}(value=make_value()):\n    assert value\n',
        ("значение по умолчанию у аргумента value",)),
    "фикстура с именем теста, autouse": (
        '@pytest.fixture(autouse=True)\ndef {name}():\n    yield\n',
        ("фикстура с именем теста",)),
    "фикстура с именем теста, без вызова": (
        '@pytest.fixture\ndef {name}():\n    return 1\n',
        ("фикстура с именем теста",)),
    "global": (
        'def {name}():\n    global STATE\n    STATE = 1\n',
        ("global", "в добавленной функции")),
    "nonlocal": (
        'def {name}():\n    value = 1\n\n    def inner():\n        nonlocal value\n'
        '        value = 2\n    inner()\n    assert value == 2\n',
        ("nonlocal", "в добавленной функции")),
    "присваивание атрибуту модуля": (
        'def {name}():\n    guard.LIMIT = 1\n',
        ("присваивание атрибуту внешнего имени guard",)),
    "составное присваивание атрибуту": (
        'def {name}():\n    config.LIMIT += 1\n',
        ("присваивание атрибуту внешнего имени config",)),
    "присваивание элементу внешнего имени": (
        'def {name}():\n    os.environ["ARTEL_X"] = "1"\n',
        ("присваивание атрибуту внешнего имени os",)),
    "del атрибута внешнего имени": (
        'def {name}():\n    del guard.LIMIT\n',
        ("присваивание атрибуту внешнего имени guard",)),
    "setattr": (
        'def {name}():\n    setattr(guard, "LIMIT", 1)\n', ("вызов setattr",)),
    "delattr": (
        'def {name}():\n    delattr(guard, "LIMIT")\n', ("вызов delattr",)),
}

SHAPE_CLEAN = {
    "pytest.mark.parametrize с литералами": (
        '@pytest.mark.parametrize("value", [1, "a", (2, 3)])\n'
        'def {name}(value):\n    assert value\n'),
    "pytest.mark без вызова": '@pytest.mark.slow\ndef {name}():\n    assert True\n',
    "monkeypatch.setattr через параметр": (
        'def {name}(monkeypatch):\n    monkeypatch.setattr(guard, "LIMIT", 1)\n'
        '    assert guard.LIMIT == 1\n'),
    "присваивание элементу локального имени": (
        'def {name}():\n    data = {{}}\n    data["k"] = 1\n    assert data\n'),
}


def as_method(text: str, name: str) -> str:
    """Тот же текст методом класса: `self` первым параметром, отступ
    в четыре пробела."""
    if f"def {name}()" in text:
        text = text.replace(f"def {name}()", f"def {name}(self)")
    else:
        text = text.replace(f"def {name}(", f"def {name}(self, ")
    return textwrap.indent(text, "    ")


@pytest.mark.parametrize("form", ["функция", "метод"])
@pytest.mark.parametrize("case", sorted(SHAPE_VIOLATIONS))
def test_ac5_shape_errors_name_identifier_and_reason(case, form):
    """`guard.appended_function_shape_errors` на каждом случае (а)–(е) требования 5 отдаёт ошибку с идентификатором и причиной — у функции и у метода с общим отступом.

    Сценарий: декоратор не `pytest.mark` (и `pytest.mark` с вызовом в
    аргументе), значение по умолчанию, фикстура с именем теста (с вызовом
    и без), `global`, `nonlocal`, присваивание, составное присваивание и
    `del` атрибута или элемента внешнего имени, `setattr`, `delattr`;
    имя функции и идентификатор — случайные.

    Ловит мутацию: общий отступ метода не снимается — нарушение в
    добавленном методе даёт ошибку разбора вместо своей причины; пропущен
    любой из пунктов (а)–(е) — пустой список; ошибка не называет
    идентификатор.
    """
    seed, rng = seeded()
    name = f"test_ac5_{word(rng)}"
    text, needles = SHAPE_VIOLATIONS[case]
    text = text.format(name=name)
    ident = f"tests/test_{word(rng)}.py::{name}"
    if form == "метод":
        text, ident = as_method(text, name), f"tests/test_{word(rng)}.py::TestBox::{name}"
    errors = guard.appended_function_shape_errors(ident, text)
    assert any(ident in e and all(n in e for n in needles) for e in errors), \
        f"зерно: {seed}; {case}/{form}: нет {needles} с {ident} в {errors}"
    assert not any(NOT_PARSED in e for e in errors), \
        f"зерно: {seed}; {case}/{form}: {errors}"


@pytest.mark.parametrize("form", ["функция", "метод"])
@pytest.mark.parametrize("case", sorted(SHAPE_CLEAN))
def test_ac5_shape_errors_empty_on_allowed_forms(case, form):
    """`guard.appended_function_shape_errors` на разрешённых формах — пустой список.

    Сценарий: `pytest.mark.parametrize` с аргументами-литералами,
    `pytest.mark.<имя>` без вызова, `monkeypatch.setattr(…)` через
    параметр-фикстуру, присваивание элементу имени, связанного в самой
    функции; каждая форма — функцией и методом.

    Ловит мутацию: любой декоратор считается нарушением (`pytest.mark`
    не отличён); корень цели присваивания не сверяется с параметрами и
    локальными именами — `monkeypatch`/локальный словарь дают находку.
    """
    seed, rng = seeded()
    name = f"test_ac5_{word(rng)}"
    text = SHAPE_CLEAN[case].format(name=name)
    if form == "метод":
        text = as_method(text, name)
    ident = f"tests/test_{word(rng)}.py::{name}"
    assert guard.appended_function_shape_errors(ident, text) == [], \
        f"зерно: {seed}; {case}/{form}"


def test_ac5_shape_errors_self_attribute_in_method_allowed():
    """Метод с `self.x = 1` — пустой список: корень цели — параметр.

    Ловит мутацию: `self` не считается параметром — присваивание атрибуту
    экземпляра даёт находку «присваивание атрибуту внешнего имени self».
    """
    seed, rng = seeded()
    name = f"test_ac5_{word(rng)}"
    text = (f"    def {name}(self):\n        self.x = {rng.randint(1, 99)}\n"
            f"        assert self.x\n")
    assert guard.appended_function_shape_errors(f"{PATH}::TestBox::{name}", text) == [], \
        f"зерно: {seed}"


def test_ac5_shape_errors_unparsable_text_single_error():
    """Метод, текст которого после снятия общего отступа не разбирается (многострочная строка с колонки 0), — единственная ошибка «текст добавленной функции не разбирается» с идентификатором.

    Ловит мутацию: неразбираемый текст даёт пустой список находок (как
    `long_lived_sign_hits` сегодня) и проходит выход; к ошибке разбора
    добавляются находки прочих пунктов.
    """
    seed, rng = seeded()
    name = f"test_ac5_{word(rng)}"
    text = (f'    def {name}(self):\n        text = """\n'
            f'строка с колонки 0 {word(rng)}\n"""\n        assert text\n')
    ident = f"{PATH}::TestBox::{name}"
    errors = guard.appended_function_shape_errors(ident, text)
    assert len(errors) == 1 and ident in errors[0] and NOT_PARSED in errors[0], \
        f"зерно: {seed}; {errors}"


# ---------------------------------------------------------------- AC-8

class CollectedNames:
    """Плагин внутреннего сбора pytest: имена собранных элементов."""

    def __init__(self):
        self.names = None

    def pytest_collection_finish(self, session):
        self.names = [item.name for item in session.items]


def test_ac8_occurrences_not_collected_as_test(tmp_path):
    """Импорт `test_function_occurrences` по имени не даёт pytest лишнего теста; функция отдаёт имена каждого определения с повторами.

    Сценарий: атрибут `__test__` функции ложен; на байтах с двумя
    одноимёнными функциями и методом класса ответ — имена по порядку
    файла с повтором; модуль во временном каталоге с `from scripts.guard
    import test_function_occurrences` и одной тестовой функцией (имя
    случайное) собирается `pytest.main(["--collect-only", …])` в процессе
    теста — собрана ровно эта функция.

    Ловит мутацию: атрибут снят — импортированная функция guard
    собирается как второй тест; ответ функции изменён (повторы
    схлопнуты).
    """
    seed, rng = seeded()
    assert getattr(guard.test_function_occurrences, "__test__", True) is False, \
        f"зерно: {seed}"
    name = f"test_{word(rng)}"
    source = (f"def {name}():\n    pass\n\n\ndef {name}():\n    pass\n\n\n"
              f"class TestC:\n    def test_m(self):\n        pass\n").encode("utf-8")
    assert guard.test_function_occurrences(source) == ([name, name, "TestC::test_m"], ""), \
        f"зерно: {seed}"
    module = tmp_path / f"test_probe_{word(rng)}.py"
    module.write_text("from scripts.guard import test_function_occurrences\n\n\n"
                      f"def {name}():\n    assert test_function_occurrences\n",
                      encoding="utf-8")
    collector = CollectedNames()
    code = pytest.main([str(module), "--collect-only", "-q", "-p", "no:cacheprovider",
                        "--import-mode=importlib", "--rootdir", str(tmp_path)],
                       plugins=[collector])
    assert code == 0, f"зерно: {seed}; код сбора {code}"
    assert collector.names == [name], f"зерно: {seed}; {collector.names}"
