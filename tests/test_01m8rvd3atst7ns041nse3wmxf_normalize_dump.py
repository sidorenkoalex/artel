"""Нормализация дампа дерева: сумма кода вне тестовых функций не зависит от версии Python (AC-4).

Группа: долгоживущий
Красен до реализации: функции `guard.normalize_ast_dump` ещё нет — обращение к атрибуту и подмена `mock.patch` падают на `AttributeError`.

Поверхность — чистые функции `guard.normalize_ast_dump(text)` и
`guard.code_outside_tests_digest(source)`: без песочницы, git и
процессов. Три формы дампа одного дерева файла-образца (3.11, 3.12 с
`type_params=[]`, 3.13 без пустых полей) — литералы ниже: форма 3.13 —
вывод `ast.dump(…, include_attributes=False)` интерпретатора 3.13.12,
форма 3.12 — тот же дамп с `show_empty=True` (все пустые списки и
`type_params=[]`), форма 3.11 — форма 3.12 без `type_params=[]`. Голый
`return` во всех трёх формах — `Return()`, литерал `None` — обязательное
поле `Constant(value=None)`.

Провалидировано временным стабом реализации (снят, не закоммичен): все
тесты файла зелёные, тесты суммы Т6а-1 — тоже.
"""
import ast
import hashlib
import random
from unittest import mock

import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")

# Файл-образец: класс с декоратором, `pytestmark`, помощник с голым
# `return`, присваивание `x = None` после `def`; тестовых функций нет.
SAMPLE = '''import pytest

pytestmark = pytest.mark.size("small")


def helper():
    return


@pytest.mark.skip
class Sample:
    pass


x = None
'''

DUMP_313 = (
    "Module(body=[Import(names=[alias(name='pytest')]), "
    "Assign(targets=[Name(id='pytestmark', ctx=Store())], "
    "value=Call(func=Attribute(value=Attribute(value=Name(id='pytest', ctx=Load()), "
    "attr='mark', ctx=Load()), attr='size', ctx=Load()), args=[Constant(value='small')])), "
    "FunctionDef(name='helper', args=arguments(), body=[Return()]), "
    "ClassDef(name='Sample', body=[Pass()], "
    "decorator_list=[Attribute(value=Attribute(value=Name(id='pytest', ctx=Load()), "
    "attr='mark', ctx=Load()), attr='skip', ctx=Load())]), "
    "Assign(targets=[Name(id='x', ctx=Store())], value=Constant(value=None))])")

DUMP_312 = (
    "Module(body=[Import(names=[alias(name='pytest')]), "
    "Assign(targets=[Name(id='pytestmark', ctx=Store())], "
    "value=Call(func=Attribute(value=Attribute(value=Name(id='pytest', ctx=Load()), "
    "attr='mark', ctx=Load()), attr='size', ctx=Load()), args=[Constant(value='small')], "
    "keywords=[])), "
    "FunctionDef(name='helper', args=arguments(posonlyargs=[], args=[], kwonlyargs=[], "
    "kw_defaults=[], defaults=[]), body=[Return()], decorator_list=[], type_params=[]), "
    "ClassDef(name='Sample', bases=[], keywords=[], body=[Pass()], "
    "decorator_list=[Attribute(value=Attribute(value=Name(id='pytest', ctx=Load()), "
    "attr='mark', ctx=Load()), attr='skip', ctx=Load())], type_params=[]), "
    "Assign(targets=[Name(id='x', ctx=Store())], value=Constant(value=None))], "
    "type_ignores=[])")

