"""Подключение гейта «тесты красные до кода» к `advance` из `tests_writing`: долгоживущий тест критерия раздела «Зелёный с рождения» у задачи пульта и у задачи внешнего проекта (AC-6, AC-8).

Группа: долгоживущий
Красен до реализации: константы `tests_writing.GREEN_LONG_LIVED_COUNTED_ACTION` в базе нет — первая строка каждого теста («имя есть») падает утверждением; без неё у задачи пульта прошедший на базе долгоживущий тест раздела получает отказ «не провал проверки на базе — прошёл», а записи требования 5 нет ни на одном выходе.

Стенд — `FailToPassSandbox` долгоживущего файла
`tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py` (настоящий git,
клон артели с `origin`, шпион `subprocess.Popen`): команда компонента —
поддельный исполняемый `pytest` песочницы, отчёт JUnit пишет шпион по
тестам `test_ac<n>_…` переданных файлов с исходом, заданным сценарием;
вложенный pytest не запускается. Запись артели песочницы (`test_profile`)
тест переписывает у себя на компонент `default` с `report: junit-xml` —
того же вида, что запись пульта. Задача внешнего проекта — учебный проект
песочницы с одним компонентом `junit-xml`.

Держит связку «опорная SPEC — долгоживущий файл кодовой ветки — прогон
на базе — решение гейта — журнал задачи — FSM». Номера критериев, имена
файлов и функций — из `random`; зерно печатается и входит в текст
провала.
"""
import re
from types import SimpleNamespace

import pytest

from orchestrator import config, project_profile, store
from orchestrator.advance_gates import tests_writing
from tests.fixtures import _sandbox
from tests.sandbox import ARTEL_TEST_PROFILE
from tests.test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass import FailToPassSandbox

F2P_ACTION = "переход отклонён: честный FAIL_TO_PASS"
LONG_NOT_PASSED = ("не прошёл на базе — тест долгоживущего файла критерия "
                   "раздела «Зелёный с рождения» — ")
PASSED_ON_BASE = "не провал проверки на базе — прошёл"
PULT_COMPONENT = "default"


@pytest.fixture
def box():
    """Песочница честного FAIL_TO_PASS после `setUp()`."""
    yield from _sandbox(FailToPassSandbox)


def pult_project(box) -> SimpleNamespace:
    """Запись артели песочницы — компонент с отчётом JUnit и поддельным
    `pytest` (вид записи пульта) вместо `test_profile`."""
    text = config.TARGETS.read_text(encoding="utf-8")
    block = ("    components:\n"
             f"      {PULT_COMPONENT}:\n"
             f"        command: [{box.pytest_cmd}]\n"
             "        report: junit-xml\n"
             "        long_lived_dir: tests\n"
             "        long_lived_name: test_<id>_<name>.py\n"
             "        weakening_scope: [tests/**/*.py]\n"
             "        mutation_claim_scope: [tests/test_*.py]\n"
             "        failure_errors: [AssertionError]\n")
    assert ARTEL_TEST_PROFILE in text, "запись артели песочницы иного вида"
    config.TARGETS.write_text(text.replace(ARTEL_TEST_PROFILE, block),
                              encoding="utf-8")
    return SimpleNamespace(name=config.DEFAULT_TARGET, comp=PULT_COMPONENT,
                           layout="", kind="junit", code="orchestrator/x.py")


def long_py(box, n: int) -> tuple[str, str]:
    """(имя функции, текст) долгоживущего файла с тестом критерия `n`."""
    name = f"test_ac{n}_{box.word()}"
    text = "\n".join([
        '"""Долгоживущая фикстура ' + box.word() + ".", "",
        "Группа: долгоживущий",
        "Красен " + "до реализации: фикстура " + box.word() + ".", '"""', "",
        "", f"def {name}():",
        '    """Фикстурный метод.', "",
        "    Ловит " + "мутацию: фикстура " + box.word() + " — сумма другая.",
        '    """', "    assert 2 + 2 == 4", ""])
    return name, text


HELPER = "test_helper_"


def manual_plank(box, n: int) -> str:
    """Файл планки без тестов критериев: пометка `manual` критерия `n` и
    вспомогательный тест без метки критерия; шпион раннера получает
    запись этого теста (`helper_records`) — сухому сбору нужен тест."""
    helper = HELPER + box.word()
    return "\n".join([
        '"""Разовая фикстура ' + box.word() + ".", "", "Группа: разовый",
        "Красен " + "до реализации: фикстура " + box.word() + ".", '"""', "",
        f"# AC-{n}: manual — внешняя система {box.word()} без тестового "
        "контура", "", "",
        f"def {helper}():", '    """Вспомогательный тест."""',
        "    assert 1 + 1 == 3", ""])


def helper_records(box) -> None:
    """Отчёт шпиона несёт и провал вспомогательных тестов без метки
    критерия (`HELPER…`) файлов прогона."""
    labelled = box.junit_xml

    def junit_xml(files: list) -> str:
        extra = "".join(
            f'<testcase file="{rel}" classname="" name="{name}" time="0.01">'
            f'<failure message="assert 2 == 3">assert 2 == 3</failure>'
            f'</testcase>'
            for rel, text in files
            for name in re.findall(rf"^def ({HELPER}\w+)\(", text, re.M))
        return labelled(files).replace("</testsuite>", extra + "</testsuite>")

    box.junit_xml = junit_xml


