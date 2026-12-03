"""Сценарий деления полного набора на части `scripts/ci_suite_parts.py`: номер части по sha256 пути, выбор файлов части, склейка отчётов junit частей, каталоги артефактов частей, сверка публикаций и командная строка.

Группа: долгоживущий
Красен до реализации: модуля `scripts.ci_suite_parts` нет — первая проверка каждого теста `importlib.util.find_spec(...) is not None` падает утверждением.

Малые тесты на фиксированных входах: без git, без вложенного pytest и без
запуска процессов; файловые входы — во временном каталоге `tmp_path`.
Командная строка — вызов `main(argv)` модуля в процессе теста.
"""
import importlib.util
import io
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest

from orchestrator import forge

pytestmark = pytest.mark.size("small")

MODULE = "scripts.ci_suite_parts"

NINE = ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py",
        "tests/test_d.py", "tests/test_e.py", "tests/test_f.py",
        "tests/test_g.py", "tests/test_h.py", "tests/sub/test_i.py"]

PART_ONE = b"""<?xml version="1.0" encoding="utf-8"?>
<testsuites name="pytest tests"><testsuite name="pytest" errors="1" failures="1" skipped="0" tests="2" time="12.5">
<testcase classname="tests.test_a" name="test_one" time="5.0"><failure message="boom">trace one</failure></testcase>
<testcase classname="tests.test_a" name="test_two" time="7.5"><error message="bad">trace two</error></testcase>
</testsuite></testsuites>
"""

PART_TWO = b"""<?xml version="1.0" encoding="utf-8"?>
<testsuites name="pytest tests"><testsuite name="pytest" errors="1" failures="0" skipped="1" tests="2" time="30.25">
<testcase classname="tests.test_b" name="test_three" time="1.25"><skipped message="no">skip</skipped></testcase>
<testcase classname="tests.test_b" name="test_four" time="29.0"><error message="bad">trace four</error></testcase>
</testsuite></testsuites>
"""

TWO_SUITES = b"""<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" errors="0" failures="0" skipped="0" tests="1" time="1.0">
<testcase classname="tests.test_c" name="test_x" time="1.0"/>
</testsuite><testsuite name="pytest" errors="0" failures="0" skipped="0" tests="1" time="1.0">
<testcase classname="tests.test_c" name="test_y" time="1.0"/>
</testsuite></testsuites>
"""

DTD = b"""<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE testsuites [<!ENTITY boom "boom">]>
<testsuites><testsuite name="pytest" errors="0" failures="0" skipped="0" tests="1" time="1.0">
<testcase classname="tests.test_c" name="test_x" time="1.0"/>
</testsuite></testsuites>
"""


def one_case_report(classname: str, name: str, suite_time: str) -> bytes:
    """Отчёт части формы pytest с одним успешным `testcase`."""
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<testsuites '
            f'name="pytest tests"><testsuite name="pytest" errors="0" '
            f'failures="0" skipped="0" tests="1" time="{suite_time}">\n'
            f'<testcase classname="{classname}" name="{name}" time="1.0"/>\n'
            f'</testsuite></testsuites>\n').encode("utf-8")


REFUSALS = {
    "empty": [],
    "dtd": [DTD],
    "two_suites": [TWO_SUITES],
    "time_abc": [one_case_report("tests.test_c", "test_x", "abc")],
    "time_nan": [one_case_report("tests.test_c", "test_x", "nan")],
    "key_in_two_parts": [PART_ONE,
                         one_case_report("tests.test_a", "test_one", "3.0")],
}

PUBLICATION = ("::notice title=plan-appendix-docs::ref=abcdef; "
               "outcome=applied; diffs=aaa,bbb")


def publication(ref: str, outcome: str, diffs: str) -> str:
    return (f"::notice title=plan-appendix-docs::ref={ref}; "
            f"outcome={outcome}; diffs={diffs}")


