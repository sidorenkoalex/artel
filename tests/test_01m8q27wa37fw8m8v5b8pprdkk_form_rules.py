"""Правила гейта формы тестов `in_dev -> verifying` на функции решения
`orchestrator.advance_gates.test_form.form_findings` от троек (путь головы,
текст базы или `None`, текст головы) — без git и базы пульта.

Группа: долгоживущий
Красен до реализации: модуля orchestrator.advance_gates.test_form ещё нет — импорт в теле каждого теста падает ImportError, констант действий формы нет в refusal_classes.REFUSAL_CLASSES.

Образцы нарушений — строки-литералы внутри тестов. Текст правила в находке
сверяется с выводом самих функций guard (`guard.lint_errors_from_files`,
`guard.pytest_style_errors_from_files`) на том же тексте — тест не держит
копии формулировок guard. Имена функций, пути и числа берутся от зерна;
зерно печатается и входит в текст каждого провала.

Провалидировано временным стабом `form_findings` (guard с базой в
`lint_base`, `tests/sandbox.py` без правила ожидания, неразбираемая голова —
находка с текстом исключения) и двумя записями перечня классов: все методы
зелёные; стаб удалён, не закоммичен.
"""
import ast
import random
from collections import Counter
from unittest import mock

import pytest

from orchestrator import test_lint
from orchestrator.advance_gates import refusal_classes
from scripts import guard

pytestmark = pytest.mark.size("small")

FORM_ACTION = "переход отклонён: форма тестов"
FORM_GIT_ACTION = "переход отклонён: форма тестов — git не ответил"
SANDBOX = "tests/sandbox.py"
HEADER = "import time\nfrom pathlib import Path\n\nimport pytest\n\n\n"
ALPHABET = "abcdefghijklmnopqrstuvwxyz"


class Inputs:
    """Случайные имена и числа сценария от напечатанного зерна."""

    def __init__(self, seed: int):
        self.seed = seed
        self.rng = random.Random(seed)
        self.used: set = set()

    def word(self) -> str:
        while True:
            value = "".join(self.rng.choice(ALPHABET) for _ in range(7))
            if value not in self.used:
                self.used.add(value)
                return value

    def pause(self) -> int:
        return self.rng.randint(1, 9)

    def path(self) -> str:
        if self.rng.random() < 0.5:
            return f"tests/test_{self.word()}.py"
        return f"tests/{self.word()}/test_{self.word()}.py"

    def note(self, text) -> str:
        return f"зерно: {self.seed}; {text}"


@pytest.fixture
def inputs():
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    return Inputs(seed)


def form_findings(triples):
    from orchestrator.advance_gates import test_form
    return test_form.form_findings(list(triples))


def line_of(source: str, marker: str) -> int:
    return source[:source.index(marker)].count("\n") + 1


def lint_of(path: str, head: str, base=None) -> list:
    return guard.lint_errors_from_files(
        [(path, head)], lint_base=None if base is None else {path: base})


def style_of(path: str, head: str, base=None) -> list:
    return guard.pytest_style_errors_from_files(
        [(path, head)], lint_base=None if base is None else {path: base})


def at(found: list, address: str, line: int) -> list:
    return [f for f in found if f.startswith(f"{address}: строка {line}:")]


# ------------------------------------------------------------------ AC-1