def add_long_lived(box, t, n: int) -> str:
    """Долгоживущий файл задачи с тестом критерия `n` в рабочей копии и
    файл планки с маркером «Зелёный с рождения:» с тестом того же
    критерия (сухому сбору планки нужен тест); возвращает идентификатор
    записи долгоживущего теста."""
    box.write_plank(t, {f"test_{box.word()}.py": box.py_plank(
        (n,), marker="Зелёный " + "с рождения: фикстура держит прежнее.")})
    rel = f"tests/test_{t.low}_{box.word()}.py"
    name, text = long_py(box, n)
    box.write_code(t, rel, text)
    return project_profile.test_id(t.project.comp, rel, name)


def green_rows(box, t) -> list:
    return [r["detail"] or "" for r in store.task_steps(box.conn, t.id)
            if r["action"] == tests_writing.GREEN_LONG_LIVED_COUNTED_ACTION]


@pytest.mark.parametrize("case", ["long_lived_passed", "all_marked",
                                  "plank_red", "long_lived_red"])
def test_ac6_pult_advance_counts_green_long_lived_test(box, case):
    """Задача пульта: `advance` из `tests_writing` принимает прошедший долгоживущий тест раздела и пишет запись требования 5; красный — отказ.

    Сценарий (опорная SPEC — один критерий `n` в разделе «## Зелёный с
    рождения»): `long_lived_passed` — долгоживущий файл задачи с тестом
    `n`, прошедшим на базе: задача в `in_dev`, одна запись
    `GREEN_LONG_LIVED_COUNTED_ACTION` с узлом теста в детали;
    `all_marked` — у критерия пометка `manual` вместо теста: `in_dev`,
    одна запись с деталью «нет»; `plank_red` — тест критерия только в
    файле планки без маркера, падает `assert` на базе: `in_dev`, одна
    запись «нет»; `long_lived_red` — долгоживущий тест раздела падает на
    базе: отказ «переход отклонён: честный FAIL_TO_PASS» с находкой
    «<идентификатор>: не прошёл на базе — тест долгоживущего файла …»,
    задача в `tests_writing`, записи требования 5 нет.

    Ловит мутацию: признак задачи пульта не передан в решение (прошедший
    тест — отказ «прошёл»); запись требования 5 не пишется на раннем
    выходе «пометка вместо теста» или при пустом перечне («нет» нет);
    запись пишется до сбора находок (появляется и при отказе); красный
    долгоживущий тест раздела отфильтрован до решения (успех вместо
    отказа).
    """
    assert hasattr(tests_writing, "GREEN_LONG_LIVED_COUNTED_ACTION"), \
        "константы записи требования 5 ещё нет"
    n = box.numbers(1)[0]
    t = box.new_task(pult_project(box), (n,), green=(n,))
    rid = None
    if case == "all_marked":
        helper_records(box)
        box.write_plank(t, {f"test_{box.word()}.py": manual_plank(box, n)})
    elif case == "plank_red":
        box.write_plank(t, {f"test_{box.word()}.py": box.py_plank((n,))})
    else:
        rid = add_long_lived(box, t, n)
        box.junit_case[n] = (("passed", "") if case == "long_lived_passed"
                             else ("failure", "assert 1 == 2"))
    if case == "long_lived_red":
        detail, rows, output = box.refusal(t, F2P_ACTION)
        assert f"{rid}: {LONG_NOT_PASSED}" in detail, box.explain(rows, output)
        assert green_rows(box, t) == [], box.explain(rows, output)
        return
    rows, output = box.passes(t)
    expected = [rid] if case == "long_lived_passed" else ["нет"]
    assert green_rows(box, t) == expected, box.explain(rows, output)


def test_ac8_external_project_passed_long_lived_test_refused(box):
    """Задача внешнего проекта: прошедший на базе долгоживущий тест критерия раздела — прежний отказ «не провал проверки на базе — прошёл».

    Сценарий: учебный проект с компонентом `junit-xml` (поддельный
    `pytest`), опорная SPEC с критерием `n` в разделе «## Зелёный с
    рождения», долгоживущий файл задачи с тестом `n`, прошедшим на базе.
    `advance` отказывает «переход отклонён: честный FAIL_TO_PASS»; деталь
    несёт «<идентификатор>: не провал проверки на базе — прошёл»; задача
    в `tests_writing`; записи `GREEN_LONG_LIVED_COUNTED_ACTION` нет.

    Ловит мутацию: признак задачи пульта считается по наличию раздела или
    по компоненту с отчётом, а не по проекту пульта — внешний проект
    получает приём зелёного (задача в `in_dev`, запись требования 5).
    """
    assert hasattr(tests_writing, "GREEN_LONG_LIVED_COUNTED_ACTION"), \
        "константы записи требования 5 ещё нет"
    n = box.numbers(1)[0]
    t = box.new_task(box.junit_project(), (n,), green=(n,))
    rid = add_long_lived(box, t, n)
    box.junit_case[n] = ("passed", "")
    detail, rows, output = box.refusal(t, F2P_ACTION)
    assert f"{rid}: {PASSED_ON_BASE}" in detail, box.explain(rows, output)
    assert green_rows(box, t) == [], box.explain(rows, output)
