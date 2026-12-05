"""Сверка ссылок «Чем покрыто после» матрицы неослабления с деревом кодовой ветки и с мандатом ослабления того же файла ответа: `mandate.coverage_refusals` и `mandate.coverage_warning` (AC-1…AC-7, AC-10).

Группа: долгоживущий
Красен до реализации: функций `mandate.coverage_refusals` и `mandate.coverage_warning` в `orchestrator/advance_gates/mandate.py` ещё нет — первая проверка каждого теста «функция есть» падает утверждением.

Малые тесты чистых функций: входы — литералы (текст ответа строкой,
`files` — список путей, `read` — `dict.get` словаря «путь → текст»,
профиль — литерал `project_profile.Profile`); без git, без базы пульта,
без записи проекта. Текст ответа несёт матрицу из пяти канонических
столбцов, проходящую форму `mandate.matrix_refusals`: каждый элемент
мандата назван в «Что меняется», у ячейки без ссылки «Решение» — «ок при
условии: <замена>», при мандате ослабления — строка независимой проверки.
"""
import pytest

from orchestrator import project_profile
from orchestrator.advance_gates import mandate

WEAK = "Ослабление тестов разрешено:"
BY_ID = "Ослабление теста по идентификатору разрешено:"
ZONES = "Расширение зон разрешено:"
CONDITIONAL = "ок при условии: замена фикстуры сценария"

HEADERS = ("Что меняется", "Какое свойство сейчас держит",
           "Остаётся ли свойство после изменения", "Чем покрыто после",
           "Решение")

# Класс `K` с тестом `test_m` (строки 2–3), функция модуля `test_f`
# (строки 6–7) и функция `helper` без префикса `test_` (строки 10–11).
TEST_A = """class K:
    def test_m(self):
        assert True


def test_f():
    assert True


def helper():
    return 1
"""

# Модуль без тестовых функций.
NO_TESTS = """def helper():
    return 1
"""

# Ровно 10 строк; тестовая функция занимает строки 8–10.
TEN_LINES = '''"""Модуль."""
import os

X = os.sep



def test_z():
    x = 1
    assert x
'''

WEB = project_profile.Profile(
    command=("npx", "vitest", "run"), long_lived_dir="src",
    long_lived_name="<name>.<id>.test.ts", weakening_scope=("src/**",),
    mutation_claim_scope=("src/**",), report="pult-vitest", workdir="web",
    component="web")

API = project_profile.Profile(
    command=("npx", "vitest", "run"), long_lived_dir="api",
    long_lived_name="<name>.<id>.test.ts", weakening_scope=("api/**",),
    mutation_claim_scope=("api/**",), report="pult-vitest", workdir="api",
    component="api")


def answer(*rows, mandates=()) -> str:
    """Файл ответа: строки мандатов `mandates`, строка независимой
    проверки и матрица; строка данных — ячейка «Чем покрыто после» либо
    пара (ячейка, «Решение»); «Решение» по умолчанию — «ок». Элементы
    мандатов названы в «Что меняется» каждой строки (идентификатор — между
    обратными кавычками)."""
    named = []
    for line in mandates:
        if line.startswith(BY_ID):
            named.append(f"`{line[len(BY_ID):].strip()}`")
        else:
            named.extend(e.strip() for e in line.split(":", 1)[1].split(",")
                         if e.strip())
    changed = ", ".join(named) or "фикстура сценария"
    table = ["| " + " | ".join(HEADERS) + " |",
             "|" + "---|" * len(HEADERS)]
    for row in rows:
        cell, decision = row if isinstance(row, tuple) else (row, "ок")
        table.append("| " + " | ".join(
            (changed, "фикстура сценария", "да", cell, decision)) + " |")
    return ("Ответ Оператора.\n\n" + "".join(f"{m}\n" for m in mandates)
            + "\nНезависимая проверка: годно\n\n"
            + "## Матрица неослабления\n\n" + "\n".join(table) + "\n")


def refused(reasons: list, row: int, *parts: str) -> bool:
    """Среди причин есть строка с номером `строка данных <row>` и всеми
    `parts`."""
    return any(f"строка данных {row}" in r and all(p in r for p in parts)
               for r in reasons)