def as_zip(xml: bytes) -> bytes:
    """ZIP-архив артефакта с одним `junit.xml` — форма, которую разбирает
    `forge.parse_junit_times`."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("junit.xml", xml)
    return buf.getvalue()


def make_tree(root: Path, paths: list[str]) -> None:
    for rel in paths:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")


def make_part_dirs(parent: Path, names: list[str],
                   files: dict[str, bytes] | None = None) -> None:
    """Каталоги артефактов частей; в каждом — `junit.xml` (по умолчанию
    отчёт с одним случаем, ключ которого несёт имя каталога)."""
    for name in names:
        d = parent / name
        d.mkdir(parents=True)
        data = (files or {}).get(name)
        if data is None:
            data = one_case_report(f"tests.{name.replace('-', '_')}",
                                   "test_case", "1.0")
        (d / "junit.xml").write_bytes(data)


# ------------------------------------------------------------------ AC-1

@pytest.mark.parametrize("path, parts, expected", [
    ("tests/test_a.py", 4, 4),
    ("tests/test_b.py", 4, 2),
    ("tests/test_d.py", 4, 1),
    ("tests/test_f.py", 4, 3),
    ("tests/sub/test_i.py", 4, 1),
    ("tests/test_a.py", 3, 2),
    ("tests/test_b.py", 3, 3),
])
def test_ac1_part_of_is_sha256_of_path_plus_one(path, parts, expected):
    """Номер части пути — остаток sha256 пути в UTF-8 по числу частей плюс один.

    Сценарий: литеральные пути и ответы критерия для четырёх и трёх
    частей, включая путь во вложенном каталоге.

    Ловит мутацию: встроенный `hash()` или другой хэш (md5, sha1) — номер
    части расходится с литералом; остаток без `+ 1` — ответ на единицу
    меньше (части 0..N-1).
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    assert ci_suite_parts.part_of(path, parts) == expected


def test_ac1_select_partitions_test_files(tmp_path):
    """Выбор частей на каталоге с девятью файлами `test_*.py`, помощником и `conftest.py`.

    Сценарий: `tests/test_a.py`…`tests/test_h.py`, `tests/sub/test_i.py`,
    `tests/helper.py`, `tests/conftest.py`. Объединение частей 1–4 —
    ровно девять файлов `test_*.py`, части попарно не пересекаются, каждая
    отсортирована; `parts=0` и `part=5` при `parts=4` — `ValueError`.

    Ловит мутацию: обход без подкаталогов — `tests/sub/test_i.py` выпадает
    из объединения; в часть попадают `helper.py` или `conftest.py`;
    часть не отсортирована; неверный номер части не отклоняется.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    make_tree(tmp_path, NINE + ["tests/helper.py", "tests/conftest.py"])
    chosen = [ci_suite_parts.select(tmp_path, part, 4) for part in range(1, 5)]
    union = [p for part in chosen for p in part]
    assert sorted(union) == sorted(NINE), chosen
    assert len(union) == len(set(union)), f"части пересекаются: {chosen}"
    for part in chosen:
        assert part == sorted(part), f"часть не отсортирована: {part}"
    with pytest.raises(ValueError):
        ci_suite_parts.select(tmp_path, 1, 0)
    with pytest.raises(ValueError):
        ci_suite_parts.select(tmp_path, 5, 4)


# ------------------------------------------------------------------ AC-2

def test_ac2_merge_reports_sums_counts_and_takes_max_time():
    """Склейка двух отчётов частей: один `testsuite`, суммы счётчиков, наибольшее время, случаи целиком.

    Сценарий: первая часть — `failure` и `error` (`time="12.5"`), вторая —
    `skipped` и `error` (`time="30.25"`). В результате ровно один
    `testsuite` с `tests=4`, `failures=1`, `errors=2`, `skipped=1`,
    `time=30.25`; у каждого `testcase` те же вложенные элементы;
    `forge.parse_junit_times` на ZIP-архиве результата отдаёт четыре ключа
    с временами частей и 30.25 без причины отказа.

    Ловит мутацию: время — сумма частей (42.75) или первой части (12.5);
    `errors` берётся одной части (1); вложенные `failure`/`error`/
    `skipped` теряются при переносе `testcase`.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    merged, reason = ci_suite_parts.merge_reports([PART_ONE, PART_TWO])
    assert merged is not None, reason
    root = ElementTree.fromstring(merged)
    suites = list(root.iter("testsuite"))
    assert len(suites) == 1, merged
    suite = suites[0]
    assert int(suite.get("tests")) == 4
    assert int(suite.get("failures")) == 1
    assert int(suite.get("errors")) == 2
    assert int(suite.get("skipped")) == 1
    assert float(suite.get("time")) == 30.25
    children = {f"{c.get('classname')}::{c.get('name')}":
                sorted(child.tag for child in c) for c in root.iter("testcase")}
    assert children == {"tests.test_a::test_one": ["failure"],
                        "tests.test_a::test_two": ["error"],
                        "tests.test_b::test_three": ["skipped"],
                        "tests.test_b::test_four": ["error"]}
    times, suite_seconds, why = forge.parse_junit_times(as_zip(merged))
    assert why == ""
    assert times == {"tests.test_a::test_one": 5.0,
                     "tests.test_a::test_two": 7.5,
                     "tests.test_b::test_three": 1.25,
                     "tests.test_b::test_four": 29.0}
    assert suite_seconds == 30.25