def test_ac1_added_and_changed_functions_found(inputs):
    """Добавленный метод с паузой, изменённая функция с циклом до срока и добавленная функция с чтением `targets.yaml` от `__file__` — по находке.

    Файл класса: в базе — метод без нарушений, голова добавляет метод с
    `time.sleep(<n>)` — находка `путь::Класс::метод` со строкой паузы. Файл
    функций: функция базы переписана циклом `while time.monotonic() <
    deadline`, добавлена функция, читающая `Path(__file__)…/"targets.yaml"`, —
    находки `путь::функция` со строкой цикла и строкой чтения. Текст каждой
    находки — строка вывода `guard.lint_errors_from_files` на голове, других
    находок по этим файлам нет.

    Ловит мутацию: гейт сравнивает с базой весь файл и, видя в нём
    неизменённый метод, молчит о добавленном; изменённая функция считается
    неизменённой по совпадению имени без сравнения узла — цикл до срока не
    найден; правило чтения живых файлов не подключено.
    """
    cls = f"Zk{inputs.word().capitalize()}Test"
    kept, added = inputs.word(), inputs.word()
    p1 = inputs.path()
    base1 = (HEADER + f"class {cls}:\n    def test_{kept}(self):\n"
             f"        assert {inputs.pause()} > 0\n")
    head1 = base1 + (f"\n    def test_{added}(self):\n"
                     f"        time.sleep({inputs.pause()})\n")
    changed, reader = inputs.word(), inputs.word()
    p2 = inputs.path()
    base2 = HEADER + f"def test_{changed}():\n    value = 1\n    assert value\n"
    head2 = (HEADER + f"def test_{changed}():\n"
             f"    deadline = time.monotonic() + {inputs.pause()}\n"
             f"    while time.monotonic() < deadline:\n        pass\n\n\n"
             f"def test_{reader}():\n"
             f"    text = (Path(__file__).parent.parent / \"targets.yaml\")"
             f".read_text()\n    assert text\n")
    found = form_findings([(p1, base1, head1), (p2, base2, head2)])
    cases = [(p1, head1, f"{p1}::{cls}::test_{added}", line_of(head1, "time.sleep(")),
             (p2, head2, f"{p2}::test_{changed}", line_of(head2, "while ")),
             (p2, head2, f"{p2}::test_{reader}", line_of(head2, "targets.yaml"))]
    for path, head, address, line in cases:
        hits = at(found, address, line)
        assert len(hits) == 1, inputs.note(f"{address}, строка {line}: {found}")
        assert hits[0] in lint_of(path, head), inputs.note(
            f"{hits[0]} — не текст guard: {lint_of(path, head)}")
    assert len(found) == len(cases), inputs.note(f"лишние находки: {found}")


def test_ac1_unchanged_shifted_and_renamed_functions_pass(inputs):
    """Неизменённая функция с паузой в изменённом файле, функция, сдвинутая добавленным кодом, и функции переименованного файла — находок нет.

    Три тройки: (1) функция с `time.sleep` есть в базе и в голове, голова
    добавляет ниже чистую функцию; (2) голова вставляет чистую функцию НАД
    той же функцией с паузой — её номер строки меняется; (3) переименованный
    файл: путь головы новый, база — текст по старому пути, функции с паузой и
    чтением `targets.yaml` не изменены, добавлена чистая функция.

    Ловит мутацию: проверяется весь изменённый файл, а не изменённые
    функции; функции сравниваются с базой с номерами строк (`ast.dump` с
    `include_attributes=True` или сравнение по строкам) — сдвинутая функция
    считается изменённой.
    """
    triples = []
    for shift in (False, True):
        slow, clean = inputs.word(), inputs.word()
        slow_def = f"def test_{slow}():\n    time.sleep({inputs.pause()})\n"
        clean_def = f"def test_{clean}():\n    assert {inputs.pause()} > 0\n"
        base = HEADER + slow_def
        head = (HEADER + clean_def + "\n\n" + slow_def if shift
                else base + "\n\n" + clean_def)
        triples.append((inputs.path(), base, head))
    slow, reader, clean = inputs.word(), inputs.word(), inputs.word()
    base = (HEADER + f"def test_{slow}():\n    time.sleep({inputs.pause()})\n\n\n"
            f"def test_{reader}():\n"
            f"    return (Path(__file__).parent / \"targets.yaml\").read_text()\n")
    head = base + f"\n\ndef test_{clean}():\n    assert {inputs.pause()} > 0\n"
    triples.append((inputs.path(), base, head))
    found = form_findings(triples)
    assert found == [], inputs.note(f"находки неизменённых функций: {found}")


