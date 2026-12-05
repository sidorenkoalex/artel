"""Предел сценариев в тестах задачи — чистые функции правил модуля
`orchestrator/advance_gates/scenario_limit.py`: перечень записи, признак
сценария, число вариантов `parametrize`, раздел SPEC «Долгоживущие
сценарии», решение о пределе, узел проверки и отказ гейта (ADR-0033,
поправка 02.12.2026, пп. А2, А4).

Группа: долгоживущий
Красен до реализации: модуля orchestrator/advance_gates/scenario_limit.py ещё нет — первое утверждение каждого теста (find_spec) падает провалом проверки.

Все входы — литералы теста: исходники файлов тестов и SPEC — строками,
записи и правила — словарями, `load` — `dict.get` над словарём текстов
модулей пакета `tests` по путям `"tests/<модуль>.py"`.
"""

import importlib.util
import textwrap

MODULE = "orchestrator.advance_gates.scenario_limit"


def _src(text):
    return textwrap.dedent(text).lstrip("\n")


def _spec(section_lines, criteria=4):
    """Текст SPEC с критериями AC-1…AC-<criteria> и (если задан) разделом
    «Долгоживущие сценарии» из строк `section_lines`."""
    items = "\n".join(f"AC-{n}. Критерий номер {n} держит поведение."
                      for n in range(1, criteria + 1))
    text = f"# SPEC\n\n## Требования\n\n1. Требование.\n\n" \
           f"## Критерии приёмки\n\n{items}\n\n"
    if section_lines is not None:
        text += "## Долгоживущие сценарии\n\n" + "\n".join(section_lines) \
            + "\n\n"
    return text + "## Не входит\n\n- ничего.\n"


# --- AC-1: перечень записи ------------------------------------------------

def test_ac1_record_rules_reads_and_rejects_scenarios_field():
    """Поле scenarios записи проекта: отсутствие, годные формы и отступления.

    Запись без поля — «перечня нет» `(None, None)`; полное поле, пустое
    отображение и одно `max_variants: 1` дают правила ровно формы
    требования 2; каждое одиночное отступление (опечатка подполя, строка
    вместо списка, негодный идентификатор, негодное точечное имя, граница
    и тип `max_variants`, повтор элемента, список вместо отображения) —
    `(None, причина)` с префиксом и именем подполя.

    Ловит мутацию: граница max_variants сдвинута (1 отвергнут либо 0
    принят); `"2"` и `2.0` приведены через `int(...)` и приняты; неизвестное
    подполе `fixture` молча пропущено; `True` принято числом; список вместо
    отображения прочитан как `(None, None)`; пустое отображение принято за
    «перечня нет» — вывод функции на этих входах меняется.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    entry = {"path": "/srv/demo", "base": "main"}  # прочие поля записи
    assert scenario_limit.record_rules(dict(entry)) == (None, None)

    full = {"fixtures": ["real_git"], "sandboxes": ["RealGitSandbox"],
            "launchers": ["subprocess.run", "tests.sandbox.stand_git"],
            "max_variants": 2}
    assert scenario_limit.record_rules({**entry, "scenarios": full}) == (
        {"fixtures": ("real_git",), "sandboxes": ("RealGitSandbox",),
         "launchers": ("subprocess.run", "tests.sandbox.stand_git"),
         "max_variants": 2}, None)
    assert scenario_limit.record_rules({**entry, "scenarios": {}}) == (
        {"fixtures": (), "sandboxes": (), "launchers": (),
         "max_variants": None}, None)
    # 1 — нижняя граница: ловит сравнение «больше 1» вместо «не меньше 1»
    assert scenario_limit.record_rules(
        {**entry, "scenarios": {"max_variants": 1}}) == (
        {"fixtures": (), "sandboxes": (), "launchers": (),
         "max_variants": 1}, None)

    prefix = "поле scenarios записи проекта: "
    deviations = [
        ({"fixture": ["real_git"]}, "fixture"),          # опечатка подполя
        ({"fixtures": "real_git"}, "fixtures"),          # строка, не список
        ({"fixtures": ["real-git"]}, "fixtures"),        # не идентификатор
        ({"launchers": ["subprocess."]}, "launchers"),   # пустое звено
        ({"max_variants": 0}, "max_variants"),           # ниже границы
        ({"max_variants": True}, "max_variants"),        # булево
        ({"max_variants": "2"}, "max_variants"),         # int("2") принял бы
        ({"max_variants": 2.0}, "max_variants"),         # int(2.0) принял бы
        ({"sandboxes": ["RealGitSandbox", "RealGitSandbox"]}, "sandboxes"),
    ]
    for value, subfield in deviations:
        rules, reason = scenario_limit.record_rules(
            {**entry, "scenarios": value})
        assert rules is None, value
        assert isinstance(reason, str) and reason.startswith(prefix), \
            (value, reason)
        assert subfield in reason, (value, reason)

    rules, reason = scenario_limit.record_rules(
        {**entry, "scenarios": ["real_git"]})
    assert rules is None
    assert isinstance(reason, str) and reason.startswith(prefix), reason


# --- AC-2: фикстуры ---------------------------------------------------------

AC2_RULES = {"fixtures": ("real_git",), "sandboxes": ("RealGitSandbox",),
             "launchers": ("subprocess.run",), "max_variants": None}

AC2_SOURCE = _src('''
    import subprocess
    import pytest
    import shutil as sp
    from subprocess import run
    from tests.test_stand import Stand as St
    from tests.test_other import stand, calm


    def _sandbox(cls):
        yield cls


    def _boot():
        return 1


    @pytest.fixture
    def box():
        yield from _sandbox(St)


    @pytest.fixture
    def plain():
        return 1


    @pytest.fixture
    def outer(box):
        return box


    def test_a(real_git):
        assert real_git


    def test_b(tmp_path):
        assert tmp_path


    def test_c(box):
        assert box


    def test_d(plain):
        assert plain


    def test_e(outer):
        assert outer


    @pytest.mark.usefixtures("real_git")
    def test_f():
        assert True


    def test_g(stand):
        assert stand is None


    def test_h(calm):
        assert calm


    @pytest.mark.usefixtures("real_git")
    class TestK:
        def test_k(self):
            assert True


    class TestL:
        pytestmark = pytest.mark.usefixtures("real_git")

        def test_l(self):
            assert True


    class TestP:
        @pytest.fixture
        def inner(self):
            subprocess.run(["true"])

        def test_p(self, inner):
            assert inner is None


    class TestQ:
        def test_q(self):
            assert True
''')

AC2_MODULES = {
    "tests/test_stand.py": _src('''
        from tests.sandbox import RealGitSandbox


        class Stand(RealGitSandbox):
            pass
    '''),
    "tests/sandbox.py": _src('''
        class RealGitSandbox:
            pass
    '''),
    "tests/test_other.py": _src('''
        import pytest
        import subprocess as sp


        def run():
            return 1


        def _boot():
            sp.run(["true"])


        @pytest.fixture
        def stand():
            _boot()


        @pytest.fixture
        def calm():
            return run()
    '''),
}


def test_ac2_fixtures_resolved_in_their_own_module():
    """Фикстуры файла, импортированные фикстуры и марки usefixtures.

    Исходник `tests/test_x.py` несёт фикстуры перечня, своего файла (через
    класс-песочницу другого модуля), цепочку фикстур, марки на функции,
    классе и в `pytestmark` класса, фикстуру тела класса и две фикстуры,
    импортированные из `tests/test_other.py`, где `sp`, `run` и `_boot`
    привязаны иначе, чем в вызывающем файле. Сценарии — ровно восемь
    названных функций; без `load` сценарии, зависящие от других модулей,
    исчезают, а прямая фикстура перечня остаётся.

    Ловит мутацию: фикстура своего файла не прослеживается (`test_c`
    выпадает); импортированная фикстура не читается (`test_g`); чужое
    определение судится по импортам и помощникам вызывающего файла
    (`test_g` выпадает, `test_h` становится сценарием); импорт с `as` не
    раскрывается (`test_c`); цепочка фикстур на один шаг (`test_e`);
    `usefixtures` не читается на функции (`test_f`), классе (`test_k`) или
    в `pytestmark` класса (`test_l`); фикстура тела класса не читается
    (`test_p`); сценарием считается любая фикстура (`test_b`, `test_d`,
    `test_h`, `test_q`) — меняется набор ключей результата.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    found = scenario_limit.scenario_functions(
        AC2_SOURCE, "tests/test_x.py", AC2_RULES, AC2_MODULES.get)
    assert set(found) == {"test_a", "test_c", "test_e", "test_f", "test_g",
                          "TestK::test_k", "TestL::test_l", "TestP::test_p"}
    assert "real_git" in found["test_a"]
    assert "RealGitSandbox" in found["test_c"] and "box" in found["test_c"]
    assert "stand" in found["test_g"] and "subprocess.run" in found["test_g"]

    alone = scenario_limit.scenario_functions(
        AC2_SOURCE, "tests/test_x.py", AC2_RULES)
    assert "test_a" in alone
    for name in ("test_c", "test_g", "test_h"):
        assert name not in alone, name


