"""`amend-tests` по функциям: пересчёт перечня функций задачи в новый лок, разница функций в записи «правка планки», обращение с файлом перечня (ADR-0033 п.10; AC-7, AC-8).

Группа: долгоживущий
Красен до реализации: `amend-tests` не знает перечня функций — новый лок не несёт пересчитанного `long_lived_functions.sha256.txt`, запись «правка планки» не называет функций, файл перечня обращается как обычный файл планки, а неразбираемый файл и испорченный перечень функций лока не останавливают команду.

Стенд — песочница переходов на настоящем git
(`tests.test_long_lived_transitions._TransitionSandbox`: пульт со
ссылкой документов, bare `origin`, рабочая копия кодовой ветки). Держит
связку «команда `amend.cmd_amend_tests` (рабочая копия и `--from-branch`)
— кодовая ветка и её голова в `origin` — ссылка документов — лок — журнал».
Задача в `in_dev`; кодовая ветка несёт долгоживущий файл задачи с тремя
тестовыми функциями и помощником; лок кладётся тестом сам: перечень
файлов, перечень функций (или его нет — лок до этой задачи) одним
коммитом ссылки документов и `tests_locked_sha` на её голову. Ожидаемые
суммы функций считаются здесь независимо от реализации (правило
требования 2). Сухой сбор и прогон планки (дочерний pytest) исполняет
сама команда, не тест.

Два теста держат прежнее поведение и зелены уже до реализации: лок без
перечня функций остаётся без него, внешний проект не пересчитывает файл
(AC-7); остальные красны по причине маркера выше. Провалидировано
временным стабом реализации (снят, не закоммичен): все тесты файла
зелёные.

Наблюдаются вывод команды (`SystemExit` отказа), головы кодовой ветки, её
копии в `origin` и ссылки документов, `tests_locked_sha`, деревья лока и
записи «правка планки». Имена функций и слова правок — из `random`; зерно
печатается и входит в текст провала.
"""
import hashlib
import random
import shutil
import string
import tempfile
from pathlib import Path

import pytest

from orchestrator import amend, config, store, workspace
from orchestrator.advance_gates import acceptance as acceptance_gates
from scripts import guard
from tests.fixtures import _sandbox
from tests.sandbox import artel_target_entry, init_bare_origin
from tests.test_git_fixation import RealPultGitTest
from tests.test_long_lived_transitions import (SPEC_TEXT, _TransitionSandbox,
                                                capture_call, plank_source)

pytestmark = pytest.mark.size("medium")

PLANK = "acceptance_tests"
PLANK_FILE = "test_ac1_plank.py"
FILES_NAME = "long_lived.sha256.txt"
FUNCS_NAME = "long_lived_functions.sha256.txt"
REFUSED = "SystemExit"
GROUPS = ("добавлены", "изменены", "удалены")
UNCHANGED = "функции без изменений"

OWN_HEAD = '''"""Фикстура долгоживущего файла задачи.

Группа: долгоживущий
"""


def helper():
    return {helper}
'''

OWN_FUNCTION = '''

def test_ac1_{name}():
    """Фикстурная функция.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    value = {value}
    assert value == {value}
'''

LONE_CR = "# пометка\r# вторая часть строки\n"


def word(rng: random.Random, size: int = 8) -> str:
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(size))


def own_source(functions: dict[str, int], helper: int = 1) -> str:
    return OWN_HEAD.format(helper=helper) + "".join(
        OWN_FUNCTION.format(name=name, value=value)
        for name, value in functions.items())


def manual_digests(path: str, data: bytes) -> dict[str, str]:
    """{`<путь>::<имя>`: sha256} по требованию 2, независимо от
    реализации: строки — сегменты по байту `\\n` со своим `\\n`, от первого
    декоратора по `end_lineno` узла."""
    chunks = data.split(b"\n")
    lines = [chunk + b"\n" for chunk in chunks[:-1]] + [chunks[-1]]
    digests = {}
    for name, node in guard.qualified_test_methods(data.decode("utf-8")).items():
        start = node.decorator_list[0].lineno if node.decorator_list else node.lineno
        digests[f"{path}::{name}"] = hashlib.sha256(
            b"".join(lines[start - 1:node.end_lineno])).hexdigest()
    return digests


