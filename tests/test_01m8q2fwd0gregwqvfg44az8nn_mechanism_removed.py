"""Механизм общей фикстуры снят целиком: ни его имён, ни строк «ADR-0032 п.4» в коде, тестах и скилах, файлы его тестов удалены.

Группа: долгоживущий
Красен до реализации: `tests/sandbox.py` и `scripts/guard.py` ещё несут `shared_readonly`, `SharedStateError`, `SHARED_ADR`, `_SandboxRefs`, поле `statements` у `_StyleViolation` и строки «ADR-0032 п. 4», а три файла тестов механизма лежат в `tests/` (стабом реализации не проверялся — снятие механизма целиком и есть реализация; красный прогон называет ровно эти файлы и строки, тест исключения зелёный).

Поиск — чтением файлов дерева кода (без git): `tests/` целиком,
`scripts/guard.py`, `orchestrator/`, `skills/`, `templates/`. Из поиска
исключён ровно один путь — этот файл (он сам называет искомые имена);
сравнение — полного пути, не маской и не префиксом.
"""
import ast
import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.size("small")

CODE_ROOT = Path(__file__).resolve().parent.parent
OWN_FILE = Path(__file__).resolve()
EXCLUDED = (OWN_FILE,)

SEARCH_ROOTS = ("tests", "scripts/guard.py", "orchestrator", "skills",
                "templates")
MECHANISM_NAMES = ("shared_readonly", "SharedReadonly", "_SharedModuleState",
                   "SharedStateError", "SHARED_ADR", "STYLE_OTHER_SHARED_CALL",
                   "STYLE_BUILD_NOT_LOCAL", "STYLE_SECOND_SHARED",
                   "STYLE_OTHER_SANDBOXES")
RULE_NAMES = ("_SandboxRefs", "_sandbox_class_names", "COMMON_SANDBOX_FIXTURES",
              "SANDBOX_ROOT_CLASSES", "_SharedFixture", "_shared_readonly_calls",
              "_shared_state_violations")
ADR_FORMS = ("ADR-0032 п. 4", "ADR-0032 п.4")
TWO_FILES = ("scripts/guard.py", "tests/sandbox.py")