def test_ac2_module_autouse_fixture_covers_whole_file():
    """Фикстура уровня модуля с autouse и запуском делает сценарием всё.

    Ловит мутацию: `autouse=True` уровня модуля не читается — `test_1`,
    `test_2` и метод класса `test_3` выпадают из результата.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    source = _src('''
        import subprocess
        import pytest


        @pytest.fixture(autouse=True)
        def env():
            subprocess.run(["true"])


        def test_1():
            assert True


        def test_2():
            assert True


        class TestM:
            def test_3(self):
                assert True
    ''')
    found = scenario_limit.scenario_functions(
        source, "tests/test_y.py", AC2_RULES)
    assert set(found) == {"test_1", "test_2", "TestM::test_3"}


def test_ac2_class_autouse_fixture_covers_only_its_class():
    """Autouse-фикстура тела класса действует только на свой класс.

    Ловит мутацию: autouse-фикстура класса применена ко всему файлу
    (`TestS::test_s`, `test_t` становятся сценариями) либо не применена
    вовсе (`TestR::test_r` выпадает).
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    source = _src('''
        import subprocess
        import pytest


        class TestR:
            @pytest.fixture(autouse=True)
            def auto(self):
                subprocess.run(["true"])

            def test_r(self):
                assert True


        class TestS:
            def test_s(self):
                assert True


        def test_t():
            assert True
    ''')
    found = scenario_limit.scenario_functions(
        source, "tests/test_z.py", AC2_RULES)
    assert set(found) == {"TestR::test_r"}


def test_ac2_module_pytestmark_usefixtures():
    """Список `pytestmark` модуля с usefixtures перечня — сценарии все.

    Ловит мутацию: `pytestmark` модуля не читается (или читается только
    одиночной маркой, не списком) — `test_u` и `TestV::test_v` выпадают.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    source = _src('''
        import pytest

        pytestmark = [pytest.mark.usefixtures("real_git")]


        def test_u():
            assert True


        class TestV:
            def test_v(self):
                assert True
    ''')
    found = scenario_limit.scenario_functions(
        source, "tests/test_w.py", AC2_RULES)
    assert set(found) == {"test_u", "TestV::test_v"}


def test_ac2_pytest_aliases_recognised():
    """Псевдонимы pytest в декораторах фикстур и марках usefixtures.

    Ловит мутацию: псевдоним pytest не распознан — `pt.fixture` (`test_w`),
    `fx` (`test_x`), `mk.usefixtures` (`test_y`) или `pt.mark.usefixtures`
    (`test_z`) выпадает; либо функция без фикстур `test_n` попадает в
    сценарии.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    source = _src('''
        import subprocess
        import pytest as pt
        from pytest import fixture as fx
        from pytest import mark as mk


        @pt.fixture
        def rig1():
            subprocess.run(["true"])


        @fx
        def rig2():
            subprocess.run(["true"])


        def test_w(rig1):
            assert rig1 is None


        def test_x(rig2):
            assert rig2 is None


        @mk.usefixtures("real_git")
        def test_y():
            assert True


        @pt.mark.usefixtures("real_git")
        def test_z():
            assert True


        def test_n():
            assert True
    ''')
    found = scenario_limit.scenario_functions(
        source, "tests/test_v.py", AC2_RULES)
    assert set(found) == {"test_w", "test_x", "test_y", "test_z"}


# --- AC-3: классы -----------------------------------------------------------

AC3_RULES = {"fixtures": (), "sandboxes": ("RealGitSandbox",),
             "launchers": ("subprocess.run",), "max_variants": None}

AC3_SOURCE = _src('''
    import subprocess
    import unittest
    from tests.sandbox import RealGitSandbox
    import tests.sandbox as sb
    from tests import sandbox
    from tests.sandbox import OriginRealGitSandbox as ORS
    from tests.test_missing import Stand
    from tests.test_rig import Rig
    from tests.test_plain import Plain
    from tests.sandbox import RealGitSandbox as Box
    from tests.test_broken import Broken


    class Base:
        pass


    class A(RealGitSandbox):
        def test_m(self):
            assert True


    class I(Rig):
        def test_m(self):
            assert True


    class J(Plain):
        def test_m(self):
            assert True


    class Local(sb.OriginRealGitSandbox):
        pass


    class B(Local):
        def test_m(self):
            assert True


    class C(unittest.TestCase):
        def test_m(self):
            assert True


    class D(Stand):
        def test_m(self):
            assert True


    class E(unittest.TestCase):
        def setUp(self):
            subprocess.run(["true"])

        def test_m(self):
            assert True


    class F(unittest.TestCase):
        @classmethod
        def setUpClass(cls):
            subprocess.run(["true"])

        def test_m(self):
            assert True


    class G(sandbox.OriginRealGitSandbox):
        def test_m(self):
            assert True


    class H(ORS):
        def test_m(self):
            assert True


    class K(Broken):
        def test_m(self):
            assert True


    class X(Y):
        def test_m(self):
            assert True


    class Y(X):
        def test_m(self):
            assert True
''')

AC3_BROKEN_PARSED = _src('''
    from tests.sandbox import RealGitSandbox


    class Broken(RealGitSandbox):
        pass
''')

AC3_MODULES = {
    "tests/test_broken.py": AC3_BROKEN_PARSED + "\n\ndef oops(:\n",
    "tests/sandbox.py": _src('''
        class RealGitSandbox:
            pass


        class OriginRealGitSandbox(RealGitSandbox):
            pass
    '''),
    "tests/test_missing.py": None,
    "tests/test_rig.py": _src('''
        from tests.sandbox import RealGitSandbox as Base


        class Rig(Base):
            pass
    '''),
    "tests/test_plain.py": _src('''
        class Box:
            pass


        class Plain(Box):
            pass
    '''),
}

AC3_ALL = {f"{c}::test_m" for c in "ABCDEFGHIJKXY"}


