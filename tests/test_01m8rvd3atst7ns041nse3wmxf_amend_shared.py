"""`amend-tests` в общем файле модуля и флаг `--accept-module-code` на настоящем git (AC-1 — AC-3).

Группа: долгоживущий
Красен до реализации: `amend-tests` не знает общих файлов — правку `tests/test_shared.py` из рабочей копии отклоняет «за пределами» или «нет изменений», при `--from-branch` расхождение общего файла не видит («нет расхождения»), перечня кода вне функций не пишет, строки общих файлов при пересчёте теряет, а аргумента `accept_module_code` у `cmd_amend_tests` нет (`TypeError`).

Стенд — песочница переходов на настоящем git
(`tests.test_long_lived_transitions._TransitionSandbox`: пульт со
ссылкой документов, bare `origin`, рабочая копия кодовой ветки) по
образцу `tests/test_amend_long_lived.py` и
`tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_amend_functions.py` — временный
дублёр, не настоящий репозиторий. Держит связку «команда
`amend.cmd_amend_tests` (рабочая копия и `--from-branch`) — кодовая ветка
и её голова в `origin` — ссылка документов — лок — журнал».

База ветки несёт общий файл `tests/test_shared.py`: помощник `helper`, две
функции задачи (`test_ac1_first`, `test_ac1_second`) и функцию другой
задачи (`test_ac2_other_task`). Лок кладёт тест сам (выход из
`tests_writing` таких локов ещё не порождает) одним коммитом ссылки
документов, `tests_locked_sha` — его голова. Две формы лока (решение 3
гейта SPEC), каждый случай гоняется на обеих:
- `long` — лок с долгоживущим файлом: перечень файлов несёт файл задачи
  `tests/test_<id>_alpha.py`, перечень функций — его функцию и две функции
  задачи общего файла;
- `plank` — лок только с планкой: перечень файлов пуст, перечень функций
  несёт только две функции задачи общего файла.

Ожидаемые суммы функций считаются здесь независимо от реализации
(`function_digests`, правило SPEC Т5: строки блоба от `def` по
`end_lineno`); суммы кода вне функций — `guard.code_outside_tests_digest`,
как велит требование 4 SPEC. Наблюдаются вывод команды (`SystemExit`
отказа), головы кодовой ветки, её копии в `origin` и ссылки документов,
`tests_locked_sha`, деревья лока, записи журнала. Имена и слова правок —
из `random`; зерно печатается и входит в текст провала.

До реализации зелён один случай — задача без общих файлов (прежнее
поведение: перечня кода вне функций нет); остальные красны по причине
маркера выше. Провалидировано временным стабом реализации (снят, не
закоммичен): все тесты файла зелёные.
"""
import ast
import hashlib
import random
import re
import shutil
import string
import tempfile
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import amend, config, store, workspace
from orchestrator.advance_gates import acceptance as acceptance_gates
from scripts import guard
from tests.fixtures import _sandbox
from tests.sandbox import init_bare_origin
from tests.test_git_fixation import RealPultGitTest
from tests.test_long_lived_transitions import (SPEC_TEXT, _TransitionSandbox,
                                                capture_call, plank_source)

pytestmark = pytest.mark.size("medium")

PLANK = "acceptance_tests"
PLANK_FILE = "test_ac1_plank.py"
FILES_NAME = "long_lived.sha256.txt"
FUNCS_NAME = "long_lived_functions.sha256.txt"
MODULE_NAME = "long_lived_module_code.sha256.txt"
REFUSED = "SystemExit"
FLAG = "accept-module-code"
GROUPS = ("добавлены", "изменены", "удалены")
FORMS = ["long", "plank"]
# Канал чтения блоба общего файла (требование 1 SPEC) — цель подмены сбоя.
BLOB_BYTES = "orchestrator.advance_gates.acceptance.blob_bytes"

SHARED = "tests/test_shared.py"
FIRST = f"{SHARED}::test_ac1_first"
SECOND = f"{SHARED}::test_ac1_second"
OTHER = f"{SHARED}::test_ac2_other_task"

SHARED_SOURCE = '''"""Общий файл tests/ базы: помощник, две функции задачи и функция другой задачи.

Группа: долгоживущий
"""


def helper():
    return 1


def test_ac1_first():
    """Функция задачи.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    assert helper() == 1


def test_ac1_second():
    """Функция задачи.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    assert helper() + 1 == 2


def test_ac2_other_task():
    """Функция другой задачи.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    assert helper() > 0
'''

FIRST_BODY = "    assert helper() == 1\n"
OTHER_BODY = "    assert helper() > 0\n"
HELPER_BODY = "def helper():\n    return 1\n"

