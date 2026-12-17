"""Сверка независимого ожидания с действующим разбором зелёных критериев.

Группа: долгоживущий
Красен до реализации: модуль spec_green_check отсутствует; наличие поверхности проверяется утверждением до импорта.
"""
import importlib.util
import re

import pytest

from orchestrator.advance_gates import tests_writing


def spec_text(context, green, criteria=8, elsewhere=""):
    """Автономный документ: объявления критериев отделены от упоминаний."""
    return ("## Контекст\n" + context + "\n## Требования\n" + elsewhere
            + "\n## Критерии приёмки\n"
            + "\n".join(f"AC-{n}. Свойство {n}." for n in range(1, criteria + 1))
            + "\n## Зелёный с рождения\n" + green + "\n## Не входит\nНичего.\n")


@pytest.mark.parametrize("context,green,expected,actual,elsewhere", [
    ("Ожидаемые зелёные AC: 6, 8", "AC-6, AC-8 — совместимость", {6, 8}, {6, 8}, ""),
    ("Ожидаемые зелёные AC: 8,6", "AC-6,AC-8 — совместимость", {6, 8}, {6, 8}, ""),
    ("Ожидаемые зелёные AC: нет", "", set(), set(), ""),
    ("Старый документ.", "AC-6 — совместимость", None, {6}, ""),
    ("Ожидаемые зелёные AC: 6,8", "- AC-6 — совместимость\n* AC-8 — сохранение AC-2", {6, 8}, {6, 8}, ""),
    ("Ожидаемые зелёные AC: 6", "AC-6 — совместимость\nКритерии AC-1–AC-5 проверяют новые контракты", {6}, {6}, ""),
    ("Ожидаемые зелёные AC: 6", "AC-6 — пояснение AC-1–AC-5", {6}, {6}, ""),
    ("Ожидаемые зелёные AC: 6", "AC-6 - пояснение AC-1-AC-5", {6}, {6}, ""),
    ("Ожидаемые зелёные AC: 6", "AC-6 – пояснение AC-1—AC-5", {6}, {6}, ""),
    ("Контекст.", "AC-6 — совместимость", None, {6}, "Ожидаемые зелёные AC: 8"),
    ("В предложении Ожидаемые зелёные AC: 8", "AC-6 — совместимость", None, {6}, ""),
    ("> Ожидаемые зелёные AC: 8", "AC-6 — совместимость", None, {6}, ""),
    ("- Ожидаемые зелёные AC: 8", "AC-6 — совместимость", None, {6}, ""),
    ("* Ожидаемые зелёные AC: 8", "AC-6 — совместимость", None, {6}, ""),
])
def test_ac1_allowed_declarations(context, green, expected, actual, elsewhere):
    """Согласованные множества и отсутствие декларации допускают старые тексты.

    Ловит мутацию: ожидание становится обязательным, сравнивается порядок
    чисел или упоминание в пояснении принимается за декларацию/диапазон.
    """
    assert importlib.util.find_spec("orchestrator.spec_green_check") is not None, "модуля ещё нет"
    from orchestrator import spec_green_check
    assert hasattr(spec_green_check, "check"), "функции ещё нет"
    text = spec_text(context, green, elsewhere=elsewhere)
    result = spec_green_check.check(text)
    assert isinstance(result, dict)
    assert result["expected"] == expected
    assert expected is None or isinstance(result["expected"], set)
    assert isinstance(result["actual"], set)
    assert result["actual"] == actual == tests_writing.green_list(text)
    assert result["reason_code"] is None
    assert result["refusal"] is None


@pytest.mark.parametrize("context", [
    "Ожидаемые зелёные AC: 8",
    "Ожидаемые зелёные AC: 6,6",
    "Ожидаемые зелёные AC: 6\nОжидаемые зелёные AC: 6",
    "Ожидаемые зелёные AC: 6\nОжидаемые зелёные AC 1",
    "Ожидаемые зелёные AC 6",
    "Ожидаемые зелёные AC:6",
    "Ожидаемые зелёные AC: ",
    "Ожидаемые зелёные AC: 0",
    "Ожидаемые зелёные AC: 06",
    "Ожидаемые зелёные AC: -6",
    "Ожидаемые зелёные AC: AC-6",
    "Ожидаемые зелёные AC: 1;6",
    "Ожидаемые зелёные AC: 1 6",
    "Ожидаемые зелёные AC: нет пока",
    "Ожидаемые зелёные AC: 6 — совместимость",
])
def test_ac2_invalid_expectation(context):
    """Неверная строка и вторая декларация отвергаются раньше несовпадения.

    AC-8 упомянут в требованиях, но не объявлен среди шести критериев.
    Ловит мутацию: set скрывает дубли либо номер из упоминания считается
    объявленным; возвращается частичное expected вместо None.
    """
    assert importlib.util.find_spec("orchestrator.spec_green_check") is not None, "модуля ещё нет"
    from orchestrator import spec_green_check
    assert hasattr(spec_green_check, "check"), "функции ещё нет"
    text = spec_text(context, "AC-1, AC-6 — совместимость", 6, "См. AC-8.")
    result = spec_green_check.check(text)
    assert result["reason_code"] == "green_syntax"
    assert result["expected"] is None
    assert result["actual"] == {1, 6} == tests_writing.green_list(text)
    refusal = result["refusal"]
    assert isinstance(refusal, str) and refusal.strip()
    assert any(line.strip() in refusal for line in context.splitlines())
    assert re.search(r"исправ|единствен|одн[ауой]+ строк|укаж|запиш", refusal, re.I), refusal


