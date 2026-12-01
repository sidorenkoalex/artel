"""Гейт формы тестов `in_dev -> verifying` на подменах `gitcmd`:
`orchestrator.advance_gates.test_form.form_gate(conn, task_id, t)` — отбор
записей диффа, состав отказа, сбой git, задачи вне области.

Группа: долгоживущий
Красен до реализации: модуля orchestrator.advance_gates.test_form с функцией form_gate ещё нет — импорт в теле каждого теста падает ImportError.

Git не запускается: `orchestrator.gitcmd.diff_base`, `diff_name_status` и
`show` подменены строкой `mock.patch`, подмена `show` отдаёт текст головы
по ревизии ветки и текст базы по ревизии, которую вернула подмена
`diff_base`, и записывает каждое чтение. Строка задачи — из временной БД
песочницы `tmp_root` (не БД пульта). Ожидаемые находки берутся выводом
`test_form.form_findings` на тех же тройках (путь головы, текст базы или
`None`, текст головы) в самом тесте. Имена, пути и паузы — от зерна; зерно
печатается и входит в текст каждого провала.

Провалидировано временным стабом `form_gate` (база `diff_base`, записи
`diff_name_status` через разбор пар гейта неослабления, чтение `show`,
находки `form_findings`, отказ `GateRefusal`): все методы зелёные; стаб
удалён, не закоммичен.
"""
import contextlib
import random
from collections import Counter
from unittest import mock

import pytest

from orchestrator import config, idgen, store
from orchestrator.advance_gates import refusal_classes

pytestmark = pytest.mark.size("small")

FORM_ACTION = "переход отклонён: форма тестов"
FORM_GIT_ACTION = "переход отклонён: форма тестов — git не ответил"
BASE_REV = "zbase0000rev"
HEADER = "import time\n\nimport pytest\n\n\n"
ALPHABET = "abcdefghijklmnopqrstuvwxyz"


class Inputs:
    """Случайные имена и паузы сценария от напечатанного зерна."""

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

    def sample_path(self) -> str:
        if self.rng.random() < 0.5:
            return f"tests/test_{self.word()}.py"
        return f"tests/{self.word()}/test_{self.word()}.py"

    def clean(self) -> str:
        return (HEADER + f"def test_{self.word()}():\n"
                f"    assert {self.pause()} > 0\n")

    def slow(self) -> str:
        return (HEADER + f"def test_{self.word()}():\n"
                f"    time.sleep({self.pause()})\n")

    def note(self, text) -> str:
        return f"зерно: {self.seed}; {text}"


class Git:
    """Подмены `gitcmd`: база — `BASE_REV`, тексты сторон — словари путей;
    `reads` — каждое чтение `show` парой (ревизия, путь)."""

    def __init__(self, entries, head: dict, base: dict, *,
                 base_rev=BASE_REV, entries_ok=True):
        self.entries = entries
        self.head = head
        self.base = base
        self.base_rev = base_rev
        self.entries_ok = entries_ok
        self.reads: list = []
        self.base_calls = 0

    def diff_base(self, branch, repo=None):
        self.base_calls += 1
        return self.base_rev

    def diff_name_status(self, *args, **kwargs):
        return list(self.entries) if self.entries_ok else None

    def show(self, rev, rel, *, repo=None):
        self.reads.append((rev, rel))
        side = self.base if rev == BASE_REV else self.head
        if rel in side:
            return side[rel], ""
        return None, "git не ответил"

    def base_reads(self) -> set:
        return {rel for rev, rel in self.reads if rev == BASE_REV}

    def head_reads(self) -> set:
        return {rel for rev, rel in self.reads if rev != BASE_REV}

    def patched(self) -> contextlib.ExitStack:
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch("orchestrator.gitcmd.diff_base",
                                       self.diff_base))
        stack.enter_context(mock.patch("orchestrator.gitcmd.diff_name_status",
                                       self.diff_name_status))
        stack.enter_context(mock.patch("orchestrator.gitcmd.show", self.show))
        return stack


@pytest.fixture
def inputs():
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    return Inputs(seed)


@pytest.fixture
def task(tmp_root):
    """(соединение временной БД, id задачи артели в `in_dev`, её строка)."""
    store.create_schema(store.db())
    conn = store.db()
    task_id = idgen.new_task_id()
    store.insert_task(conn, task_id, "Задача гейта формы", "in_dev",
                      f"task/{task_id.lower()}-form", config.DEFAULT_TARGET,
                      25.0)
    return conn, task_id


