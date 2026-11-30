"""Перечень функций задачи на выходе из `tests_writing`, его чтение «чей это тест» и сверка функций на пяти рубежах (ADR-0033 п.9; AC-3 — AC-6).

Группа: долгоживущий
Красен до реализации: выход из `tests_writing` не пишет `long_lived_functions.sha256.txt`, функции `acceptance.long_lived_functions_manifest` нет, узел сверки рубежей не сверяет функции — тесты падают на отсутствии файла в дереве лока, на `AttributeError` и на переходах, которые проходят при правленой функции.

Стенд — песочница переходов на настоящем git
(`tests.test_long_lived_transitions._TransitionSandbox`: пульт с
ссылкой документов, bare `origin`, рабочая копия кодовой ветки); её база
несёт общий файл `tests/test_shared.py` с тремя зелёными тестовыми
функциями. Держит связку «выход из `tests_writing` — коммит лока в
ссылке документов — журнал» (AC-3) и «дерево лока — общий узел сверки —
переходы `fsm.cmd_advance`/`fsm.cmd_approve`/тело гейта мержа» (AC-4 —
AC-6). Гейты переходов вне предмета подменены проходом в самой песочнице;
лок каталога `acceptance_tests/` и прогон планки — настоящие (дочерний
pytest прогона планки заводит сам пульт на рубеже, не тест).

Три теста держат прежнее поведение и зелены уже до реализации: выход
внешнего проекта без перечня функций (AC-3), проход пяти рубежей при
правке вне функций перечня (AC-4), прежняя сверка файлов у лока без
перечня функций (AC-5); остальные красны по причине маркера ниже.
Провалидировано временным стабом реализации (снят, не закоммичен): все
тесты файла зелёные.

Лок, кроме AC-3, кладётся тестом сам: коммит перечней в ссылку документов
и `tests_locked_sha` на её голову. Ожидаемые суммы функций считаются здесь
независимо от реализации (`manual_digests`, правило требования 2). Слова
правок — из `random`; зерно печатается и входит в текст провала.
"""
import hashlib
import random
import re
import shutil
import string
import tempfile
from pathlib import Path

import pytest

from orchestrator import config, store, workspace
from orchestrator.advance_gates import acceptance as acceptance_gates
from orchestrator.advance_gates import tests_writing
from scripts import guard
from tests.fixtures import _sandbox
from tests.sandbox import artel_target_entry, declare_target, init_bare_origin
from tests.test_git_fixation import RealPultGitTest
from tests.test_long_lived_transitions import (SPEC_TEXT, _TransitionSandbox,
                                                plank_source)

pytestmark = pytest.mark.size("medium")

PLANK = "acceptance_tests"
FILES_NAME = "long_lived.sha256.txt"
FUNCS_NAME = "long_lived_functions.sha256.txt"
SHARED = "tests/test_shared.py"
WRITTEN = "перечень долгоживущих тестов записан"
LOCK_REFUSAL = "лок приёмочных тестов"
IMPOSSIBLE = "сверка невозможна"

SHARED_SOURCE = '''"""Общий файл tests/ базы ветки: три зелёные тестовые функции."""


def test_ac1_first():
    """Первая функция перечня."""
    value = 1
    assert value == 1


def test_ac1_second():
    """Вторая функция перечня."""
    value = 2
    assert value == 2


# комментарий файла вне функций перечня


def test_ac1_third():
    """Третья функция, вне перечня."""
    value = 3
    assert value == 3
'''

FIRST = f"{SHARED}::test_ac1_first"
SECOND = f"{SHARED}::test_ac1_second"

OWN_HEAD = '''"""Фикстура долгоживущего файла задачи.

Группа: долгоживущий
"""
'''

OWN_FUNCTION = '''

def test_ac1_{name}():
    """Фикстурная функция.

    Ловит мутацию: фикстура песочницы — сумма перестаёт совпадать.
    """
    value = {value}
    assert value == {value}
'''

OWN_HELPER_ONLY = OWN_HEAD + '''

def helper():
    return 1
'''


def word(rng: random.Random, size: int = 8) -> str:
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(size))


def own_source(names) -> str:
    return OWN_HEAD + "".join(OWN_FUNCTION.format(name=name, value=n)
                              for n, name in enumerate(names, start=1))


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


