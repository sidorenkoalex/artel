"""Коды выхода командной строки `scripts/ci_suite_parts.py`: нечитаемая публикация части — отказ 1, часть вне 1..N — неверные аргументы 2.

Малый тест на временном каталоге `tmp_path`: без git и без запуска
процессов — `main(argv)` модуля в процессе теста. Случаи критериев SPEC — в
`tests/test_ci_suite_parts.py`; здесь граница кодов 1 и 2 (ревью задачи
01M8WG37MED5QWDVMJT07D6GA6, R1-F2).
"""
import pytest

from scripts import ci_suite_parts

pytestmark = pytest.mark.size("small")

PUBLICATION = ("::notice title=plan-appendix-docs::ref=abcdef; "
               "outcome=applied; diffs=aaa,bbb")

REPORT = b"""<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" errors="0" failures="0" skipped="0" tests="1" time="1.0">
<testcase classname="tests.test_c" name="test_x" time="1.0"/>
</testsuite></testsuites>
"""


def test_unreadable_publication_is_refusal_not_bad_arguments(tmp_path):
    """Нечитаемая публикация части — отказ 1; часть вне 1..N — неверные аргументы 2.

    Сценарий: у части 3 `publication.txt` не в UTF-8 — `check-publication`
    отдаёт 1, а не 2; `select --part 5 --parts 4` — 2 без файла `--out`.

    Ловит мутацию: `check-publication` не ловит `UnicodeDecodeError` чтения
    публикации, а `main` ловит любой `ValueError` команды как неверные
    аргументы — код 2 и ложная причина в логе CI вместо отказа 1; проверка
    `--part` вне 1..N снята — `select` бросает `ValueError` мимо кода 2.
    """
    own = tmp_path / "own.txt"
    own.write_text(PUBLICATION + "\n", encoding="utf-8")
    parts = tmp_path / "parts"
    for k in range(1, 5):
        d = parts / f"junit-part-{k}-1"
        d.mkdir(parents=True)
        (d / "junit.xml").write_bytes(REPORT)
        (d / "publication.txt").write_bytes(
            b"\xff\xfe" if k == 3 else (PUBLICATION + "\n").encode("utf-8"))
    assert ci_suite_parts.main(["check-publication", "--parts", "4",
                                "--dir", str(parts), "--own", str(own)]) == 1

    out = tmp_path / "part.txt"
    assert ci_suite_parts.main(["select", "--part", "5", "--parts", "4",
                                "--root", str(tmp_path), "--out",
                                str(out)]) == 2
    assert not out.exists()
