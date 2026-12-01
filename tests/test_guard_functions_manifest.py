"""Круговой путь перечня функций задачи: запись → разбор
(`scripts/guard.py`, SPEC 01M8Q3Y2VWRMR3QRSP3RKVEBE4, требование 3;
замечание ревью R1-F1).

Перечень пишет и читает сам пульт: любое имя, которое кладёт
`long_lived_function_digests`, обязан принять
`parse_long_lived_functions_manifest`. Остальные свойства формата держат
долгоживущие файлы задачи `tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_*.py`.
"""
import pytest

from scripts import guard

pytestmark = pytest.mark.size("small")

NON_ASCII_SOURCE = '''class Проверка:
    def test_x(self):
        assert True

    def test_ё(self):
        assert True


def test_функция():
    assert True
'''


def test_non_ascii_names_survive_render_and_parse():
    """Ловит мутацию: разбор перечня функций принимает только ASCII-имена
    (`[A-Za-z_]\\w*`) — перечень с классом `Проверка`, записанный самим
    пультом, объявляется испорченным, и задача заклинивается на рубежах."""
    digests, reason = guard.long_lived_function_digests(
        "tests/test_a_b.py", NON_ASCII_SOURCE.encode("utf-8"))
    assert reason == ""
    assert set(digests) == {"tests/test_a_b.py::Проверка::test_x",
                            "tests/test_a_b.py::Проверка::test_ё",
                            "tests/test_a_b.py::test_функция"}

    parsed = guard.parse_long_lived_functions_manifest(
        guard.render_long_lived_functions_manifest(digests))

    assert parsed == (digests, "")


@pytest.mark.parametrize("ident", [
    "tests/test_a_b.py::1Класс::test_x",
    "tests/test_a_b.py::Класс-x::test_x",
    "tests/test_a_b.py::::test_x",
])
def test_non_identifier_name_is_refused(ident):
    """Ловит мутацию: разбор, расширенный под не-ASCII имена, принимает
    любой сегмент — имя с цифрой в начале, с дефисом или пустое."""
    digests, reason = guard.parse_long_lived_functions_manifest(
        f"{'a' * 64}  {ident}\n")

    assert digests is None
    assert "не по формату" in reason