class FunctionsSandbox(_TransitionSandbox):
    """`_TransitionSandbox`, у которого база ветки несёт `SHARED_SOURCE`;
    задача в `tests_writing`, планка — один разовый файл."""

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
        self.set_row(state="tests_writing")

    def note(self, text: str = "") -> str:
        return f"зерно: {self.seed}; {text}"

    def docs_ref(self) -> str:
        return f"refs/artifacts/{self.TASK}"

    def docs_head(self) -> str:
        return self.git("rev-parse", self.docs_ref()).strip()

    def plank_rel(self, name: str) -> str:
        directory = acceptance_gates.long_lived_manifest_rel(self.TASK).rsplit("/", 1)[0]
        return f"{directory}/{name}"

    def tree_text(self, rev: str, rel: str) -> str | None:
        """Текст `rel` в дереве `rev`; `None` — пути там нет."""
        if not self.git("ls-tree", "--name-only", rev, "--", rel).strip():
            return None
        return self.git("show", f"{rev}:{rel}")

    def lock(self, files: dict | None, functions: str | None,
             state: str = "in_dev") -> str:
        """Лок, положенный тестом: перечень файлов `files` ({путь: сумма};
        `None` — без файла) и текст перечня функций (`None` — без файла)
        одним коммитом ссылки документов; `tests_locked_sha` — её голова."""
        docs = {}
        if files is not None:
            docs[f"{PLANK}/{FILES_NAME}"] = guard.render_long_lived_manifest(files)
        if functions is not None:
            docs[f"{PLANK}/{FUNCS_NAME}"] = functions
        self.artifact_commit(docs, "лок, положенный тестом")
        locked = self.docs_head()
        self.set_row(state=state, tests_locked_sha=locked)
        return locked

    def shared_functions(self, *idents: str) -> str:
        digests = manual_digests(SHARED, SHARED_SOURCE.encode("utf-8"))
        return render_functions({i: digests[i] for i in idents})

    def journal_rows(self, action: str) -> list[str]:
        return [row["detail"] or "" for row in store.task_steps(store.db(), self.TASK)
                if row["action"] == action]

    def boundaries(self):
        return (("in_dev -> verifying", self.advance_in_dev, "in_dev"),
                ("verifying -> review", self.advance_verifying, "verifying"),
                ("review -> acceptance", self.advance_review, "review"),
                ("approve из acceptance", self.approve_acceptance, "acceptance"))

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
    yield from _sandbox(FunctionsSandbox)


# ---------------------------------------------------------------- AC-3

def test_ac3_exit_writes_function_manifest_in_lock_commit(box):
    """Выход из `tests_writing` задачи артели кладёт перечень функций в дерево коммита лока рядом с прежним перечнем файлов.

    Сценарий: кодовая ветка несёт два долгоживущих файла задачи — с
    2–4 тестовыми функциями (имена случайные) и без тестовых функций.
    После выхода (`in_dev`): перечень файлов в дереве лока побайтно
    равен прежнему формату с суммами байтов обоих файлов; перечень
    функций — по строке на каждую функцию первого файла с суммой по
    требованию 2, строк второго файла нет; запись «перечень долгоживущих
    тестов записан» называет число функций.

    Ловит мутацию: перечень функций пишется отдельным коммитом после
    лока (в дереве `tests_locked_sha` его нет); меняется перечень файлов
    (строки функций попали в него); в деталь записи не дописано число
    функций.
    """
    names = [f"{word(box.rng)}_{n}" for n in range(box.rng.randint(2, 4))]
    empty_own = f"tests/test_{box.TASK.lower()}_beta.py"
    own_text = own_source(names)
    box.wt_commit({box.own: own_text, empty_own: OWN_HELPER_ONLY})

    out = box.exit_tests_writing()

    assert box.state() == "in_dev", box.note(out)
    locked = box.row()["tests_locked_sha"]
    files = {box.own: hashlib.sha256(own_text.encode("utf-8")).hexdigest(),
             empty_own: hashlib.sha256(OWN_HELPER_ONLY.encode("utf-8")).hexdigest()}
    assert box.tree_text(locked, box.plank_rel(FILES_NAME)) == \
        guard.render_long_lived_manifest(files), box.note(out)
    functions = box.tree_text(locked, box.plank_rel(FUNCS_NAME))
    assert functions is not None, box.note(f"перечня функций нет в дереве лока\n{out}")
    expected = manual_digests(box.own, own_text.encode("utf-8"))
    assert len(expected) == len(names), box.note("фикстура: число функций")
    assert parse_lines(functions) == expected, box.note(functions)
    assert [line.partition("  ")[2] for line in functions.splitlines()] == \
        sorted(expected), box.note(functions)
    details = box.journal_rows(WRITTEN)
    count = len(names)
    assert any(re.search(rf"(?<![\w]){count}\s+функц|функц\w*\W+{count}(?![\w])", d)
               for d in details), box.note(f"{details}")


