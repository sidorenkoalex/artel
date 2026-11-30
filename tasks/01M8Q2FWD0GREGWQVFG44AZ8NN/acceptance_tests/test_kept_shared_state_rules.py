"""Оставленные тесты файла `tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py`: AC-1 — с новым текстом правила `scope=`, AC-6 и четыре пары AC-7 — зелёные и чувствительны к названным мутациям.

Группа: разовый
Красен до реализации: тесты AC-1 этого файла ещё сравнивают через константу `SCOPE_ADR` старый текст «… — только через shared_readonly (ADR-0032 п. 4)»: строки «запрещена — только уровня функции» в их теле нет, а обёртки, снимающие или искажающие строки нового текста, их не роняют (проверки AC-4 этого файла зелёные с рождения — правила размера уже действуют).

Тесты файла правил вызываются прямо из его модуля по всем вариантам их
меток `parametrize`. Мутации накладываются в памяти этого процесса
обёрткой публичной функции `scripts.guard` (`monkeypatch.setattr`), файлы
на диске не меняются: обёртка снимает, искажает или добавляет строки
ошибок так, как их дала бы мутированная реализация.
"""
import ast
import importlib
import random
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT  # noqa: E402

from scripts import guard  # noqa: E402

RULES_FILE = "tests/test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules.py"
RULES_MODULE = "tests.test_01m6y2p1jdcffc88nr1jcrwwh9_shared_state_rules"
FIXED_PART = "запрещена — только уровня функции"
NO_SIZE_MARK = "размер — нет метки размера"

POSITIVE = ("test_ac1_wide_scope_literal_refused",
            "test_ac1_non_literal_scope_refused_with_expression")
NEGATIVE = "test_ac1_function_scope_not_refused"
PAIRS = "test_ac7_each_named_mutation_flips_a_pair"


def rules():
    return importlib.import_module(RULES_MODULE)


def variants(fn):
    """Все наборы аргументов функции по её меткам `parametrize`."""
    combos = [{}]
    for mark in getattr(fn, "pytestmark", []):
        if mark.name != "parametrize":
            continue
        names, values = mark.args[0], mark.args[1]
        names = ([n.strip() for n in names.split(",")]
                 if isinstance(names, str) else list(names))
        combos = [{**combo, **dict(zip(names, value if len(names) > 1
                                       else (value,)))}
                  for combo in combos for value in values]
    return combos


def calls(name, **only):
    """(подпись, вызов) для каждого варианта теста `name` файла правил;
    `only` — отбор вариантов по значениям аргументов."""
    fn = getattr(rules(), name)
    out = []
    for kwargs in variants(fn):
        if all(kwargs.get(k) == v for k, v in only.items()):
            out.append((f"{name}{kwargs}", lambda fn=fn, kw=kwargs: fn(**kw)))
    assert out, f"у {name} нет вариантов {only}"
    return out


def pair_calls(*mutations):
    names = {kw["mutation"] for kw in variants(getattr(rules(), PAIRS))}
    missing = set(mutations) - names
    assert not missing, f"в {PAIRS} нет пар {sorted(missing)}"
    return [c for m in mutations for c in calls(PAIRS, mutation=m)]


def function_node(name):
    tree = ast.parse((Path(CODE_ROOT) / RULES_FILE).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"в {RULES_FILE} нет функции {name}")


