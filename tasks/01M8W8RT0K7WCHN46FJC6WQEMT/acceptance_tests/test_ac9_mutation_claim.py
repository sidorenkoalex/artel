"""Заявка «Ловит мутацию: …» на выходе из `tests_writing` держится без второго вызова (AC-9, требование 7).

Группа: разовый
Зелёный с рождения: AC-9 — критерий раздела SPEC «## Зелёный с рождения»: проверка заявки в guard (`long_lived_errors_from_files`, `appended_function_errors`) и её единственный вызов в гейте выхода из `tests_writing` уже есть в базе, задача их не меняет.

Функции guard вызываются прямо (публичная поверхность критерия).
Подключение — `advance` из `tests_writing` на песочнице `FailToPassSandbox`
долгоживущего файла `tests/test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass.py`
(настоящий git, шпион `subprocess.Popen`, команда компонента —
поддельный `pytest` песочницы, вложенный pytest не запускается); запись
артели песочницы переписана на компонент с отчётом JUnit — вид записи
пульта. Имена — из `random`; зерно печатается и входит в текст провала.
"""
import random
from types import SimpleNamespace

import pytest

from orchestrator import config
from scripts import guard
from tests.fixtures import _sandbox
from tests.sandbox import ARTEL_TEST_PROFILE
from tests.test_01m5aqh8m2dkbv30nby86j34a7_fail_to_pass import FailToPassSandbox

LONG_LIVED_ACTION = "переход отклонён: долгоживущие файлы tests/"
CLAIM = "«Ловит мутацию: …»"
LETTERS = "abcdefghijkmnpqrstuvwxyz"
TASK = "01M8W8RT0K7WCHN46FJC6WQEMT"


@pytest.fixture
def rng():
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    gen = random.Random(seed)
    gen.seed_value = seed
    return gen


@pytest.fixture
def box():
    """Песочница честного FAIL_TO_PASS после `setUp()`."""
    yield from _sandbox(FailToPassSandbox)


def word(gen, size: int = 6) -> str:
    return "".join(gen.choice(LETTERS) for _ in range(size))


def green_docstring_function(name: str, indent: str = "") -> str:
    """Тестовая функция, в докстринге которой «Зелёный с рождения: …»
    вместо «Ловит мутацию: …»."""
    return "\n".join([
        f"{indent}def {name}():",
        f'{indent}    """Фикстурный метод.', "",
        f"{indent}    Зелёный " + "с рождения: фикстура держит прежнее.",
        f'{indent}    """', f"{indent}    assert 2 + 2 == 4", ""])


def long_lived_text(gen, name: str) -> str:
    return "\n".join([
        '"""Долгоживущая фикстура ' + word(gen) + ".", "",
        "Группа: долгоживущий",
        "Красен " + "до реализации: фикстура " + word(gen) + ".", '"""', "", "",
        green_docstring_function(name)])


def test_ac9_guard_rejects_green_form_instead_of_mutation_claim(rng):
    """Обе проверки guard отклоняют метод без «Ловит мутацию: …» с формой «Зелёный с рождения: …» в докстринге.

    Сценарий: новый долгоживущий файл `tests/test_<id>_<имя>.py` с
    функцией `test_ac<n>_…`, докстринг которой несёт «Зелёный с рождения:
    …», — `long_lived_errors_from_files` даёт ошибку, называющую функцию и
    «Ловит мутацию: …»; та же функция, дописанная в файл модуля с
    докстрингом «Группа: долгоживущий» и той же формой, —
    `appended_function_errors` даёт ошибку с идентификатором узла и
    «Ловит мутацию: …».

    Зелёный с рождения: держит существующую проверку заявки в guard.
    """
    n = rng.randint(1, 40)
    name = f"test_ac{n}_{word(rng)}"
    rel = f"tests/test_{TASK.lower()}_{word(rng)}.py"
    errors = guard.long_lived_errors_from_files(
        [(rel, long_lived_text(rng, name))], TASK)
    hits = [e for e in errors if name in e and CLAIM in e]
    assert hits, f"зерно: {rng.seed_value}; {errors}"

    ident = f"tests/test_{word(rng)}.py::{name}"
    source = green_docstring_function(name).replace(
        '"""Фикстурный метод.', '"""Фикстурный метод.\n\n    Группа: долгоживущий')
    errors = guard.appended_function_errors(ident, source, "", TASK)
    hits = [e for e in errors if e.startswith(ident) and CLAIM in e]
    assert hits, f"зерно: {rng.seed_value}; {errors}"


def pult_project(box) -> SimpleNamespace:
    """Запись артели песочницы — компонент с отчётом JUnit и поддельным
    `pytest` вместо `test_profile`."""
    text = config.TARGETS.read_text(encoding="utf-8")
    block = ("    components:\n"
             "      default:\n"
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
    return SimpleNamespace(name=config.DEFAULT_TARGET, comp="default",
                           layout="", kind="junit", code="orchestrator/x.py")


def test_ac9_advance_refuses_long_lived_method_without_claim_once(box):
    """`advance` из `tests_writing` с новым долгоживущим файлом, метод которого без «Ловит мутацию: …», — отказ, находка о методе ровно один раз.

    Сценарий: задача пульта, критерий `n`; планка — файл с тестом `n`,
    новый долгоживущий файл задачи — функция `test_ac<n>_…` с формой
    «Зелёный с рождения: …» вместо заявки. Отказ «переход отклонён:
    долгоживущие файлы tests/», задача в `tests_writing`, имя функции с
    «Ловит мутацию: …» встречается в детали отказа ровно один раз.

    Зелёный с рождения: держит единственный вызов проверки заявки в гейте
    выхода из `tests_writing`.
    """
    n = box.numbers(1)[0]
    t = box.new_task(pult_project(box), (n,))
    box.write_plank(t, {f"test_{box.word()}.py": box.py_plank((n,))})
    name = f"test_ac{n}_{box.word()}"
    box.write_code(t, f"tests/test_{t.low}_{box.word()}.py",
                   long_lived_text(box.rng, name))
    detail, rows, output = box.refusal(t, LONG_LIVED_ACTION)
    claims = [part for part in detail.split(name)[1:]
              if CLAIM in part.split("\n", 1)[0]]
    assert detail.count(name) == 1 and len(claims) == 1, \
        box.explain(rows, output)