def test_ac3_exit_without_long_lived_files_writes_empty_function_manifest(box):
    """Задача без долгоживущих файлов — в дереве лока пустой перечень функций.

    Сценарий: кодовая ветка без файлов задачи; выход из `tests_writing`
    проходит; в дереве `tests_locked_sha` перечень файлов пуст и файл
    перечня функций есть и пуст; запись «перечень долгоживущих тестов
    записан» называет ноль функций.

    Ловит мутацию: перечень функций не пишется при нуле функций — его
    отсутствие в дереве лока читается как «лок до этой задачи».
    """
    out = box.exit_tests_writing()

    assert box.state() == "in_dev", box.note(out)
    locked = box.row()["tests_locked_sha"]
    assert box.tree_text(locked, box.plank_rel(FILES_NAME)) == "", box.note(out)
    assert box.tree_text(locked, box.plank_rel(FUNCS_NAME)) == "", box.note(out)
    details = box.journal_rows(WRITTEN)
    assert any(re.search(r"(?<![\w])0\s+функц|функц\w*\W+0(?![\w])", d)
               for d in details), box.note(f"{details}")


def test_ac3_external_project_exit_writes_no_function_manifest(box):
    """Задача вымышленного внешнего проекта — перечня функций в дереве лока нет, перечень файлов прежний.

    Сценарий: задача переведена во внешний проект с профилем тестов
    (клон — тот же репозиторий песочницы); кодовая ветка несёт
    долгоживущий файл задачи с тестовыми функциями. Выход проходит; в
    дереве лока перечень файлов — сумма байтов файла, файла перечня
    функций нет.

    Ловит мутацию: перечень функций пишется у внешнего проекта (область
    требования 1 определяется не признаком артели).
    """
    box.as_external()
    own_text = own_source([word(box.rng), word(box.rng)])
    box.wt_commit({box.own: own_text})

    out = box.exit_tests_writing()

    assert box.state() == "in_dev", box.note(out)
    locked = box.row()["tests_locked_sha"]
    assert box.tree_text(locked, box.plank_rel(FILES_NAME)) == \
        guard.render_long_lived_manifest(
            {box.own: hashlib.sha256(own_text.encode("utf-8")).hexdigest()}), box.note(out)
    assert box.tree_text(locked, box.plank_rel(FUNCS_NAME)) is None, box.note(out)


def test_ac3_lone_carriage_return_refused_before_any_manifest(box):
    """Долгоживущий файл с одиночным `\\r` вне перевода строки — выход отклонён действием `LONG_LIVED_ACTION` с путём, ни одного перечня в ссылке документов.

    Сценарий: файл задачи с тестовыми функциями и строкой комментария,
    внутри которой `\\r` без `\\n` (форма проходит сухой сбор). Выход:
    задача остаётся в `tests_writing`, `tests_locked_sha` пуст, запись
    журнала `tests_writing.LONG_LIVED_ACTION` называет путь файла; в
    дереве головы ссылки документов нет ни перечня файлов, ни перечня
    функций.

    Ловит мутацию: неразбираемый файл пропущен гейтом перечня (функции
    файла не попали в перечень, а выход прошёл), или отказ приходит
    после коммита перечня файлов в ссылку документов.
    """
    text = own_source([word(box.rng)]) + "# пометка\r# вторая часть строки\n"
    box.wt_commit({box.own: text})

    out = box.exit_tests_writing()

    assert box.state() == "tests_writing", box.note(out)
    assert not box.row()["tests_locked_sha"], box.note(out)
    refusals = box.journal_rows(tests_writing.LONG_LIVED_ACTION)
    assert any(box.own in detail for detail in refusals), box.note(f"{refusals}\n{out}")
    head = box.docs_head()
    assert box.tree_text(head, box.plank_rel(FILES_NAME)) is None, box.note(out)
    assert box.tree_text(head, box.plank_rel(FUNCS_NAME)) is None, box.note(out)


# ---------------------------------------------------------------- AC-4