def render_functions(digests: dict[str, str]) -> str:
    return "".join(f"{digests[ident]}  {ident}\n" for ident in sorted(digests))


def parse_lines(text: str) -> dict[str, str]:
    """Строки `<sha256>␣␣<идентификатор>` — разбор здесь, без guard."""
    found = {}
    for line in text.splitlines():
        digest, _sep, ident = line.partition("  ")
        found[ident] = digest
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


class AmendFunctionsSandbox(_TransitionSandbox):
    """`_TransitionSandbox` с локом, положенным тестом: кодовая ветка несёт
    долгоживущий файл задачи; задача в `in_dev`."""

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
        (self.root / "tests" / "test_base.py").write_text(
            '"""Файл tests/ базы."""\n\n\ndef test_base():\n    assert True\n',
            encoding="utf-8")
        self.git("add", "tests")
        self.git("commit", "-q", "-m", "база: tests/")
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
        self.functions = {word(self.rng): n for n in range(1, 4)}
        self.own_text = own_source(self.functions)
        self.set_row(state="tests_writing")

    def note(self, text: str = "") -> str:
        return f"зерно: {self.seed}; {text}"

    def ident(self, name: str) -> str:
        return f"{self.own}::test_ac1_{name}"

    def docs_ref(self) -> str:
        return f"refs/artifacts/{self.TASK}"

    def rev(self, ref: str) -> str:
        found = self.git("for-each-ref", "--format=%(objectname)", ref).strip()
        return found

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

    def own_functions_text(self, text: str | None = None) -> str:
        data = (text or self.own_text).encode("utf-8")
        return render_functions(manual_digests(self.own, data))

    def lock(self, functions: str | None = "own", files: dict | None = None) -> str:
        """Лок, положенный тестом. Кодовая ветка несёт файл задачи
        (`files` не задан) и отправлена в `origin`; перечень файлов — его
        сумма (или `files`); перечень функций — по файлу задачи (`"own"`),
        данный текст или без файла (`None`)."""
        if files is None:
            self.wt_commit({self.own: self.own_text})
            files = {self.own: hashlib.sha256(self.own_text.encode("utf-8")).hexdigest()}
        self.wt_git("push", "-q", "origin", f"{self.branch}:{self.branch}")
        docs = {f"{PLANK}/{FILES_NAME}": guard.render_long_lived_manifest(files)}
        if functions == "own":
            functions = self.own_functions_text()
        if functions is not None:
            docs[f"{PLANK}/{FUNCS_NAME}"] = functions
        self.artifact_commit(docs, "лок, положенный тестом")
        locked = self.rev(self.docs_ref())
        self.set_row(state="in_dev", tests_locked_sha=locked)
        return locked

    def write_wt(self, rel: str, text: str) -> None:
        path = self.wt / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def heads(self) -> tuple:
        return (self.rev(f"refs/heads/{self.branch}"), self.rev(self.docs_ref()),
                self.row()["tests_locked_sha"], self.origin_head())

    def amend_details(self) -> list[str]:
        return [row["detail"] or "" for row in store.task_steps(store.db(), self.TASK)
                if row["action"] == amend.AMEND_ACTION]

    def amend(self, from_branch: bool = False) -> str:
        return capture_call(amend.cmd_amend_tests, self.TASK,
                            f"правка {word(self.rng)}", from_branch=from_branch)

    def lock_functions(self) -> str | None:
        return self.tree_text(self.row()["tests_locked_sha"], self.plank_rel(FUNCS_NAME))

    def as_external(self) -> str:
        """Задача переведена во вымышленный внешний проект с профилем
        тестов артели: клон проекта — тот же репозиторий песочницы
        (символьная ссылка), рабочая копия заведена заново в области
        проекта."""
        name = f"ext{word(self.rng, 6)}"
        config.TARGETS.write_text(
            config.TARGETS.read_text(encoding="utf-8").rstrip("\n") + "\n"
            + artel_target_entry(name=name), encoding="utf-8")
        clone = config.PROJECTS / name / "repo"
        clone.parent.mkdir(parents=True, exist_ok=True)
        clone.symlink_to(self.root, target_is_directory=True)
        self.git("worktree", "remove", "--force", str(self.wt))
        self.set_row(target=name)
        self.wt, error = workspace.ensure(self.TASK, self.branch)
        if error is not None:
            raise RuntimeError(f"рабочая копия внешнего проекта не заведена: {error}")
        return name


