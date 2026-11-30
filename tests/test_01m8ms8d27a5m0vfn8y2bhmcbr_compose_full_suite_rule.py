"""Правило состава полного набора `compose`: проверка `compose_full_suite_refusal` по путям отчёта.

Группа: долгоживущий

Малые тесты чистой функции `orchestrator.acceptance.compose_full_suite_refusal`
(поверхность решения AC-3): список путей файлов тестов отчёта от корня дерева
и значение `long_lived_dir` → пустая строка (в отчёте есть тест из каталога)
либо непустая причина с именем каталога. Без git, БД пульта и процессов.

Красен до реализации: функции `compose_full_suite_refusal` в `orchestrator.acceptance` ещё нет — обращение к атрибуту модуля падает `AttributeError`.
"""
import random
import string

import pytest

from orchestrator import acceptance

pytestmark = pytest.mark.size("small")

LETTERS = string.ascii_lowercase


# --------------------------------------------------------------- AC-3

@pytest.mark.parametrize("paths, lld", [
    (["tests/test_a.py"], "tests"),
    (["tests/sub/deep/test_b.py"], "tests"),
    (["src/app/tests/test_c.py"], "src/app/tests"),
    (["src/test_x.py", "src/app/tests/pkg/test_d.py"], "src/app/tests"),
])
def test_ac3_file_in_dir_or_nested_gives_empty(paths, lld):
    """Отчёт с файлом теста в каталоге `long_lived_dir` (прямо или во вложенном каталоге) — пустая строка.

    Рядом с файлом каталога может лежать и файл вне его: достаточно одного
    теста из каталога.

    Ловит мутацию: функция требует, чтобы ВСЕ пути лежали под каталогом (а не
    хотя бы один), или сверяет только родителя файла с каталогом — вложенный
    `tests/sub/deep/test_b.py` выдаёт причину.
    """
    assert acceptance.compose_full_suite_refusal(paths, lld) == "", (paths, lld)


@pytest.mark.parametrize("paths, lld", [
    ([], "tests"),
    ([], "src/app/tests"),
    (["src/test_x.py", "test_y.py"], "tests"),
    (["src/app/test_z.py"], "src/app/tests"),
    (["tests_extra/test_e.py"], "tests"),
    (["src/app/tests_extra/test_f.py", "src/app/testsuite/test_g.py"],
     "src/app/tests"),
])
def test_ac3_no_file_in_dir_gives_reason_with_dir(paths, lld):
    """Пустой список, пути только вне каталога, каталог-сосед с тем же началом имени — непустая причина с `long_lived_dir`.

    Ловит мутацию: сравнение по началу строки без границы каталога
    (`path.startswith(lld)`) — `tests_extra/…` при `tests` сходит за файл
    каталога и даёт пустую строку; пустой список путей пропущен как «нечего
    проверять»; причина не называет каталог.
    """
    reason = acceptance.compose_full_suite_refusal(paths, lld)
    assert reason, (paths, lld)
    assert lld in reason, (paths, lld, reason)


@pytest.mark.parametrize("plain, dotted, lld, slashed", [
    (["tests/test_a.py"], ["./tests/test_a.py"], "tests", "tests/"),
    (["src/app/tests/pkg/test_b.py"], ["./src/app/tests/pkg/test_b.py"],
     "src/app/tests", "src/app/tests/"),
    (["src/test_x.py"], ["./src/test_x.py"], "tests", "tests/"),
    (["tests_extra/test_e.py"], ["./tests_extra/test_e.py"], "tests",
     "tests/"),
])
def test_ac3_dot_slash_and_trailing_slash_same_answer(plain, dotted, lld,
                                                      slashed):
    """Путь с `./` в начале и `long_lived_dir` с завершающей `/` дают тот же ответ, что без них.

    Пустой ответ сравнивается точно; причина — по факту непустоты (текст
    причины вправе называть путь в том виде, в каком он пришёл), и у причины
    с завершающей `/` в каталоге — имя каталога без неё.

    Ловит мутацию: путь не нормализуется — `./tests/test_a.py` не начинается
    с `tests/` и выдаёт причину; каталог с завершающей `/` склеивается в
    `tests//` и ни один путь под него не попадает, либо срезание `/`
    превращает границу каталога в простой префикс (`tests/` → `tests`
    без границы — `tests_extra/…` проходит).
    """
    base = acceptance.compose_full_suite_refusal(plain, lld)
    variants = {
        "./": acceptance.compose_full_suite_refusal(dotted, lld),
        "/": acceptance.compose_full_suite_refusal(plain, slashed),
        "./ и /": acceptance.compose_full_suite_refusal(dotted, slashed),
    }
    for kind, got in variants.items():
        if base == "":
            assert got == "", (kind, plain, lld, got)
        else:
            assert got, (kind, plain, lld)
            assert lld in got, (kind, plain, lld, got)


def test_ac3_random_dirs_inside_outside_and_sibling():
    """Случайные каталоги: файл под каталогом — пусто, файл в соседе с тем же началом имени и вне — причина.

    На каждом прогоне — случайный `long_lived_dir` глубиной 1–3 и случайные
    вложенные пути; зерно печатается и входит в текст провала.

    Ловит мутацию: граница каталога проверяется префиксом строки — сосед
    `<каталог>_<хвост>` даёт пустую строку; вложенность глубже одного уровня
    не распознана.
    """
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    rng = random.Random(seed)

    def word():
        return "".join(rng.choices(LETTERS, k=rng.randint(3, 8)))

    for _ in range(20):
        lld = "/".join(word() for _ in range(rng.randint(1, 3)))
        nested = "/".join(word() for _ in range(rng.randint(0, 3)))
        inside = f"{lld}/{nested}/test_{word()}.py" if nested \
            else f"{lld}/test_{word()}.py"
        sibling = f"{lld}{rng.choice(['_', '-', ''])}{word()}/test_{word()}.py"
        outside = f"{word()}_{word()}/test_{word()}.py"
        where = f"зерно {seed}, lld={lld!r}"
        assert acceptance.compose_full_suite_refusal(
            [outside, inside], lld) == "", f"{where}: {inside}"
        for paths in ([sibling], [outside], [sibling, outside]):
            reason = acceptance.compose_full_suite_refusal(paths, lld)
            assert reason and lld in reason, f"{where}: {paths} → {reason!r}"