def edit_function(box, scenario: str) -> None:
    """Правка общего файла кодовой ветки по сценарию AC-4."""
    token = word(box.rng)
    if scenario == "изменена":
        box.wt_commit({SHARED: SHARED_SOURCE.replace(
            '"""Первая функция перечня."""', f'"""Первая функция перечня, {token}."""')})
    elif scenario == "удалена функция":
        start = SHARED_SOURCE.index("def test_ac1_second")
        end = SHARED_SOURCE.index("# комментарий файла")
        box.wt_commit({SHARED: SHARED_SOURCE[:start] + SHARED_SOURCE[end:]})
    elif scenario == "удалён файл":
        box.wt_commit(remove=[SHARED])
    else:
        box.wt_commit({SHARED: SHARED_SOURCE.replace(
            '"""Третья функция, вне перечня."""', f'"""Третья функция, {token}."""')
            .replace("# комментарий файла вне функций перечня", f"# комментарий {token}")})


@pytest.mark.parametrize("scenario, expected", [
    ("изменена", [f"{FIRST} изменена"]),
    ("удалена функция", [f"{SECOND} удалена"]),
    ("удалён файл", [f"{FIRST} удалена", f"{SECOND} удалена"]),
])
def test_ac4_changed_function_refused_at_every_boundary(box, scenario, expected):
    """Правка функции перечня в общем файле базы — каждый из пяти рубежей отказывает с идентификатором.

    Сценарий: в дереве лока пустой перечень файлов и перечень функций
    `test_ac1_first` и `test_ac1_second` файла `tests/test_shared.py`
    базы. На кодовой ветке правлена первая функция (изменена), удалена
    вторая (удалена) либо удалён весь файл (обе удалены). Переходы
    `in_dev -> verifying`, `verifying -> review`, `review -> acceptance`,
    `approve` из `acceptance` оставляют задачу в исходном состоянии с
    текстом «<идентификатор> изменена/удалена» и подсказкой
    `amend-tests`; тело гейта мержа — `("stopped",)` с идентификатором.

    Ловит мутацию: сверка функций снята с одного из рубежей; исполняется
    только при непустом перечне файлов (внутри `if digests:`); сверяется
    только наличие функции без суммы (случай «изменена» проходит).
    """
    box.lock({}, box.shared_functions(FIRST, SECOND))
    edit_function(box, scenario)
    for name, call, before in box.boundaries():
        text = call()
        assert box.state() == before, box.note(f"{scenario}, {name}: {text}")
        for needle in expected:
            assert needle in text, box.note(f"{scenario}, {name}: нет «{needle}»\n{text}")
        assert acceptance_gates.LONG_LIVED_MANIFEST_HINT in text, box.note(f"{name}: {text}")
    outcome, text = box.merge_gate_body()
    assert outcome == ("stopped",), box.note(f"{scenario}, гейт мержа: {text}")
    for needle in expected:
        assert needle in text, box.note(f"{scenario}, гейт мержа: {text}")


def test_ac4_edit_outside_listed_functions_passes_every_boundary(box):
    """Правка третьей функции и комментария общего файла — все пять рубежей проходят.

    Сценарий: тот же лок, что выше; на кодовой ветке правлены функция
    `test_ac1_third` (вне перечня) и комментарий файла вне функций
    перечня. Переходы идут подряд `in_dev -> verifying -> review ->
    acceptance -> merge_gate`, тело гейта мержа доходит до ожидания CI.

    Ловит мутацию: сверка функций сравнивает сумму всего файла или ищет
    функцию по имени без файла/класса — правка функции вне перечня или
    комментария файла отклоняет переход.
    """
    box.lock({}, box.shared_functions(FIRST, SECOND))
    edit_function(box, "вне перечня")
    for name, call, before in box.boundaries():
        text = call()
        assert box.state() != before, box.note(f"{name}: {text}")
    outcome, text = box.merge_gate_body()
    assert (outcome[0] if outcome else None) == "wait", box.note(text)