@pytest.fixture
def box():
    yield from _sandbox(AmendFunctionsSandbox)


def assert_untouched(box, before: tuple, events: int, out: str, *needles: str) -> None:
    assert REFUSED in out, box.note(f"команда не отказала:\n{out}")
    for needle in needles:
        assert needle in out, box.note(f"отказ не называет {needle}:\n{out}")
    assert box.heads() == before, box.note(f"головы или лок сдвинуты:\n{out}")
    assert len(box.amend_details()) == events, box.note(f"есть событие правки:\n{out}")


def assert_relocked(box, before: tuple, events: int, out: str) -> str:
    """Команда прошла: лок сдвинут, одно новое событие правки; деталь."""
    assert REFUSED not in out, box.note(out)
    assert box.heads()[2] != before[2], box.note(f"лок не сдвинут:\n{out}")
    details = box.amend_details()
    assert len(details) == events + 1, box.note(out)
    return details[-1]


def edit_functions(box) -> tuple[str, dict]:
    """Правка тела первой функции, новая функция, удаление последней:
    (текст, {группа: идентификатор})."""
    names = list(box.functions)
    added = word(box.rng)
    functions = dict(box.functions)
    functions[names[0]] = 10 + box.rng.randrange(1000)
    del functions[names[-1]]
    functions[added] = 7
    return own_source(functions), {"изменены": box.ident(names[0]),
                                   "добавлены": box.ident(added),
                                   "удалены": box.ident(names[-1])}


def assert_new_lock_recomputed(box, text: str, out: str) -> None:
    functions = box.lock_functions()
    assert functions is not None, box.note(f"в новом локе нет перечня функций:\n{out}")
    assert parse_lines(functions) == manual_digests(box.own, text.encode("utf-8")), \
        box.note(f"перечень нового лока:\n{functions}\n{out}")


# ---------------------------------------------------------------- AC-7

def test_ac7_worktree_recomputes_functions_and_names_groups(box):
    """Рабочая копия: правка тела, новая функция и удаление другой — новый лок несёт пересчитанный перечень функций, запись называет группы.

    Сценарий: лок с перечнем функций файла задачи; в рабочей копии тело
    первой функции правлено, добавлена новая тестовая функция, удалена
    последняя. Команда проходит; перечень функций в дереве нового лока —
    суммы файла головы кодовой ветки; последняя запись «правка планки»
    ставит идентификаторы в группы «добавлены», «изменены», «удалены».

    Ловит мутацию: перечень функций не пересчитан (в новом локе прежний
    или его нет — следующий рубеж отказывает на законной правке);
    перечень расширен без строки в журнале.
    """
    box.lock()
    before, events = box.heads(), len(box.amend_details())
    text, groups = edit_functions(box)
    box.write_wt(box.own, text)

    out = box.amend()

    detail = assert_relocked(box, before, events, out)
    assert_new_lock_recomputed(box, text, out)
    for group, ident in groups.items():
        assert in_group(detail, group, ident), box.note(f"{ident} не в «{group}»: {detail}")