DUMP_311 = (
    "Module(body=[Import(names=[alias(name='pytest')]), "
    "Assign(targets=[Name(id='pytestmark', ctx=Store())], "
    "value=Call(func=Attribute(value=Attribute(value=Name(id='pytest', ctx=Load()), "
    "attr='mark', ctx=Load()), attr='size', ctx=Load()), args=[Constant(value='small')], "
    "keywords=[])), "
    "FunctionDef(name='helper', args=arguments(posonlyargs=[], args=[], kwonlyargs=[], "
    "kw_defaults=[], defaults=[]), body=[Return()], decorator_list=[]), "
    "ClassDef(name='Sample', bases=[], keywords=[], body=[Pass()], "
    "decorator_list=[Attribute(value=Attribute(value=Name(id='pytest', ctx=Load()), "
    "attr='mark', ctx=Load()), attr='skip', ctx=Load())]), "
    "Assign(targets=[Name(id='x', ctx=Store())], value=Constant(value=None))], "
    "type_ignores=[])")

FORMS = {"3.11": DUMP_311, "3.12": DUMP_312, "3.13": DUMP_313}


@pytest.mark.parametrize("left, right", [
    ("3.11", "3.12"),
    ("3.11", "3.13"),
    ("3.12", "3.13"),
])
def test_ac4_three_forms_normalize_equal_and_keep_constant_none(left, right):
    """Формы дампа двух версий Python одного дерева после нормализации равны.

    Сценарий: в `normalize_ast_dump` поданы литералы двух форм дампа
    файла-образца (3.11 со всеми пустыми списками, 3.12 с ещё и
    `type_params=[]`, 3.13 без пустых полей); нормализованные тексты
    равны, и в каждом остаётся `Constant(value=None)` и `Return()`.

    Ловит мутацию: нормализация снимает `value=None` у `Constant` (в
    тексте нет `Constant(value=None)`); снимает пустые поля 3.13, но не
    `type_params=[]` 3.12 (формы 3.12 и 3.13 расходятся); не снимает
    пустые списки 3.11 (формы 3.11 и 3.13 расходятся).
    """
    a = guard.normalize_ast_dump(FORMS[left])
    b = guard.normalize_ast_dump(FORMS[right])
    assert a == b, f"{left} → {a}\n{right} → {b}"
    for text in (a, b):
        assert "Constant(value=None)" in text, text
        assert "Return()" in text, text


def test_ac4_form_313_is_fixed_point():
    """Нормальная форма — форма 3.13: её нормализация тождественна.

    Сценарий: в `normalize_ast_dump` подан литерал формы 3.13; ответ равен
    поданному тексту — на интерпретаторе пульта (3.13) сумма равна сумме
    сырого дампа.

    Ловит мутацию: нормальная форма отличается от формы 3.13 (например,
    нормализация дописывает пустые поля или снимает `value=None`) — суммы
    залоченных тестов Т6а-1 расходятся.
    """
    assert guard.normalize_ast_dump(DUMP_313) == DUMP_313


@pytest.mark.parametrize("case, left, right", [
    ("разные элементы decorator_list",
     "Module(body=[ClassDef(name='C', bases=[], keywords=[], body=[Pass()], "
     "decorator_list=[Name(id='a', ctx=Load())], type_params=[])], type_ignores=[])",
     "Module(body=[ClassDef(name='C', bases=[], keywords=[], body=[Pass()], "
     "decorator_list=[Name(id='b', ctx=Load())], type_params=[])], type_ignores=[])"),
    ("пустой и непустой decorator_list",
     "Module(body=[ClassDef(name='C', bases=[], keywords=[], body=[Pass()], "
     "decorator_list=[], type_params=[])], type_ignores=[])",
     "Module(body=[ClassDef(name='C', bases=[], keywords=[], body=[Pass()], "
     "decorator_list=[Name(id='a', ctx=Load())], type_params=[])], type_ignores=[])"),
    ("литерал с type_params=[], против пустого",
     "Module(body=[Expr(value=Constant(value='type_params=[], '))], type_ignores=[])",
     "Module(body=[Expr(value=Constant(value=''))], type_ignores=[])"),
    ("литерал с decorator_list=[], против пустого",
     "Module(body=[Expr(value=Constant(value='decorator_list=[], '))])",
     "Module(body=[Expr(value=Constant(value=''))])"),
    ("литерал с type_params=[] внутри вызова",
     "Module(body=[Expr(value=Call(func=Name(id='f', ctx=Load()), "
     "args=[Constant(value='a, type_params=[]')], keywords=[]))], type_ignores=[])",
     "Module(body=[Expr(value=Call(func=Name(id='f', ctx=Load()), "
     "args=[Constant(value='a')], keywords=[]))], type_ignores=[])"),
])
def test_ac4_different_trees_stay_different(case, left, right):
    """Дампы различных деревьев после нормализации остаются различными.

    Сценарий: два дампа различаются только непустым полем
    (`decorator_list`) либо только содержимым строковой константы, в том
    числе текстом `type_params=[], ` внутри литерала; нормализованные
    тексты различны.

    Ловит мутацию: нормализация склеивает различие в непустом поле или
    внутри строкового литерала — например, снимает текст `type_params=[], `
    заменой подстроки по всему дампу, или вырожденная `return ""`.
    """
    assert guard.normalize_ast_dump(left) != guard.normalize_ast_dump(right), case