ADDED_FUNCTION = '''

def {name}():
    """Добавленная функция.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    assert helper() == 1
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

TWO_CRITERIA = ("AC-1. Первый критерий песочницы.\n\n"
                "AC-2. Второй критерий песочницы.")


def word(rng: random.Random, size: int = 8) -> str:
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(size))


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise RuntimeError(f"фикстура: «{old}» встречается не один раз")
    return text.replace(old, new)


def edit_first(text: str, rng: random.Random) -> str:
    """Правка тела функции задачи `test_ac1_first`."""
    return replace_once(text, FIRST_BODY, f'    assert helper() == 1, "{word(rng)}"\n')


def edit_other(text: str, rng: random.Random) -> str:
    """Правка тела функции другой задачи."""
    return replace_once(text, OTHER_BODY, f'    assert helper() > 0, "{word(rng)}"\n')


def edit_helper(text: str, rng: random.Random) -> str:
    """Правка помощника — кода вне тестовых функций."""
    return replace_once(text, HELPER_BODY,
                        f"def helper():\n    return 1 + 0 * {rng.randint(2, 999)}\n")


def add_function(text: str, name: str) -> str:
    return text + ADDED_FUNCTION.format(name=name)


def function_digests(path: str, data: bytes) -> dict[str, str]:
    """{`<путь>::<имя>`: sha256} тестовых функций уровня модуля по правилу
    SPEC Т5, независимо от реализации: строки — сегменты по байту `\\n` со
    своим `\\n`, от первого декоратора (или `def`) по `end_lineno`."""
    chunks = data.split(b"\n")
    lines = [chunk + b"\n" for chunk in chunks[:-1]] + [chunks[-1]]
    found = {}
    for node in ast.parse(data).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                and node.name.startswith("test_"):
            start = node.decorator_list[0].lineno if node.decorator_list else node.lineno
            found[f"{path}::{node.name}"] = hashlib.sha256(
                b"".join(lines[start - 1:node.end_lineno])).hexdigest()
    return found


def outside_digest(text: str) -> str:
    digest, reason = guard.code_outside_tests_digest(text.encode("utf-8"))
    if digest is None:
        raise RuntimeError(f"фикстура не разбирается: {reason}")
    return digest


def parse_functions(text: str | None) -> dict[str, str]:
    """Строки `<sha256>␣␣<идентификатор>` — разбор здесь, без guard."""
    found = {}
    for line in (text or "").splitlines():
        digest, _sep, ident = line.partition("  ")
        found[ident] = digest
    return found


def parse_module_code(text: str | None) -> dict[str, tuple[str, str | None]]:
    """Строки `<сумма>␣<сумма базы или ->␣␣<путь>` — разбор здесь."""
    found = {}
    for line in (text or "").splitlines():
        sums, _sep, path = line.partition("  ")
        accepted, _sp, base = sums.partition(" ")
        found[path] = (accepted, None if base == "-" else base)
    return found


def in_group(detail: str, group: str, ident: str) -> bool:
    """`ident` стоит в группе `group` записи: последнее имя группы перед
    ним в тексте записи — `group`."""
    at = detail.find(ident)
    if at < 0:
        return False
    before = detail[:at]
    positions = {name: before.rfind(name) for name in GROUPS}
    nearest = max(positions, key=positions.get)
    return positions[nearest] >= 0 and nearest == group


def names_file(text: str, path: str) -> bool:
    """`path` назван как файл, а не только префиксом идентификатора."""
    return re.search(re.escape(path) + r"(?!::)", text) is not None


def accepted_line(path: str) -> str:
    return f"код вне тестовых функций {path} отличается от базы и от лока — принят"


def refused_line(path: str) -> str:
    return f"код вне тестовых функций {path} отличается от базы и от лока"


def added_line(ident: str) -> str:
    return f"тестовая функция {ident} добавлена — принята"


def module_code():
    """Модуль гейта Т6а-1 — импорт в теле теста, как у его тестов."""
    from orchestrator.advance_gates import module_code as found
    return found


class AmendSharedSandbox(_TransitionSandbox):
    """`_TransitionSandbox`, у которого база ветки несёт `SHARED_SOURCE`;
    лок кладёт тест (`lock`)."""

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
             f"{PLANK}/{PLANK_FILE}": plank_source()},
            "SPEC и планка")
        self.own = f"tests/test_{self.TASK.lower()}_alpha.py"
        self.set_row(state="tests_writing")

    def note(self, text: str = "") -> str:
        return f"зерно: {self.seed}; {text}"

    def docs_ref(self) -> str:
        return f"refs/artifacts/{self.TASK}"

    def rev(self, ref: str) -> str:
        return self.git("for-each-ref", "--format=%(objectname)", ref).strip()

    def origin_head(self) -> str:
        line = self.git("ls-remote", "origin", f"refs/heads/{self.branch}").strip()
        return line.split()[0] if line else ""

    def plank_rel(self, name: str) -> str:
        directory = acceptance_gates.long_lived_manifest_rel(self.TASK).rsplit("/", 1)[0]
        return f"{directory}/{name}"

    def tree_text(self, rev: str, rel: str) -> str | None:
        """Текст `rel` в дереве `rev`; `None` — пути там нет."""
        if not self.git("ls-tree", "--name-only", rev, "--", rel).strip():
            return None
        return self.git("show", f"{rev}:{rel}")

    def lock_text(self, name: str) -> str | None:
        """Файл планки `name` в дереве текущего лока."""
        return self.tree_text(self.row()["tests_locked_sha"], self.plank_rel(name))

    def own_functions(self, form: str) -> dict[str, str]:
        return (function_digests(self.own, OWN_SOURCE.encode("utf-8"))
                if form == "long" else {})

    def lock(self, form: str, shared: bool = True) -> str:
        """Лок, положенный тестом, по форме `form`; кодовая ветка отправлена
        в `origin`. `shared=False` — перечень функций без функций общего
        файла (задача без общих файлов)."""
        files: dict[str, str] = {}
        if form == "long":
            self.wt_commit({self.own: OWN_SOURCE})
            files = {self.own: hashlib.sha256(OWN_SOURCE.encode("utf-8")).hexdigest()}
        functions = dict(self.own_functions(form))
        if shared:
            found = function_digests(SHARED, (self.wt / SHARED).read_bytes())
            functions.update({ident: found[ident] for ident in (FIRST, SECOND)})
        self.wt_git("push", "-q", "origin", f"{self.branch}:{self.branch}")
        self.artifact_commit(
            {f"{PLANK}/{FILES_NAME}": guard.render_long_lived_manifest(files),
             f"{PLANK}/{FUNCS_NAME}": guard.render_long_lived_functions_manifest(functions)},
            "лок, положенный тестом")
        locked = self.rev(self.docs_ref())
        self.set_row(state="in_dev", tests_locked_sha=locked)
        return locked

    def write_wt(self, rel: str, text: str) -> None:
        path = self.wt / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def wt_shared(self) -> str:
        return (self.wt / SHARED).read_text(encoding="utf-8")

    def materialize_lock(self) -> None:
        """Планка дерева лока — на диск рабочей копии, как её кладёт пульт."""
        locked = self.row()["tests_locked_sha"]
        directory = self.plank_rel("").rstrip("/")
        for rel in self.git("ls-tree", "-r", "--name-only", locked, "--",
                            directory).split():
            self.write_wt(rel, self.git("show", f"{locked}:{rel}"))

    def heads(self) -> tuple:
        return (self.rev(f"refs/heads/{self.branch}"), self.rev(self.docs_ref()),
                self.row()["tests_locked_sha"], self.origin_head())

    def amend_details(self) -> list[str]:
        return [row["detail"] or "" for row in store.task_steps(store.db(), self.TASK)
                if row["action"] == amend.AMEND_ACTION]

    def last_step(self) -> str:
        rows = store.task_steps(store.db(), self.TASK)
        return f"{rows[-1]['action']} {rows[-1]['detail'] or ''}" if rows else ""

    def amend(self, from_branch: bool = False, flag: bool = False) -> str:
        kwargs = {"from_branch": from_branch}
        if flag:
            kwargs["accept_module_code"] = True
        return capture_call(amend.cmd_amend_tests, self.TASK,
                            f"правка {word(self.rng)}", **kwargs)


@pytest.fixture
def box():
    yield from _sandbox(AmendSharedSandbox)


def assert_untouched(box, before: tuple, events: int, out: str, *needles: str) -> None:
    """Отказ до первой записи: головы кодовой ветки, `origin`, ссылки
    документов и лок прежние, событий правки не прибавилось."""
    assert REFUSED in out, box.note(f"команда не отказала:\n{out}")
    for needle in needles:
        assert needle in out, box.note(f"отказ не называет {needle}:\n{out}")
    assert box.heads() == before, box.note(f"головы или лок сдвинуты:\n{out}")
    assert len(box.amend_details()) == events, box.note(f"есть событие правки:\n{out}")


def assert_relocked(box, before: tuple, events: int, out: str) -> str:
    """Команда прошла: лок сдвинут на голову ссылки документов, одно новое
    событие правки; возвращает его деталь."""
    assert REFUSED not in out, box.note(out)
    heads = box.heads()
    assert heads[2] != before[2], box.note(f"лок не сдвинут:\n{out}")
    assert heads[2] == heads[1], box.note(f"лок не на голове ссылки документов:\n{out}")
    details = box.amend_details()
    assert len(details) == events + 1, box.note(out)
    return details[-1]


def shared_lines(text: str | None) -> list[str]:
    """Строки перечня функций, принадлежащие общему файлу, побайтно."""
    return [line for line in (text or "").splitlines(keepends=True) if SHARED in line]


# ---------------------------------------------------------------- AC-1

@pytest.mark.parametrize("form", FORMS)
def test_ac1_worktree_task_function_added_function_and_helper_accepted(box, form):
    """Правка тела функции задачи, новая тестовая функция и правка помощника в рабочей копии без флага — новый лок с обоими перечнями.

    Сценарий: лок формы `form`; в рабочей копии общего файла правлено тело
    `test_ac1_first`, правлен помощник и дописана тестовая функция со
    случайным именем. Команда без флага проходит: перечень функций нового
    лока — суммы новой головы (файл задачи, обе функции задачи общего
    файла и добавленная), перечень кода вне функций — строка общего файла
    с суммой новой головы и суммой базы; вывод несёт «… — принят» и
    «тестовая функция … добавлена — принята»; запись «правка планки»
    ставит добавленную функцию в «добавлены», правленую — в «изменены» и
    называет общий файл. После этого гейт Т6а-1 молчит, а переход
    `in_dev -> verifying` (сверка перечня Т5 настоящая) проходит.

    Ловит мутацию: строки общих файлов выпадают при пересчёте по перечню
    файлов (или путь только планки пишет пустой перечень); строка кода вне
    функций пишется без суммы базы; принятый файл или добавленная функция
    не названы в выводе или журнале; правка помощника не принята — гейт
    Т6а-1 или сверка перечня отказывают на следующем переходе.
    """
    box.lock(form)
    before, events = box.heads(), len(box.amend_details())
    added = f"{SHARED}::test_ac1_{word(box.rng)}"
    text = add_function(edit_helper(edit_first(SHARED_SOURCE, box.rng), box.rng),
                        added.split("::")[1])
    box.write_wt(SHARED, text)

    out = box.amend()

    detail = assert_relocked(box, before, events, out)
    digests = function_digests(SHARED, text.encode("utf-8"))
    expected = box.own_functions(form) | {i: digests[i] for i in (FIRST, SECOND, added)}
    functions = parse_functions(box.lock_text(FUNCS_NAME))
    assert functions == expected, box.note(f"перечень функций:\n{functions}\n{out}")
    module = parse_module_code(box.lock_text(MODULE_NAME))
    assert module == {SHARED: (outside_digest(text), outside_digest(SHARED_SOURCE))}, \
        box.note(f"перечень кода вне функций: {module}\n{out}")
    assert accepted_line(SHARED) in out, box.note(out)
    assert added_line(added) in out, box.note(out)
    assert in_group(detail, "добавлены", added), box.note(detail)
    assert in_group(detail, "изменены", FIRST), box.note(detail)
    assert names_file(detail, SHARED), box.note(detail)
    assert module_code().module_code_gate(store.db(), box.TASK, box.row()) is None, box.note()
    moved = box.advance_in_dev()
    assert box.state() == "verifying", box.note(moved)


@pytest.mark.parametrize("form", FORMS)
def test_ac1_worktree_other_task_function_edit_refused(box, form):
    """Правка функции другой задачи общего файла в рабочей копии — отказ с её идентификатором до записей.

    Сценарий: лок формы `form`; в рабочей копии рядом с годной правкой
    функции задачи правлено тело `test_ac2_other_task`. Отказ называет
    `tests/test_shared.py::test_ac2_other_task`; головы обеих веток,
    `origin` и лок прежние, событий правки нет.

    Ловит мутацию: чужая функция правится без отказа (проверка чужих
    функций снята) или отказ случается после коммита кодовой ветки.
    """
    box.lock(form)
    before, events = box.heads(), len(box.amend_details())
    box.write_wt(SHARED, edit_other(edit_first(SHARED_SOURCE, box.rng), box.rng))

    out = box.amend()

    assert_untouched(box, before, events, out, OTHER)


@pytest.mark.parametrize("form", FORMS)
def test_ac1_worktree_hand_edited_module_code_manifest_refused(box, form):
    """Ручная правка перечня кода вне функций в рабочей копии — отказ с именем файла.

    Сценарий: лок формы `form`; планка лока выложена на диск, рядом с
    годной правкой функции задачи в каталог планки положен
    `long_lived_module_code.sha256.txt` со строкой общего файла. Отказ
    называет имя файла перечня; головы и лок прежние, событий правки нет.

    Ловит мутацию: ручной перечень кода вне функций принят как обычный
    файл планки — строка в обход команды уезжает в лок.
    """
    box.lock(form)
    before, events = box.heads(), len(box.amend_details())
    box.materialize_lock()
    box.write_wt(SHARED, edit_first(SHARED_SOURCE, box.rng))
    box.write_wt(box.plank_rel(MODULE_NAME),
                 f"{box.rng.getrandbits(256):064x} -  {SHARED}\n")

    out = box.amend()

    assert_untouched(box, before, events, out, MODULE_NAME)


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("case", ["не разбирается", "объявляет utf-7"])
def test_ac1_worktree_unparsable_shared_file_refused(box, form, case):
    """Общий файл после правки не разбирается или объявляет `utf-7` — отказ с путём до записей.

    Сценарий: лок формы `form`; в рабочей копии общий файл с правкой
    функции задачи дополнен строкой, которая не разбирается как Python,
    либо начинается объявлением `# -*- coding: utf-7 -*-`. Отказ называет
    `tests/test_shared.py`; головы и лок прежние, событий правки нет.

    Ловит мутацию: неразбираемый файл или иная кодировка принимаются —
    перечни пересчитываются по тексту, а не по байтам, и лок сдвигается.
    """
    box.lock(form)
    before, events = box.heads(), len(box.amend_details())
    text = edit_first(SHARED_SOURCE, box.rng)
    text = (text + f"\n\ndef broken_{word(box.rng)}(:\n    pass\n"
            if case == "не разбирается" else "# -*- coding: utf-7 -*-\n" + text)
    box.write_wt(SHARED, text)

    out = box.amend()

    assert_untouched(box, before, events, out, SHARED)


@pytest.mark.parametrize("form", FORMS)
def test_ac1_worktree_plank_only_edit_keeps_shared_lines(box, form):
    """Правится только файл планки — строки общего файла в новом перечне функций побайтно прежние.

    Сценарий: лок формы `form`; планка лока выложена на диск, файл планки
    дописан комментарием, общий файл не тронут. Команда проходит; строки
    `tests/test_shared.py::…` перечня функций нового лока побайтно равны
    строкам прежнего.

    Ловит мутацию: пересчёт Т5 по перечню файлов (или путь только планки)
    заменяет перечень функций своим — строки общих файлов молча выпадают.
    """
    box.lock(form)
    old = shared_lines(box.lock_text(FUNCS_NAME))
    before, events = box.heads(), len(box.amend_details())
    box.materialize_lock()
    box.write_wt(box.plank_rel(PLANK_FILE), plank_source() + f"# правка {word(box.rng)}\n")

    out = box.amend()

    assert_relocked(box, before, events, out)
    new = shared_lines(box.lock_text(FUNCS_NAME))
    assert len(old) == 2 and new == old, box.note(f"было {old}, стало {new}\n{out}")


@pytest.mark.parametrize("form", FORMS)
def test_ac1_worktree_shared_file_only_edit_relocks(box, form):
    """Правка только тела функции задачи общего файла в рабочей копии — не «нет изменений», а новый лок с пересчитанной строкой.

    Сценарий: лок формы `form`; в рабочей копии правлено только тело
    `test_ac1_first`, файл планки не менялся. Команда проходит; строка
    `test_ac1_first` перечня функций нового лока — сумма новой головы,
    строка `test_ac1_second` прежняя.

    Ловит мутацию: правка только общего файла из рабочей копии — отказ
    «нет изменений» (сравнение идёт только по файлу планки и перечню
    файлов).
    """
    box.lock(form)
    old = parse_functions(box.lock_text(FUNCS_NAME))
    before, events = box.heads(), len(box.amend_details())
    text = edit_first(SHARED_SOURCE, box.rng)
    box.write_wt(SHARED, text)

    out = box.amend()

    assert_relocked(box, before, events, out)
    functions = parse_functions(box.lock_text(FUNCS_NAME))
    digests = function_digests(SHARED, text.encode("utf-8"))
    assert functions.get(FIRST) == digests[FIRST] != old[FIRST], box.note(f"{functions}\n{out}")
    assert functions.get(SECOND) == old[SECOND], box.note(f"{functions}\n{out}")


@pytest.mark.parametrize("form", FORMS)
def test_ac1_from_branch_blob_read_failure_refused(box, form):
    """Сбой чтения блоба общего файла при пересчёте — отказ до записей с путём, а не лок без его строки.

    Сценарий: лок формы `form`; в кодовую ветку закоммичена правка тела
    `test_ac1_first`. `orchestrator.advance_gates.acceptance.blob_bytes`
    подменена: для `tests/test_shared.py` отвечает `None`, прочие пути
    читает настоящая функция. `--from-branch` отказывает, причина называет
    `tests/test_shared.py`; головы кодовой ветки, `origin`, ссылки
    документов и лок прежние, событий правки нет.

    Ловит мутацию: сбой чтения блоба общего файла молча пропускается —
    файл выходит из перечня, и лок сдвигается без его строк.
    """
    box.lock(form)
    box.wt_commit({SHARED: edit_first(SHARED_SOURCE, box.rng)})
    before, events = box.heads(), len(box.amend_details())
    real = acceptance_gates.blob_bytes

    def failing(rev, rel, *args, **kwargs):
        if rel == SHARED:
            return None
        return real(rev, rel, *args, **kwargs)

    with mock.patch(BLOB_BYTES, failing):
        out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out, SHARED)


@pytest.mark.parametrize("form", FORMS)
def test_ac1_worktree_traceability_counts_task_functions_only(box, form):
    """Трассируемость считается по тексту функций задачи общего файла, а не по всему файлу.

    Сценарий: лок формы `form`; SPEC в ссылке документов несёт AC-1 и
    AC-2, планка и функции задачи покрывают только AC-1, а `test_ac2_…`
    есть лишь у функции другой задачи общего файла. Годная правка функции
    задачи в рабочей копии — отказ, называющий AC-2; головы и лок прежние.

    Ловит мутацию: трассируемость считается по всему тексту общего файла —
    функция другой задачи покрывает AC-2, и лок сдвигается.
    """
    box.lock(form)
    box.artifact_commit({"SPEC.md": SPEC_TEXT.format(task=box.TASK, criteria=TWO_CRITERIA)},
                        "SPEC с двумя критериями")
    before, events = box.heads(), len(box.amend_details())
    box.write_wt(SHARED, edit_first(SHARED_SOURCE, box.rng))

    out = box.amend()

    assert_untouched(box, before, events, out, "AC-2")


def test_ac1_task_without_shared_files_has_no_module_code_manifest(box):
    """Задача без общих файлов — новый лок без перечня кода вне функций.

    Сценарий: лок с долгоживущим файлом задачи, перечень функций несёт
    только его функцию (общий файл базы — чужой); в рабочей копии файл
    задачи дописан комментарием. Команда проходит; в дереве нового лока
    файла `long_lived_module_code.sha256.txt` нет.

    Ловит мутацию: перечень кода вне функций пишется каждой задаче с
    перечнем функций, а не только задаче с общими файлами.
    """
    box.lock("long", shared=False)
    before, events = box.heads(), len(box.amend_details())
    box.write_wt(box.own, OWN_SOURCE + f"# правка {word(box.rng)}\n")

    out = box.amend()

    assert_relocked(box, before, events, out)
    assert box.lock_text(MODULE_NAME) is None, box.note(out)


# ---------------------------------------------------------------- AC-2

@pytest.mark.parametrize("form", FORMS)
def test_ac2_from_branch_task_function_edit_relocks_and_pushes_without_flag(box, form):
    """`--from-branch`, закоммиченная правка только функции задачи общего файла — новый лок без флага, голова в `origin`.

    Сценарий: лок формы `form`; в кодовую ветку закоммичена правка тела
    `test_ac1_first`, файл планки на ссылке документов и долгоживущие
    файлы перечня файлов с локом не расходятся. Команда без флага
    проходит: строка `test_ac1_first` нового лока — сумма новой головы,
    строки общего файла в перечне кода вне функций нет (код вне функций не
    менялся), голова кодовой ветки есть в `origin`.

    Ловит мутацию: правка только общего файла при `--from-branch` даёт
    отказ «нет расхождения»; флаг требуется и при правке одних функций;
    голова кодовой ветки не отправлена в `origin`.
    """
    box.lock(form)
    text = edit_first(SHARED_SOURCE, box.rng)
    box.wt_commit({SHARED: text})
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_relocked(box, before, events, out)
    functions = parse_functions(box.lock_text(FUNCS_NAME))
    assert functions.get(FIRST) == function_digests(SHARED, text.encode("utf-8"))[FIRST], \
        box.note(f"{functions}\n{out}")
    assert SHARED not in parse_module_code(box.lock_text(MODULE_NAME)), box.note(out)
    heads = box.heads()
    assert heads[3] == heads[0], box.note(f"голова кодовой ветки не в origin:\n{out}")


@pytest.mark.parametrize("form", FORMS)
def test_ac2_from_branch_added_function_named_without_flag(box, form):
    """`--from-branch`, закоммиченное добавление тестовой функции — новый лок с ней без флага, вывод и запись её называют.

    Сценарий: лок формы `form`; в кодовую ветку закоммичен общий файл с
    дописанной тестовой функцией со случайным именем (в базе её нет). Без
    флага команда проходит; перечень функций нового лока несёт её с суммой
    новой головы; вывод несёт «тестовая функция … добавлена — принята»,
    запись «правка планки» ставит её в «добавлены».

    Ловит мутацию: флаг требуется при добавлении тестовой функции;
    добавленная функция принимается молча, без вывода и журнала; не
    попадает в перечень функций.
    """
    box.lock(form)
    added = f"{SHARED}::test_ac1_{word(box.rng)}"
    text = add_function(SHARED_SOURCE, added.split("::")[1])
    box.wt_commit({SHARED: text})
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    detail = assert_relocked(box, before, events, out)
    functions = parse_functions(box.lock_text(FUNCS_NAME))
    assert functions.get(added) == function_digests(SHARED, text.encode("utf-8"))[added], \
        box.note(f"{functions}\n{out}")
    assert added_line(added) in out, box.note(out)
    assert in_group(detail, "добавлены", added), box.note(detail)


@pytest.mark.parametrize("form", FORMS)
def test_ac2_from_branch_other_function_changed_before_lock_refused(box, form):
    """`--from-branch`: чужая функция, изменённая коммитом ещё до прежнего лока, — отказ с её идентификатором до записей.

    Сценарий: в кодовую ветку закоммичена правка тела
    `test_ac2_other_task`, затем положен лок формы `form` (на прежней и
    новой голове функция одинакова, от базы ветки отличается), затем
    закоммичена годная правка функции задачи. `--from-branch` отказывает,
    называя `tests/test_shared.py::test_ac2_other_task`; головы кодовой
    ветки, `origin`, ссылки документов и лок прежние, событий правки нет.

    Ловит мутацию: чужая функция сравнивается не с базой ветки, а с
    прежней головой (или с локом) — правка, сделанная до лока, проходит.
    """
    box.wt_commit({SHARED: edit_other(SHARED_SOURCE, box.rng)})
    box.lock(form)
    box.wt_commit({SHARED: edit_first(box.wt_shared(), box.rng)})
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out, OTHER)


@pytest.mark.parametrize("form", FORMS)
def test_ac2_from_branch_helper_edit_needs_flag(box, form):
    """`--from-branch`, закоммиченная правка помощника: без флага — отказ до записей с путём и флагом; с флагом — новый лок.

    Сценарий: лок формы `form`; в кодовую ветку закоммичена правка
    помощника общего файла. (а) Без `--accept-module-code` — отказ: вывод
    несёт «код вне тестовых функций tests/test_shared.py отличается от
    базы и от лока» и имя флага, последняя запись журнала называет путь и
    флаг; головы кодовой ветки, `origin`, ссылки документов и лок прежние,
    событий правки нет. (б) Та же команда с флагом проходит: перечень кода
    вне функций нового лока — строка общего файла с суммой новой головы и
    суммой базы, вывод несёт «… — принят», запись «правка планки» называет
    файл.

    Ловит мутацию: правка кода вне функций принимается при `--from-branch`
    молча без флага; отказ без флага случается после первой записи (или
    после отправки в `origin`); файл не назван в выводе или журнале;
    перечень кода вне функций не пересчитан при флаге.
    """
    box.lock(form)
    text = edit_helper(SHARED_SOURCE, box.rng)
    box.wt_commit({SHARED: text})
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out, refused_line(SHARED), FLAG)
    last = box.last_step()
    assert SHARED in last and FLAG in last, box.note(f"последняя запись журнала: {last}")

    out = box.amend(from_branch=True, flag=True)

    detail = assert_relocked(box, before, events, out)
    module = parse_module_code(box.lock_text(MODULE_NAME))
    assert module == {SHARED: (outside_digest(text), outside_digest(SHARED_SOURCE))}, \
        box.note(f"{module}\n{out}")
    assert accepted_line(SHARED) in out, box.note(out)
    assert names_file(detail, SHARED), box.note(detail)


@pytest.mark.parametrize("form", FORMS)
def test_ac2_worktree_committed_helper_edit_needs_flag(box, form):
    """Форма из рабочей копии: закоммиченная на кодовой ветке правка помощника плюс правка планки — без флага отказ, с флагом принято.

    Сценарий: лок формы `form`; в кодовую ветку закоммичена правка
    помощника общего файла (не этой командой); в рабочей копии выложена
    планка лока и дописан файл планки. (а) Без флага — отказ с путём
    общего файла; головы обеих веток, `origin` и лок прежние, событий
    правки нет. (б) С флагом — команда проходит, перечень кода вне функций
    нового лока несёт строку общего файла с суммой головы и суммой базы.

    Ловит мутацию: форма из рабочей копии принимает закоммиченную правку
    кода вне функций без флага (проверяет только байты рабочей копии
    против головы кодовой ветки).
    """
    box.lock(form)
    text = edit_helper(SHARED_SOURCE, box.rng)
    box.wt_commit({SHARED: text})
    box.materialize_lock()
    box.write_wt(box.plank_rel(PLANK_FILE), plank_source() + f"# правка {word(box.rng)}\n")
    before, events = box.heads(), len(box.amend_details())

    out = box.amend()

    assert_untouched(box, before, events, out, SHARED)

    out = box.amend(flag=True)

    assert_relocked(box, before, events, out)
    module = parse_module_code(box.lock_text(MODULE_NAME))
    assert module == {SHARED: (outside_digest(text), outside_digest(SHARED_SOURCE))}, \
        box.note(f"{module}\n{out}")


@pytest.mark.parametrize("form", FORMS)
def test_ac2_from_branch_docs_head_module_manifest_copy_replaced(box, form):
    """`--from-branch`: копия перечня кода вне функций на голове ссылки документов не входит в расхождение и заменяется пересчитанной.

    Сценарий: лок формы `form`. (а) На голову ссылки документов положен
    перечень кода вне функций со случайными суммами, кодовая ветка не
    менялась — отказ «нет расхождения», головы и лок прежние. (б) Затем в
    кодовую ветку закоммичена правка помощника; команда с флагом
    проходит, и перечень кода вне функций нового лока — пересчитанный по
    голове и базе, а не копия с головы ссылки документов.

    Ловит мутацию: перечень с головы ссылки документов входит в сравнение
    планки (копия сама по себе засчитана правкой) или попадает в лок как
    есть.
    """
    box.lock(form)
    forged = (f"{box.rng.getrandbits(256):064x} {box.rng.getrandbits(256):064x}"
              f"  {SHARED}\n")
    box.artifact_commit({f"{PLANK}/{MODULE_NAME}": forged}, "копия перечня на голове")
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out, "нет расхождения")

    text = edit_helper(SHARED_SOURCE, box.rng)
    box.wt_commit({SHARED: text})
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True, flag=True)

    assert_relocked(box, before, events, out)
    module = parse_module_code(box.lock_text(MODULE_NAME))
    assert module == {SHARED: (outside_digest(text), outside_digest(SHARED_SOURCE))}, \
        box.note(f"{module}\n{out}")


@pytest.mark.parametrize("form", FORMS)
def test_ac2_from_branch_dirty_shared_file_refused(box, form):
    """`--from-branch`: незакоммиченная правка общего файла — отказ с его путём, хотя долгоживущие файлы не расходятся.

    Сценарий: лок формы `form`; в кодовую ветку закоммичена годная правка
    функции задачи, а в рабочей копии поверх неё — ещё одна,
    незакоммиченная; файл задачи перечня файлов (форма `long`) с локом не
    расходится. Отказ называет `tests/test_shared.py`; головы и лок
    прежние, событий правки нет.

    Ловит мутацию: незакоммиченная правка общего файла не замечена
    (проверка стоит под условием расхождения долгоживущих файлов) — прогон
    берёт файл с диска, а лок сдвигается по голове.
    """
    box.lock(form)
    box.wt_commit({SHARED: edit_first(SHARED_SOURCE, box.rng)})
    box.write_wt(SHARED, edit_helper(box.wt_shared(), box.rng))
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out, SHARED)


@pytest.mark.parametrize("form", FORMS)
def test_ac2_from_branch_plank_only_edit_keeps_shared_lines(box, form):
    """`--from-branch`: правка только файла планки на ссылке документов — строки общего файла сохранены.

    Сценарий: лок формы `form`; коммитом в ссылку документов дописан файл
    планки, кодовая ветка не менялась. Команда проходит; строки
    `tests/test_shared.py::…` перечня функций нового лока побайтно равны
    прежним.

    Ловит мутацию: в ветке без правки общих файлов пересчёт перечня
    функций идёт только по перечню файлов — строки общих файлов выпадают.
    """
    box.lock(form)
    old = shared_lines(box.lock_text(FUNCS_NAME))
    box.artifact_commit({f"{PLANK}/{PLANK_FILE}": plank_source()
                         + f"# правка {word(box.rng)}\n"}, "правка планки")
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_relocked(box, before, events, out)
    new = shared_lines(box.lock_text(FUNCS_NAME))
    assert len(old) == 2 and new == old, box.note(f"было {old}, стало {new}\n{out}")


# ---------------------------------------------------------------- AC-3

@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("from_branch", [False, True])
def test_ac3_duplicate_task_function_refused(box, form, from_branch):
    """Функция задачи определена дважды на новой голове — отказ обеих форм до первой записи с файлом и идентификатором.

    Сценарий: лок формы `form`; общий файл дополнен ниже вторым `def
    test_ac1_first` (копия тела) — в рабочей копии либо коммитом кодовой
    ветки для `--from-branch`. Отказ называет
    `tests/test_shared.py::test_ac1_first`; головы кодовой ветки,
    `origin`, ссылки документов и лок прежние, событий правки нет.

    Ловит мутацию: команда полагается на гейт Т6а-1 и пропускает
    повторное определение — перечень функций считается по одному из двух
    `def`, и лок сдвигается.
    """
    box.lock(form)
    start = SHARED_SOURCE.index("def test_ac1_first():")
    block = SHARED_SOURCE[start:SHARED_SOURCE.index("\n\n\n", start)]
    text = SHARED_SOURCE + "\n\n" + block + "\n"
    if from_branch:
        box.wt_commit({SHARED: text})
    else:
        box.write_wt(SHARED, text)
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=from_branch)

    assert_untouched(box, before, events, out, FIRST)