def test_ac7_worktree_hand_edited_function_manifest_refused(box):
    """Ручная правка перечня функций в рабочей копии — отказ с именем файла, лок не сдвинут.

    Сценарий: лок с перечнем функций; в рабочей копии рядом с годной
    правкой файла задачи перечень функций переписан (сумма первой
    функции заменена). Отказ называет `long_lived_functions.sha256.txt`;
    головы кодовой ветки, `origin`, ссылки документов и лок прежние,
    событий правки не прибавилось.

    Ловит мутацию: ручная правка перечня функций принята как правка
    файла планки — перечень в обход пересчёта уезжает в лок.
    """
    box.lock()
    before, events = box.heads(), len(box.amend_details())
    edited, _groups = edit_functions(box)
    box.write_wt(box.own, edited)
    forged = render_functions({ident: "0" * 64 for ident in
                               manual_digests(box.own, box.own_text.encode("utf-8"))})
    box.write_wt(box.plank_rel(PLANK_FILE), plank_source())
    box.write_wt(box.plank_rel(FILES_NAME), guard.render_long_lived_manifest(
        {box.own: hashlib.sha256(box.own_text.encode("utf-8")).hexdigest()}))
    box.write_wt(box.plank_rel(FUNCS_NAME), forged)

    out = box.amend()

    assert_untouched(box, before, events, out, FUNCS_NAME)


def test_ac7_worktree_missing_function_manifest_is_not_removal(box):
    """Перечня функций нет на диске рабочей копии — он не считается удалённым, новый лок несёт пересчитанный.

    Сценарий: лок с перечнем функций; в рабочей копии планка выложена
    без файла перечня функций, файл задачи правлен. Команда проходит;
    перечень функций нового лока — суммы новой головы.

    Ловит мутацию: отсутствие файла на диске засчитано удалением файла
    планки — новый лок теряет перечень функций, и задача молча
    становится «локом до этой задачи».
    """
    box.lock()
    before, events = box.heads(), len(box.amend_details())
    text, _groups = edit_functions(box)
    box.write_wt(box.own, text)
    box.write_wt(box.plank_rel(PLANK_FILE), plank_source())

    out = box.amend()

    assert_relocked(box, before, events, out)
    assert_new_lock_recomputed(box, text, out)


def test_ac7_worktree_lone_carriage_return_refused_before_code_commit(box):
    """Правка, после которой файл задачи несёт одиночный `\\r`, — отказ с путём до коммита кодовой ветки.

    Сценарий: лок с перечнем функций; в рабочей копии файл задачи
    правлен и несёт строку комментария с `\\r` без `\\n` (сухой сбор
    такую форму собирает, чтение текстом превращает `\\r` в `\\n`).
    Отказ называет путь файла; головы кодовой ветки, `origin`, ссылки
    документов и лок прежние, событий правки нет.

    Ловит мутацию: разбор идёт по тексту, а не по байтам рабочей копии
    (форма принимается), или пересчёт с отказом идёт после коммита
    кодовой ветки (голова сдвинута).
    """
    box.lock()
    before, events = box.heads(), len(box.amend_details())
    text, _groups = edit_functions(box)
    box.write_wt(box.own, text + LONE_CR)

    out = box.amend()

    assert_untouched(box, before, events, out, box.own)


def test_ac7_worktree_corrupt_lock_function_manifest_refused(box):
    """Испорченный перечень функций в дереве лока — отказ `amend-tests` с причиной до записей.

    Сценарий: лок несёт перечень функций из мусорной строки; в рабочей
    копии — годная правка файла задачи. Отказ; головы кодовой ветки,
    `origin`, ссылки документов и лок прежние, событий правки нет.

    Ловит мутацию: испорченный перечень функций лока принят за «перечня
    нет» — команда прежняя, лок сдвинут без перечня функций.
    """
    box.lock(functions=f"мусор {word(box.rng)}\n")
    before, events = box.heads(), len(box.amend_details())
    text, _groups = edit_functions(box)
    box.write_wt(box.own, text)

    out = box.amend()

    assert_untouched(box, before, events, out)