# AC-1 -----------------------------------------------------------------------

def test_ac1_missing_file_refused_with_row_number_artel():
    """Две строки данных: файл первой есть в дереве (путь с заглавными буквами), файла второй нет — ровно одна причина, о второй строке.

    Строка 1 покрыта `tests/Test_A.py` (файл с тестом есть в `files` и
    `read`), строка 2 — `tests/test_b.py`, которого в `files` нет.
    Результат — одна причина, начинается с «строка данных 2», называет
    путь и «файла нет в кодовой ветке задачи».

    Ловит мутацию: файлы не сверяются (причин нет); номер строки
    считается от заголовка таблицы или с нуля (причина о «строка данных 3»
    или «1»); путь сверяется в нижнем регистре — `tests/test_a.py` не
    найден в `files`, строка 1 ложно отказана, причин две.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    files = {"tests/Test_A.py": TEST_A}
    reasons = mandate.coverage_refusals(
        answer("tests/Test_A.py", "tests/test_b.py"), list(files), files.get)
    assert len(reasons) == 1, reasons
    assert reasons[0].startswith("строка данных 2"), reasons
    assert "tests/test_b.py" in reasons[0], reasons
    assert "файла нет в кодовой ветке задачи" in reasons[0], reasons


def test_ac1_file_without_tests_refused():
    """Ячейка `tests/sandbox.py`: файл есть в дереве, но тестовых функций в нём нет — причина «в файле нет тестов».

    Ловит мутацию: файл без тестов признан покрытием по одному факту
    наличия в дереве — причин нет.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    files = {"tests/sandbox.py": NO_TESTS}
    reasons = mandate.coverage_refusals(
        answer("tests/sandbox.py"), list(files), files.get)
    assert refused(reasons, 1, "tests/sandbox.py", "в файле нет тестов"), \
        reasons