def test_ac4_verifying_checks_lock_tree_not_docs_head(box):
    """На `verifying -> review` сверка идёт по перечню функций дерева лока, а не головы ссылки документов.

    Сценарий: лок с перечнем двух функций; первая функция правлена на
    кодовой ветке; затем на голову ссылки документов положен перечень
    функций без правленой функции (отличный от лока). Переход
    `verifying -> review` отклонён, текст называет «<первая> изменена».

    Ловит мутацию: сверка функций читает перечень с головы ссылки
    документов — правленой функции там нет, и переход проходит.
    """
    box.lock({}, box.shared_functions(FIRST, SECOND))
    edit_function(box, "изменена")
    box.artifact_commit({f"{PLANK}/{FUNCS_NAME}": box.shared_functions(SECOND)},
                        "перечень функций на голове, отличный от лока")
    assert box.docs_head() != box.row()["tests_locked_sha"], box.note("фикстура")

    text = box.advance_verifying()

    assert box.state() == "verifying", box.note(text)
    assert f"{FIRST} изменена" in text, box.note(text)


# ---------------------------------------------------------------- AC-5

def lose_head_blob(box, rel: str) -> None:
    """Блоб `rel` головы кодовой ветки удалён из хранилища объектов:
    путь в дереве есть, `git show` его не отдаёт."""
    blob = box.git("rev-parse", f"{box.branch}:{rel}").strip()
    path = Path(box.git("rev-parse", "--git-common-dir").strip())
    if not path.is_absolute():
        path = box.root / path
    (path / "objects" / blob[:2] / blob[2:]).unlink()


@pytest.mark.parametrize("scenario", [
    "перечень функций испорчен",
    "git не отдал файл головы",
    "файл головы с одиночным \\r",
])
def test_ac5_check_impossible_refuses(box, scenario):
    """Сбой сверки функций — отказ «сверка невозможна», а не пропуск.

    Сценарий: лок с пустым перечнем файлов и перечнем функций общего
    файла; затем (а) перечень функций в дереве лока — мусор; (б) блоб
    файла головы, названного перечнем, удалён из хранилища (путь в
    дереве есть, git его не отдаёт); (в) файл головы с одиночным `\\r`
    вне перевода строки (функции перечня в нём не тронуты). Переход
    `verifying -> review` отклонён, текст несёт «сверка невозможна».

    Ловит мутацию: сбой (испорченный перечень, непрочитанный или
    неразбираемый файл) трактуется как «функций нет» — переход проходит.
    """
    if scenario == "перечень функций испорчен":
        box.lock({}, f"мусор {word(box.rng)}\n")
    else:
        box.lock({}, box.shared_functions(FIRST, SECOND))
    if scenario == "git не отдал файл головы":
        box.wt_commit({SHARED: SHARED_SOURCE + f"# {word(box.rng)}\n"})
        lose_head_blob(box, SHARED)
    elif scenario == "файл головы с одиночным \\r":
        box.wt_commit({SHARED: SHARED_SOURCE + "# пометка\r# вторая часть\n"})

    text = box.advance_verifying()

    assert box.state() == "verifying", box.note(f"{scenario}: {text}")
    assert IMPOSSIBLE in text, box.note(f"{scenario}: {text}")


def test_ac5_lock_without_function_manifest_checks_files_as_before(box):
    """Лок с перечнем файлов и без перечня функций — прежняя сверка файлов: совпадающий файл проходит, правленый отказывает «<путь> изменён».

    Сценарий: долгоживущий файл задачи на кодовой ветке, лок — перечень
    файлов с его суммой, файла перечня функций нет. Переход `verifying
    -> review` проходит; после правки файла (и правки общего файла базы)
    — отклонён с «<путь> изменён», без «сверка невозможна».

    Ловит мутацию: отсутствие перечня функций в старом локе даёт отказ
    (принято за сбой сверки) — совпадающий файл не проходит.
    """
    own_text = own_source([word(box.rng)])
    box.wt_commit({box.own: own_text})
    box.lock({box.own: hashlib.sha256(own_text.encode("utf-8")).hexdigest()}, None)

    text = box.advance_verifying()
    assert box.state() == "review", box.note(text)

    box.wt_commit({box.own: own_source([word(box.rng)]), SHARED: SHARED_SOURCE + "# x\n"})
    text = box.advance_verifying()
    assert box.state() == "verifying", box.note(text)
    assert f"{box.own} изменён" in text, box.note(text)
    assert IMPOSSIBLE not in text, box.note(text)