def test_ac7_worktree_function_manifest_file_under_old_lock_refused(box):
    """Задача, залоченная до этой задачи: файл с именем перечня функций в планке рабочей копии — отказ, а не занесение в лок.

    Сценарий: лок без перечня функций; в рабочей копии планка выложена
    с добавленным файлом `long_lived_functions.sha256.txt` (годные строки
    по файлу задачи). Отказ называет файл; головы, лок прежние, событий
    правки нет.

    Ловит мутацию: файл с именем перечня у старого лока принят как
    перечень (или как обычный файл планки) — лок сдвинут, и задача
    обретает перечень функций в обход выхода из `tests_writing`.
    """
    box.lock(functions=None)
    before, events = box.heads(), len(box.amend_details())
    box.write_wt(box.plank_rel(PLANK_FILE), plank_source())
    box.write_wt(box.plank_rel(FILES_NAME), guard.render_long_lived_manifest(
        {box.own: hashlib.sha256(box.own_text.encode("utf-8")).hexdigest()}))
    box.write_wt(box.plank_rel(FUNCS_NAME), box.own_functions_text())

    out = box.amend()

    assert_untouched(box, before, events, out, FUNCS_NAME)


def test_ac7_worktree_helper_only_edit_says_functions_unchanged(box):
    """Правка только тела помощника вне тестовых функций — запись «правка планки» несёт «функции без изменений».

    Сценарий: лок с перечнем функций; в рабочей копии правлено только
    тело помощника `helper` файла задачи. Команда проходит; деталь
    последней записи «правка планки» несёт «функции без изменений»,
    перечень функций нового лока равен прежнему.

    Ловит мутацию: пустая разница функций не названа «функции без
    изменений» (строки о функциях в записи нет).
    """
    box.lock()
    before, events = box.heads(), len(box.amend_details())
    text = own_source(box.functions, helper=2 + box.rng.randrange(100))
    box.write_wt(box.own, text)

    out = box.amend()

    detail = assert_relocked(box, before, events, out)
    assert UNCHANGED in detail, box.note(detail)
    assert_new_lock_recomputed(box, text, out)


def test_ac7_worktree_lock_without_function_manifest_stays_without(box):
    """Задача с локом без перечня функций — новый лок перечня функций не несёт.

    Сценарий: лок без файла перечня функций (лок до этой задачи); в
    рабочей копии — годная правка файла задачи. Команда проходит; в
    дереве нового лока файла перечня функций нет.

    Ловит мутацию: область `amend-tests` определяется не ответом функции
    чтения — перечень функций создаётся у задачи, залоченной до этой
    задачи.
    """
    box.lock(functions=None)
    before, events = box.heads(), len(box.amend_details())
    text, _groups = edit_functions(box)
    box.write_wt(box.own, text)

    out = box.amend()

    assert_relocked(box, before, events, out)
    assert box.lock_functions() is None, box.note(out)


def test_ac7_worktree_plank_only_keeps_empty_function_manifest(box):
    """Пустые перечни файлов и функций лока, правится только файл планки — пустой перечень функций сохранён и в сравнение не входит.

    Сценарий: у задачи нет долгоживущих файлов, лок — пустой перечень
    файлов и пустой перечень функций. (а) В рабочей копии правлен только
    файл планки, файла перечня функций на диске нет: команда проходит, в
    новом локе перечень функций — пустой файл. (б) Затем планка на диске
    совпадает с локом, перечня функций на диске нет: отказ «нет
    изменений», лок прежний.

    Ловит мутацию: пустой перечень функций теряется при правке одной
    планки; его отсутствие на диске засчитано правкой планки.
    """
    box.lock(functions="", files={})
    before, events = box.heads(), len(box.amend_details())
    edited = plank_source() + f"# правка {word(box.rng)}\n"
    box.write_wt(box.plank_rel(PLANK_FILE), edited)

    out = box.amend()

    assert_relocked(box, before, events, out)
    assert box.lock_functions() == "", box.note(out)

    before, events = box.heads(), len(box.amend_details())
    box.write_wt(box.plank_rel(PLANK_FILE), edited)
    out = box.amend()
    assert_untouched(box, before, events, out, "нет изменений")


