"""Перечень кода вне функций, проверка и гейт общего файла задачи на настоящем git (AC-2 — AC-6).

Группа: долгоживущий
Красен до реализации: модуля `orchestrator/advance_gates/module_code.py` ещё нет — каждый тест падает на `ImportError` его импорта в теле теста (тесты AC-6 — после перехода, на чтении константы действия и вызове гейта).

Стенд — песочница переходов на настоящем git
(`tests.test_long_lived_transitions._TransitionSandbox`: пульт со
ссылкой документов, bare `origin`, рабочая копия кодовой ветки), как у
`tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py`. База ветки
несёт общий файл `tests/test_shared.py`: помощник, `pytestmark`, функция
задачи на уровне модуля и метод задачи в классе, а также функция и метод
другой задачи. Лок кладёт тест сам: перечень файлов (пустой — общий файл
вне его), перечень функций задачи и, где нужно, перечень кода вне функций
одним коммитом ссылки документов; `tests_locked_sha` — его голова.
Суммы строк перечня кода вне функций считаются здесь независимо от
реализации (`manual_digest`, правило требования 1 SPEC). Движение main —
коммит в главной копии и push в `origin`, подтяжка — merge в рабочей
копии. Значения правок — из `random`; зерно печатается и входит в текст
провала.

Держит связки: «дерево лока — перечень кода вне функций»
(`module_code.module_code_manifest`, AC-2), «лок + голова + база ветки —
находки» (`module_code.module_code_findings`, AC-3, AC-4), «находки и
сбои git — отказ гейта и класс отказа» (`module_code.module_code_gate`,
AC-5), «`fsm.cmd_advance` из `in_dev` — порядок гейтов» (AC-6). Гейт
ёмкости в AC-6 не подменяется закрытым именем (правило долгоживущих
файлов): он настоящий, а потолок `config.REVIEW_SNAPSHOT_DIFF_MAX_BYTES`
опущен до нуля — дойди переход до гейта ёмкости, тот отказал бы своим
действием; отсутствие его записи — знак, что он не вызван.

Провалидировано временным стабом реализации (снят, не закоммичен): все
тесты файла зелёные.
"""
import ast
import contextlib
import hashlib
import random
import shutil
import string
import tempfile
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import config, store, workspace
from orchestrator.advance_gates import acceptance as acceptance_gates
from orchestrator.advance_gates import capacity
from orchestrator.advance_gates import refusal_classes
from scripts import guard
from tests.fixtures import _sandbox
from tests.sandbox import init_bare_origin
from tests.test_git_fixation import PLAN_READY, RealPultGitTest
from tests.test_long_lived_transitions import (SPEC_TEXT, _TransitionSandbox,
                                                plank_source)

pytestmark = pytest.mark.size("medium")

PLANK = "acceptance_tests"
FILES_NAME = "long_lived.sha256.txt"
FUNCS_NAME = "long_lived_functions.sha256.txt"
MODULE_NAME = "long_lived_module_code.sha256.txt"
SHARED = "tests/test_shared.py"
FRESH = "tests/test_fresh_shared.py"
CHANGED = "код вне тестовых функций изменён веткой против базы"
OTHER_BASE = "записана при иной базе"
ADDED = "добавлена веткой вне перечня задачи"
TWICE = "определён дважды"
IMPOSSIBLE = "сверка невозможна"
LOCK_REFUSAL = "лок приёмочных тестов"
# Функция базы ветки и перечисление дерева пульта — цели подмены сбоев git
# (AC-3, AC-5): общий вход git пульта, которым ходят гейты.
DIFF_BASE = "orchestrator.gitcmd.diff_base"
LS_TREE = "orchestrator.gitcmd.ls_tree_files"

SHARED_SOURCE = '''"""Общий файл tests/ базы: помощник, функции задачи и другой задачи."""
import unittest

import pytest

pytestmark = pytest.mark.size("small")


def helper():
    return 1


def test_ac1_first():
    """Функция перечня задачи."""
    assert helper() == 1


def test_other_task():
    """Функция другой задачи — в базе, вне перечня."""
    assert helper() == 1


# комментарий вне функций


class SharedTest(unittest.TestCase):

    def test_ac1_second(self):
        """Метод перечня задачи."""
        self.assertEqual(helper(), 1)

    def test_other_method(self):
        """Метод другой задачи — в базе, вне перечня."""
        self.assertEqual(helper(), 1)
'''

FIRST = f"{SHARED}::test_ac1_first"
SECOND = f"{SHARED}::SharedTest::test_ac1_second"
OTHER = f"{SHARED}::test_other_task"
OTHER_METHOD = f"{SHARED}::SharedTest::test_other_method"

FRESH_SOURCE = '''"""Новый общий файл ветки: помощник и функция автора тестов."""


def fresh_helper():
    return {value}


def test_ac1_fresh():
    """Функция перечня задачи в файле, которого нет в базе."""
    assert fresh_helper() == {value}
'''

OWN_SOURCE = '''"""Фикстура долгоживущего файла задачи.

Группа: долгоживущий
"""


def test_ac1_own():
    """Фикстурная функция.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    assert 1 + 1 == 2
'''


def module_code():
    """Модуль гейта — импорт в теле теста: до реализации его нет, и импорт
    на уровне модуля уронил бы сбор файла."""
    from orchestrator.advance_gates import module_code as found
    return found