def test_ac1_new_file_and_copy_check_all_functions(inputs):
    """У нового файла и у копии (база `None`) проверяются все функции.

    Новый файл: две функции с паузой и функция с циклом до срока — по
    находке на каждую. Копия существующего текста под новым путём с
    функцией с паузой — находка у неё.

    Ловит мутацию: файл без базы пропускается целиком либо `None` базы
    трактуется как «база равна голове» — нарушения новых файлов не видны.
    """
    names = [inputs.word() for _ in range(3)]
    path = inputs.path()
    head = (HEADER
            + f"def test_{names[0]}():\n    time.sleep({inputs.pause()})\n\n\n"
            + f"def test_{names[1]}():\n    time.sleep({inputs.pause()})\n\n\n"
            + f"def test_{names[2]}():\n"
              f"    deadline = time.monotonic() + {inputs.pause()}\n"
              f"    while time.monotonic() < deadline:\n        pass\n")
    copied_name = inputs.word()
    copy_path = inputs.path()
    copied = HEADER + f"def test_{copied_name}():\n    time.sleep({inputs.pause()})\n"
    found = form_findings([(path, None, head), (copy_path, None, copied)])
    expected = lint_of(path, head) + lint_of(copy_path, copied)
    assert Counter(found) == Counter(expected), inputs.note(found)
    for name in names:
        assert any(f.startswith(f"{path}::test_{name}: ") for f in found), \
            inputs.note(f"{name}: {found}")
    assert any(f.startswith(f"{copy_path}::test_{copied_name}: ")
               for f in found), inputs.note(found)


def test_ac1_sandbox_module_exempt_only_at_its_path(inputs):
    """`tests/sandbox.py` с добавленной паузой — находок правила ожидания нет; тот же текст под другим именем `tests/` и в `tests/<подкаталог>/sandbox.py` — находка.

    Голова добавляет к модулю помощников функцию с `time.sleep(<n>)`. Тот же
    дифф (та же база, та же голова) подаётся под тремя путями.

    Ловит мутацию: `tests/sandbox.py` не исключён — пауза помощника даёт
    отказ; исключение сделано по имени файла `sandbox.py` без каталога —
    файл `tests/<подкаталог>/sandbox.py` проходит непроверенным; исключение
    по префиксу каталога снимает правило с любого файла `tests/`.
    """
    helper, waiter = inputs.word(), inputs.word()
    base = HEADER + f"def {helper}():\n    return {inputs.pause()}\n"
    head = base + f"\n\ndef wait_{waiter}():\n    time.sleep({inputs.pause()})\n"
    line = line_of(head, "time.sleep(")
    found = form_findings([(SANDBOX, base, head)])
    assert not [f for f in found if f in lint_of(SANDBOX, head, base)], \
        inputs.note(f"правило ожидания у {SANDBOX}: {found}")
    for other in (f"tests/{inputs.word()}_helpers.py",
                  f"tests/{inputs.word()}/sandbox.py"):
        found = form_findings([(other, base, head)])
        assert at(found, f"{other}::wait_{waiter}", line), \
            inputs.note(f"{other}: {found}")


def test_ac1_unparsable_head_is_finding(inputs):
    """Голова с синтаксической ошибкой — находка «файл не разбирается» с путём и текстом исключения разбора.

    Голова — функция с незакрытой скобкой; текст исключения берётся из
    `ast.parse` той же головы в самом тесте.

    Ловит мутацию: неразбираемый файл молча пропускается, как в функциях
    guard (они полагаются на сухой сбор); находка без текста ошибки разбора
    — разработчику не видно, что чинить.
    """
    path = inputs.path()
    head = HEADER + f"def test_{inputs.word()}(:\n    pass\n"
    with pytest.raises(SyntaxError) as caught:
        ast.parse(head)
    message = caught.value.msg
    found = form_findings([(path, HEADER, head)])
    hits = [f for f in found if path in f and "не разбирается" in f
            and message in f]
    assert hits, inputs.note(f"нет находки «{message}» у {path}: {found}")