def test_ac7_external_project_function_file_not_recomputed(box):
    """Задача вымышленного внешнего проекта с файлом перечня функций в дереве лока — `amend-tests` прежний, файл не пересчитывается.

    Сценарий: задача переведена во внешний проект с профилем тестов;
    лок несёт `long_lived_functions.sha256.txt` с устаревшими суммами;
    в рабочей копии — годная правка файла задачи. Команда проходит; файл
    в дереве нового лока побайтно прежний.

    Ловит мутацию: область `amend-tests` определяется наличием файла, а
    не признаком артели — перечень у внешнего проекта пересчитан.
    """
    box.as_external()
    stale = render_functions({box.ident(name): "1" * 64 for name in box.functions})
    box.lock(functions=stale)
    before, events = box.heads(), len(box.amend_details())
    text, _groups = edit_functions(box)
    box.write_wt(box.own, text)

    out = box.amend()

    assert_relocked(box, before, events, out)
    assert box.lock_functions() == stale, box.note(out)


# ---------------------------------------------------------------- AC-8

def test_ac8_from_branch_recomputes_and_replaces_docs_head_copy(box):
    """`--from-branch`: правка функции в кодовой ветке — новый лок несёт пересчитанный перечень, копия с головы ссылки документов заменена.

    Сценарий: лок с перечнем функций; правка тела первой функции
    закоммичена в кодовую ветку; на голову ссылки документов положен
    перечень функций, отличный от лока (суммы нулей). Команда проходит;
    перечень нового лока — суммы головы кодовой ветки, не копия с
    головы; деталь записи «правка планки» ставит первую функцию в
    «изменены».

    Ловит мутацию: перечень функций с головы ссылки документов попадает
    в лок как есть (или входит в расхождение планки).
    """
    box.lock()
    names = list(box.functions)
    functions = dict(box.functions)
    functions[names[0]] = 10 + box.rng.randrange(1000)
    text = own_source(functions)
    box.wt_commit({box.own: text})
    box.artifact_commit({f"{PLANK}/{FUNCS_NAME}": render_functions(
        {ident: "0" * 64 for ident in manual_digests(box.own, text.encode("utf-8"))})},
        "перечень функций на голове, отличный от лока")
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    detail = assert_relocked(box, before, events, out)
    assert_new_lock_recomputed(box, text, out)
    assert in_group(detail, "изменены", box.ident(names[0])), box.note(detail)


def test_ac8_from_branch_plank_only_keeps_empty_function_manifest(box):
    """`--from-branch` при пустых перечнях лока: правка только файла планки — пустой перечень функций сохранён, его копия с головы в сравнение не входит.

    Сценарий: лок — пустой перечень файлов и пустой перечень функций.
    (а) На голову ссылки документов положен перечень функций с одной
    строкой (отличный от лока) без иной правки: отказ «нет расхождения»,
    лок прежний. (б) Затем коммитом в ссылку документов правлен файл
    планки: команда проходит, в новом локе перечень функций — пустой
    файл.

    Ловит мутацию: в ветке без долгоживущих файлов перечень функций
    сравнивается как обычный файл планки — копия с головы сама по себе
    засчитана правкой и уезжает в лок.
    """
    box.lock(functions="", files={})
    box.artifact_commit({f"{PLANK}/{FUNCS_NAME}": render_functions(
        {f"tests/test_x_{word(box.rng)}.py::test_y": "2" * 64})},
        "копия перечня функций на голове")
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out, "нет расхождения")

    box.artifact_commit({f"{PLANK}/{PLANK_FILE}": plank_source()
                         + f"# правка {word(box.rng)}\n"}, "правка планки")
    before, events = box.heads(), len(box.amend_details())
    out = box.amend(from_branch=True)
    assert_relocked(box, before, events, out)
    assert box.lock_functions() == "", box.note(out)