def test_ac3_sandbox_classes_resolved_through_modules():
    """Класс-песочница по базам своего файла и модулей пакета tests.

    Базы прямые и через промежуточный класс, через `import … as`,
    `from tests import sandbox`, через модуль, которого нет (`None`), через
    модули, где `Base`/`Box` привязаны иначе, чем в вызывающем файле, через
    неразбираемый текст, `setUp`/`setUpClass` с запуском и цикл наследования
    `X`/`Y`. Затем тот же исходник: с разбираемым `test_broken`, без `load`
    и с `Stand` в перечне песочниц.

    Ловит мутацию: только прямые базы (`B` выпадает); модуль базы не
    читается (`B`, `G`, `H` одинаковы с `load` и без); `from tests import
    <модуль>` не разрешается (`G`); `as` не раскрывается (`H`); базы
    чужого модуля судятся по контексту вызывающего (`I` выпадает, `J`
    становится сценарием); неразрешённая база считается песочницей (`C`,
    `D`); `setUp` (`E`) или `setUpClass` (`F`) не читается; цикл `X`/`Y`
    роняет обход; неразбираемый текст `load` бросает `SyntaxError` или
    разбирается частично (`K` становится сценарием); текст из `load` не
    читается вовсе (`K` при разбираемом тексте не сценарий).
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    found = scenario_limit.scenario_functions(
        AC3_SOURCE, "tests/test_cls.py", AC3_RULES, AC3_MODULES.get)
    expected = {f"{c}::test_m" for c in "ABEFGHI"}
    assert set(found) & AC3_ALL == expected
    for name in ("C", "D", "J", "K", "X", "Y"):
        assert f"{name}::test_m" not in found, name

    parsed = {**AC3_MODULES, "tests/test_broken.py": AC3_BROKEN_PARSED}
    found = scenario_limit.scenario_functions(
        AC3_SOURCE, "tests/test_cls.py", AC3_RULES, parsed.get)
    assert "K::test_m" in found

    alone = scenario_limit.scenario_functions(
        AC3_SOURCE, "tests/test_cls.py", AC3_RULES)
    assert "A::test_m" in alone
    for name in ("B", "G", "H", "I", "J", "K"):
        assert f"{name}::test_m" not in alone, name

    wider = {**AC3_RULES, "sandboxes": ("RealGitSandbox", "Stand")}
    found = scenario_limit.scenario_functions(
        AC3_SOURCE, "tests/test_cls.py", wider, AC3_MODULES.get)
    assert "D::test_m" in found


# --- AC-4: запуск и помощники -----------------------------------------------

AC4_RULES = {"fixtures": (), "sandboxes": ("RealGitSandbox",),
             "launchers": ("subprocess.run", "subprocess.Popen",
                           "tests.sandbox.stand_git"),
             "max_variants": None}

AC4_SOURCE = _src('''
    import os
    import subprocess as sp
    from subprocess import Popen
    from tests import sandbox
    from tests.sandbox import RealGitSandbox


    def go():
        spawn()


    def spawn():
        Popen(["true"])


    def quiet():
        return 1


    def run():
        return 1


    def loop():
        loop()


    def launch():
        sp.run(["true"])


    def test_a():
        sp.run(["true"])


    def test_b():
        go()


    def test_c():
        quiet()


    def test_d():
        run()


    def test_e():
        sandbox.stand_git()


    def test_f():
        os.system("true")


    def test_g():
        RealGitSandbox()


    def test_h():
        loop()


    def test_i(tool):
        tool.run()
        tool.Popen()


    def test_j():
        start = lambda: sp.run(["true"])
        start()


    class K:
        def start(self):
            sp.run(["true"])

        def test_m(self):
            self.start()


    def test_k():
        test_a()


    def test_l():
        launch()
''')


def test_ac4_launchers_and_helper_chains():
    """Запуск процессов по раскрытому имени и цепочки помощников.

    Вызовы через псевдоним модуля, `from … import`, `from tests import
    sandbox`, функцию файла с именем запуска, метод чужого объекта с тем же
    последним звеном, цепочку помощников, рекурсивный помощник, лямбду,
    помощник через `self`, обращение к классу-песочнице и вызов тестовой
    функции голым именем. Сценарии — ровно семь названных.

    Ловит мутацию: псевдоним импорта не раскрывается (`test_a`, `test_e`
    выпадают); функция файла `run` принята за запуск (`test_d`); имя
    сравнивается последним звеном (`test_i`); цепочка помощников на один
    шаг (`test_b`); обращение к песочнице не читается (`test_g`); лямбда не
    обходится (`test_j`); помощник через `self` не прослеживается
    (`K::test_m`); рекурсия зависает (`test_h`); любая функция файла
    принята за помощника (`test_k` становится сценарием).
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    found = scenario_limit.scenario_functions(
        AC4_SOURCE, "tests/test_run.py", AC4_RULES)
    assert set(found) == {"test_a", "test_b", "test_e", "test_g", "test_j",
                          "test_l", "K::test_m"}
    assert "subprocess.run" in found["test_a"]
    assert "subprocess.Popen" in found["test_b"]
    assert "go" in found["test_b"] or "spawn" in found["test_b"]


# --- AC-5: число вариантов ---------------------------------------------------

AC5_SOURCE = _src('''
    import pytest

    CASES = [1, 2, 3, 4]
    TWICE = [1, 2]
    TWICE = [1, 2, 3]


    def make():
        return [1, 2]


    def test_none():
        assert True


    @pytest.mark.parametrize("v", [1, 2, 3])
    def test_list(v):
        assert v


    @pytest.mark.parametrize("v", (1, 2, 3))
    def test_tuple(v):
        assert v


    @pytest.mark.parametrize("v", argvalues=[1, 2])
    def test_kw(v):
        assert v


    @pytest.mark.parametrize("v", [])
    def test_empty(v):
        assert v


    @pytest.mark.parametrize("a", [1, 2])
    @pytest.mark.parametrize("b", [1, 2, 3])
    def test_two(a, b):
        assert a and b


    @pytest.mark.parametrize("v", CASES)
    def test_name(v):
        assert v


    @pytest.mark.parametrize("v", make())
    def test_call(v):
        assert v


    @pytest.mark.parametrize("v", TWICE)
    def test_twice(v):
        assert v


    @pytest.mark.parametrize("a", [1, 2])
    @pytest.mark.parametrize("b", make())
    def test_mixed(a, b):
        assert a and b


    @pytest.mark.parametrize("a", [1, 2])
    class TestCls:
        @pytest.mark.parametrize("b", [1, 2])
        def test_m(self, a, b):
            assert a and b
''')


def test_ac5_variant_count_multiplies_known_lists():
    """Число вариантов — произведение длин списков всех действующих марок.

    Функция без марок, список, кортеж, `argvalues=`, пустой список, две
    марки, марка класса и метода, `pytestmark` модуля, имя уровня модуля
    с одним присваиванием, вызов вместо списка, имя с двумя присваиваниями
    и смесь литеральной и неопределённой марки.

    Ловит мутацию: сумма вместо произведения (5 вместо 6); читается только
    декоратор функции (класс и `pytestmark` дают 1 и 2); неопределённое
    число принято за 1; имя `CASES` не раскрывается; пустой список дал
    `None` или 1 вместо 0; `argvalues=` либо кортеж не читаются;
    неопределённая марка пропущена — смесь даёт 2 вместо `None`.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    expected = {
        "test_none": 1, "test_list": 3, "test_tuple": 3, "test_kw": 2,
        "test_empty": 0, "test_two": 6, "TestCls::test_m": 4,
        "test_name": 4, "test_call": None, "test_twice": None,
        "test_mixed": None,
    }
    got = {name: scenario_limit.variant_count(AC5_SOURCE, name)
           for name in expected}
    assert got == expected

    module_mark = _src('''
        import pytest

        pytestmark = pytest.mark.parametrize("m", [1, 2, 3])


        def test_m(m):
            assert m
    ''')
    assert scenario_limit.variant_count(module_mark, "test_m") == 3


# --- AC-6: раздел SPEC «Долгоживущие сценарии» ------------------------------

def test_ac6_spec_declaration_accepts_valid_section():
    """Годные формы раздела дают текст записи пунктов, `declared` его читает.

    Пункты с префиксами «- »/«* », без префикса, со строкой предела
    сценариев и вариантов и тремя видами тире; свободный текст с «см.
    AC-3» и строка «Заметка» пунктами не становятся; без раздела — «нет».

    Ловит мутацию: строка без префикса стала свободным текстом (критериев
    не `{2, 4}`); номер из середины свободного текста засчитан (в критериях
    3); строка предела вариантов не читается `declared` (не 5); принимается
    только «—» (строки с «–» и «-» дают ошибку); строка предела сценариев
    не читается (предел остался 2).
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    lines = ["- AC-2 — связка «команда — журнал»",
             "* AC-4: связка «гейт — git»",
             "Сценарии держат связки, см. AC-3",
             "- Заметка: без формы"]
    detail, errors = scenario_limit.spec_declaration(_spec(lines))
    assert errors == []
    assert detail == "- AC-2 — связка «команда — журнал»\n" \
                     "* AC-4: связка «гейт — git»"
    assert scenario_limit.declared(detail) == ({2, 4}, 2, None)

    detail, errors = scenario_limit.spec_declaration(
        _spec(["AC-2 — связка один", "AC-4 — связка два"]))
    assert errors == []
    assert scenario_limit.declared(detail)[0] == {2, 4}

    three = ["- AC-1 — связка один", "- AC-2 — связка два",
             "- AC-4 — связка три"]
    for limit_line in ("- Предел сценариев: 3 — три связки независимы",
                       "- Предел сценариев: 3 – три связки независимы",
                       "Предел сценариев: 3 - три связки независимы"):
        detail, errors = scenario_limit.spec_declaration(
            _spec(three + [limit_line]))
        assert errors == [], limit_line
        assert scenario_limit.declared(detail)[1] == 3, limit_line

    for variants_line in ("- Предел вариантов: 5 — пять форматов входа",
                          "- Предел вариантов: 5 – пять форматов входа",
                          "Предел вариантов: 5 - пять форматов входа"):
        detail, errors = scenario_limit.spec_declaration(
            _spec(["- AC-2 — связка", variants_line]))
        assert errors == [], variants_line
        assert scenario_limit.declared(detail)[2] == 5, variants_line

    assert scenario_limit.spec_declaration(_spec(None)) == (
        scenario_limit.DECLARED_NONE, [])
    assert scenario_limit.declared(scenario_limit.DECLARED_NONE) == (
        set(), 2, None)