def test_ac1_unparsable_base_checks_all_head_functions(inputs):
    """База с синтаксической ошибкой — базы нет, функция головы с паузой даёт находку.

    База — тот же текст функции с паузой, испорченный лишней скобкой в
    другой функции; голова разбирается.

    Ловит мутацию: неразбираемая база трактуется как «файл не изменён»
    либо сбой — у головы не проверяется ни одна функция или гейт падает
    исключением.
    """
    slow = inputs.word()
    slow_def = f"def test_{slow}():\n    time.sleep({inputs.pause()})\n"
    base = HEADER + slow_def + f"\n\ndef test_{inputs.word()}(:\n    pass\n"
    head = HEADER + slow_def
    path = inputs.path()
    found = form_findings([(path, base, head)])
    assert at(found, f"{path}::test_{slow}", line_of(head, "time.sleep(")), \
        inputs.note(found)


# ------------------------------------------------------------------ AC-2


def test_ac2_style_violations_of_changed_functions(inputs):
    """Добавленная фикстура с утверждением, добавленный `request.getfixturevalue(` и изменённая функция со скрытым пропуском — находки стиля; неизменённая фикстура с утверждением — нет.

    База: фикстура с `assert` (остаётся неизменной) и тест без нарушений.
    Голова: тот же тест переписан вызовом `pytest.xfail(` в теле, добавлены
    фикстура с `assert` и тест с `request.getfixturevalue(`. Каждая находка —
    строка вывода `guard.pytest_style_errors_from_files` на голове с адресом
    функции и строкой нарушения.

    Ловит мутацию: стиль проверяется только у новых файлов (изменённый
    файл со своей базой не проверяется); база не передаётся в
    `lint_base` — неизменённая фикстура с утверждением даёт находку.
    """
    old_fx, new_fx = f"fx_{inputs.word()}", f"fx_{inputs.word()}"
    skipped, asking = inputs.word(), inputs.word()
    old_fixture = (f"@pytest.fixture\ndef {old_fx}():\n    value = "
                   f"{inputs.pause()}\n    assert value\n    return value\n")
    base = (HEADER + old_fixture
            + f"\n\ndef test_{skipped}({old_fx}):\n    assert {old_fx}\n")
    head = (HEADER + old_fixture
            + f"\n\ndef test_{skipped}({old_fx}):\n"
              f"    pytest.xfail(\"причина {inputs.word()}\")\n"
            + f"\n\n@pytest.fixture\ndef {new_fx}():\n"
              f"    value = {inputs.pause()}\n    assert value > 0\n"
              f"    return value\n"
            + f"\n\ndef test_{asking}(request):\n"
              f"    assert request.getfixturevalue(\"{new_fx}\")\n")
    path = inputs.path()
    found = form_findings([(path, base, head)])
    style = style_of(path, head)
    cases = [(f"{path}::{new_fx}", line_of(head, "assert value > 0")),
             (f"{path}::test_{asking}", line_of(head, "request.getfixturevalue(")),
             (f"{path}::test_{skipped}", line_of(head, "pytest.xfail("))]
    for address, line in cases:
        hits = at(found, address, line)
        assert hits and all(h in style for h in hits), \
            inputs.note(f"{address}, строка {line}: {found}")
    assert not [f for f in found if f.startswith(f"{path}::{old_fx}:")], \
        inputs.note(f"неизменённая фикстура: {found}")


def test_ac2_mixed_styles_only_when_head_introduces(inputs):
    """Смешение стилей, внесённое головой, — находка с именем файла; смешение, бывшее в базе, при добавлении функции в стиле файла — нет.

    Файл 1: база — тест-функции модуля, голова добавляет класс с тестовым
    методом. Файл 2: база уже смешивает (функция и класс), голова добавляет
    ещё одну тест-функцию модуля.

    Ловит мутацию: смешение проверяется без базы — файл, смешанный до
    задачи, даёт отказ за любую правку; смешение не проверяется вовсе.
    """
    def fn(name):
        return f"def test_{name}():\n    assert {inputs.pause()} > 0\n"

    def cls(name):
        return (f"class Test{name.capitalize()}:\n    def test_{inputs.word()}"
                f"(self):\n        assert {inputs.pause()} > 0\n")

    p1, p2 = inputs.path(), inputs.path()
    base1 = HEADER + fn(inputs.word())
    head1 = base1 + "\n\n" + cls(inputs.word())
    base2 = HEADER + fn(inputs.word()) + "\n\n" + cls(inputs.word())
    head2 = base2 + "\n\n" + fn(inputs.word())
    found = form_findings([(p1, base1, head1), (p2, base2, head2)])
    mixed = [e for e in style_of(p1, head1) if e.startswith(f"{p1}: ")]
    assert mixed and all(m in found for m in mixed), inputs.note(found)
    assert not [f for f in found if f.startswith(f"{p2}")], inputs.note(found)