@pytest.mark.parametrize("scenario", ["функция изменена", "сверка функций невозможна"])
def test_ac5_both_refusals_named_in_detail_and_journal(box, scenario):
    """Отказ обеих сверок — запись журнала и текст отказа несут причину сверки файлов и причину сверки функций.

    Сценарий: лок с перечнем файлов (файл задачи) и перечнем функций
    общего файла (или испорченным перечнем функций); на кодовой ветке
    правлены файл задачи и первая функция общего файла. Переход
    `verifying -> review` отклонён; последняя запись
    `LONG_LIVED_MANIFEST_ACTION` несёт и «<файл> изменён», и «<первая>
    изменена» (или «сверка невозможна»).

    Ловит мутацию: пишется только первая причина — причина сверки
    функций вытесняет перечень расхождений файлов или наоборот.
    """
    own_text = own_source([word(box.rng)])
    box.wt_commit({box.own: own_text})
    functions = (box.shared_functions(FIRST, SECOND) if scenario == "функция изменена"
                 else f"мусор {word(box.rng)}\n")
    box.lock({box.own: hashlib.sha256(own_text.encode("utf-8")).hexdigest()}, functions)
    edit_function(box, "изменена")
    box.wt_commit({box.own: own_source([word(box.rng)])})

    text = box.advance_verifying()

    assert box.state() == "verifying", box.note(text)
    details = box.journal_rows(acceptance_gates.LONG_LIVED_MANIFEST_ACTION)
    assert details, box.note(text)
    second = f"{FIRST} изменена" if scenario == "функция изменена" else IMPOSSIBLE
    for needle in (f"{box.own} изменён", second):
        assert needle in details[-1], box.note(f"нет «{needle}» в записи: {details[-1]}")
        assert needle in text, box.note(f"нет «{needle}» в выводе: {text}")


# ---------------------------------------------------------------- AC-6

def read_functions(box, target: str | None = None):
    return acceptance_gates.long_lived_functions_manifest(
        box.TASK, box.row(), target or config.DEFAULT_TARGET)


def test_ac6_reads_lock_tree_and_role_edit_hits_plank_lock(box):
    """Функция «чей это тест» читает перечень из дерева лока; правка перечня ролью на голове ссылки документов отклоняется локом каталога.

    Сценарий: лок с перечнем двух функций общего файла; затем на голову
    ссылки документов положен перечень с добавленной третьей функцией.
    `long_lived_functions_manifest` отвечает перечнем лока (третьей
    функции в нём нет — задаче она не принадлежит); переход `in_dev ->
    verifying` отклонён прежним отказом лока каталога `acceptance_tests/`.

    Ловит мутацию: перечень читается с головы ссылки документов — роль
    расширяет перечень задачи задним числом без следа.
    """
    box.lock({}, box.shared_functions(FIRST, SECOND))
    digests = manual_digests(SHARED, SHARED_SOURCE.encode("utf-8"))
    widened = render_functions(digests)
    box.artifact_commit({f"{PLANK}/{FUNCS_NAME}": widened}, "роль расширила перечень")

    found = read_functions(box)

    assert found == ({FIRST: digests[FIRST], SECOND: digests[SECOND]}, ""), box.note(f"{found}")
    text = box.advance_in_dev()
    assert box.state() == "in_dev", box.note(text)
    assert LOCK_REFUSAL in text, box.note(text)


@pytest.mark.parametrize("functions, expected", [
    (None, (None, "")),
    ("", ({}, "")),
])
def test_ac6_lock_tree_without_or_with_empty_function_manifest(box, functions, expected):
    """Дерево лока без файла перечня функций — (None, ""), с пустым файлом — ({}, "").

    Сценарий: задача артели, лок — пустой перечень файлов и (а) без
    файла перечня функций (лок до этой задачи), (б) с пустым файлом.

    Ловит мутацию: отсутствие файла и пустой файл — один ответ: лок до
    этой задачи читается как «пустой перечень» (или наоборот), и
    `amend-tests` начинает писать перечень старой задаче.
    """
    box.lock({}, functions)
    assert read_functions(box) == expected, box.note()


def test_ac6_external_project_with_file_in_lock_tree_is_out_of_scope(box):
    """Задача вымышленного внешнего проекта с файлом перечня функций в дереве лока — (None, "").

    Сценарий: лок несёт годный перечень функций, задача переведена в
    объявленный внешний проект; функция чтения с этим проектом отвечает
    «перечня функций нет».

    Ловит мутацию: область функции чтения определяется наличием файла в
    дереве лока, а не признаком артели.
    """
    box.lock({}, box.shared_functions(FIRST, SECOND))
    name = f"ext{word(box.rng, 6)}"
    declare_target(name)
    box.set_row(target=name)
    assert read_functions(box, name) == (None, ""), box.note()