@pytest.mark.parametrize("value,green,expected,actual", [
    ("6", "AC-1, AC-6 — совместимость", {6}, {1, 6}),
    ("1,6", "AC-6 — совместимость", {1, 6}, {6}),
    ("нет", "AC-6 — совместимость", set(), {6}),
    ("6", "", {6}, set()),
    ("6", "AC-6, AC-8 — совместимость", {6}, {6, 8}),
])
def test_ac3_mismatch_both_directions(value, green, expected, actual):
    """Обе направленные разности, пустое множество и лишний actual различимы.

    Ловит мутацию: сравнивается одно включение, пустое expected отключает
    сверку или неизвестный номер actual ошибочно даёт green_syntax.
    """
    assert importlib.util.find_spec("orchestrator.spec_green_check") is not None, "модуля ещё нет"
    from orchestrator import spec_green_check
    assert hasattr(spec_green_check, "check"), "функции ещё нет"
    text = spec_text("Ожидаемые зелёные AC: " + value, green, 6)
    result = spec_green_check.check(text)
    assert result["reason_code"] == "green_mismatch"
    assert result["expected"] == expected
    assert expected is None or isinstance(result["expected"], set)
    assert isinstance(result["actual"], set)
    assert result["actual"] == actual == tests_writing.green_list(text)
    refusal = result["refusal"]
    assert isinstance(refusal, str) and refusal.strip()
    assert re.search(r"ожида", refusal, re.I), refusal
    assert re.search(r"прочит|фактич|разбор|actual", refusal, re.I), refusal
    assert re.search(r"исправ|соглас|свер|провер", refusal, re.I), refusal
    for n in expected | actual:
        assert re.search(rf"(?<!\d){n}(?!\d)", refusal), refusal


@pytest.mark.parametrize("dash", ["-", "–", "—"])
@pytest.mark.parametrize("prefix", ["", "- ", "* ", "AC-6, ", "* AC-6, AC-2, "])
@pytest.mark.parametrize("context,expected", [
    ("Ожидаемые зелёные AC: 6", {6}),
    ("", None),
    ("Ожидаемые зелёные AC: 6\nОжидаемые зелёные AC: 6", None),
    ("Ожидаемые зелёные AC: 1,6", {1, 6}),
])
def test_ac4_range_priority(dash, prefix, context, expected):
    """Диапазон в каждой позиции списка сохраняет независимо разобранное ожидание.

    Ловит мутацию: проверяется лишь первый номер/одно тире, диапазон
    пропускается без ожидания или отказ стирает валидное expected.
    """
    assert importlib.util.find_spec("orchestrator.spec_green_check") is not None, "модуля ещё нет"
    from orchestrator import spec_green_check
    assert hasattr(spec_green_check, "check"), "функции ещё нет"
    line = prefix + "AC-1" + dash + "AC-5 проверяют новые контракты"
    text = spec_text(context, "AC-6 — совместимость\n" + line, 6)
    result = spec_green_check.check(text)
    assert result["reason_code"] == "green_range"
    assert result["expected"] == expected
    assert expected is None or isinstance(result["expected"], set)
    assert isinstance(result["actual"], set)
    assert result["actual"] == tests_writing.green_list(text)
    assert result["actual"] == ({1, 2, 6} if "AC-2" in prefix else {1, 6})
    refusal = result["refusal"]
    assert isinstance(refusal, str) and refusal.strip()
    assert line in refusal
    assert re.search(r"спис|перечис|пояснен", refusal, re.I), refusal


@pytest.mark.parametrize("ending", [".", ";", "!"])
def test_range_before_punctuation(ending):
    """Ловит мутацию: конец диапазона требует разделителя green_list и пропускает точку.

    Ограничение позиции относится к первому номеру, который читает
    green_list; пунктуация после последнего номера диапазон не отменяет.
    """
    from orchestrator import spec_green_check

    line = "AC-1–AC-5" + ending
    text = spec_text("Ожидаемые зелёные AC: 1", line, 6)
    result = spec_green_check.check(text)
    assert result["reason_code"] == "green_range"
    assert result["expected"] == {1}
    assert result["actual"] == {1} == tests_writing.green_list(text)
    assert line in result["refusal"]