def test_ac2_sandbox_module_keeps_style_rule(inputs):
    """Добавленная в `tests/sandbox.py` фикстура с утверждением и паузой — находка стиля есть, находки ожидания по часам нет.

    Ловит мутацию: гейт пропускает `tests/sandbox.py` целиком — нарушение
    стиля помощника проходит; исключение песочницы снято и с правила
    ожидания — пауза помощника даёт находку.
    """
    name = f"fx_{inputs.word()}"
    base = HEADER + f"def {inputs.word()}():\n    return {inputs.pause()}\n"
    head = base + (f"\n\n@pytest.fixture\ndef {name}():\n"
                   f"    time.sleep({inputs.pause()})\n"
                   f"    value = {inputs.pause()}\n    assert value > 0\n"
                   f"    return value\n")
    found = form_findings([(SANDBOX, base, head)])
    style = at(style_of(SANDBOX, head, base), f"{SANDBOX}::{name}",
               line_of(head, "assert value > 0"))
    assert style and all(s in found for s in style), inputs.note(found)
    lint = lint_of(SANDBOX, head, base)
    assert lint, inputs.note("образец обязан нарушать правило ожидания")
    assert not [f for f in found if f in lint], inputs.note(found)


# ------------------------------------------------------------------ AC-3

TEMPLATES = (
    "def {n}():\n    assert {k} > 0\n",
    "def {n}():\n    time.sleep({k})\n",
    "def {n}():\n    deadline = time.monotonic() + {k}\n"
    "    while time.monotonic() < deadline:\n        pass\n",
    "def {n}():\n    return (Path(__file__).parent / \"roles.yaml\").read_text()\n",
    "@pytest.fixture\ndef {n}():\n    value = {k}\n    assert value\n    return value\n",
    "def {n}(request):\n    return request.getfixturevalue(\"tmp_path\")\n",
    "def {n}():\n    pytest.xfail(\"причина {k}\")\n",
    "class Test{N}:\n    def test_m(self):\n        time.sleep({k})\n",
)


def random_file(inputs: Inputs) -> tuple:
    """(база или `None`, голова): функции из `TEMPLATES`; голова оставляет,
    переписывает, удаляет и сдвигает функции базы и добавляет свои; база
    иногда не разбирается."""
    rng = inputs.rng

    def item():
        name = inputs.word()
        return [f"test_{name}", rng.randrange(len(TEMPLATES)), rng.randint(1, 9)]

    def render(items):
        return HEADER + "\n\n".join(
            TEMPLATES[t].format(n=n, N=n.capitalize(), k=k) for n, t, k in items)

    base_items = [item() for _ in range(rng.randint(1, 5))]
    head_items = []
    for name, template, k in base_items:
        roll = rng.random()
        if roll < 0.55:
            head_items.append([name, template, k])
        elif roll < 0.85:
            head_items.append([name, rng.randrange(len(TEMPLATES)), k + 1])
    for _ in range(rng.randint(0, 3)):
        head_items.insert(rng.randint(0, len(head_items)), item())
    if not head_items:
        head_items.append(item())
    roll = rng.random()
    base = (None if roll < 0.25
            else render(base_items) + "\ndef broken(:\n" if roll < 0.35
            else render(base_items))
    return base, render(head_items)


def test_ac3_live_files_list_is_test_lint_own(inputs):
    """Имя, добавленное подменой в `test_lint.LIVE_FILES`, даёт находку у функции, читающей этот файл от `__file__`; без подмены находки нет.

    Ловит мутацию: в модуле гейта формы своя копия перечня живых файлов
    или своя копия правила — подмена перечня `test_lint` гейт не меняет.
    """
    live = f"zq{inputs.word()}.yaml"
    name = inputs.word()
    path = inputs.path()
    head = (HEADER + f"def test_{name}():\n"
            f"    return (Path(__file__).parent / \"{live}\").read_text()\n")
    assert form_findings([(path, None, head)]) == [], inputs.note(live)
    with mock.patch.object(test_lint, "LIVE_FILES",
                           tuple(test_lint.LIVE_FILES) + (live,)):
        found = form_findings([(path, None, head)])
    assert at(found, f"{path}::test_{name}", line_of(head, live)), \
        inputs.note(f"{live}: {found}")