def test_ac4_random_string_literals_stay_different():
    """Случайные строковые литералы, отличающиеся только хвостом пустого поля, не склеиваются.

    Сценарий: для случайного слова `w` строятся дампы модуля с
    константой `'<w>'` и с константой `'<w>, type_params=[]'` (и
    `'<w>, keywords=[]'`), плюс два разных случайных слова; каждая пара
    после нормализации различна. Зерно печатается и входит в текст
    провала.

    Ловит мутацию: нормализация правит текст внутри строковых констант
    (снимает `, type_params=[]` или `, keywords=[]` по всему дампу) —
    различные файлы получают одну сумму.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    for _ in range(20):
        w = "".join(rng.choice("abcdefghij_") for _ in range(rng.randint(1, 12)))
        other = w + rng.choice("klmnop")
        for tail in (", type_params=[]", ", keywords=[]", ""):
            left = f"Module(body=[Expr(value=Constant(value='{w}{tail}'))], type_ignores=[])"
            right = f"Module(body=[Expr(value=Constant(value='{other}'))], type_ignores=[])"
            plain = f"Module(body=[Expr(value=Constant(value='{w}'))], type_ignores=[])"
            assert guard.normalize_ast_dump(left) != guard.normalize_ast_dump(right), \
                f"зерно: {seed}; {left} / {right}"
            if tail:
                assert guard.normalize_ast_dump(left) != guard.normalize_ast_dump(plain), \
                    f"зерно: {seed}; {left} / {plain}"


def test_ac4_digest_is_taken_from_normalized_dump():
    """Сумма кода вне функций считается от вывода `normalize_ast_dump`.

    Сценарий: `scripts.guard.normalize_ast_dump` подменена функцией-меткой
    `lambda s: "N:" + s`; `code_outside_tests_digest` на файле-образце без
    тестовых функций (с припиской случайного присваивания) отвечает
    SHA-256 (hex) utf-8 байтов `"N:" + ast.dump(ast.parse(файл),
    include_attributes=False)` текущего интерпретатора и пустой причиной.
    Метка не тождественна ни на одной версии Python. Зерно печатается и
    входит в текст провала.

    Ловит мутацию: `code_outside_tests_digest` не зовёт
    `normalize_ast_dump` (вторая реализация или сумма от сырого
    `ast.dump`) — сумма без метки `N:` расходится с ожидаемой.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    source = SAMPLE + f"\n\ny_{seed} = {seed}\n"
    expected = hashlib.sha256(
        ("N:" + ast.dump(ast.parse(source), include_attributes=False)).encode("utf-8")
    ).hexdigest()
    with mock.patch("scripts.guard.normalize_ast_dump", lambda s: "N:" + s):
        found = guard.code_outside_tests_digest(source.encode("utf-8"))
    assert found == (expected, ""), f"зерно: {seed}; {found}"