def constants(node):
    return [n.value for n in ast.walk(node)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def names_used(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


@pytest.mark.parametrize("name", [
    "test_ac1_wide_scope_literal_refused",
    "test_ac1_non_literal_scope_refused_with_expression",
])
def test_ac3_positive_tests_spell_full_text_in_body(name):
    """Положительный тест AC-1 записывает полную строку отказа в своём теле, не константой модуля.

    Сценарий: разбор исходника файла правил; у функции теста среди
    строковых литералов (в том числе частей f-строки и регулярного
    выражения) есть «фикстура уровня» и «запрещена — только уровня
    функции»; имени `SCOPE_ADR` в теле нет.

    Ловит мутацию: ожидаемый текст оставлен в константе модуля
    (`SCOPE_ADR` или новая) — литералов нового текста в теле нет либо имя
    константы участвует в сравнении.
    """
    node = function_node(name)
    texts = constants(node)
    assert any("фикстура уровня" in t for t in texts), texts
    assert any(FIXED_PART in t for t in texts), texts
    assert "SCOPE_ADR" not in names_used(node)


def test_ac3_function_scope_test_does_not_compare_scope_adr():
    """Отрицательный тест AC-1 не сравнивает через `SCOPE_ADR`.

    Сценарий: разбор исходника файла правил; в теле
    `test_ac1_function_scope_not_refused` имени `SCOPE_ADR` нет.

    Ловит мутацию: отрицательная проверка осталась на старой подстроке
    `SCOPE_ADR` — имя константы в теле теста.
    """
    assert "SCOPE_ADR" not in names_used(function_node(NEGATIVE))


def survivors(pairs):
    """Подписи вариантов, которые прошли, а не упали `AssertionError`."""
    alive = []
    for label, call in pairs:
        try:
            call()
        except AssertionError:
            continue
        alive.append(label)
    return alive


def wrap_style(monkeypatch, edit):
    original = guard.pytest_style_errors_from_files

    def wrapped(files, **kwargs):
        return edit(files, original(files, **kwargs))

    monkeypatch.setattr(guard, "pytest_style_errors_from_files", wrapped)


def scope_calls_all():
    return (calls(POSITIVE[0]) + calls(POSITIVE[1]) + calls(NEGATIVE)
            + pair_calls("scope_module_skipped",
                         "fixture_scope_assignment_skipped"))


def test_ac3_kept_scope_tests_green():
    """Три теста AC-1 и две пары правила `scope=` проходят на реализации без мутаций.

    Сценарий: каждый вариант `test_ac1_wide_scope_literal_refused`,
    `test_ac1_non_literal_scope_refused_with_expression`,
    `test_ac1_function_scope_not_refused` и пары `scope_module_skipped`,
    `fixture_scope_assignment_skipped` вызывается и не падает.

    Ловит мутацию: правило `scope=` пишет иной текст, чем ищут тесты (старый
    со ссылкой на ADR или без уровня) — положительные варианты падают.
    """
    for label, call in scope_calls_all():
        call()


def test_ac3_rule_removed_reddens_positive_tests(monkeypatch):
    """Мутация «правило `scope=` снято» роняет оба положительных теста AC-1 во всех вариантах.

    Сценарий: обёртка снимает из ошибок все строки с «запрещена — только
    уровня функции»; каждый вариант двух положительных тестов падает
    `AssertionError`.

    Ловит мутацию: положительный тест не ищет строку отказа (утверждение
    ослаблено до «ошибки есть») — вариант проходит без строки отказа.
    """
    wrap_style(monkeypatch, lambda files, errors:
               [line for line in errors if FIXED_PART not in line])
    alive = survivors(calls(POSITIVE[0]) + calls(POSITIVE[1]))
    assert alive == [], "не покраснели: " + "; ".join(alive)


def test_ac3_wrong_level_reddens_positive_tests(monkeypatch):
    """Мутация с чужим уровнем в тексте отказа роняет оба положительных теста: ожидание — полная строка, не подстрока.

    Сценарий: обёртка заменяет в строках отказа уровень (или выражение)
    между «фикстура уровня» и «запрещена» на постороннее слово; каждый
    вариант двух положительных тестов падает `AssertionError`.

    Ловит мутацию: ожидание сужено до подстроки — тест ищет только «запрещена — только уровня функции» без подстановки уровня или выражения и проходит с чужим уровнем.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    other = "zq" + "".join(random.Random(seed).choice("abcdefgh")
                           for _ in range(6))
    pattern = re.compile(r"фикстура уровня .+? запрещена")
    wrap_style(monkeypatch, lambda files, errors:
               [pattern.sub(f"фикстура уровня {other} запрещена", line)
                for line in errors])
    alive = survivors(calls(POSITIVE[0]) + calls(POSITIVE[1]))
    assert alive == [], f"зерно {seed}; " + "не покраснели: " + "; ".join(alive)


def test_ac3_refusal_on_any_scope_reddens_negative_side(monkeypatch):
    """Мутация «отказ на любой `scope=`» роняет отрицательный тест AC-1 и разрешённую сторону двух пар.

    Сценарий: обёртка добавляет к ошибкам каждого исходника с вызовом
    `fixture(` строку «фикстура уровня <значение> запрещена — только уровня
    функции», где написание значения случайно (`function`, `"function"`,
    `None`, пусто, в обратных кавычках); каждый вариант
    `test_ac1_function_scope_not_refused` и пары `scope_module_skipped`,
    `fixture_scope_assignment_skipped` падают `AssertionError`.

    Ловит мутацию: отказ на любой `scope=`, в том числе `function`, `None` и вызов без `scope` — отрицательная проверка, сверяющая конкретное написание уровня, а не неизменную часть, его не замечает.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    spelling = rng.choice(["function", '"function"', "None", "", "`None`"])

    def refuse_any(files, errors):
        extra = [f"{label}::fx: строка 1: фикстура уровня {spelling} "
                 f"{FIXED_PART}" for label, source in files
                 if "fixture(" in source]
        return list(errors) + extra

    wrap_style(monkeypatch, refuse_any)
    negatives = calls(NEGATIVE) + pair_calls(
        "scope_module_skipped", "fixture_scope_assignment_skipped")
    alive = survivors(negatives)
    assert alive == [], f"зерно {seed}; " + "не покраснели: " + "; ".join(alive)


# ------------------------------------------------------------------ AC-4

SIZE_PAIRS = ("size_line_on_plank_file",
              "inner_acceptance_tests_segment_loses_size")
PLANK_TEST = "test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal"
INNER_TEST = "test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size"


def is_plank_label(label):
    return "acceptance_tests/" in label and not label.startswith("tests/")


def wrap_long_lived(monkeypatch, edit):
    original = guard.long_lived_errors_from_files

    def wrapped(files, *args, **kwargs):
        return edit(files, original(files, *args, **kwargs))

    monkeypatch.setattr(guard, "long_lived_errors_from_files", wrapped)


def test_ac4_kept_size_tests_green():
    """Тесты AC-6 и четыре оставленные пары AC-7 проходят на реализации без мутаций.

    Сценарий: каждый вариант двух тестов AC-6 и пары
    `size_line_on_plank_file`, `inner_acceptance_tests_segment_loses_size`,
    `scope_module_skipped`, `fixture_scope_assignment_skipped` вызывается и
    не падает; все четыре пары есть среди вариантов теста AC-7.

    Ловит мутацию: правила размера задеты снятием механизма (размер у файла
    планки или потерян у `tests/acceptance_tests/…`) либо пара удалена
    вместе с парами механизма — вариант падает или пары нет.
    """
    everything = (calls(PLANK_TEST) + calls(INNER_TEST)
                  + pair_calls(*SIZE_PAIRS, "scope_module_skipped",
                               "fixture_scope_assignment_skipped"))
    for label, call in everything:
        call()


def test_ac4_size_on_plank_reddens_plank_tests(monkeypatch):
    """Мутация «правила размера применяются к файлам планки» роняет тест AC-6 о файле планки и пару `size_line_on_plank_file`.

    Сценарий: обёртка добавляет строку «размер — нет метки размера» каждой
    метке планки (`acceptance_tests/…` и метке снимка с этим сегментом не в
    `tests/`); каждый вариант
    `test_ac6_plank_file_has_no_size_line_but_keeps_move_refusal` и пара
    `size_line_on_plank_file` падают `AssertionError`.

    Ловит мутацию: тест AC-6 о файле планки перестал проверять отсутствие
    строки размера (проверяет только отказ «перенеси файл») — проходит.
    """
    def size_on_plank(files, errors):
        extra = [f"{label}:1: {NO_SIZE_MARK} — объяви метку"
                 for label, _source in files if is_plank_label(label)]
        return list(errors) + extra

    wrap_long_lived(monkeypatch, size_on_plank)
    alive = survivors(calls(PLANK_TEST) + pair_calls(SIZE_PAIRS[0]))
    assert alive == [], "не покраснели: " + "; ".join(alive)


def test_ac4_inner_segment_loses_size_reddens_inner_tests(monkeypatch):
    """Мутация «путь с сегментом `acceptance_tests/` теряет размер» роняет тест AC-6 о таком пути и пару `inner_acceptance_tests_segment_loses_size`.

    Сценарий: обёртка снимает строки «размер — нет метки размера» у меток с
    сегментом `acceptance_tests/`; тест
    `test_ac6_long_lived_file_with_inner_acceptance_tests_segment_keeps_size`
    и пара `inner_acceptance_tests_segment_loses_size` падают
    `AssertionError`.

    Ловит мутацию: тест AC-6 о долгоживущем файле с сегментом
    `acceptance_tests/` перестал требовать строку размера — проходит.
    """
    def loses_size(files, errors):
        return [line for line in errors
                if not (NO_SIZE_MARK in line and "acceptance_tests/" in line)]

    wrap_long_lived(monkeypatch, loses_size)
    alive = survivors(calls(INNER_TEST) + pair_calls(SIZE_PAIRS[1]))
    assert alive == [], "не покраснели: " + "; ".join(alive)