def row(conn, task_id: str, *, is_canary: bool = False):
    if is_canary:
        store.update_task(conn, task_id, is_canary=1)
    return store.get_task(conn, task_id)


def form_gate(conn, task_id, t):
    from orchestrator.advance_gates import test_form
    return test_form.form_gate(conn, task_id, t)


def form_findings(triples):
    from orchestrator.advance_gates import test_form
    return test_form.form_findings(list(triples))


# ------------------------------------------------------------------ AC-4


def test_ac4_entry_selection_and_sides(inputs, task):
    """Записи удаления, файла вне `tests/` и не-`.py` не читаются; у переименования голова — новый путь, база — старый; у добавления и копии база не читается.

    Дифф: `D` файла тестов, `M` файла `docs/…py`, `M` файла
    `tests/…/data.txt`, `R` старого пути в новый, `A` нового файла, `C`
    копии. Все читаемые стороны чистые — гейт не отказывает. Чтения `show`
    сверяются по паре (ревизия, путь): база — ревизия, которую вернул
    `diff_base`.

    Ловит мутацию: гейт зовёт `show` на удалённый файл (ложный отказ «git не
    ответил» на законное удаление) или на путь вне `tests/**/*.py`; база
    переименования читается по новому пути (ложный отказ: в базе пути нет)
    или голова — по старому; у копии база читается по исходному пути —
    функции копии считаются неизменёнными и не проверяются.
    """
    conn, task_id = task
    gone, docs, data = (inputs.sample_path(), f"docs/{inputs.word()}.py",
                        f"tests/{inputs.word()}/data.txt")
    old, new = inputs.sample_path(), inputs.sample_path()
    added = inputs.sample_path()
    source, copy = inputs.sample_path(), inputs.sample_path()
    entries = [("D", gone, None), ("M", docs, None), ("M", data, None),
               ("R087", old, new), ("A", added, None), ("C075", source, copy)]
    renamed = inputs.clean()
    head = {new: renamed + f"\n\ndef test_{inputs.word()}():\n    pass\n",
            added: inputs.clean(), copy: inputs.clean(), source: inputs.clean()}
    base = {old: renamed, source: head[source], gone: inputs.clean()}
    git = Git(entries, head, base)
    with git.patched():
        refusal = form_gate(conn, task_id, row(conn, task_id))
    assert refusal is None, inputs.note(f"чистый дифф дал отказ: {refusal}")
    read = {rel for _rev, rel in git.reads}
    assert not read & {gone, docs, data}, inputs.note(f"лишние чтения: {git.reads}")
    assert {new, added, copy} <= git.head_reads(), inputs.note(git.reads)
    assert old in git.base_reads(), inputs.note(f"база переименования: {git.reads}")
    assert old not in git.head_reads(), inputs.note(git.reads)
    assert not git.base_reads() & {new, added, copy, source}, \
        inputs.note(f"база добавления, копии или нового пути: {git.reads}")


def test_ac4_refusal_detail_holds_every_finding_and_hint(inputs, task):
    """Нарушения в двух файлах — отказ «форма тестов» класса «чинит роль»; деталь несёт каждую находку `form_findings` на тех же тройках ровно столько раз, сколько их в выводе; подсказка — `artel.py advance <id>` и эскалация.

    Файл `M` с базой: голова добавляет функцию с паузой. Файл `A`: функция
    с паузой. Ожидаемые находки — `form_findings` от троек (путь головы,
    текст базы или `None`, текст головы) в самом тесте; их две.

    Ловит мутацию: деталь называет только первую находку (`errors[0]`) или
    первый файл; находки ложатся в `hint`, а не в `detail` (журнал теряет
    их); подсказка потеряна или без команды повтора и указания об
    эскалации для залоченного файла; отказ с действием вне перечня классов
    — `auto` останавливается на Операторе вместо шага разработчика.
    """
    conn, task_id = task
    changed, added = inputs.sample_path(), inputs.sample_path()
    base_text = inputs.clean()
    head_text = (base_text + f"\n\ndef test_{inputs.word()}():\n"
                 f"    time.sleep({inputs.pause()})\n")
    added_text = inputs.slow()
    entries = [("M", changed, None), ("A", added, None)]
    git = Git(entries, {changed: head_text, added: added_text},
              {changed: base_text})
    with git.patched():
        refusal = form_gate(conn, task_id, row(conn, task_id))
    expected = form_findings([(changed, base_text, head_text),
                              (added, None, added_text)])
    assert len(expected) == 2, inputs.note(f"образец: {expected}")
    assert refusal is not None, inputs.note("нарушения без отказа")
    assert refusal.action == FORM_ACTION, inputs.note(refusal)
    assert refusal_classes.refusal_class(refusal.action) == \
        refusal_classes.ROLE_FIXES, inputs.note(refusal)
    for finding, count in Counter(expected).items():
        assert refusal.detail.count(finding) == count, inputs.note(
            f"«{finding}» в детали {refusal.detail.count(finding)} раз: "
            f"{refusal.detail}")
    assert f"artel.py advance {task_id}" in refusal.hint, inputs.note(refusal.hint)
    assert "эскал" in refusal.hint.lower(), inputs.note(refusal.hint)