@pytest.mark.parametrize("kind", ["empty", "dtd", "two_suites", "time_abc",
                                  "time_nan", "key_in_two_parts"])
def test_ac2_merge_reports_refusals(kind):
    """Негодный вход склейки — отказ `(None, причина)`, а не отчёт.

    Сценарий: пустой список; отчёт с объявлением DTD; два `testsuite` в
    одной части; `time="abc"` и `time="nan"`; один ключ
    `<classname>::<name>` в двух частях.

    Ловит мутацию: повтор ключа между частями молча принят (склеен
    отчёт с двумя одинаковыми ключами); нечисловое или неконечное время
    принято за ноль или NaN; второй `testsuite` части отброшен молча.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    merged, reason = ci_suite_parts.merge_reports(REFUSALS[kind])
    assert merged is None, kind
    assert isinstance(reason, str) and reason.strip(), kind


# ------------------------------------------------------------------ AC-3

ALL_DIRS = ["junit-part-1-9", "junit-part-1-10", "junit-part-2-1",
            "junit-part-2-2", "junit-part-3-1", "junit-part-4-1"]


def test_ac3_latest_part_dirs_takes_highest_attempt(tmp_path):
    """Для каждой части берётся каталог с наибольшей попыткой, номер попытки — числом.

    Сценарий: `junit-part-1-9`, `junit-part-1-10`, `junit-part-2-1`,
    `junit-part-2-2`, `junit-part-3-1`, `junit-part-4-1`, в каждом
    `junit.xml`; часть 1 — из `junit-part-1-10`, часть 2 — из
    `junit-part-2-2`.

    Ловит мутацию: берётся первая попытка (`junit-part-2-1`); номер
    попытки сравнивается строкой — выбрана попытка 9 вместо 10.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    make_part_dirs(tmp_path, ALL_DIRS)
    chosen, reason = ci_suite_parts.latest_part_dirs(tmp_path, 4)
    assert chosen is not None, reason
    assert {part: Path(d).name for part, d in chosen.items()} == {
        1: "junit-part-1-10", 2: "junit-part-2-2",
        3: "junit-part-3-1", 4: "junit-part-4-1"}


@pytest.mark.parametrize("kind", ["missing_part_3", "extra_part_5",
                                  "no_junit_xml"])