def test_ac8_from_branch_lone_carriage_return_refused_before_push(box):
    """`--from-branch`: файл задачи с одиночным `\\r`, закоммиченный в кодовую ветку, — отказ с путём до отправки головы в `origin`.

    Сценарий: лок с перечнем функций, кодовая ветка в `origin`; затем в
    кодовую ветку закоммичена правка файла задачи со строкой, несущей
    `\\r` без `\\n`. Отказ называет путь; голова кодовой ветки в
    `origin`, голова ссылки документов и лок прежние, событий правки нет.

    Ловит мутацию: отправка в `origin` до проверки разбора — голова с
    неразбираемым файлом уходит в `origin`.
    """
    box.lock()
    text, _groups = edit_functions(box)
    box.wt_commit({box.own: text + LONE_CR})
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out, box.own)


def test_ac8_from_branch_function_manifest_file_under_old_lock_refused(box):
    """`--from-branch`, задача залочена до этой задачи: файл с именем перечня функций на голове ссылки документов — отказ.

    Сценарий: лок без перечня функций; в кодовую ветку закоммичена
    годная правка файла задачи, на голову ссылки документов положен
    `long_lived_functions.sha256.txt` с годными строками. Отказ называет
    файл; голова в `origin`, голова ссылки документов и лок прежние,
    событий правки нет.

    Ловит мутацию: проверка перечня функций стоит только в форме рабочей
    копии — `--from-branch` заносит файл перечня у старого лока в лок.
    """
    box.lock(functions=None)
    text, _groups = edit_functions(box)
    box.wt_commit({box.own: text})
    box.artifact_commit({f"{PLANK}/{FUNCS_NAME}": box.own_functions_text(text)},
                        "файл перечня функций у старого лока")
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out, FUNCS_NAME)


def test_ac8_from_branch_corrupt_lock_function_manifest_refused_before_push(box):
    """`--from-branch`: испорченный перечень функций в дереве лока — отказ до записей и до отправки в `origin`.

    Сценарий: лок несёт мусорный перечень функций; в кодовую ветку
    закоммичена годная правка файла задачи. Отказ; голова кодовой ветки
    в `origin`, голова ссылки документов и лок прежние, событий правки
    нет.

    Ловит мутацию: проверка испорченного перечня функций стоит только в
    форме рабочей копии — `--from-branch` отправляет голову в `origin` и
    сдвигает лок.
    """
    box.lock(functions=f"мусор {word(box.rng)}\n")
    text, _groups = edit_functions(box)
    box.wt_commit({box.own: text})
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    assert_untouched(box, before, events, out)


def test_ac8_from_branch_helper_only_edit_says_functions_unchanged(box):
    """`--from-branch`: правка только тела помощника, закоммиченная в кодовую ветку, — запись несёт «функции без изменений».

    Сценарий: лок с перечнем функций; в кодовую ветку закоммичена правка
    тела `helper` файла задачи. Команда проходит; деталь последней
    записи «правка планки» несёт «функции без изменений».

    Ловит мутацию: пустая разница функций в форме `--from-branch` не
    названа «функции без изменений».
    """
    box.lock()
    text = own_source(box.functions, helper=2 + box.rng.randrange(100))
    box.wt_commit({box.own: text})
    before, events = box.heads(), len(box.amend_details())

    out = box.amend(from_branch=True)

    detail = assert_relocked(box, before, events, out)
    assert UNCHANGED in detail, box.note(detail)