def test_ac6_spec_declaration_rejects_each_deviation():
    """Каждое одиночное отступление формы раздела — ошибка и пустая запись.

    Ловит мутацию: пункт без связки принят; строка предела без двоеточия
    молча стала свободным текстом; повтор критерия или несуществующий
    критерий приняты; критериев сверх предела проходит; предел сценариев
    не больше 2 или предел вариантов 0 приняты; предел без обоснования
    принят; вторая строка предела принята; форма не проверяется у предела
    вариантов — во всех случаях ошибок нет либо запись непуста.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    deviations = [
        ["- AC-2"],
        ["AC-2"],
        ["- AC-2 — связка один", "- AC-2 — связка два"],
        ["- AC-9 — связка"],
        ["- AC-1 — связка один", "- AC-2 — связка два",
         "- AC-3 — связка три"],
        ["- Предел сценариев: 2 — обоснование"],
        ["Предел сценариев: 4"],
        ["- Предел вариантов: 0 — обоснование"],
        ["- Предел сценариев 4 — обоснование"],
        ["Предел вариантов 3 — обоснование"],
        ["- Предел сценариев: 3 — обоснование один",
         "- Предел сценариев: 4 — обоснование два"],
        ["- Предел вариантов: 5"],
        ["Предел вариантов: 5 –"],
        ["- Предел вариантов: 5 — обоснование один",
         "- Предел вариантов: 6 — обоснование два"],
    ]
    head = "раздел «Долгоживущие сценарии»: "
    for lines in deviations:
        detail, errors = scenario_limit.spec_declaration(_spec(lines))
        assert errors, lines
        assert all(e.startswith(head) for e in errors), (lines, errors)
        assert detail == "", lines


# --- AC-7: решение о пределе ---------------------------------------------------

NODE = "tests/test_x.py::"
NAMED_2_4 = "- AC-2 — связка один\n- AC-4 — связка два"
NAMED_2_4_LIMIT_3 = NAMED_2_4 + "\n- Предел сценариев: 3 — три связки"


def _sc(name, added, variants=1):
    return (NODE + name, "причина", variants, added)


def test_ac7_limit_findings_count_and_labels():
    """Счёт сценариев и метки критериев по объявлению раздела.

    Без раздела и с объявлением AC-2, AC-4 (и пределом 3): добавленные и
    изменённые сценарии, с меткой названного и неназванного критерия и без
    метки; порядок находок — число первым, затем по входу.

    Ловит мутацию: «не меньше» вместо «больше» (два сценария дают
    находку); добавленный сценарий без метки проходит; без раздела
    сценарии проходят; изменённые в счёт не идут; находка о метке у
    изменённой `test_ac7_old`; находка о метке только при превышении;
    строка предела SPEC не читается (предел 3); находки переставлены
    сортировкой (порядок `test_z`, `test_y`, `test_x` нарушен).
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit
    none = scenario_limit.DECLARED_NONE
    limit = scenario_limit.limit_findings

    found = limit([_sc("test_q", True)], none, None)
    assert len(found) == 1
    assert NODE + "test_q" in found[0] and "без метки критерия" in found[0]

    found = limit([_sc("test_ac1_x", True)], none, None)
    assert len(found) == 1
    assert NODE + "test_ac1_x" in found[0] and "AC-1" in found[0]

    assert limit([_sc("test_ac7_old", False), _sc("test_p", False)],
                 none, None) == []
    assert limit([_sc("test_p", False), _sc("test_o", False),
                  _sc("test_n", False)], none, None) == \
        ["сценариев 3 при пределе 2"]

    found = limit([_sc("test_z", True), _sc("test_y", True),
                   _sc("test_x", True)], none, None)
    assert len(found) == 4
    assert found[0] == "сценариев 3 при пределе 2"
    assert NODE + "test_z" in found[1]
    assert NODE + "test_y" in found[2]
    assert NODE + "test_x" in found[3]

    named = [_sc("test_ac2_x", True), _sc("test_ac4_y", True)]
    assert limit(named, NAMED_2_4, None) == []
    assert limit(named + [_sc("test_old", False)], NAMED_2_4, None) == \
        ["сценариев 3 при пределе 2"]
    assert limit(named + [_sc("test_old", False)],
                 NAMED_2_4_LIMIT_3, None) == []

    found = limit(named + [_sc("test_q", True)], NAMED_2_4_LIMIT_3, None)
    assert len(found) == 1 and "без метки критерия" in found[0]

    found = limit([_sc("test_ac2_x", True), _sc("test_ac3_z", True)],
                  NAMED_2_4, None)
    assert len(found) == 1 and "AC-3" in found[0]

    assert limit([_sc("test_ac2_x", True), _sc("test_ac3_z", False)],
                 NAMED_2_4, None) == []
    found = limit([_sc("test_ac2_x", True), _sc("test_ac3_z", False),
                   _sc("test_old", False)], NAMED_2_4, None)
    assert any("сценариев 3" in f for f in found)

    assert limit([_sc("test_ac2_x", True), _sc("test_ac2_w", True)],
                 NAMED_2_4, None) == []