def test_ac3_latest_part_dirs_refusals(tmp_path, kind):
    """Неполный или лишний набор каталогов частей — отказ с причиной.

    Сценарий: без `junit-part-3-1` — отказ со словами «часть 3»; лишний
    `junit-part-5-1` при `parts=4` — отказ; выбранный каталог
    (`junit-part-1-10`) без `junit.xml` — отказ.

    Ловит мутацию: недостающая часть пропускается молча — отчёт
    неполного набора склеивается как полный; часть сверх `parts` не
    замечена; выбранный каталог без отчёта не отклонён.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    names = [n for n in ALL_DIRS
             if not (kind == "missing_part_3" and n == "junit-part-3-1")]
    if kind == "extra_part_5":
        names.append("junit-part-5-1")
    make_part_dirs(tmp_path, names)
    if kind == "no_junit_xml":
        (tmp_path / "junit-part-1-10" / "junit.xml").unlink()
    chosen, reason = ci_suite_parts.latest_part_dirs(tmp_path, 4)
    assert chosen is None, kind
    assert reason.strip(), kind
    if kind == "missing_part_3":
        assert "часть 3" in reason.lower(), reason


def test_ac3_publication_errors_name_the_part():
    """Сверка публикации итогового задания с публикациями частей: расхождение называет номер части.

    Сценарий: у части 2 другой список диффов — одна ошибка с «2»; у части
    3 исход `no-appendices` против `applied` — ошибка с «3»; у итогового
    публикация есть, у части 4 нет — ошибка с «4»; строки различаются
    только `ref` — `[]`; публикации нет ни у итогового, ни у частей — `[]`.

    Ловит мутацию: сверка публикаций только по первой части (часть 2 не
    видна); строки сравниваются целиком — различие одного `ref` даёт
    ложную ошибку; отсутствие публикации у части не замечено.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    own = PUBLICATION
    parts = {1: own, 2: publication("abcdef", "applied", "aaa,ccc"),
             3: own, 4: own}
    errors = ci_suite_parts.publication_errors(own, parts)
    assert len(errors) == 1, errors
    assert "2" in errors[0], errors

    parts = {1: own, 2: own, 3: publication("abcdef", "no-appendices", ""),
             4: own}
    errors = ci_suite_parts.publication_errors(own, parts)
    assert errors and all("3" in e for e in errors), errors

    errors = ci_suite_parts.publication_errors(
        own, {1: own, 2: own, 3: own, 4: None})
    assert errors and all("4" in e for e in errors), errors

    other_ref = publication("fedcba", "applied", "aaa,bbb")
    assert ci_suite_parts.publication_errors(
        own, {1: other_ref, 2: own, 3: other_ref, 4: own}) == []
    assert ci_suite_parts.publication_errors(
        None, {1: None, 2: None, 3: None, 4: None}) == []


# ------------------------------------------------------------------ AC-4

def test_ac4_select_command_writes_part_or_refuses_empty(tmp_path):
    """Команда `select`: непустая часть — код 0 и файл путей по строке; пустая часть — код 1 без файла.

    Сценарий: каталог с девятью файлами; часть 4 из 4 выбирается в файл
    `--out` — строки файла равны ответу `select` на том же входе. Каталог
    с одним `tests/test_a.py` (часть 4): часть 1 пуста — код 1, файла нет.

    Ловит мутацию: `main` возвращает 1 на любом пути или не пишет файл
    выбора; пустая часть записана пустым файлом и pytest `@FILE` пошёл
    бы по всему каталогу.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    root = tmp_path / "repo"
    make_tree(root, NINE)
    out = tmp_path / "part-4.txt"
    code = ci_suite_parts.main(["select", "--part", "4", "--parts", "4",
                                "--root", str(root), "--out", str(out)])
    assert code == 0
    assert out.read_text(encoding="utf-8").splitlines() == \
        ci_suite_parts.select(root, 4, 4)

    lone = tmp_path / "lone"
    make_tree(lone, ["tests/test_a.py"])
    empty_out = tmp_path / "part-1.txt"
    code = ci_suite_parts.main(["select", "--part", "1", "--parts", "4",
                                "--root", str(lone), "--out", str(empty_out)])
    assert code == 1
    assert not empty_out.exists()


def test_ac4_merge_command_writes_parseable_report_or_nothing(tmp_path):
    """Команда `merge`: части 1–4 — код 0 и отчёт, который пульт разбирает; без части 3 — код 1 без файла.

    Сценарий: каталоги `junit-part-<k>-1` с `junit.xml` по одному случаю;
    записанный отчёт, упакованный в ZIP (форма артефакта, которую читает
    пульт), `forge.parse_junit_times` разбирает с ключами всех четырёх
    частей без причины отказа. Без каталога части 3 — код 1, файла нет.

    Ловит мутацию: склеенный отчёт неполного набора записан, и пульт
    прочёл бы его как полный; склеенный отчёт не разбирается
    `parse_junit_times`; `main` не пишет склеенный отчёт.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    full = tmp_path / "full"
    make_part_dirs(full, [f"junit-part-{k}-1" for k in range(1, 5)])
    out = tmp_path / "merged.xml"
    code = ci_suite_parts.main(["merge", "--parts", "4", "--dir", str(full),
                                "--out", str(out)])
    assert code == 0
    assert out.exists()
    times, _suite, why = forge.parse_junit_times(as_zip(out.read_bytes()))
    assert why == ""
    assert sorted(times) == sorted(
        f"tests.junit_part_{k}_1::test_case" for k in range(1, 5))

    partial = tmp_path / "partial"
    make_part_dirs(partial, [f"junit-part-{k}-1" for k in (1, 2, 4)])
    missing = tmp_path / "missing.xml"
    code = ci_suite_parts.main(["merge", "--parts", "4", "--dir", str(partial),
                                "--out", str(missing)])
    assert code == 1
    assert not missing.exists()


