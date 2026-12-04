"""AC-3: метка размера не меняет вывод guard о долгоживущем файле.

Группа: разовый
Зелёный с рождения: правило размера выключено у всех проектов, задача сохраняет это поведение и снимает код

Образец долгоживущего файла — фиксированный литерал; id задачи и путь —
вымышленные; метод образца назван без номера критерия, чтобы
трассируемость не приняла строку образца за тест другого критерия. Только `guard.long_lived_errors_from_files` без флагов
размера (на базе флаг по умолчанию выключен, после правки его нет).
"""
from scripts import guard

TASK = "01AAAAAAAAAAAAAAAAAAAAAAAA"
LABEL = "tests/test_01aaaaaaaaaaaaaaaaaaaaaaaa_sample.py"

SAMPLE = "\n".join([
    '"""Образец долгоживущего файла.',
    "",
    "Группа: долгоживущий",
    '"""',
    "import pytest",
    "",
    "from tests.sandbox import RealGitSandbox",
    "{mark}",
    "",
    "class CaseTest(RealGitSandbox):",
    "",
    "    def test_sample(self):",
    '        """Образец.',
    "",
    "        Ловит " + "мутацию: образец.",
    '        """',
    "        assert self is not None",
    "",
])


def test_ac3_size_mark_does_not_change_errors():
    """Образец без `pytestmark` и с `pytestmark = pytest.mark.size("bogus")` даёт одинаковый список ошибок, строк «размер —» нет.

    Сценарий: тот же долгоживущий образец с тяжёлой песочницей
    `RealGitSandbox` дважды подаётся в `guard.long_lived_errors_from_files`
    с вымышленным id задачи — без метки и с меткой вне перечня размеров.

    Ловит мутацию: правила размера остались в guard безусловно включёнными
    (у образца с меткой «bogus» появляется строка «размер —», списки
    расходятся).
    """
    plain = guard.long_lived_errors_from_files(
        [(LABEL, SAMPLE.format(mark=""))], TASK)
    marked = guard.long_lived_errors_from_files(
        [(LABEL, SAMPLE.format(mark='\npytestmark = pytest.mark.size("bogus")\n'))],
        TASK)
    assert plain == marked, f"без метки: {plain}\nс меткой: {marked}"
    sized = [e for e in plain + marked if "размер —" in e]
    assert sized == [], sized
