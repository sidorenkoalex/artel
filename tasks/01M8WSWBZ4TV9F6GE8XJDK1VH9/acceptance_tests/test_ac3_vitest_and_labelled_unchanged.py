"""Номер критерия записи vitest и файла с меткой — прежний.

Группа: разовый
Зелёный с рождения: на коде базы record_criterion разбивает имя по ` > ` (vitest) или `::` (junit-xml) без снятия хвоста, и последние сегменты `AC-4: тест`, `test_ac4_y`, `AC-5: тест` несут метку своего вида — критерий AC-3 из раздела SPEC «Зелёный с рождения».

Входы фиксированные: дублёры записи (`CaseResult`) и файла
(`CriterionFile`) в памяти, без репозитория.
"""
from collections import namedtuple

from orchestrator.advance_gates import acceptance
from orchestrator.reporters.outcome import CaseResult

Profile = namedtuple("Profile", "component report")


def _number(rel, name, report, labelled):
    cfile = acceptance.CriterionFile(rel, rel, Profile("default", report),
                                     labelled, frozenset({4, 5}), True)
    return acceptance.record_criterion(
        CaseResult(f"default:{rel}::{name}", "passed"), cfile)


def test_ac3_vitest_and_labelled_junit_keep_bracket_in_name():
    """`[` в имени vitest и файла с меткой в junit-xml хвостом не считается.

    Файл с меткой в отчёте pult-vitest: `suite [x] > AC-4: тест` — 4; файл
    без метки в отчёте pult-vitest: `d [x] > test_ac4_y` — 4; файл с меткой
    `AC-<n>: ` в отчёте junit-xml: `suite [x]::AC-5: тест` — 5.

    Ловит мутацию: хвост снимается и у vitest — остаётся `suite ` без
    метки, `None` вместо 4; хвост снимается у файла без метки независимо от
    отчёта — `d [x] > test_ac4_y` даёт `None` вместо 4; хвост снимается по
    признаку разделителя `::`, а не отсутствия метки — `suite [x]::AC-5:
    тест` даёт `None` вместо 5.
    """
    assert _number("src/a.test.ts", "suite [x] > AC-4: тест",
                   "pult-vitest", True) == 4
    assert _number("src/b.test.ts", "d [x] > test_ac4_y",
                   "pult-vitest", False) == 4
    assert _number("tests/a.test.ts", "suite [x]::AC-5: тест",
                   "junit-xml", True) == 5