# ------------------------------------------------------------------ AC-5


@pytest.mark.parametrize("failure", ["diff_base", "diff_name_status",
                                     "head", "base"])
def test_ac5_git_failure_refuses(inputs, task, failure):
    """Сбой git — `diff_base` вернул `None`, `diff_name_status` вернул `None`, `show` не прочитал голову либо базу пути из диффа — отказ «git не ответил» класса «чинит Оператор».

    Дифф: `M` чистого файла и `R` старого пути в новый, все стороны
    читаются, кроме одной по варианту: голова `M`-файла либо база
    переименования (старый путь). При сбое чтения деталь называет путь.

    Ловит мутацию: `None` базы или списка диффа трактуется как «диффа нет»
    — гейт пропускает непроверенную ветку; непрочитанная база трактуется
    как «базы нет» (все функции проверены как новые) или непрочитанная
    голова — как удалённый файл, и переход идёт дальше.
    """
    conn, task_id = task
    plain, old, new = inputs.sample_path(), inputs.sample_path(), inputs.sample_path()
    plain_base, renamed = inputs.clean(), inputs.clean()
    head = {plain: plain_base + "\n\ndef test_extra():\n    pass\n",
            new: renamed}
    base = {plain: plain_base, old: renamed}
    missing = None
    if failure == "head":
        missing = plain
        del head[plain]
    elif failure == "base":
        missing = old
        del base[old]
    git = Git([("M", plain, None), ("R090", old, new)], head, base,
              base_rev=None if failure == "diff_base" else BASE_REV,
              entries_ok=failure != "diff_name_status")
    with git.patched():
        refusal = form_gate(conn, task_id, row(conn, task_id))
    assert refusal is not None, inputs.note(f"{failure}: сбой git без отказа")
    assert refusal.action == FORM_GIT_ACTION, inputs.note(refusal)
    assert refusal_classes.refusal_class(refusal.action) == \
        refusal_classes.OPERATOR_FIXES, inputs.note(refusal)
    assert refusal.detail.strip(), inputs.note(refusal)
    if missing is not None:
        assert missing in refusal.detail, inputs.note(
            f"{failure}: деталь не называет {missing}: {refusal.detail}")


# ------------------------------------------------------------------ AC-6


@pytest.mark.parametrize("case, artel, canary, reaches_git", [
    ("канарейка артели", True, True, False),
    ("внешний проект", False, False, False),
    ("артель", True, False, True),
])
def test_ac6_out_of_scope_skips_git(inputs, task, case, artel, canary,
                                    reaches_git):
    """Канарейка и задача внешнего проекта — «нет отказа» без обращения к `gitcmd.diff_base`; задача артели — обращается.

    Признак проекта — подмена `repo_context.is_artel`; дифф подмены несёт
    файл с паузой, так что дошедший до git гейт отказал бы. Третий вариант —
    контроль: задача артели без канарейки доходит до `diff_base`.

    Ловит мутацию: снято условие канарейки или проекта — гейт зовёт
    `diff_base` и отказывает задаче, к которой правило не относится;
    проект узнаётся сравнением с `config.DEFAULT_TARGET`, а не
    `repo_context.is_artel`, — подмена признака не меняет исход.
    """
    conn, task_id = task
    path = inputs.sample_path()
    git = Git([("A", path, None)], {path: inputs.slow()}, {})
    t = row(conn, task_id, is_canary=canary)
    with git.patched(), mock.patch("orchestrator.repo_context.is_artel",
                                   return_value=artel):
        refusal = form_gate(conn, task_id, t)
    if reaches_git:
        assert git.base_calls > 0, inputs.note(f"{case}: diff_base не вызван")
        assert refusal is not None, inputs.note(f"{case}: пауза без отказа")
    else:
        assert git.base_calls == 0, inputs.note(f"{case}: вызван diff_base")
        assert refusal is None, inputs.note(f"{case}: {refusal}")