def is_test_node(node: ast.AST) -> bool:
    return (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test_"))


def manual_digest(data: bytes) -> str:
    """Сумма кода вне тестовых функций по требованию 1, независимо от
    реализации: из тела модуля и тела каждого класса верхнего уровня
    убраны все `def`/`async def` с именем `test_…`, SHA-256 дампа без
    атрибутов позиций."""
    tree = ast.parse(data)
    tree.body = [node for node in tree.body if not is_test_node(node)]
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            node.body = [sub for sub in node.body if not is_test_node(sub)]
    return hashlib.sha256(
        ast.dump(tree, include_attributes=False).encode("utf-8")).hexdigest()


def render_module_code(lines: dict[str, tuple[str, str | None]]) -> str:
    """Строки перечня требования 2: `<принятая>␣<база или ->␣␣<путь>`."""
    return "".join(f"{accepted} {base or '-'}  {path}\n"
                   for path, (accepted, base) in sorted(lines.items()))


def word(rng: random.Random, size: int = 8) -> str:
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(size))


class ModuleCodeSandbox(_TransitionSandbox):
    """`_TransitionSandbox`, у которого база ветки несёт `SHARED_SOURCE`;
    задача в `in_dev` с планкой из одного разового файла."""

    def setUp(self):
        RealPultGitTest.setUp(self)
        self.seed = random.randrange(1 << 30)
        print(f"зерно: {self.seed}")
        self.rng = random.Random(self.seed)
        origin = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, origin, ignore_errors=True)
        init_bare_origin(origin, self.git)
        self.git("remote", "add", "origin", str(origin))
        (self.root / "tests").mkdir(exist_ok=True)
        (self.root / SHARED).write_text(SHARED_SOURCE, encoding="utf-8")
        self.git("add", "tests")
        self.git("commit", "-q", "-m", "база: общий файл tests/")
        self.git("push", "-q", "origin",
                 f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
        self.branch = self.row()["branch"]
        self.wt, error = workspace.ensure(self.TASK, self.branch)
        if error is not None:
            raise RuntimeError(f"рабочая копия не заведена: {error}")
        self.base_sha = self.wt_git("rev-parse", "HEAD").strip()
        self.artifact_commit(
            {"SPEC.md": SPEC_TEXT.format(task=self.TASK, criteria=self.CRITERIA),
             f"{PLANK}/test_ac1_plank.py": plank_source()},
            "SPEC и планка")
        self.own = f"tests/test_{self.TASK.lower()}_alpha.py"
        self.set_row(state="in_dev")

    def note(self, text: str = "") -> str:
        return f"зерно: {self.seed}; {text}"

    def docs_ref(self) -> str:
        return f"refs/artifacts/{self.TASK}"

    def docs_head(self) -> str:
        return self.git("rev-parse", self.docs_ref()).strip()

    def head(self) -> str:
        return self.wt_git("rev-parse", "HEAD").strip()

    def lock(self, functions: dict[str, str] | None, module_lines: str | None = None,
             files: dict[str, str] | None = None, files_text: str | None = None) -> str:
        """Лок, положенный тестом: перечень файлов (`files`, по умолчанию
        пустой, либо сырой текст `files_text`), перечень функций
        (`functions` — {идентификатор: сумма}; `None` — без файла) и текст
        перечня кода вне функций (`None` — без файла) одним коммитом
        ссылки документов; `tests_locked_sha` — её голова."""
        docs = {f"{PLANK}/{FILES_NAME}": (files_text if files_text is not None
                                          else guard.render_long_lived_manifest(files or {}))}
        if functions is not None:
            docs[f"{PLANK}/{FUNCS_NAME}"] = guard.render_long_lived_functions_manifest(functions)
        if module_lines is not None:
            docs[f"{PLANK}/{MODULE_NAME}"] = module_lines
        self.artifact_commit(docs, "лок, положенный тестом")
        locked = self.docs_head()
        self.set_row(state="in_dev", tests_locked_sha=locked)
        return locked

    def functions_of(self, path: str, text: str, *idents: str) -> dict[str, str]:
        digests, reason = guard.long_lived_function_digests(path, text.encode("utf-8"))
        if digests is None:
            raise RuntimeError(f"фикстура не разбирается: {reason}")
        return {ident: digests[ident] for ident in idents}

    def shared_lock(self, module_lines: str | None = None) -> str:
        """Лок с перечнем функций задачи `FIRST`, `SECOND` общего файла."""
        return self.lock(self.functions_of(SHARED, SHARED_SOURCE, FIRST, SECOND),
                         module_lines)

    def main_commit(self, files: dict[str, str]) -> None:
        """Коммит в main главной копии и push в `origin` — main ушёл вперёд."""
        for rel, text in files.items():
            (self.root / rel).write_text(text, encoding="utf-8")
        self.git("add", "--", *files)
        self.git("commit", "-q", "-m", "main: правка общего файла")
        self.git("push", "-q", "origin",
                 f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")

    def pull_main(self, *strategy: str) -> None:
        """Подтяжка main в кодовую ветку merge-коммитом."""
        self.wt_git("merge", "-q", "--no-edit", *strategy,
                    f"origin/{config.MAIN_BRANCH}")

    def findings(self):
        return module_code().module_code_findings(
            self.TASK, self.row(), config.DEFAULT_TARGET, self.head())

    def gate(self):
        return module_code().module_code_gate(store.db(), self.TASK, self.row())

    def journal_rows(self, action: str) -> list[str]:
        return [row["detail"] or "" for row in store.task_steps(store.db(), self.TASK)
                if row["action"] == action]

    def task_refs(self) -> str:
        """Головы веток задачи и ссылки документов в репозитории пульта."""
        return self.git("for-each-ref", "--format=%(refname) %(objectname)",
                        f"refs/heads/{self.branch}", f"refs/remotes/origin/{self.branch}",
                        self.docs_ref())


@pytest.fixture
def box():
    yield from _sandbox(ModuleCodeSandbox)


def shared_with(old: str, new: str) -> str:
    """`SHARED_SOURCE` с одной заменой (`old == ""` — `new` в конец файла)."""
    if old == "":
        return SHARED_SOURCE + new
    if SHARED_SOURCE.count(old) != 1:
        raise RuntimeError(f"фикстура: «{old}» в SHARED_SOURCE не единственна")
    return SHARED_SOURCE.replace(old, new)


# ---------------------------------------------------------------- AC-2

def test_ac2_manifest_absent_in_lock_tree_is_empty_dict(box):
    """В дереве лока нет перечня кода вне функций — пустой словарь.

    Сценарий: лок с перечнем функций общего файла без файла
    `long_lived_module_code.sha256.txt`; `module_code_manifest` отвечает
    `({}, "")`.

    Ловит мутацию: отсутствие файла в дереве лока читается как сбой
    (None, причина) — гейт отказывает каждой задаче с общим файлом.
    """
    box.shared_lock()
    found = module_code().module_code_manifest(box.TASK, box.row(), config.DEFAULT_TARGET)
    assert found == ({}, ""), box.note(f"{found}")


def test_ac2_manifest_lines_with_base_digest_and_dash(box):
    """Строки с суммой базы и с `-` — словарь пар (сумма, сумма базы или None).

    Сценарий: перечень кода вне функций в дереве лока несёт строку общего
    файла с суммой базы и строку нового файла с `-` (суммы — случайные 64
    знака `[0-9a-f]`); функция чтения отвечает {путь: (сумма, сумма базы)}
    и {путь: (сумма, None)}.

    Ловит мутацию: сумма базы не читается (в паре только принятая
    сумма) или `-` читается как строка, а не `None`.
    """
    hexes = [f"{box.rng.getrandbits(256):064x}" for _ in range(3)]
    lines = {SHARED: (hexes[0], hexes[1]), FRESH: (hexes[2], None)}
    box.shared_lock(render_module_code(lines))
    found = module_code().module_code_manifest(box.TASK, box.row(), config.DEFAULT_TARGET)
    assert found == (lines, ""), box.note(f"{found}")


@pytest.mark.parametrize("case", [
    "одна сумма",
    "сумма базы не из 64 знаков",
    "повтор пути",
])
def test_ac2_malformed_manifest_is_error(box, case):
    """Строка с одной суммой, сумма базы не из 64 знаков, повтор пути — (None, причина).

    Сценарий: перечень кода вне функций в дереве лока испорчен одним из
    трёх способов; функция чтения отвечает `None` с непустой причиной.

    Ловит мутацию: нестрогий разбор — строка иной формы пропускается, а
    повтор пути перезаписывает прежнюю строку (как у прежнего перечня
    файлов, `guard.parse_long_lived_manifest`).
    """
    a, b = (f"{box.rng.getrandbits(256):064x}" for _ in range(2))
    text = {"одна сумма": f"{a}  {SHARED}\n",
            "сумма базы не из 64 знаков": f"{a} {b[:40]}  {SHARED}\n",
            "повтор пути": f"{a} {b}  {SHARED}\n{b} -  {SHARED}\n"}[case]
    box.shared_lock(text)
    found = module_code().module_code_manifest(box.TASK, box.row(), config.DEFAULT_TARGET)
    assert found[0] is None and found[1], box.note(f"{case}: {found}")


def test_ac2_reads_lock_tree_and_role_edit_hits_plank_lock(box):
    """Правка перечня ролью на голове ссылки документов — функция чтения отвечает содержимым лока, переход отклонён локом каталога.

    Сценарий: лок со строкой перечня кода вне функций; затем на голову
    ссылки документов положена другая строка того же пути. Функция
    чтения отвечает строкой лока; `fsm.cmd_advance` из `in_dev`
    оставляет задачу в `in_dev` с прежним отказом лока каталога
    `acceptance_tests/`.

    Ловит мутацию: перечень читается с головы ссылки документов — роль
    задним числом принимает свою правку кода вне функций.
    """
    locked_line = {SHARED: (f"{box.rng.getrandbits(256):064x}", None)}
    box.shared_lock(render_module_code(locked_line))
    box.artifact_commit({f"{PLANK}/{MODULE_NAME}": render_module_code(
        {SHARED: (f"{box.rng.getrandbits(256):064x}", None)})}, "роль правит перечень")
    found = module_code().module_code_manifest(box.TASK, box.row(), config.DEFAULT_TARGET)
    assert found == (locked_line, ""), box.note(f"{found}")
    text = box.advance_in_dev()
    assert box.state() == "in_dev", box.note(text)
    assert LOCK_REFUSAL in text, box.note(text)


# ---------------------------------------------------------------- AC-3

@pytest.mark.parametrize("case, old, new, needle", [
    ("помощник изменён", "def helper():\n    return 1",
     "def helper():\n    return {value}", CHANGED),
    ("новый помощник", "", "\n\ndef helper_{token}():\n    return {value}\n", CHANGED),
    ("skip unittest над классом", "class SharedTest(",
     "@unittest.skip(\"{token}\")\nclass SharedTest(", CHANGED),
    ("skip pytest над классом", "class SharedTest(",
     "@pytest.mark.skip(reason=\"{token}\")\nclass SharedTest(", CHANGED),
    ("pytestmark изменён", "pytest.mark.size(\"small\")",
     "pytest.mark.size(\"medium\")", CHANGED),
    ("pytestmark добавлен", "", "\n\npytestmark = [pytest.mark.{token}]\n", CHANGED),
    ("переприсваивание имени на уровне модуля", "", "\n\ntest_ac1_first = None\n", CHANGED),
    ("переприсваивание имени на уровне класса", "", "\n    test_ac1_second = None\n", CHANGED),
    ("объявление utf-7", "\"\"\"Общий файл",
     "# -*- coding: utf-7 -*-\n# +AAo-helper = None\n\"\"\"Общий файл", "объявление кодировки"),
])
def test_ac3_branch_edit_outside_tests_refused(box, case, old, new, needle):
    """Правка кода вне тестовых функций общего файла — отказ `MODULE_CODE_ACTION` с путём.

    Сценарий: лок с функциями задачи общего файла, перечня кода вне
    функций нет; ветка меняет помощник, добавляет помощник, ставит
    декоратор пропуска unittest или pytest над классом с методом задачи,
    меняет или добавляет `pytestmark`, переприсваивает ниже `def` имя
    функции задачи на уровне модуля или класса, добавляет объявление
    `utf-7` со строкой `# +AAo-<оператор>`. Гейт отвечает отказом
    `MODULE_CODE_ACTION`, деталь называет путь и (`utf-7`) «объявление
    кодировки»; находки `module_code_findings` называют путь.

    Ловит мутацию: новый помощник пропускается; пропуск над классом,
    `pytestmark` или переприсваивание имени проходят; разбор текста
    вместо байтов блоба (код за `+AAo-` не виден, объявление `utf-7`
    принято).
    """
    box.shared_lock()
    box.wt_commit({SHARED: shared_with(old, new.format(
        value=box.rng.randint(2, 999), token=word(box.rng)))})
    refusal = box.gate()
    assert refusal is not None, box.note(f"{case}: гейт пропустил")
    assert refusal.action == module_code().MODULE_CODE_ACTION, box.note(f"{case}: {refusal}")
    assert SHARED in refusal.detail and needle in refusal.detail, box.note(f"{case}: {refusal}")
    found, reason = box.findings()
    assert reason == "" and any(SHARED in f for f in found), box.note(f"{case}: {found} {reason}")


def test_ac3_comment_edit_outside_tests_passes(box):
    """Правка комментария вне функций общего файла — гейт отвечает `None`.

    Сценарий: лок с функциями задачи общего файла; ветка меняет
    комментарий вне функций и добавляет пустые строки.

    Ловит мутацию: сумма от текста файла, а не от дерева без тестовых
    функций — правка комментария даёт ложный отказ.
    """
    box.shared_lock()
    box.wt_commit({SHARED: shared_with("# комментарий вне функций",
                                       f"# комментарий {word(box.rng)}\n\n")})
    assert box.gate() is None, box.note()
    assert box.findings() == ([], ""), box.note()


def test_ac3_main_change_pulled_passes_and_branch_revert_refused(box):
    """Правка помощника из main, подтянутая веткой, проходит; её отмена веткой — отказ.

    Сценарий: лок с функциями задачи общего файла; main меняет помощник,
    ветка подтягивает main — гейт `None` (база ветки — новая голова
    main). Затем ветка возвращает у себя файл к прежней базе — отказ
    `MODULE_CODE_ACTION` с путём.

    Ловит мутацию: сравнение с головой main на момент лока вместо базы
    ветки — ложный отказ после подтяжки и пропуск отмены правки main.
    """
    box.shared_lock()
    box.main_commit({SHARED: shared_with("def helper():\n    return 1",
                                         f"def helper():\n    return {box.rng.randint(2, 999)}")})
    box.pull_main()
    assert box.gate() is None, box.note("после подтяжки main")
    box.wt_commit({SHARED: SHARED_SOURCE})
    refusal = box.gate()
    assert refusal is not None and refusal.action == module_code().MODULE_CODE_ACTION, \
        box.note(f"{refusal}")
    assert SHARED in refusal.detail, box.note(f"{refusal}")


def test_ac3_active_manifest_line_accepts_branch_code(box):
    """Действующая строка перечня (сумма базы равна нынешней базе) с суммой головы — `None`.

    Сценарий: ветка меняет помощник; лок несёт строку `<сумма головы>
    <сумма базы>  tests/test_shared.py`. Гейт `None`, находок нет.

    Ловит мутацию: перечень требования 2 не читается — правка, принятая
    строкой, отклоняется как правка против базы.
    """
    edited = shared_with("def helper():\n    return 1",
                         f"def helper():\n    return {box.rng.randint(2, 999)}")
    box.wt_commit({SHARED: edited})
    box.shared_lock(render_module_code({SHARED: (
        manual_digest(edited.encode("utf-8")), manual_digest(SHARED_SOURCE.encode("utf-8")))}))
    assert box.gate() is None, box.note()
    assert box.findings() == ([], ""), box.note()


def test_ac3_line_recorded_at_previous_base_refused(box):
    """Строка, записанная при прежней базе, не действует после подтяжки main — отказ «записана при иной базе».

    Сценарий: ветка меняет помощник, лок принимает это строкой с суммой
    прежней базы; main добавляет в файл свой помощник, ветка подтягивает
    main и возвращает файл к принятому строкой снимку. Отказ
    `MODULE_CODE_ACTION` с путём и «записана при иной базе».

    Ловит мутацию: строка действует при любой базе — ветка отменяет
    правку main возвратом к принятому снимку без отказа.
    """
    edited = shared_with("def helper():\n    return 1",
                         f"def helper():\n    return {box.rng.randint(2, 999)}")
    box.wt_commit({SHARED: edited})
    box.shared_lock(render_module_code({SHARED: (
        manual_digest(edited.encode("utf-8")), manual_digest(SHARED_SOURCE.encode("utf-8")))}))
    box.main_commit({SHARED: SHARED_SOURCE + f"\n\ndef helper_{word(box.rng)}():\n    return 0\n"})
    box.pull_main()
    box.wt_commit({SHARED: edited})
    refusal = box.gate()
    assert refusal is not None and refusal.action == module_code().MODULE_CODE_ACTION, \
        box.note(f"{refusal}")
    assert SHARED in refusal.detail and OTHER_BASE in refusal.detail, box.note(f"{refusal}")


def test_ac3_file_absent_in_base_needs_dash_line(box):
    """Общий файл, которого нет в базе: без строки перечня — отказ, со строкой `-` и совпадающей суммой — `None`.

    Сценарий: ветка добавляет файл с помощником и функцией задачи (её
    идентификатор — в перечне функций лока, файла нет в перечне файлов).
    Лок без перечня кода вне функций — отказ `MODULE_CODE_ACTION` с
    путём; лок со строкой `<сумма головы> -  <путь>` — `None`.

    Ловит мутацию: файл вне базы проходит без строки перечня (нет базы —
    нечего сравнивать); строка с `-` не читается.
    """
    text = FRESH_SOURCE.format(value=box.rng.randint(2, 999))
    box.wt_commit({FRESH: text})
    functions = box.functions_of(FRESH, text, f"{FRESH}::test_ac1_fresh")
    box.lock(functions)
    refusal = box.gate()
    assert refusal is not None and refusal.action == module_code().MODULE_CODE_ACTION, \
        box.note(f"{refusal}")
    assert FRESH in refusal.detail, box.note(f"{refusal}")
    box.lock(functions, render_module_code({FRESH: (manual_digest(text.encode("utf-8")), None)}))
    assert box.gate() is None, box.note()


def test_ac3_dash_line_stale_after_file_arrives_in_base(box):
    """Строка с `-`, а файл с тем же путём пришёл в базу из main с иным кодом вне функций — отказ «записана при иной базе».

    Сценарий: ветка добавляет новый общий файл, лок принимает его
    строкой с `-`; main добавляет файл с тем же путём и другим
    помощником, ветка подтягивает main, сохраняя свой файл. Отказ
    `MODULE_CODE_ACTION` с путём и «записана при иной базе».

    Ловит мутацию: строка с `-` действует и тогда, когда файл уже есть в
    базе — правка базы файла веткой проходит.
    """
    text = FRESH_SOURCE.format(value=box.rng.randint(2, 499))
    box.wt_commit({FRESH: text})
    box.lock(box.functions_of(FRESH, text, f"{FRESH}::test_ac1_fresh"),
             render_module_code({FRESH: (manual_digest(text.encode("utf-8")), None)}))
    box.main_commit({FRESH: FRESH_SOURCE.format(value=box.rng.randint(500, 999))})
    box.pull_main("-s", "ours")
    refusal = box.gate()
    assert refusal is not None and refusal.action == module_code().MODULE_CODE_ACTION, \
        box.note(f"{refusal}")
    assert FRESH in refusal.detail and OTHER_BASE in refusal.detail, box.note(f"{refusal}")


@pytest.mark.parametrize("case", ["перечня функций нет", "общих файлов нет"])
def test_ac3_no_shared_files_skips_branch_base(box, case):
    """Задача без общих файлов — `None` без обращения к базе ветки.

    Сценарий: лок без перечня функций либо с перечнем функций только
    своего долгоживущего файла (он в перечне файлов); ветка меняет
    помощник общего файла базы. Функция базы `gitcmd.diff_base`
    подменена счётчиком вызовов: гейт `None`, находки `([], "")`, вызовов
    базы нет.

    Ловит мутацию: область — по перечню файлов или по всем файлам
    `tests/` вместо перечня функций (правка помощника чужого файла
    отклоняется); база ветки определяется до проверки области.
    """
    box.wt_commit({box.own: OWN_SOURCE, SHARED: shared_with(
        "def helper():\n    return 1", f"def helper():\n    return {box.rng.randint(2, 999)}")})
    own_digest = hashlib.sha256(OWN_SOURCE.encode("utf-8")).hexdigest()
    functions = (None if case == "перечня функций нет"
                 else box.functions_of(box.own, OWN_SOURCE, f"{box.own}::test_ac1_own"))
    box.lock(functions, files={box.own: own_digest})
    with mock.patch(DIFF_BASE, return_value=None) as base:
        refusal = box.gate()
        found = box.findings()
    assert refusal is None, box.note(f"{case}: {refusal}")
    assert found == ([], ""), box.note(f"{case}: {found}")
    assert base.call_count == 0, box.note(f"{case}: база ветки определялась")


@pytest.mark.parametrize("case, addition, ident", [
    ("уровень модуля", "\n\ndef test_other_task():\n    assert helper() == {value}\n", OTHER),
    ("тот же класс",
     "\n    def test_other_method(self):\n        self.assertEqual(helper(), {value})\n",
     OTHER_METHOD),
])
def test_ac3_second_def_of_base_function_outside_manifest(box, case, addition, ident):
    """Второе `def` функции другой задачи из базы — находка кода вне тестовых функций с идентификатором (решение Оператора 3).

    Сценарий: в базе общего файла есть функция (и метод) другой задачи,
    не из перечня; ветка дописывает ниже второе `def` с тем же именем и
    иным телом — на уровне модуля либо в том же классе.
    `module_code_findings` возвращает находку, которая несёт путь, «код
    вне тестовых функций изменён веткой против базы» и идентификатор этой
    функции.

    Ловит мутацию: повторное def функции базы вне перечня проходит —
    сумма кода вне функций вычитает оба определения, а подсчёт по
    словарю отбора видит одно.
    """
    box.shared_lock()
    box.wt_commit({SHARED: shared_with("", addition.format(value=box.rng.randint(2, 999)))})
    found, reason = box.findings()
    assert reason == "", box.note(f"{case}: {reason}")
    assert any(SHARED in f and CHANGED in f and ident in f for f in found), \
        box.note(f"{case}: {found}")


def test_ac3_unreadable_files_manifest_is_check_impossible(box):
    """Перечень файлов в дереве лока испорчен — (None, «сверка невозможна»), а не пустой список (решение Оператора 5).

    Сценарий: лок с перечнем функций общего файла и мусором вместо
    перечня файлов; ветка меняет помощник общего файла.
    `module_code_findings` отвечает `None` с причиной, несущей «сверка
    невозможна».

    Ловит мутацию: непрочитанный перечень даёт пустой список находок
    (или считается пустым перечнем файлов).
    """
    box.wt_commit({SHARED: shared_with("def helper():\n    return 1",
                                       f"def helper():\n    return {box.rng.randint(2, 999)}")})
    box.lock(box.functions_of(SHARED, SHARED_SOURCE, FIRST, SECOND),
             files_text=f"мусор {word(box.rng)}\n")
    found = box.findings()
    assert found[0] is None and IMPOSSIBLE in found[1], box.note(f"{found}")


# ---------------------------------------------------------------- AC-4

def assert_same_as_gate(box, found: list) -> None:
    """Находки `module_code_findings` — те же, что деталь отказа гейта."""
    refusal = box.gate()
    if refusal is None or refusal.action != module_code().MODULE_CODE_ACTION:
        raise AssertionError(box.note(f"нет отказа MODULE_CODE_ACTION: {refusal}"))
    missing = [f for f in found if f not in refusal.detail]
    if not found or missing:
        raise AssertionError(box.note(f"находки {found} не в детали {refusal.detail}"))


def test_ac4_added_function_and_method_refused(box):
    """Добавленные веткой тестовая функция модуля и тестовый метод класса — отказ с идентификатором каждой.

    Сценарий: лок с функциями задачи общего файла; ветка добавляет
    функцию модуля и метод в существующий класс (имена случайные).
    Находки называют оба идентификатора с «добавлена веткой вне перечня
    задачи»; отказ гейта `MODULE_CODE_ACTION` несёт те же находки.

    Ловит мутацию: добавленные функции не проверяются (сумма кода вне
    функций их вычитает, и правка проходит).
    """
    box.shared_lock()
    fn, meth = f"test_{word(box.rng)}", f"test_{word(box.rng)}"
    text = shared_with("    def test_ac1_second(self):",
                       f"    def {meth}(self):\n        self.assertTrue(True)\n\n"
                       "    def test_ac1_second(self):") + f"\n\ndef {fn}():\n    assert True\n"
    box.wt_commit({SHARED: text})
    found, reason = box.findings()
    assert reason == "", box.note(reason)
    for ident in (f"{SHARED}::{fn}", f"{SHARED}::SharedTest::{meth}"):
        assert any(ident in f and ADDED in f for f in found), box.note(f"{ident}: {found}")
    assert_same_as_gate(box, found)


def test_ac4_function_from_main_passes(box):
    """Функция другой задачи пришла в общий файл из main подтяжкой — `None`.

    Сценарий: лок с функциями задачи; main дописывает в файл тестовую
    функцию, ветка подтягивает main.

    Ловит мутацию: добавленной считается функция, которой нет только в
    перечне задачи — функции из main дают ложный отказ.
    """
    box.shared_lock()
    box.main_commit({SHARED: SHARED_SOURCE + f"\n\ndef test_{word(box.rng)}():\n    assert True\n"})
    box.pull_main()
    assert box.findings() == ([], ""), box.note()
    assert box.gate() is None, box.note()


def test_ac4_manifest_function_absent_in_base_passes(box):
    """Функция из перечня функций лока, которой нет в базе (дописана автором тестов), — `None`.

    Сценарий: ветка дописывает в общий файл функцию задачи; лок несёт её
    в перечне функций вместе с прежними.

    Ловит мутацию: добавленной считается функция, которой нет только в
    базе — функции автора тестов из перечня дают ложный отказ.
    """
    name = f"test_ac1_{word(box.rng)}"
    text = SHARED_SOURCE + f"\n\ndef {name}():\n    assert helper() == 1\n"
    box.wt_commit({SHARED: text})
    box.lock(box.functions_of(SHARED, text, FIRST, SECOND, f"{SHARED}::{name}"))
    assert box.findings() == ([], ""), box.note()
    assert box.gate() is None, box.note()


def test_ac4_renamed_other_task_function_refused(box):
    """Ветка переименовала функцию другой задачи — отказ с новым идентификатором.

    Сценарий: лок с функциями задачи; ветка переименовывает
    `test_other_task` в случайное имя. Находка называет новый
    идентификатор с «добавлена веткой вне перечня задачи», отказ гейта
    несёт те же находки.

    Ловит мутацию: добавленные функции не проверяются — переименование
    вычитается суммой кода вне функций и проходит.
    """
    box.shared_lock()
    new = f"test_{word(box.rng)}"
    box.wt_commit({SHARED: shared_with("def test_other_task():", f"def {new}():")})
    found, reason = box.findings()
    assert reason == "", box.note(reason)
    assert any(f"{SHARED}::{new}" in f and ADDED in f for f in found), box.note(f"{found}")
    assert_same_as_gate(box, found)


@pytest.mark.parametrize("case, old, ident", [
    ("функция модуля", "def test_ac1_first():", FIRST),
    ("метод класса", "    def test_ac1_second(self):", SECOND),
])
def test_ac4_second_def_of_task_function_refused(box, case, old, ident):
    """Второе `def` с идентификатором функции задачи и тем же текстом — отказ «определён дважды».

    Сценарий: лок с функциями задачи; ветка дописывает ниже (в конец
    модуля либо класса) копию функции задачи. Находка
    «<идентификатор> определён дважды»; отказ гейта несёт те же находки.

    Ловит мутацию: повторное `def` проходит — подсчёт определений по
    словарю отбора видит одно, а сумма кода вне функций вычитает оба.
    """
    box.shared_lock()
    start = SHARED_SOURCE.index(old)
    end = SHARED_SOURCE.index("\n\n", start)
    copy = SHARED_SOURCE[start:end]
    box.wt_commit({SHARED: SHARED_SOURCE + "\n" + ("" if old.startswith(" ") else "\n") + copy + "\n"})
    found, reason = box.findings()
    assert reason == "", box.note(f"{case}: {reason}")
    assert any(f"{ident} {TWICE}" in f for f in found), box.note(f"{case}: {found}")
    assert_same_as_gate(box, found)


# ---------------------------------------------------------------- AC-5

def lose_head_blob(box, rel: str) -> None:
    """Блоб `rel` головы кодовой ветки удалён из хранилища объектов:
    путь в дереве есть, git его не отдаёт."""
    blob = box.git("rev-parse", f"{box.branch}:{rel}").strip()
    path = Path(box.git("rev-parse", "--git-common-dir").strip())
    if not path.is_absolute():
        path = box.root / path
    (path / "objects" / blob[:2] / blob[2:]).unlink()


@pytest.mark.parametrize("case", [
    "база ветки не определена",
    "дерево базы не перечислено",
    "блоб головы не прочитан",
])
def test_ac5_git_failure_is_operator_refusal(box, case):
    """Сбой git — отказ `MODULE_CODE_GIT_ACTION`, находки — (None, причина).

    Сценарий: лок с функциями задачи общего файла, ветка правит
    комментарий файла; затем `gitcmd.diff_base` отвечает `None`, либо
    `gitcmd.ls_tree_files` не отвечает на дерево базы ветки, либо блоб
    файла головы удалён из хранилища. Гейт — отказ
    `MODULE_CODE_GIT_ACTION`; `module_code_findings` — `None` с непустой
    причиной.

    Ловит мутацию: сбой трактуется как «нет изменений» — гейт
    пропускает, находки пустые.
    """
    box.shared_lock()
    box.wt_commit({SHARED: shared_with("# комментарий вне функций", f"# {word(box.rng)}")})
    def listing(rev, rel, *, repo=None):
        """Перечисление дерева тем же ответом, что `ls_tree_files`; дерево
        базы ветки — «git не ответил»."""
        if rev == box.base_sha:
            return None
        out = box.git("ls-tree", "-r", "--name-only", rev, "--", rel)
        return [line for line in out.split("\n") if line]

    with contextlib.ExitStack() as stack:
        if case == "база ветки не определена":
            stack.enter_context(mock.patch(DIFF_BASE, return_value=None))
        elif case == "дерево базы не перечислено":
            stack.enter_context(mock.patch(LS_TREE, side_effect=listing))
        else:
            lose_head_blob(box, SHARED)
        refusal = box.gate()
        found = box.findings()
    assert refusal is not None, box.note(f"{case}: гейт пропустил")
    assert refusal.action == module_code().MODULE_CODE_GIT_ACTION, box.note(f"{case}: {refusal}")
    assert found[0] is None and found[1], box.note(f"{case}: {found}")


def test_ac5_unparsable_head_is_role_refusal(box):
    """Голова общего файла не разбирается — отказ `MODULE_CODE_ACTION` с путём и причиной.

    Сценарий: лок с функциями задачи общего файла; ветка дописывает в
    файл строку, которая не разбирается как Python. Отказ гейта —
    `MODULE_CODE_ACTION`, деталь называет путь и не пуста сверх него.

    Ловит мутацию: неразбираемый файл головы трактуется как «нет
    изменений» или как сбой git (класс «чинит Оператор»).
    """
    box.shared_lock()
    box.wt_commit({SHARED: SHARED_SOURCE + f"\n\ndef broken_{word(box.rng)}(:\n"})
    refusal = box.gate()
    assert refusal is not None and refusal.action == module_code().MODULE_CODE_ACTION, \
        box.note(f"{refusal}")
    assert SHARED in refusal.detail and refusal.detail.strip() != SHARED, box.note(f"{refusal}")


@pytest.mark.parametrize("name, text, klass", [
    ("MODULE_CODE_ACTION", "переход отклонён: код вне тестовых функций", "чинит роль"),
    ("MODULE_CODE_GIT_ACTION", "переход отклонён: код вне тестовых функций — git не ответил",
     "чинит Оператор"),
])
def test_ac5_actions_registered_in_refusal_classes(name, text, klass):
    """Обе константы действий — в перечне классов отказа со своими классами.

    Сценарий: константа модуля гейта равна тексту SPEC, а
    `refusal_classes.REFUSAL_CLASSES` относит её к «чинит роль» (находки)
    или «чинит Оператор» (сбой git).

    Ловит мутацию: действие вне перечня — `auto` относит отказ к «чинит
    Оператор» и останавливается вместо шага разработчика.
    """
    action = getattr(module_code(), name)
    assert action == text
    assert refusal_classes.REFUSAL_CLASSES.get(action) == klass


# ---------------------------------------------------------------- AC-6

def advance_in_dev_real_pull(box) -> str:
    """`fsm.cmd_advance` из `in_dev` с PLAN ready: подтяжка main и сверка
    перечня — настоящие, гейт ёмкости настоящий с потолком 0 байт (дойди
    переход до него — он отказал бы)."""
    with mock.patch.object(config, "REVIEW_SNAPSHOT_DIFF_MAX_BYTES", 0):
        return box.advance()


def test_ac6_refusal_on_in_dev_before_capacity_gate(box):
    """`advance` из `in_dev` с правкой помощника общего файла — отказ `MODULE_CODE_ACTION` до гейта ёмкости, головы не меняются.

    Сценарий: лок с функциями задачи; ветка меняет помощник общего
    файла; main после ответвления не менялся. `fsm.cmd_advance` из
    `in_dev`: задача остаётся в `in_dev`, последняя запись отказа —
    `MODULE_CODE_ACTION` с деталью, равной детали `module_code_gate` на
    той же голове; записи гейта ёмкости (потолок 0 — он отказал бы) нет;
    головы веток задачи и ссылки документов прежние.

    Ловит мутацию: гейт не подключён к переходу; поставлен после гейта
    ёмкости (запись ёмкости вместо `MODULE_CODE_ACTION`).
    """
    box.shared_lock()
    box.wt_commit({SHARED: shared_with("def helper():\n    return 1",
                                       f"def helper():\n    return {box.rng.randint(2, 999)}")})
    box.artifact_commit({"PLAN.md": PLAN_READY.format(task=box.TASK)}, "PLAN готов")
    refs = box.task_refs()

    text = advance_in_dev_real_pull(box)

    assert box.state() == "in_dev", box.note(text)
    rows = box.journal_rows(module_code().MODULE_CODE_ACTION)
    assert rows, box.note(text)
    refusal = box.gate()
    assert refusal is not None and rows[-1] == refusal.detail, box.note(f"{rows[-1]}\n{refusal}")
    assert capacity.CAPACITY_GATE_REASON not in text, box.note(f"гейт ёмкости вызван: {text}")
    assert box.task_refs() == refs, box.note("головы веток задачи или ссылка документов сдвинулись")


def test_ac6_manifest_refusal_precedes_module_code_gate(box):
    """Ветка правит и функцию перечня, и помощник — только отказ сверки перечня, записи `MODULE_CODE_ACTION` нет.

    Сценарий: лок с функциями задачи; ветка меняет тело функции задачи
    и помощник общего файла. `fsm.cmd_advance` из `in_dev`: задача в
    `in_dev`, есть запись `LONG_LIVED_MANIFEST_ACTION`, записи
    `MODULE_CODE_ACTION` нет.

    Ловит мутацию: гейт подключён раньше сверки перечня (или раньше
    подтяжки) — первым отказывает он.
    """
    box.shared_lock()
    text = shared_with("def helper():\n    return 1",
                       f"def helper():\n    return {box.rng.randint(2, 999)}")
    text = text.replace('"""Функция перечня задачи."""', f'"""Функция задачи, {word(box.rng)}."""')
    box.wt_commit({SHARED: text})
    box.artifact_commit({"PLAN.md": PLAN_READY.format(task=box.TASK)}, "PLAN готов")

    out = advance_in_dev_real_pull(box)

    assert box.state() == "in_dev", box.note(out)
    assert box.journal_rows(acceptance_gates.LONG_LIVED_MANIFEST_ACTION), box.note(out)
    assert not box.journal_rows(module_code().MODULE_CODE_ACTION), box.note(out)


def test_ac6_clean_branch_moves_on(box):
    """Чистая ветка (код вне функций общего файла не тронут) — переход из `in_dev` дальше.

    Сценарий: лок с функциями задачи; ветка правит только комментарий
    общего файла. `module_code_gate` на голове — `None`, переход
    `in_dev -> verifying` проходит (гейты вне предмета — проходом
    песочницы), записи `MODULE_CODE_ACTION` нет.

    Ловит мутацию: гейт отказывает при неизменном коде вне функций —
    переход не проходит.
    """
    box.shared_lock()
    box.wt_commit({SHARED: shared_with("# комментарий вне функций", f"# {word(box.rng)}")})
    assert box.gate() is None, box.note()

    out = box.advance_in_dev()

    assert box.state() == "verifying", box.note(out)
    assert not box.journal_rows(module_code().MODULE_CODE_ACTION), box.note(out)