def test_ac3_style_rule_is_guard_own(inputs):
    """Подмена `guard.pytest_style_errors_from_files` пустым списком снимает все находки стиля, находки ожидания по часам и живых файлов остаются.

    Набор троек от зерна с нарушениями обоих правил; с подменой вывод гейта
    формы как мультимножество равен выводу `guard.lint_errors_from_files` с
    базой в `lint_base`.

    Ловит мутацию: копия правил стиля в модуле гейта формы — подмена guard
    находки стиля не снимает; подмена снимает и находки ожидания (правила
    ожидания идут через ту же точку).
    """
    triples = []
    while True:
        path = inputs.path()
        base, head = random_file(inputs)
        triples.append((path, base, head))
        lint = [e for p, b, h in triples for e in lint_of(p, h, b)]
        style = [e for p, b, h in triples for e in style_of(p, h, b)]
        if lint and style and len(triples) >= 3:
            break
    with mock.patch.object(guard, "pytest_style_errors_from_files",
                           lambda *args, **kwargs: []):
        found = form_findings(triples)
    assert Counter(found) == Counter(lint), inputs.note(
        f"с подменой стиля: {found}\nожидалось: {lint}\nтройки: {triples}")


def test_ac3_findings_equal_guard_output_as_multisets(inputs):
    """Без подмен находки гейта формы на наборе троек от зерна совпадают как мультимножества с выводом обеих функций guard с базой в `lint_base`.

    Несколько раундов: в каждом 3–7 троек с базой `None`, разбираемой и
    неразбираемой базой; путей `tests/sandbox.py` и неразбираемых голов в
    наборе нет.

    Ловит мутацию: находка потеряна (одно из правил не вызвано у файла с
    базой или без неё) или задвоена (правило вызвано дважды, файл подан
    в оба вызова и списки сложены с повтором); база подана не своему файлу.
    """
    for round_no in range(4):
        triples = []
        for _ in range(inputs.rng.randint(3, 7)):
            base, head = random_file(inputs)
            triples.append((inputs.path(), base, head))
        expected = Counter(
            e for p, b, h in triples
            for e in lint_of(p, h, b) + style_of(p, h, b))
        found = Counter(form_findings(triples))
        assert found == expected, inputs.note(
            f"раунд {round_no}: лишние {found - expected}, потеряны "
            f"{expected - found}\nтройки: {triples}")


# ------------------------------------------------------------------ AC-7


def test_ac7_form_actions_are_module_constants_in_refusal_classes():
    """Обе константы действий модуля гейта формы — записи перечня классов: отказ по форме — «чинит роль», сбой git — «чинит Оператор».

    Константы ищутся среди строковых значений модуля `test_form` по тексту
    действий требований 4 и 5.

    Ловит мутацию: литерал перечня разошёлся с константой модуля (лишний
    пробел, другое тире) — действие формы не найдено в перечне и считается
    «чинит Оператор», `auto` останавливается вместо шага разработчика;
    запись сбоя git пропущена в перечне или отнесена к «чинит роль».
    """
    from orchestrator.advance_gates import test_form
    values = {v for v in vars(test_form).values() if isinstance(v, str)}
    for action, kind in ((FORM_ACTION, refusal_classes.ROLE_FIXES),
                         (FORM_GIT_ACTION, refusal_classes.OPERATOR_FIXES)):
        assert action in values, f"константы «{action}» нет в модуле гейта"
        assert refusal_classes.REFUSAL_CLASSES.get(action) == kind, \
            f"«{action}»: {refusal_classes.REFUSAL_CLASSES.get(action)}"
        assert refusal_classes.refusal_class(action) == kind