def test_ac4_check_publication_command(tmp_path):
    """Команда `check-publication`: совпадение публикаций — код 0, расхождение у части — код 1.

    Сценарий: каталоги частей 1–4 с `junit.xml` и `publication.txt`;
    файл `--own` с той же строкой и переводом строки — код 0; у части 2
    другой список диффов — код 1.

    Ловит мутацию: `main` возвращает 1 на любом пути (совпадение
    публикаций отклонено) или расхождение части не доходит до кода выхода.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    own = tmp_path / "own.txt"
    own.write_text(PUBLICATION + "\n", encoding="utf-8")

    same = tmp_path / "same"
    make_part_dirs(same, [f"junit-part-{k}-1" for k in range(1, 5)])
    for k in range(1, 5):
        (same / f"junit-part-{k}-1" / "publication.txt").write_text(
            PUBLICATION + "\n", encoding="utf-8")
    assert ci_suite_parts.main(["check-publication", "--parts", "4",
                                "--dir", str(same), "--own", str(own)]) == 0

    differ = tmp_path / "differ"
    make_part_dirs(differ, [f"junit-part-{k}-1" for k in range(1, 5)])
    for k in range(1, 5):
        line = (publication("abcdef", "applied", "aaa,ccc") if k == 2
                else PUBLICATION)
        (differ / f"junit-part-{k}-1" / "publication.txt").write_text(
            line + "\n", encoding="utf-8")
    assert ci_suite_parts.main(["check-publication", "--parts", "4",
                                "--dir", str(differ), "--own", str(own)]) == 1


@pytest.mark.parametrize("argv", [
    ["no-such-command"],
    ["select", "--parts", "4", "--out", "part.txt"],
])
def test_ac4_bad_arguments_return_two(argv):
    """Неверные аргументы — `main` возвращает 2, не бросая `SystemExit`.

    Сценарий: неизвестная команда; `select` без `--part`. Тест зовёт
    `main` без перехвата `SystemExit` и сверяет возвращённое значение.

    Ловит мутацию: неверные аргументы уходят `SystemExit` из argparse мимо
    кода возврата (тест падает исключением) или дают код, отличный от 2.
    """
    assert importlib.util.find_spec(MODULE) is not None, "модуля ещё нет"
    from scripts import ci_suite_parts
    assert ci_suite_parts.main(argv) == 2


def test_unreadable_publication_is_refusal_not_bad_arguments(tmp_path):
    """Нечитаемая публикация части — отказ 1; часть вне 1..N — неверные аргументы 2.

    Сценарий: у части 3 `publication.txt` не в UTF-8 — `check-publication`
    отдаёт 1, а не 2; `select --part 5 --parts 4` — 2 без файла `--out`.

    Ловит мутацию: `check-publication` не ловит `UnicodeDecodeError` чтения
    публикации, а `main` ловит любой `ValueError` команды как неверные
    аргументы — код 2 и ложная причина в логе CI вместо отказа 1; проверка
    `--part` вне 1..N снята — `select` бросает `ValueError` мимо кода 2.
    """
    from scripts import ci_suite_parts
    own = tmp_path / "own.txt"
    own.write_text(PUBLICATION + "\n", encoding="utf-8")
    parts = tmp_path / "parts"
    make_part_dirs(parts, [f"junit-part-{k}-1" for k in range(1, 5)])
    for k in range(1, 5):
        (parts / f"junit-part-{k}-1" / "publication.txt").write_bytes(
            b"\xff\xfe" if k == 3 else (PUBLICATION + "\n").encode("utf-8"))
    assert ci_suite_parts.main(["check-publication", "--parts", "4",
                                "--dir", str(parts), "--own", str(own)]) == 1

    out = tmp_path / "part.txt"
    assert ci_suite_parts.main(["select", "--part", "5", "--parts", "4",
                                "--root", str(tmp_path), "--out",
                                str(out)]) == 2
    assert not out.exists()
