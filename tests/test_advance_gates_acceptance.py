"""Записи вариантов параметризованной функции засчитываются её узлу.

Группа: долгоживущий
Красен до реализации: функции acceptance.node_test_name ещё нет — первая строка каждого теста «функция есть» падает провалом проверки.

Входы фиксированные: строки имён и объекты в памяти, без песочницы и без
git. Тесты без `pytest.mark.parametrize`: гейты судят их кодом пульта на
пине, где записи вариантов узлу функции ещё не раздаются.
"""
from collections import namedtuple

from orchestrator.advance_gates import acceptance
from orchestrator.reporters.outcome import CaseResult

Profile = namedtuple("Profile", "component report")


def test_ac1_tail_removed_from_plain_function():
    """Имя функции с хвостом варианта `test_x[0-0-ok]` сводится к `test_x`.

    Ловит мутацию: хвост не снимается — функция возвращает имя как есть,
    `test_x[0-0-ok]` вместо `test_x`.
    """
    assert hasattr(acceptance, "node_test_name"), "функции ещё нет"
    assert acceptance.node_test_name("test_x[0-0-ok]") == "test_x"


def test_ac1_tail_removed_keeps_class_segment():
    """Метод класса с хвостом `Класс::test_x[a]` сводится к `Класс::test_x`.

    Ловит мутацию: хвост снимается вместе с сегментом класса — результат
    `test_x` вместо `Класс::test_x`.
    """
    assert hasattr(acceptance, "node_test_name"), "функции ещё нет"
    assert acceptance.node_test_name("Класс::test_x[a]") == "Класс::test_x"


def test_ac1_name_without_bracket_unchanged():
    """Имя функции без `[` (`test_x`) возвращается без изменений.

    Ловит мутацию: срез по позиции `[` без проверки, что она найдена
    (`find` дал -1), отрезает последний символ — результат `test_`.
    """
    assert hasattr(acceptance, "node_test_name"), "функции ещё нет"
    assert acceptance.node_test_name("test_x") == "test_x"


def test_ac1_method_without_bracket_keeps_class():
    """Имя метода без `[` (`Класс::test_x`) возвращается без изменений.

    Ловит мутацию: у имени без `[` теряется сегмент класса — результат
    `test_x` вместо `Класс::test_x`.
    """
    assert hasattr(acceptance, "node_test_name"), "функции ещё нет"
    assert acceptance.node_test_name("Класс::test_x") == "Класс::test_x"


def test_ac1_tail_from_first_bracket_of_full_name():
    """Хвост `[a::b[1]]` с `::` и вложенной `[` снимается целиком: `test_x`.

    Ловит мутацию: хвост снимается с последней `[` вместо первой либо с
    первой `[` последнего сегмента по `::` — результат `test_x[a::b`
    вместо `test_x`.
    """
    assert hasattr(acceptance, "node_test_name"), "функции ещё нет"
    assert acceptance.node_test_name("test_x[a::b[1]]") == "test_x"


