"""Автономные факты исходного разбора и последующего гейта исходов.

Группа: разовый
Зелёный с рождения: green_list и criterion_findings уже различают эти тексты и записи; новая check не используется.
"""
from typing import NamedTuple

import pytest

from orchestrator.advance_gates import acceptance, tests_writing
from orchestrator.reporters import outcome


def test_ac9_original_a1_observation():
    """Одно слово перед диапазоном меняет фактический список, но не ожидание автора.

    Ловит мутацию: green_list раскрывает диапазон или считает оба текста
    одинаковыми; наблюдаемые множества перестают быть {1,6} и {6}.
    """
    body = ("## Критерии приёмки\n"
            + "\n".join(f"AC-{n}. Свойство." for n in range(1, 7))
            + "\n## Зелёный с рождения\nAC-6 — совместимость\n")
    expected = {6}  # независимое ожидание автора, задано до разбора
    before = tests_writing.green_list(body + "AC-1–AC-5 проверяют новые контракты\n")
    after = tests_writing.green_list(body + "Критерии AC-1–AC-5 проверяют новые контракты\n")
    assert before == {1, 6}
    assert after == expected
    assert before != expected


class Profile(NamedTuple):
    component: str = "default"
    report: str = "junit-xml"
    failure_errors: tuple = ("AssertionError",)


@pytest.mark.parametrize("plank,marker,listed,long_green,results,accepted", [
    (True, True, True, True, ["passed"], True),
    (True, False, True, True, ["passed"], False),
    (True, True, True, True, ["failed"], False),
    (True, True, True, True, ["skipped"], False),
    (True, True, True, True, [], False),
    (True, True, True, True, ["passed", "failed"], False),
    (False, False, True, True, ["passed"], True),
    (False, False, True, False, ["passed"], False),
    (False, False, True, True, ["failed"], False),
    (False, False, True, True, ["skipped"], False),
    (False, False, True, True, [], False),
    (False, False, True, True, ["passed", "skipped"], False),
    (True, False, False, False, ["failed"], True),
    (True, False, False, False, ["passed"], False),
    (True, False, False, False, [], False),
    (True, True, False, False, ["passed"], False),
])
def test_ac15_outcomes_are_independent(plank, marker, listed, long_green, results, accepted):
    """Согласованный перечень не заменяет маркер файла и фактический исход каждого случая.

    Синтетический отчёт отделён от реальных тестов/репозитория. Ловит
    мутацию: одного перечня достаточно, skipped считается успехом либо
    ошибочная вторая запись критерия теряется.
    """
    rel = "fixture/test_sample.py"
    cfile = acceptance.CriterionFile(rel, rel, Profile(), False, frozenset({6}), plank, marker)
    records = [
        outcome.CaseResult(f"default:{rel}::test_ac6_sample[v{i}]", result,
                           failure="AssertionError" if result == "failed" else "")
        for i, result in enumerate(results)
    ]
    found = tests_writing.criterion_findings(
        {6}, [cfile], {cfile: records}, {6} if listed else set(),
        long_lived_green=long_green)
    assert (not found) == accepted, found
    if results and not accepted:
        assert any("test_ac6_sample" in f or "вне раздела" in f for f in found), found
    if not results:
        assert any("теста нет в отчёте" in f for f in found), found