def all_files():
    for rel in SEARCH_ROOTS:
        base = CODE_ROOT / rel
        if base.is_file():
            yield base.resolve()
        elif base.is_dir():
            for path in sorted(base.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts:
                    yield path.resolve()


def searched_files():
    return [path for path in all_files() if path not in EXCLUDED]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def hits(paths, names):
    found = []
    for path in paths:
        for lineno, line in enumerate(read(path).splitlines(), start=1):
            for name in names:
                if re.search(rf"(?<![A-Za-z0-9_]){re.escape(name)}"
                             rf"(?![A-Za-z0-9_])", line):
                    found.append(f"{path.relative_to(CODE_ROOT)}:{lineno}: "
                                 f"{name}")
    return found


def test_ac5_exclusion_is_exactly_own_file():
    """Перечень исключений поиска — ровно один путь, сам этот файл, и поиск не теряет других файлов.

    Сценарий: перечень исключений сравнивается с полным путём этого файла;
    множество обойдённых файлов без исключённых отличается от полного
    обхода ровно этим путём, а другие файлы задачи в `tests/` (с тем же
    префиксом имени) в поиск входят.

    Ловит мутацию: исключение шире своего файла — остаток механизма в файлах задачи не виден (исключение маской префикса задачи, каталогом `tests/` или подстрокой имени — из поиска выпадают и соседние файлы).
    """
    assert EXCLUDED == (OWN_FILE,)
    everything = set(all_files())
    searched = set(searched_files())
    assert everything - searched == {OWN_FILE}
    prefix = OWN_FILE.name.rsplit("_", 1)[0].rsplit("_", 1)[0] + "_"
    siblings = {p for p in everything
                if p.parent == OWN_FILE.parent and p.name.startswith(prefix)}
    assert siblings - {OWN_FILE} <= searched


def test_ac5_no_mechanism_names_in_code_tests_and_skills():
    """В `tests/`, `scripts/guard.py`, `orchestrator/`, `skills/`, `templates/` нет имён механизма общей фикстуры.

    Сценарий: построчный поиск имён `shared_readonly`, `SharedReadonly`,
    `_SharedModuleState`, `SharedStateError`, `SHARED_ADR`,
    `STYLE_OTHER_SHARED_CALL`, `STYLE_BUILD_NOT_LOCAL`, `STYLE_SECOND_SHARED`,
    `STYLE_OTHER_SANDBOXES` целым словом во всех файлах областей, кроме
    этого файла. Совпадений нет.

    Ловит мутацию: часть кода механизма осталась мёртвой — константа, класс, функция или вызов с этим именем остались в `tests/sandbox.py`, `scripts/guard.py` или тестах.
    """
    found = hits(searched_files(), MECHANISM_NAMES)
    assert found == [], "\n".join(found[:40])


def test_ac5_no_rule_names_in_guard_and_sandbox():
    """В `scripts/guard.py` и `tests/sandbox.py` нет имён правил механизма и поля `statements` у `_StyleViolation`.

    Сценарий: поиск целым словом `_SandboxRefs`, `_sandbox_class_names`,
    `COMMON_SANDBOX_FIXTURES`, `SANDBOX_ROOT_CLASSES`, `_SharedFixture`,
    `_shared_readonly_calls`, `_shared_state_violations` в двух файлах;
    разбор `scripts/guard.py`: у класса `_StyleViolation` нет поля
    `statements`.

    Ловит мутацию: часть кода механизма осталась мёртвой — помощник правил песочниц, разбор общей фикстуры или поле освобождения `statements` остались после снятия правил.
    """
    paths = [CODE_ROOT / rel for rel in TWO_FILES]
    found = hits(paths, RULE_NAMES)
    assert found == [], "\n".join(found)
    tree = ast.parse(read(CODE_ROOT / "scripts/guard.py"))
    fields = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "_StyleViolation":
            for item in node.body:
                if isinstance(item, ast.AnnAssign) and isinstance(
                        item.target, ast.Name):
                    fields.append(item.target.id)
                elif isinstance(item, ast.Assign):
                    fields += [t.id for t in item.targets
                               if isinstance(t, ast.Name)]
    assert "statements" not in fields, fields


def test_ac5_no_adr_0032_item_4_lines():
    """Ни в одной строке `scripts/guard.py` и `tests/sandbox.py` нет «ADR-0032 п. 4» и «ADR-0032 п.4».

    Сценарий: проверяются все строки двух файлов, обе формы записи пункта,
    а не перечень адресов.

    Ловит мутацию: строка ADR-0032 п.4 осталась — в заголовке раздела, строке документации или тексте отказа одного из двух файлов, в любой из двух форм.
    """
    found = []
    for rel in TWO_FILES:
        for lineno, line in enumerate(read(CODE_ROOT / rel).splitlines(),
                                      start=1):
            if any(form in line for form in ADR_FORMS):
                found.append(f"{rel}:{lineno}: {line.strip()}")
    assert found == [], "\n".join(found)


@pytest.mark.parametrize("rel", [
    "tests/test_01m6xhm9qhegdq6fra5y8g12aq_shared_readonly.py",
    "tests/test_01m6y2p1jdcffc88nr1jcrwwh9_construct_failure.py",
    "tests/test_guard_shared_readonly_rules.py",
])
def test_ac5_mechanism_test_files_removed(rel):
    """Файл тестов механизма общей фикстуры отсутствует в дереве кода.

    Ловит мутацию: файл тестов механизма оставлен (удалены не все три) — путь существует, а его тесты падают на импорте снятой фикстуры.
    """
    assert not (CODE_ROOT / rel).exists()