def test_ac2_variant_records_go_to_function_node_exactly():
    """Записи вариантов раздаются узлам функций файла точно по сегментам.

    Три узла файла `tests/test_m.py` (функция `test_x`, метод
    `Класс::test_x`, непараметризованная `test_z`) и записи прогона одного
    компонента: варианты `test_x`, соседняя функция `test_x_y` с вариантом
    и без, вариант метода, `test_z` и вариант `test_x` другого файла.
    Каждому узлу достаются ровно записи его функции.

    Ловит мутацию: сравнение по началу строки — записи `test_x_y[0]` и
    `test_x_y` попадают к узлу `test_x`; хвост не снят — узлу `test_x` не
    достаётся ни одной записи; хвост снят и у метода (имя сведено к
    последнему сегменту) — запись `Класс::test_x[0]` попадает к узлу
    функции `test_x`, а узел метода остаётся пустым.
    """
    assert hasattr(acceptance, "node_test_name"), "функции ещё нет"
    profile = Profile("default", "pult-pytest")
    rel = "tests/test_m.py"

    def node(name):
        return acceptance.CriterionFile(rel, f"{rel}::{name}", profile, False,
                                        frozenset({1}), False)

    func, method, plain = node("test_x"), node("Класс::test_x"), node("test_z")
    names = ["test_x[0]", "test_x[1]", "test_x_y[0]", "test_x_y",
             "Класс::test_x[0]", "test_z"]
    records = [CaseResult(f"default:{rel}::{n}", "passed") for n in names]
    records.append(CaseResult("default:tests/test_other.py::test_x[0]",
                              "passed"))

    found = acceptance.file_records([func, method, plain],
                                    {"default": records})

    assert [r.id for r in found[func]] == [
        f"default:{rel}::test_x[0]", f"default:{rel}::test_x[1]"]
    assert [r.id for r in found[method]] == [
        f"default:{rel}::Класс::test_x[0]"]
    assert [r.id for r in found[plain]] == [f"default:{rel}::test_z"]


def test_ac1_record_criterion_ignores_variant_tail():
    """Номер критерия записи pytest берётся из имени без хвоста варианта.

    Группа: долгоживущий

    Узел файла модуля `tests/test_m.py` без метки, отчёт `junit-xml`;
    записи с хвостом варианта, несущим `::`: `test_ac1_x[a::b]` — 1,
    `Класс::test_ac2_y[p::q]` — 2, `test_x[a::test_ac3_z]` — `None` (метка
    только в хвосте), `test_ac1_x[a::b[c]` (две `[`) — 1.

    Ловит мутацию: хвост не снимается — `test_ac1_x[a::b]` даёт `None`
    вместо 1; хвост снимается с последней `[` — `test_ac1_x[a::b[c]` даёт
    `None` вместо 1; метка ищется во всём имени, а не в последнем сегменте
    имени без хвоста — `test_x[a::test_ac3_z]` даёт 3 вместо `None`.
    """
    rel = "tests/test_m.py"
    cfile = acceptance.CriterionFile(rel, f"{rel}::test_ac1_x",
                                     Profile("default", "junit-xml"), False,
                                     frozenset({1}), False)

    def number(name):
        return acceptance.record_criterion(
            CaseResult(f"default:{rel}::{name}", "passed"), cfile)

    assert number("test_ac1_x[a::b]") == 1
    assert number("Класс::test_ac2_y[p::q]") == 2
    assert number("test_x[a::test_ac3_z]") is None
    assert number("test_ac1_x[a::b[c]") == 1


def test_ac2_red_variant_with_separator_in_tail_refused():
    """Красный вариант с `::` в хвосте даёт находку гейта ветки.

    Группа: долгоживущий

    Узел функции `tests/test_m.py::test_ac1_x` критерия 1 и две записи
    прогона его компонента: `test_ac1_x[a::b]` упал, `test_ac1_x[0]`
    прошёл. Находка начинается с «AC-1 — тест критерия не прошёл на ветке»
    и называет идентификатор красного варианта.

    Ловит мутацию: красный вариант с `::` в хвосте выпадает из суждения —
    прошедший соседний вариант покрывает критерий, находок нет.
    """
    rel = "tests/test_m.py"
    node = acceptance.CriterionFile(rel, f"{rel}::test_ac1_x",
                                    Profile("default", "junit-xml"), False,
                                    frozenset({1}), False)
    red = CaseResult(f"default:{rel}::test_ac1_x[a::b]", "failed",
                     failure="AssertionError")
    green = CaseResult(f"default:{rel}::test_ac1_x[0]", "passed")

    problems = acceptance.branch_criterion_problems([node],
                                                    {"default": [red, green]})

    found = [p for p in problems
             if p.startswith("AC-1 — тест критерия не прошёл на ветке")]
    assert found, f"находки по AC-1 нет: {problems}"
    assert red.id in found[0]