def test_ac1_every_reference_in_cell_checked():
    """Ячейка с двумя ссылками: первая на файл с тестом, второй файла нет — причина называет вторую.

    Ловит мутацию: проверяется только первая ссылка ячейки (первое
    совпадение регулярного выражения) — причин нет.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    files = {"tests/test_a.py": TEST_A}
    reasons = mandate.coverage_refusals(
        answer("`tests/test_a.py`, `tests/test_b.py`"), list(files),
        files.get)
    assert refused(reasons, 1, "tests/test_b.py",
                   "файла нет в кодовой ветке задачи"), reasons


# AC-2 -----------------------------------------------------------------------

@pytest.mark.parametrize("cell", [
    "tests/test_a.py::K::test_m",
    "tests/test_a.py::K",
    "tests/test_a.py::test_f",
    "tests/test_a.py::test_f[вариант]",
    "см. `tests/test_a.py::test_f`.",
])
def test_ac2_existing_name_accepted(cell):
    """Имя теста, класс с тестами, вариант `parametrize` и имя с точкой после хвоста — причин нет.

    Ловит мутацию: класс как префикс имени тестов не признаётся
    (`::K` отказан); вариант в квадратных скобках не отбрасывается
    (`test_f[вариант]` отказан); знак после хвоста (точка, обратная
    кавычка) вошёл в имя (`test_f\\`.` не найден, отказ).
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    files = {"tests/test_a.py": TEST_A}
    assert mandate.coverage_refusals(answer(cell), list(files),
                                     files.get) == []


@pytest.mark.parametrize("cell", [
    "tests/test_a.py::K::test_z",
    "tests/test_a.py::test_fx",
    # Начало имени существующего `K::test_m` — без границы `::`.
    "tests/test_a.py::K::test",
    # Функция без префикса `test_` — не тестовая функция.
    "tests/test_a.py::helper",
])
def test_ac2_missing_name_refused(cell):
    """Имя, которого среди тестовых функций файла нет, — причина «в файле нет теста».

    Ловит мутацию: имя не проверяется (причин нет); имена сравниваются
    началом строки без границы `::` — `K::test` признан по `K::test_m`;
    любая функция файла считается тестом — `helper` принят.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    files = {"tests/test_a.py": TEST_A}
    reasons = mandate.coverage_refusals(answer(cell), list(files), files.get)
    assert refused(reasons, 1, "в файле нет теста"), reasons


# AC-3 -----------------------------------------------------------------------

@pytest.mark.parametrize("line, accepted", [
    (10, True),   # последняя строка файла и тестовой функции
    (11, False),  # на одну за концом файла
    (0, False),   # строк с номером 0 нет
])
def test_ac3_line_reference_bounds(line, accepted):
    """Ссылка `:N` на файл из 10 строк с тестовой функцией в строках 8–10: `:10` принята, `:11` и `:0` — «в файле 10 строк».

    Ловит мутацию: строка не проверяется (`:11` принят); ошибка на
    единицу — `<` вместо `≤` (`:10` отказан); `:0` принят.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    assert len(TEN_LINES.splitlines()) == 10
    files = {"tests/test_l.py": TEN_LINES}
    reasons = mandate.coverage_refusals(
        answer(f"tests/test_l.py:{line}"), list(files), files.get)
    if accepted:
        assert reasons == []
    else:
        assert refused(reasons, 1, "в файле 10 строк"), reasons


# AC-4 -----------------------------------------------------------------------

IN_WEAKENED = "входит в ослабляемые"


@pytest.mark.parametrize("mandates, cell, expected, absent", [
    # Мандат на файл целиком покрывает его функции.
    ([f"{WEAK} tests/test_a.py"], "tests/test_a.py::K::test_m",
     "входит в ослабляемые этим мандатом (элемент «tests/test_a.py»)", None),
    # Тот же тест.
    ([f"{WEAK} tests/test_a.py::K::test_m"], "tests/test_a.py::K::test_m",
     IN_WEAKENED, None),
    # Граница имён — только `::`: `test_mm` не внутри `test_m`.
    ([f"{WEAK} tests/test_a.py::K::test_m"], "tests/test_a.py::K::test_mm",
     None, IN_WEAKENED),
    ([f"{WEAK} tests/test_a.py::K::test_m"], "tests/test_a.py::test_f",
     None, None),
    # Мандат на класс покрывает его тесты.
    ([f"{WEAK} tests/test_a.py::K"], "tests/test_a.py::K::test_m",
     IN_WEAKENED, None),
    # Строка внутри ослабляемой функции (`test_m` — строки 2–3).
    ([f"{WEAK} tests/test_a.py::K::test_m"], "tests/test_a.py:3",
     IN_WEAKENED, None),
    # Строка внутри другой функции (`test_f` — строки 6–7).
    ([f"{WEAK} tests/test_a.py::K::test_m"], "tests/test_a.py:7",
     None, None),
    # Ссылка — файл с ослабляемым тестом внутри.
    ([f"{WEAK} tests/test_a.py::K::test_m"], "tests/test_a.py",
     "назовите покрывающий тест по имени", None),
    # Ссылка — класс с ослабляемым тестом внутри.
    ([f"{WEAK} tests/test_a.py::K::test_m"], "tests/test_a.py::K",
     IN_WEAKENED, None),
    # Строка вне тестовых функций (`helper` — строка 10).
    ([f"{WEAK} tests/test_a.py::K::test_m"], "tests/test_a.py:10",
     "не внутри теста", None),
    # Второй элемент одной строки мандата.
    ([f"{WEAK} tests/test_c.py::K::test_f, tests/test_a.py::K::test_m"],
     "tests/test_a.py::K::test_m",
     "входит в ослабляемые этим мандатом (элемент "
     "«tests/test_a.py::K::test_m»)", None),
    # Вторая строка мандата.
    ([f"{WEAK} tests/test_c.py::test_f", f"{WEAK} tests/test_a.py::K::test_m"],
     "tests/test_a.py::K::test_m", "«tests/test_a.py::K::test_m»", None),
    # Одноимённый тест другого файла — не тот же тест.
    ([f"{WEAK} tests/test_c.py::K::test_m"], "tests/test_a.py::K::test_m",
     None, None),
    # Другой файл целиком.
    ([f"{WEAK} tests/test_c.py"], "tests/test_a.py::K::test_m", None, None),
    # Элементы мандата зон ослабляемыми не являются.
    ([f"{ZONES} tests/test_a.py"], "tests/test_a.py::K::test_m", None, None),
], ids=["file-mandate", "same-test", "name-boundary", "other-function",
        "class-mandate", "line-in-weakened", "line-in-other",
        "file-ref-with-weakened", "class-ref-with-weakened",
        "line-outside-tests", "second-element", "second-line",
        "same-name-other-file", "other-file", "zones-mandate"])
def test_ac4_reference_in_weakened_refused(mandates, cell, expected, absent):
    """Ссылка «Чем покрыто после» сверяется с элементами всех строк мандата ослабления того же файла.

    Файлы `tests/test_a.py` и `tests/test_c.py` (класс `K` с `test_m`,
    функция `test_f`) есть в `files` и `read`; матрица одна, строки
    мандата разные. `expected` — подстрока причины о строке данных 1,
    `None` при `absent=None` — причин нет; `absent` — подстрока, которой
    среди причин быть не должно.

    Ловит мутацию: ослабляемые не сверяются; частичное пересечение (файл
    или класс с ослабляемым тестом внутри) пропущено; мандат на файл не
    покрывает его функции; граница имён без `::` (`test_mm` отказан как
    ослабляемый); строка `:N` не относится к функции; берётся только
    первый элемент строки мандата или только первая строка мандата; имя
    `W` сравнивается без пути (одноимённый `tests/test_c.py::K::test_m`
    дал бы отказ); элементы мандата зон считаются ослабляемыми.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    files = {"tests/test_a.py": TEST_A, "tests/test_c.py": TEST_A}
    reasons = mandate.coverage_refusals(
        answer(cell, mandates=mandates), list(files), files.get)
    if expected is not None:
        assert refused(reasons, 1, expected), reasons
    elif absent is not None:
        assert not any(absent in r for r in reasons), reasons
    else:
        assert reasons == []


# AC-5 -----------------------------------------------------------------------

def test_ac5_emphasis_stripped_reference_found():
    """Ячейка `_tests/test_gone.py_` при отсутствии файла — «файла нет в кодовой ветке задачи»: выделение снято, ссылка найдена.

    Ловит мутацию: выделение по краям не снимается — путь
    `tests/test_gone.py_` не выделен, вместо «файла нет» — «ссылку на тест
    не удалось выделить» либо путь с подчёркиванием.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    reasons = mandate.coverage_refusals(
        answer("_tests/test_gone.py_"), [], {}.get)
    assert refused(reasons, 1, "файла нет в кодовой ветке задачи"), reasons
    assert not any("не удалось выделить" in r for r in reasons), reasons


@pytest.mark.parametrize("cell", [
    "не покрыто: tests/test_gone.py",
    "— tests/test_gone.py",
    "нет, tests/test_gone.py",
    "ревьюер",
    "AC-7",
    "`test_m`",
])
def test_ac5_cells_without_claimed_coverage_not_checked(cell):
    """Ячейки «не покрыто…», «— …», «нет, …» и текст без пути не проверяются — причин нет.

    «Решение» — «ок при условии: <замена>», матрица проходит форму;
    `tests/test_gone.py` в `files` нет.

    Ловит мутацию: ссылки извлекаются из любой ячейки, а не только из
    признанной `_covered` (путь после «не покрыто», «—», «нет» отказан как
    «файла нет»); имя без пути или «AC-7» считается ссылкой — «не удалось
    выделить».
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    assert mandate.coverage_refusals(answer((cell, CONDITIONAL)), [],
                                     {}.get) == []


# AC-6 -----------------------------------------------------------------------

def test_ac6_unread_tree_skips_existence_but_not_weakened():
    """`files=None`, `read` молчит: существование не проверяется, а ссылка-файл при мандате на весь файл — «входит в ослабляемые».

    Ловит мутацию: при `None` отказ на существование (несуществующий
    `tests/test_x.py` отказан); при `None` пропускается и сверка с
    мандатом; мандат на весь файл даёт «назовите покрывающий тест по
    имени» вместо «входит в ослабляемые» с элементом.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    assert mandate.coverage_refusals(answer("tests/test_x.py"), None,
                                     {}.get) == []
    reasons = mandate.coverage_refusals(
        answer("tests/test_a.py", mandates=[f"{WEAK} tests/test_a.py"]),
        None, {}.get)
    assert refused(reasons, 1, IN_WEAKENED, "«tests/test_a.py»"), reasons
    assert not any("назовите покрывающий тест по имени" in r
                   for r in reasons), reasons


@pytest.mark.parametrize("cell", [
    "tests/test_a.py",
    "tests/test_a.py::K::test_zz",
    "tests/test_a.py:9",
])
def test_ac6_unread_text_skips_name_line_and_tests_checks(cell):
    """Файл есть в дереве, текст не прочитан, мандата ослабления нет (мандат зон) — причин нет.

    Ловит мутацию: при непрочитанном тексте выдаётся «в файле нет
    тестов», «в файле нет теста» или причина по строке вместо пропуска.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    assert mandate.coverage_refusals(
        answer(cell, mandates=[f"{ZONES} lib/kod.py"]),
        ["tests/test_a.py"], {}.get) == []


@pytest.mark.parametrize("element, expected", [
    ("tests/test_a.py::K::test_m", "строку нельзя отнести к тесту"),
    ("tests/test_a.py", IN_WEAKENED),
])
def test_ac6_unread_text_line_reference_against_weakened(element, expected):
    """Текст файла не прочитан, покрытие `tests/test_a.py:9`: при мандате на тест — «строку нельзя отнести к тесту», на весь файл — «входит в ослабляемые».

    Ловит мутацию: ссылка `:N` при непрочитанном тексте и `W` с именем в
    том же файле принимается молча; мандат на весь файл не покрывает
    строку файла.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    reasons = mandate.coverage_refusals(
        answer("tests/test_a.py:9", mandates=[f"{WEAK} {element}"]),
        ["tests/test_a.py"], {}.get)
    assert refused(reasons, 1, expected), reasons


# AC-7 -----------------------------------------------------------------------

WEB_TEXTS = {"src/a.test.ts": "it('другой тест', () => {})\n",
             "src/t_c.py": TEST_A}
WEB_ID = "web:src/a.test.ts::блок > тест"


@pytest.mark.parametrize("cell, files, mandates, others, expected", [
    # Путь `.py` в области профиля, файла нет.
    ("src/t_a.py", [], (), (), "файла нет в кодовой ветке задачи"),
    # Путь `.py` вне области — не ссылка; «Решение» проходит форму.
    (("lib/t_b.py", CONDITIONAL), [], (), (), None),
    # Ячейка признана по `src/t_c.py`; путь вне области в ней — не ссылка.
    ("`src/t_c.py`, `lib/t_b.py`", ["src/t_c.py"], (), (), None),
    # Идентификатор прочего компонента записи.
    ("`api:api/x.test.ts::t`", [], (), (API,),
     "файла нет в кодовой ветке задачи"),
    # Путь идентификатора — от корня репозитория, без `workdir`.
    (f"`{WEB_ID}`", ["src/a.test.ts"], (), (), None),
    (f"`{WEB_ID}`", ["web/src/a.test.ts"], (), (),
     "файла нет в кодовой ветке задачи"),
    # Путь файла области отдельным токеном.
    ("`src/b.test.ts`", [], (), (), "файла нет в кодовой ветке задачи"),
    # Мандат по идентификатору — ослабляемый элемент.
    (f"`{WEB_ID}`", ["src/a.test.ts"], (f"{BY_ID} {WEB_ID}",), (),
     IN_WEAKENED),
    # Строка файла не `.py` при мандате с именем в том же файле.
    ("`src/a.test.ts:5`", ["src/a.test.ts"], (f"{BY_ID} {WEB_ID}",), (),
     "строку нельзя отнести к тесту"),
], ids=["py-in-scope-missing", "py-out-of-scope", "cell-with-out-of-scope",
        "other-component-id", "own-id-root-path", "own-id-workdir-path",
        "file-token-missing", "id-weakened", "line-non-py-weakened"])
def test_ac7_component_profile_references(cell, files, mandates, others,
                                          expected):
    """Профиль компонента `web` (`workdir="web"`, область `src/**`) в границе гейта исходов: пути `.py` области, идентификаторы и пути файлов компонентов сверяются с деревом и мандатом.

    `read` даёт для `src/a.test.ts` текст с другим именем теста, для
    `src/t_c.py` — текст с тестовой функцией. `expected` — подстрока
    причины о строке данных 1, `None` — причин нет.

    Ловит мутацию: путь `.py` профиля не сверяется либо сверяется без
    области (путь вне области внутри признанной ячейки отказан); прочие
    компоненты пропущены (`api:…` принят); путь идентификатора
    пересчитывается через `workdir` (ищется `web/src/a.test.ts` —
    принятый случай отказан, отказной принят); у файла не `.py`
    проверяется имя по тексту (принятый случай отказан «нет теста»); пары
    кавычек ищутся в тексте со снятым выделением (идентификатор с
    пробелами не выделен — «не удалось выделить» вместо «файла нет»);
    элементы мандата по идентификатору не входят в ослабляемые.
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    reasons = mandate.coverage_refusals(
        answer(cell, mandates=mandates), files, WEB_TEXTS.get,
        profile=WEB, outcome_bounds=True, others=others)
    if expected is None:
        assert reasons == []
    else:
        assert refused(reasons, 1, expected), reasons


# AC-10 ----------------------------------------------------------------------

UNCHECKED = "сверка существования тестов матрицы не выполнена"
COVERED_M = answer("tests/test_a.py::K::test_m")


@pytest.mark.parametrize("text, branch, files, texts, expected", [
    # Дерево не прочитано — ветка названа.
    (COVERED_M, "task/x", None, {}, ("task/x",)),
    # Кодовой ветки нет.
    (COVERED_M, "", None, {}, ("кодовой ветки нет",)),
    # Дерево прочитано, текст файла ссылки — нет.
    (COVERED_M, "task/x", ["tests/test_a.py"], {}, ("task/x",)),
    # Всё прочитано — предупреждения нет.
    (COVERED_M, "task/x", ["tests/test_a.py"], {"tests/test_a.py": TEST_A},
     None),
    # Ячейки без признанного покрытия — ссылок нет, предупреждения нет.
    (answer(("не покрыто: tests/test_a.py", CONDITIONAL)), "task/x", None,
     {}, None),
    (answer(("ревьюер", CONDITIONAL)), "task/x", None, {}, None),
], ids=["tree-unread", "no-branch", "text-unread", "all-read",
        "not-covered", "reviewer"])
def test_ac10_warning_when_existence_check_skipped(text, branch, files, texts,
                                                   expected):
    """Предупреждение о пропущенной сверке существования: есть, когда ветки нет, дерево или текст файла ссылки не прочитаны; нет — когда всё прочитано или ссылок нет.

    Ловит мутацию: предупреждение без ссылок в матрице (ячейки не
    признаны); предупреждение при прочитанном дереве и тексте; пустая
    ветка не отличается от непрочитанной; имя ветки не названо;
    непрочитанный текст файла не даёт предупреждения; ссылки считаются по
    ячейкам, которые `_covered` не признаёт.
    """
    assert hasattr(mandate, "coverage_warning"), "функции ещё нет"
    warning = mandate.coverage_warning(text, branch, files, texts.get)
    if expected is None:
        assert warning is None
    else:
        assert warning is not None and UNCHECKED in warning, warning
        assert all(part in warning for part in expected), warning


def test_ac1_line_in_weakened_class_refused():
    """Мандат на класс `K`, покрытие строкой `tests/test_a.py:3` внутри `K::test_m` — причина «входит в ослабляемые» с элементом «tests/test_a.py::K».

    Группа: долгоживущий

    Строка 3 относится к функции `K::test_m`; элемент мандата — класс `K`,
    так что ослабляемость признаётся только сверкой «функция внутри
    элемента», а не равенством имён.

    Ловит мутацию: в `_weakened_reason` проверка `_within(found, name)`
    заменена на `found == name` — функция по строке `K::test_m` не равна
    элементу `K`, причины о строке данных 1 нет, утверждение падает.
    """
    files = {"tests/test_a.py": TEST_A}
    reasons = mandate.coverage_refusals(
        answer("`tests/test_a.py:3`", mandates=[f"{WEAK} tests/test_a.py::K"]),
        ["tests/test_a.py"], files.get)
    assert refused(reasons, 1, "входит в ослабляемые этим мандатом",
                   "«tests/test_a.py::K»"), reasons


def test_ac2_ts_file_reference_with_weakened_id_refused():
    """Профиль `web`, мандат по идентификатору `web:src/a.test.ts::блок > тест`, покрытие файлом `src/a.test.ts` без строки и имени — причина «назовите покрывающий тест по имени».

    Группа: долгоживущий

    Путь не `.py` и без строки отличает ветку `ref.line is None` от ветки
    «строку нельзя отнести к тесту».

    Ловит мутацию: в `_weakened_reason` ветка `ref.line is None` для пути
    не `.py` возвращает `None` — причины о строке данных 1 с «в файле есть
    ослабляемый тест» нет, утверждение падает.
    """
    reasons = mandate.coverage_refusals(
        answer("`src/a.test.ts`", mandates=[f"{BY_ID} {WEB_ID}"]),
        ["src/a.test.ts"], WEB_TEXTS.get, profile=WEB, outcome_bounds=True)
    assert refused(reasons, 1,
                   "в файле есть ослабляемый тест "
                   "«web:src/a.test.ts::блок > тест»",
                   "назовите покрывающий тест по имени"), reasons


def test_ac3_id_reference_in_weakened_whole_file_refused():
    """Профиль `web`, мандат на весь файл `src/a.test.ts`, покрытие идентификатором `web:src/a.test.ts::тест` — причина «входит в ослабляемые» с элементом «src/a.test.ts».

    Группа: долгоживущий

    У ссылки есть имя «тест», у элемента мандата имени нет: мандат на
    файл целиком покрывает любой его тест.

    Ловит мутацию: в `_weakened_reason` условие `if name is None:`
    заменено на `if name is None and ref.name is None:` — сверка доходит
    до `_within(ref.name, None)` и падает `TypeError` (`None + "::"`):
    тест красный исключением вместо списка причин.
    """
    reasons = mandate.coverage_refusals(
        answer("`web:src/a.test.ts::тест`",
               mandates=[f"{WEAK} src/a.test.ts"]),
        ["src/a.test.ts"], WEB_TEXTS.get, profile=WEB, outcome_bounds=True)
    assert refused(reasons, 1, "входит в ослабляемые этим мандатом",
                   "«src/a.test.ts»"), reasons


@pytest.mark.parametrize("cell, expected", [
    # Имени нет среди тестов файла.
    ("`src/t_c.py::test_missing`", "в файле нет теста «test_missing»"),
    # Строки нет: в `TEST_A` 11 строк.
    ("`src/t_c.py:999`", "в файле 11 строк, строки 999 нет"),
], ids=["missing-name", "missing-line"])
def test_ac4_profile_py_reference_tail_checked(cell, expected):
    """Профиль `web` вне границы гейта исходов: ссылка на путь `.py` области с хвостом `::имя` или `:N`, файл есть, а имени или строки в нём нет — причина называет хвост.

    Группа: долгоживущий

    `read` даёт для `src/t_c.py` текст `TEST_A` (11 строк).
    `outcome_bounds=False`: при `True` ссылку со строкой ещё раз выделяет
    правило путей файлов компонента, и половина `:999` мутацию не ловит.

    Ловит мутацию: в `_profile_refs` вызов `_with_tail(raw, m)` заменён на
    ссылку без хвоста — проверяется только наличие файла, причин нет, обе
    половины падают; проверка имени в `_existence_reason` снята — падает
    половина `missing-name`; проверка строки `ref.line > total` снята —
    падает половина `missing-line`.
    """
    assert len(TEST_A.splitlines()) == 11
    reasons = mandate.coverage_refusals(
        answer(cell), ["src/t_c.py"], WEB_TEXTS.get, profile=WEB,
        outcome_bounds=False)
    assert refused(reasons, 1, expected), reasons