def test_ac7_limit_findings_variants():
    """Предел вариантов: объявление заменяет запись, неопределённое число.

    Ловит мутацию: «не меньше» вместо «больше» (два варианта при пределе 2
    дают находку); объявление не действует без записи (`max_variants`
    `None` и объявленный 3 — находки нет); берётся большее из объявления и
    записи (при 10 и 3 пять вариантов проходят); строка предела вариантов
    не читается (при объявленном 5 и записи 2 — находка); неопределённое
    число принято за 1 (нет находки «не определяется»); находка о
    неопределённом числе у изменённой функции.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit
    none = scenario_limit.DECLARED_NONE
    limit = scenario_limit.limit_findings
    five = [_sc("test_v", False, 5)]

    found = limit(five, none, 2)
    assert len(found) == 1 and "5" in found[0] and "2" in found[0]
    assert limit(five, "- Предел вариантов: 5 — пять форматов", 2) == []
    assert limit(five, none, None) == []

    declared_3 = "Предел вариантов: 3 — три формата"
    found = limit(five, declared_3, None)
    assert len(found) == 1 and "5" in found[0] and "3" in found[0]
    found = limit(five, declared_3, 10)
    assert len(found) == 1 and "5" in found[0] and "3" in found[0]

    assert limit([_sc("test_v", False, 2)], none, 2) == []

    found = limit([_sc("test_ac2_x", True, None)], NAMED_2_4, 2)
    assert len(found) == 1 and "не определяется" in found[0]
    assert limit([_sc("test_ac2_x", False, None)], NAMED_2_4, 2) == []


# --- AC-8: узел проверки ---------------------------------------------------------

AC8_RULES = {"fixtures": ("real_git",), "sandboxes": ("RealGitSandbox",),
             "launchers": (), "max_variants": 2}

AC8_BASE = _src('''
    import pytest


    def make():
        return [1]


    def test_keep(real_git):
        assert real_git


    @pytest.mark.parametrize("v", make())
    def test_old(real_git, v):
        assert v
''')

AC8_HEAD = _src('''
    import pytest


    def make():
        return [1, 2]


    @pytest.fixture
    def rig(real_git):
        return real_git


    def test_keep(real_git):
        assert real_git


    @pytest.mark.parametrize("v", make())
    def test_old(real_git, v):
        assert v == 1


    @pytest.mark.parametrize("v", [1, 2, 3])
    def test_new(real_git, v):
        assert v


    def test_small():
        assert True
''')

AC8_TWO = _src('''
    from tests.sandbox import RealGitSandbox


    class K(RealGitSandbox):
        def test_m(self):
            assert True
''')


def test_ac8_scenario_findings_judges_changed_test_functions():
    """Узел судит только изменённые и добавленные тестовые функции диффа.

    Файл с базой (неизменённая `test_keep`, изменённые `test_old`, помощник
    `make`, добавленные фикстура `rig`, `test_new`, `test_small`) и новый
    файл с классом-песочницей; затем без `max_variants`, с неразбираемой
    головой и с неразбираемой базой.

    Ловит мутацию: неизменённая `test_keep` идёт в счёт; фикстура и
    помощник в числе судимых (судимых 6, `rig` в строках); `test_old` не
    идёт в счёт; признак «добавлена» не вычисляется (нет находок о метке у
    `test_new`, `K::test_m` либо находка у `test_old`); число вариантов не
    передаётся (нет «вариантов parametrize 3 при пределе 2»);
    `max_variants` правил не передаётся либо `None` не учтён; новый файл
    не судится; ошибка разбора головы или базы бросает исключение.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit
    none = scenario_limit.DECLARED_NONE

    triples = [("tests/test_one.py", AC8_BASE, AC8_HEAD),
               ("tests/test_two.py", None, AC8_TWO)]
    findings, lines, judged = scenario_limit.scenario_findings(
        triples, AC8_RULES, none)
    nodes = sorted(line.split(" — ", 1)[0] for line in lines)
    assert nodes == sorted(["tests/test_one.py::test_old",
                            "tests/test_one.py::test_new",
                            "tests/test_two.py::K::test_m"])
    assert all(" — " in line and line.split(" — ", 1)[1] for line in lines)
    assert judged == 4
    for text in lines + findings:
        assert "test_keep" not in text
        assert "tests/test_one.py::rig" not in text
        assert "tests/test_one.py::make" not in text
    assert not any("test_old" in f for f in findings)
    assert any("сценариев 3 при пределе 2" in f for f in findings)
    assert any("tests/test_one.py::test_new" in f
               and "без метки критерия" in f for f in findings)
    assert any("tests/test_two.py::K::test_m" in f
               and "без метки критерия" in f for f in findings)
    assert any("tests/test_one.py::test_new" in f
               and "вариантов parametrize 3 при пределе 2" in f
               for f in findings)

    findings, _lines, _judged = scenario_limit.scenario_findings(
        triples, {**AC8_RULES, "max_variants": None}, none)
    assert not any("вариантов parametrize" in f for f in findings)

    findings, _lines, _judged = scenario_limit.scenario_findings(
        [("tests/test_bad.py", None, "def test_x(:\n")], AC8_RULES, none)
    assert any("tests/test_bad.py" in f and "не разбирается" in f
               for f in findings)

    head = _src('''
        def test_p(real_git):
            assert real_git


        def test_r(real_git):
            assert real_git
    ''')
    _findings, lines, judged = scenario_limit.scenario_findings(
        [("tests/test_three.py", "def broken(:\n", head)], AC8_RULES, none)
    assert judged == 2
    nodes = {line.split(" — ", 1)[0] for line in lines}
    assert nodes == {"tests/test_three.py::test_p",
                     "tests/test_three.py::test_r"}


# --- AC-9: решение гейта ----------------------------------------------------------

def test_ac9_gate_refusal_order_and_texts():
    """Отказ гейта: запись, затем git, затем находки; иначе `None`.

    Ловит мутацию: «git не ответил» даёт `None`; негодное поле записи даёт
    `None`; сбой git записан действием `REFUSAL_ACTION`; находки
    проверяются раньше git; git проверяется раньше записи; подсказка не
    называет «разовые тесты», предел или id задачи.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit
    gate = scenario_limit.gate_refusal
    task = "demo-task-7"  # не id пульта: подсказка обязана нести переданный
    reason = "поле scenarios записи проекта: fixtures"
    findings = ["находка один", "находка два"]
    scenarios = ["tests/test_a.py::test_a — фикстура real_git",
                 "tests/test_a.py::test_b — песочница RealGitSandbox",
                 "tests/test_b.py::test_c — запуск subprocess.run"]

    refusal = gate(task, reason, None, [], [], 0, 2)
    assert refusal.action == scenario_limit.RECORD_REFUSAL_ACTION
    assert reason in refusal.detail
    assert "targets.yaml" in refusal.hint

    refusal = gate(task, None, "дерево головы", [], [], 0, 2)
    assert refusal.action == scenario_limit.GIT_REFUSAL_ACTION
    assert "дерево головы" in refusal.detail
    assert "git не ответил" in refusal.detail

    refusal = gate(task, None, "дерево головы", findings, scenarios, 5, 4)
    assert refusal.action == scenario_limit.GIT_REFUSAL_ACTION

    refusal = gate(task, reason, "дерево головы", findings, scenarios, 5, 4)
    assert refusal.action == scenario_limit.RECORD_REFUSAL_ACTION

    refusal = gate(task, None, None, findings, scenarios, 5, 4)
    assert refusal.action == scenario_limit.REFUSAL_ACTION
    for text in findings + scenarios + ["3 из 5"]:
        assert text in refusal.detail, text
    for text in ("разовые тесты", "не больше 4", task):
        assert text in refusal.hint, text

    assert gate(task, None, None, [], scenarios[:1], 3, 2) is None


def test_ac9_counted_detail_text():
    """Текст записи счёта со строками сценариев и без них.

    Ловит мутацию: число сценариев или судимых перепутано (нет «сценариев
    1 из 2»); предел не назван; строки сценариев не перечислены; при нуле
    сценариев печатается двоеточие с пустым перечнем.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from orchestrator.advance_gates import scenario_limit

    line = "tests/test_x.py::test_a — фикстура real_git"
    text = scenario_limit.counted_detail([line], 2, 2)
    assert "сценариев 1 из 2" in text
    assert "при пределе 2" in text
    assert line in text

    text = scenario_limit.counted_detail([], 3, 2)
    assert "сценариев 0 из 3" in text
    assert ":" not in text


def test_ac1_branch_verdict_reads_pairs_of_diff_and_tree_modules(monkeypatch):
    """Чтение ветки: пары путей записей диффа, модули из перечня дерева головы, отказ git.

    Группа: долгоживущий

    Функции `gitcmd` подменены по строковому пути атрибута функциями над
    литералами. Записи диффа под `tests`: добавление `tests/test_new.py`,
    правка `tests/test_mod.py`, удаление `tests/test_gone.py`,
    переименование `tests/test_was.py` → `tests/test_now.py`, добавление
    `tests/data.txt`. Голова `tests/test_new.py`: класс на стенде из
    `tests.test_stand` (пути нет в перечне дерева), класс на стенде из
    `tests.stand_two` (путь в перечне) и `test_f(stand)` с фикстурой из
    `tests.fx_mod` (в перечне, тело зовёт `subprocess.run`). `show` отдаёт
    текст базы только на ревизию базы `"BASE"`, текст головы — только на
    имя ветки; `ls_tree_files` отвечает только на голову и `tests`.
    Исход целиком равен `(None, *scenario_findings(тройки, …))` при
    ожидаемых тройках и `load` над перечнем; набор чтений — ровно
    ожидаемый; каждая подмена получила `repo=`. Затем по одному отказу
    каждой подмены — непустое название непрочитанного и пустые находки.

    Ловит мутацию: отказ git даёт пустой исход (проход); запись удаления
    читается (лишнее чтение `tests/test_gone.py`); у переименования база —
    новый путь (чтение `tests/test_now.py` с базы — «git не ответил»);
    модуль, которого нет в дереве, читается (лишнее чтение
    `tests/test_stand.py`, «git не ответил»); модуль фикстуры не читается
    (`test_f` выпадает из сценариев); вызов `gitcmd` без `repo=`; в тройку
    вместо текста базы передан `None` либо текст головы (`judged` и
    находки расходятся с ожидаемым исходом); перечень дерева взят с базы
    либо текст головы читается с ревизии базы («git не ответил» вместо
    прохода).
    """
    import textwrap
    from pathlib import Path

    from orchestrator.advance_gates import scenario_limit
    assert hasattr(scenario_limit, "branch_verdict"), "функции ещё нет"

    branch = "task/demo-branch"  # имя ветки, отличное от ревизии базы
    base_rev = "BASE"  # ответ diff_base: тексты базы — только с него
    repo = Path("/nonexistent/demo-repo")  # подмены сверяют его в repo=
    rules = {"fixtures": (), "sandboxes": ("RealGitSandbox",),
             "launchers": ("subprocess.run",), "max_variants": None}
    declaration = "- AC-1 — связка песочницы"

    head_texts = {
        "tests/test_new.py": textwrap.dedent('''
            from tests.fx_mod import stand
            from tests.stand_two import StandTwo
            from tests.test_stand import StandOne


            class TestOne(StandOne):
                def test_one(self):
                    assert self


            class TestTwo(StandTwo):
                def test_two(self):
                    assert self


            def test_f(stand):
                assert stand
        ''').lstrip("\n"),
        "tests/test_mod.py": textwrap.dedent('''
            import subprocess


            def test_same():
                subprocess.run(["true"], check=False)


            def test_edit():
                subprocess.run(["true", "head"], check=False)
        ''').lstrip("\n"),
        "tests/test_now.py": textwrap.dedent('''
            import subprocess


            def test_kept():
                subprocess.run(["true"], check=False)


            def test_moved_edit():
                assert 3 + 0 == 3
        ''').lstrip("\n"),
        "tests/stand_two.py": textwrap.dedent('''
            from tests.sandbox import RealGitSandbox


            class StandTwo(RealGitSandbox):
                pass
        ''').lstrip("\n"),
        "tests/fx_mod.py": textwrap.dedent('''
            import subprocess

            import pytest


            @pytest.fixture
            def stand():
                subprocess.run(["true"], check=False)
                return 1
        ''').lstrip("\n"),
        "tests/data.txt": "данные\n",
        "tests/test_stand.py": "class StandOne:\n    pass\n",
    }
    base_texts = {
        "tests/test_mod.py": textwrap.dedent('''
            import subprocess


            def test_same():
                subprocess.run(["true"], check=False)


            def test_edit():
                subprocess.run(["true", "base"], check=False)
        ''').lstrip("\n"),
        "tests/test_was.py": textwrap.dedent('''
            import subprocess


            def test_kept():
                subprocess.run(["true"], check=False)


            def test_moved_edit():
                assert 3 == 3
        ''').lstrip("\n"),
        "tests/test_gone.py": "def test_gone():\n    assert True\n",
    }
    listing = ["tests/data.txt", "tests/fx_mod.py", "tests/stand_two.py",
               "tests/test_mod.py", "tests/test_new.py", "tests/test_now.py"]
    entries = [("A", "tests/test_new.py", None),
               ("M", "tests/test_mod.py", None),
               ("D", "tests/test_gone.py", None),
               ("R087", "tests/test_was.py", "tests/test_now.py"),
               ("A", "tests/data.txt", None)]

    def install(fail):
        """Подмены `gitcmd` над литералами; `fail` — какой ответ сломан."""
        calls = {"repo": [], "reads": []}

        def diff_base(*args, **kwargs):
            calls["repo"].append(("diff_base", kwargs.get("repo")))
            return None if fail == "база" else base_rev

        def diff_name_status(*args, **kwargs):
            calls["repo"].append(("diff_name_status", kwargs.get("repo")))
            return None if fail == "дифф" else list(entries)

        def show(rev, rel, **kwargs):
            calls["repo"].append(("show", kwargs.get("repo")))
            calls["reads"].append((rev, rel))
            broken = {"голова": (branch, "tests/test_mod.py"),
                      "база текста": (base_rev, "tests/test_was.py"),
                      "модуль": (branch, "tests/fx_mod.py")}
            if broken.get(fail) == (rev, rel):
                return None, "git не ответил"
            source = {base_rev: base_texts, branch: head_texts}.get(rev, {})
            if rel in source:
                return source[rel], ""
            return None, f"нет {rel} в {rev}"

        def ls_tree_files(rev, rel_dir, **kwargs):
            calls["repo"].append(("ls_tree_files", kwargs.get("repo")))
            if fail == "дерево" or rev != branch or \
                    rel_dir.rstrip("/") != "tests":
                return None
            return list(listing)

        monkeypatch.setattr("orchestrator.gitcmd.diff_base", diff_base)
        monkeypatch.setattr("orchestrator.gitcmd.diff_name_status",
                            diff_name_status)
        monkeypatch.setattr("orchestrator.gitcmd.show", show)
        monkeypatch.setattr("orchestrator.gitcmd.ls_tree_files", ls_tree_files)
        return calls

    calls = install(None)
    verdict = scenario_limit.branch_verdict(branch, repo, rules, declaration)

    triples = [
        ("tests/test_new.py", None, head_texts["tests/test_new.py"]),
        ("tests/test_mod.py", base_texts["tests/test_mod.py"],
         head_texts["tests/test_mod.py"]),
        ("tests/test_now.py", base_texts["tests/test_was.py"],
         head_texts["tests/test_now.py"])]

    def load(path):
        return head_texts.get(path) if path in listing else None

    expected = (None, *scenario_limit.scenario_findings(
        triples, rules, declaration, load))
    assert verdict == expected
    assert any(line.startswith("tests/test_new.py::test_f ")
               for line in verdict[2]), verdict[2]
    head_reads = {"tests/test_new.py", "tests/test_mod.py",
                  "tests/test_now.py", "tests/stand_two.py", "tests/fx_mod.py"}
    base_reads = {"tests/test_mod.py", "tests/test_was.py"}
    assert set(calls["reads"]) == {(branch, rel) for rel in head_reads} | {
        (base_rev, rel) for rel in base_reads}, calls["reads"]
    names = {name for name, _repo in calls["repo"]}
    assert names == {"diff_base", "diff_name_status", "show",
                     "ls_tree_files"}, names
    assert all(got == repo for _name, got in calls["repo"]), calls["repo"]

    for fail in ("база", "дифф", "голова", "база текста", "дерево", "модуль"):
        install(fail)
        failure, findings, scenarios, _judged = scenario_limit.branch_verdict(
            branch, repo, rules, declaration)
        assert isinstance(failure, str) and failure.strip(), fail
        assert findings == [] and scenarios == [], fail


def test_ac2_gate_setup_decides_whether_limit_applies():
    """Условия проверки по признакам задачи, записям журнала и записи проекта.

    Группа: долгоживущий

    Канарейка, проект не пульт, нет записей журнала, нет поля в записи —
    «не проверяется» `(None, None, None)`; две записи — объявление из
    второй и правила `record_rules`; негодное поле — причина с
    «scenarios».

    Ловит мутацию: канарейка проверяется; внешний проект с полем
    проверяется; берётся первая запись журнала; отсутствие поля даёт
    причину; негодное поле читается как отсутствующее — исход на этих
    входах меняется.
    """
    from orchestrator.advance_gates import scenario_limit
    assert hasattr(scenario_limit, "gate_setup"), "функции ещё нет"
    setup = scenario_limit.gate_setup

    entry = {"forge": "github", "scenarios": {"fixtures": ["real_git"]}}
    first = "- AC-1 — первая связка"
    second = "- AC-2 — вторая связка"  # другая запись: ловит выбор первой
    none = (None, None, None)

    assert setup(True, True, [first], entry) == none
    assert setup(False, False, [first], entry) == none
    assert setup(False, True, [], entry) == none
    assert setup(False, True, [first], {"forge": "github"}) == none
    rules, _reason = scenario_limit.record_rules(entry)
    assert setup(False, True, [first, second], entry) == (None, second, rules)

    reason, declaration, got_rules = setup(
        False, True, [first], {"scenarios": ["real_git"]})
    assert reason and "scenarios" in reason
    assert declaration is None and got_rules is None


def test_ac3_approve_declaration_record_or_refusal():
    """Запись объявления на гейте SPEC: запись, отказ либо ничего.

    Группа: долгоживущий

    Канарейка, проект не пульт, `entry` — `None`, запись без поля —
    `(None, None)`; негодное поле — причина с «scenarios»; строка «AC-1»
    без связки — причина с «Долгоживущие сценарии»; годный раздел из двух
    пунктов — текст записи из этих пунктов; поле есть, раздела нет —
    `DECLARED_NONE`.

    Ловит мутацию: SPEC без раздела не даёт записи (предел для него не
    действует); ошибка формы раздела не даёт отказа; отсутствие поля даёт
    отказ; запись пишется у внешнего проекта или у канарейки.
    """
    from orchestrator.advance_gates import scenario_limit
    assert hasattr(scenario_limit, "approve_declaration"), "функции ещё нет"
    approve = scenario_limit.approve_declaration

    def spec(section):
        text = ("# SPEC\n\n## Требования\n\n1. Требование.\n\n"
                "## Критерии приёмки\n\nAC-1. Первый критерий.\n\n"
                "AC-2. Второй критерий.\n\n")
        if section is not None:
            text += f"## Долгоживущие сценарии\n\n{section}\n\n"
        return text + "## Не входит\n\n- ничего.\n"

    items = ["- AC-1 — связка один", "- AC-2 — связка два"]
    good = spec("\n".join(items))
    entry = {"forge": "github", "scenarios": {"fixtures": ["real_git"]}}

    assert approve(True, True, entry, good) == (None, None)
    assert approve(False, False, entry, good) == (None, None)
    assert approve(False, True, None, good) == (None, None)
    assert approve(False, True, {"forge": "github"}, good) == (None, None)

    record, reason = approve(False, True, {"scenarios": ["real_git"]}, good)
    assert record is None and reason and "scenarios" in reason

    record, reason = approve(False, True, entry, spec("- AC-1"))
    assert record is None and reason and "Долгоживущие сценарии" in reason

    assert approve(False, True, entry, good) == ("\n".join(items), None)
    assert approve(False, True, entry, spec(None)) == (
        scenario_limit.DECLARED_NONE, None)


def test_ac4_refusal_classes_preflight_and_gate_wiring():
    """Классы отказов гейта, пункт предпроверки и место вызова гейта на двух переходах.

    Группа: долгоживущий

    `refusal_class`: находки — «чинит роль», сбой git и негодная запись —
    «чинит Оператор», все три действия — ключи `REFUSAL_CLASSES`;
    `preflight.NOT_CHECKED` называет «предел сценариев»; в тексте
    `fsm_advance.in_dev` вызов `scenario_gate(conn` стоит между
    `form_gate(conn` и `_outcome_integrity_gate_refuses(conn`, в тексте
    `fsm_advance.tests_writing` — между `_tests_writing_long_lived_gate(` и
    `_tests_writing_dry_collect_gate(`.

    Ловит мутацию: действия нет в перечне классов (цикл `auto` встаёт на
    отказе, который чинит роль); сбой git отнесён к роли (шаги роли
    сгорают); вызов гейта снят с `in_dev → verifying` либо поставлен после
    полных прогонов гейта по исходам; гейт на выходе поставлен после
    сухого сбора.
    """
    import inspect

    from orchestrator import fsm_advance, preflight
    from orchestrator.advance_gates import refusal_classes, scenario_limit
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"

    classes = refusal_classes
    assert classes.refusal_class(scenario_limit.REFUSAL_ACTION) == \
        classes.ROLE_FIXES
    for action in (scenario_limit.GIT_REFUSAL_ACTION,
                   scenario_limit.RECORD_REFUSAL_ACTION):
        assert classes.refusal_class(action) == classes.OPERATOR_FIXES, action
    for action in (scenario_limit.REFUSAL_ACTION,
                   scenario_limit.GIT_REFUSAL_ACTION,
                   scenario_limit.RECORD_REFUSAL_ACTION):
        assert action in classes.REFUSAL_CLASSES, action
    assert any("предел сценариев" in item[0]
               for item in preflight.NOT_CHECKED), preflight.NOT_CHECKED

    for function, before, after in (
            (fsm_advance.in_dev, "form_gate(conn",
             "_outcome_integrity_gate_refuses(conn"),
            (fsm_advance.tests_writing, "_tests_writing_long_lived_gate(",
             "_tests_writing_dry_collect_gate(")):
        source = inspect.getsource(function)
        positions = [source.find(text)
                     for text in (before, "scenario_gate(conn", after)]
        assert -1 not in positions, (function.__name__, positions)
        assert positions == sorted(positions), (function.__name__, positions)


def test_ac5_spec_gate_approve_journals_declaration(light_transition):
    """Один `approve` задачи пульта с годным разделом — запись объявления от «operator» до записи перехода.

    Группа: долгоживущий

    Держит связку «`approve` гейта SPEC — текст SPEC задачи — запись
    пульта — журнал — FSM» на стенде `LightTransitionSandbox` с настоящим
    `fsm.cmd_approve`: запись артели песочницы дополнена полем
    `scenarios`, SPEC несёт раздел «Долгоживущие сценарии» с одним пунктом
    критерия со связкой. После `approve` задача в `tests_writing`, в
    журнале ровно одна запись `DECLARED_ACTION` от «operator» с текстом
    пункта — он же вывод `approve_declaration` на том же входе, — и она
    раньше записи перехода состояния.

    Ловит мутацию: запись не пишется вовсе (проверка молча не действует
    ни для одной задачи); раздел SPEC не разбирается (записано «нет»);
    запись пишется от имени роли; поле записи пульта не читается (записи
    нет); запись пишется после смены состояния.
    """
    from orchestrator import config, fsm, store, targets
    from orchestrator.advance_gates import scenario_limit
    from tests.sandbox import capture
    assert hasattr(scenario_limit, "DECLARED_ACTION"), "константы ещё нет"

    box = light_transition
    text = config.TARGETS.read_text(encoding="utf-8").rstrip("\n")
    config.TARGETS.write_text(
        text + "\n    scenarios:\n      fixtures: [real_git]\n",
        encoding="utf-8")
    item = "- AC-1 — связка гейта SPEC и журнала"
    spec_text = (
        f"---\ntask: {box.TASK}\ntype: spec\nauthor_role: analyst\n"
        f"status: ready\nschema_version: 5\nzones: orchestrator/catalog.py\n"
        f"budget_usd: 35\n---\n\n# SPEC: фикстура гейта\n\n## Контекст\n\n"
        f"Фикстура.\n\n## Требования\n\n1. Фикстура.\n\n"
        f"## Критерии приёмки\n\nAC-1. Фикстура.\n\n"
        f"## Долгоживущие сценарии\n\n{item}\n\n"
        f"## Не входит\n\nНичего.\n\n## Материалы\n\nНет.\n")
    box.tdir.mkdir(parents=True, exist_ok=True)
    (box.tdir / "SPEC.md").write_text(spec_text, encoding="utf-8")
    box.set_state("spec_gate")

    out = capture(fsm.cmd_approve, box.TASK)

    assert box.state() == "tests_writing", out
    rows = store.task_steps(store.db(), box.TASK)
    declared = [row for row in rows
                if row["action"] == scenario_limit.DECLARED_ACTION]
    assert len(declared) == 1, out
    assert declared[0]["actor"] == "operator"
    assert declared[0]["detail"] == item
    record, _reason = scenario_limit.approve_declaration(
        False, True, targets.target(config.DEFAULT_TARGET), spec_text)
    assert declared[0]["detail"] == record
    moved = [row["id"] for row in rows
             if row["action"] == "state -> tests_writing"]
    assert moved and declared[0]["id"] < moved[0], [
        (row["id"], row["action"]) for row in rows]


def test_ac6_tests_writing_exit_refuses_three_scenarios_over_limit():
    """Выход из `tests_writing` с тремя сценариями при пределе 2 — отказ гейта, задача остаётся.

    Группа: долгоживущий

    Держит связку «запись гейта SPEC в журнале — дифф кодовой ветки в git
    — выход из `tests_writing` — FSM» на стенде `ModuleSandbox` (настоящий
    git, файл модуля в зонах): запись артели дополнена полем `scenarios`
    с `fixtures: [real_git]`, в журнале — объявление пункта AC-1;
    кодовая ветка добавляет новый файл модуля с `test_ac1_one(real_git)`,
    `test_flow(real_git)`, `test_ac2_three(real_git)` и `test_ac2_small()`.
    Один `advance`: задача в `tests_writing`, одна запись отказа
    `REFUSAL_ACTION` с деталью, равной детали `gate_refusal` по выводу
    `branch_verdict` на той же ветке; деталь называет «сценариев 3 при
    пределе 2», три узла с `real_git`, «без метки критерия» у `test_flow`,
    AC-2 у `test_ac2_three` и не называет `::test_ac2_small`; вывод несёт
    «разовые тесты»; записи `COUNTED_ACTION` нет; `tests_locked_sha` не
    записан.

    Ловит мутацию: гейт не подключён к выходу из `tests_writing` (задача
    в `in_dev`); гейт стоит после закрепления тестов (`tests_locked_sha`
    записан); сценарий без метки критерия в счёт не идёт либо находкой не
    назван; запись счёта пишется при отказе; малая функция идёт в счёт;
    исход `gate_refusal` не возвращён переходу.
    """
    import textwrap

    from orchestrator import config, store, targets, workspace
    from orchestrator.advance_gates import scenario_limit
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    from tests.test_01m8se352g4bym2tdh4ghyyn86_module_exit import (
        CLASSY, SHARED, ModuleSandbox)

    rel = "tests/test_scen_flow.py"
    module_text = textwrap.dedent('''
        """Новый файл модуля сценариев стенда.

        Группа: долгоживущий
        """


        def test_ac1_one(real_git):
            """Сценарий критерия AC-1.

            Ловит мутацию: фикстура стенда.
            """
            assert real_git is not None


        def test_flow(real_git):
            """Сценарий без метки критерия.

            Ловит мутацию: фикстура стенда.
            """
            assert real_git is not None


        def test_ac2_three(real_git):
            """Сценарий критерия AC-2.

            Ловит мутацию: фикстура стенда.
            """
            assert real_git is not None


        def test_ac2_small():
            """Малая функция.

            Ловит мутацию: фикстура стенда.
            """
            assert 1 + 1 == 2
    ''').lstrip("\n")
    declaration = "- AC-1 — связка стенда журнала и диффа"
    box = ModuleSandbox()
    try:
        box.setUp()
        text = config.TARGETS.read_text(encoding="utf-8").rstrip("\n")
        config.TARGETS.write_text(
            text + "\n    scenarios:\n      fixtures: [real_git]\n",
            encoding="utf-8")
        store.journal(store.db(), box.TASK, "operator",
                      scenario_limit.DECLARED_ACTION, declaration)
        box.set_row(zones=f"{SHARED}, {CLASSY}, {rel}")
        box.wt_commit({rel: module_text})
        before = box.last_step_id()

        out = box.exit_tests_writing()

        assert box.state() == "tests_writing", out
        rows = [row for row in store.task_steps(store.db(), box.TASK)
                if row["id"] > before]
        refusals = [row["detail"] or "" for row in rows
                    if row["action"] == scenario_limit.REFUSAL_ACTION]
        assert len(refusals) == 1, out
        detail = refusals[0]
        rules, _reason = scenario_limit.record_rules(
            targets.target(config.DEFAULT_TARGET))
        verdict = scenario_limit.branch_verdict(
            box.branch, workspace.task_repo(box.TASK), rules, declaration)
        expected = scenario_limit.gate_refusal(
            box.TASK, None, *verdict, scenario_limit.declared(declaration)[1])
        assert expected is not None and detail == expected.detail, detail
        assert "сценариев 3 при пределе 2" in detail
        parts = detail.split("; ")
        for name in ("test_ac1_one", "test_flow", "test_ac2_three"):
            assert any(f"{rel}::{name}" in part and "real_git" in part
                       for part in parts), name
        assert any(f"{rel}::test_flow" in part and "без метки критерия" in part
                   for part in parts), detail
        assert any(f"{rel}::test_ac2_three" in part and "AC-2" in part
                   for part in parts), detail
        assert "::test_ac2_small" not in detail
        assert "разовые тесты" in out
        assert not any(row["action"] == scenario_limit.COUNTED_ACTION
                       for row in store.task_steps(store.db(), box.TASK))
        assert not box.row()["tests_locked_sha"], out
    finally:
        box.doCleanups()


def test_ac11_limit_number_only_from_ascii_digits():
    """Число строки предела — только из ASCII-цифр: надстрочная и чужая цифры — ошибка формы, не исключение.

    Группа: долгоживущий

    `spec_declaration` на SPEC с критерием AC-1 и разделом из одной строки
    предела: «²» в «Предел вариантов» и «٣» в «Предел сценариев» — без
    исключения, ошибки с «не целое»; ASCII «2» — без ошибок, запись равна
    строке. `declared`: «²» — без исключения, предел вариантов `None`;
    «٣» — предел сценариев `DEFAULT_LIMIT`; «2» — предел вариантов 2.
    Исключение разбора перехватывается и утверждается его отсутствие.

    Ловит мутацию: надстрочная цифра роняет `ValueError` (оставлена
    проверка `str.isdigit`); проверка заменена на `str.isdecimal` (`٣`
    читается как 3 — ошибок нет, предел 3); строгость перегнута и ASCII
    `2` тоже отвергается.
    """
    from orchestrator.advance_gates import scenario_limit

    def outcome(function, text):
        try:
            return function(text), None
        except Exception as exc:  # исключение разбора — предмет проверки
            return None, exc

    def spec(line):
        return ("# SPEC\n\n## Критерии приёмки\n\nAC-1. Критерий.\n\n"
                f"## Долгоживущие сценарии\n\n{line}\n\n"
                "## Не входит\n\n- ничего.\n")

    for line in ("- Предел вариантов: ² — x", "- Предел сценариев: ٣ — x"):
        result, error = outcome(scenario_limit.spec_declaration, spec(line))
        assert error is None, f"{line}: исключение разбора {error!r}"
        _text, errors = result
        assert errors and any("не целое" in e for e in errors), (line, errors)
    ascii_line = "- Предел вариантов: 2 — x"
    result, error = outcome(scenario_limit.spec_declaration, spec(ascii_line))
    assert error is None, f"исключение разбора {error!r}"
    assert result == (ascii_line, [])

    result, error = outcome(scenario_limit.declared, "Предел вариантов: ² — x")
    assert error is None, f"исключение разбора {error!r}"
    assert result[2] is None
    result, error = outcome(scenario_limit.declared, "Предел сценариев: ٣ — x")
    assert error is None, f"исключение разбора {error!r}"
    assert result[1] == scenario_limit.DEFAULT_LIMIT
    result, error = outcome(scenario_limit.declared, "Предел вариантов: 2 — x")
    assert error is None, f"исключение разбора {error!r}"
    assert result[2] == 2
