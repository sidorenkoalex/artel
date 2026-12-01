"""Гейты формы тестов и сетевых адресов на гейте мержа: функция
`_test_form_diff_gate(conn, task_id, state)` модуля
`orchestrator.fsm_merge_gate` и её место в теле `_cmd_approve_merge_gate`.

Группа: долгоживущий
Красен до реализации: функции `_test_form_diff_gate` в модуле гейта мержа ещё нет — обращение к ней по имени падает `AttributeError`; тело гейта мержа на ветке с паузой в `tests/` не эскалирует задачу (AC-8).

Закрытые имена модуля гейта мержа (`_test_form_diff_gate`,
`_cmd_approve_merge_gate` и подменяемые шаги тела гейта до новой проверки)
берутся по имени строкой (`getattr`/`mock.patch.object` с именем-константой):
их задаёт SPEC требованиями 1 и 9 как поверхность проверки.

Git не запускается: `orchestrator.gitcmd.diff_base`, `diff_name_status` и
`show` подменены строкой `mock.patch`; подмена `show` отдаёт текст головы
по ревизии ветки и текст базы по ревизии, которую вернула подмена
`diff_base`, и считает обращения. Строка задачи — из временной БД песочницы
`tmp_root`, не из БД пульта. Ожидаемые находки формы — вывод
`test_form.form_findings` на тех же тройках в самом тесте. Сетевой адрес
собирается по частям (`SEP`). Имена и паузы — от зерна; зерно печатается и
входит в текст каждого провала.

Провалидировано временным стабом `_test_form_diff_gate` (строка задачи из
базы, цепочка `_run_gates` «сетевые адреса — форма» с обёрткой действия и
подсказки, эскалация находки, отказ сбоя git) и его вызовом за гейтом
неослабления: все методы зелёные; стаб удалён, не закоммичен.
"""
import contextlib
import io
import random
from unittest import mock

import pytest

from orchestrator import config, fsm_merge_gate, idgen, store

pytestmark = pytest.mark.size("small")

GIT_ACTION = "approve отклонён: проверка формы невозможна: git не ответил"
ADVANCE_HINT = "повтори artel.py advance"
ESCALATED = "-> escalated"
BASE_REV = "zbase0000rev"
SEP = ":" + "//"
HEADER = "import time\n\nimport pytest\n\n\n"
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
CHECK = "_test_form_diff_gate"
BODY = "_cmd_approve_merge_gate"
# Шаги тела гейта мержа до новой проверки и следующий за ней шаг.
EARLIER_STEPS = (("_profile_refusal_exit", None), ("_docs_ref_unsynced", False),
                 ("_protected_path_diff_gate", False),
                 ("_test_integrity_diff_gate", False))
NEXT_STEP = "_ensure_branch_head_published"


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

    def path(self) -> str:
        return f"tests/test_{self.word()}.py"

    def clean_fn(self, name: str) -> str:
        return f"def {name}():\n    assert {self.rng.randint(1, 9)} > 0\n"

    def slow_fn(self, name: str) -> str:
        return f"def {name}():\n    time.sleep(1)\n"

    def dns_url(self) -> str:
        host = ".".join([self.word(), self.rng.choice(("org", "com", "io"))])
        return f"{self.rng.choice(('http', 'https'))}{SEP}{host}/x"

    def note(self, text) -> str:
        return f"зерно: {self.seed}; {text}"


class Git:
    """Подмены `gitcmd`: база — `BASE_REV`, тексты сторон — словари путей."""

    def __init__(self, entries, head: dict, base: dict, *,
                 base_rev=BASE_REV, entries_ok=True):
        self.entries = entries
        self.head = head
        self.base = base
        self.base_rev = base_rev
        self.entries_ok = entries_ok
        self.base_calls = 0

    def diff_base(self, branch, repo=None):
        self.base_calls += 1
        return self.base_rev

    def diff_name_status(self, *args, **kwargs):
        return list(self.entries) if self.entries_ok else None

    def show(self, rev, rel, *, repo=None):
        side = self.base if rev == BASE_REV else self.head
        if rel in side:
            return side[rel], ""
        return None, "git не ответил"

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
    """(соединение временной БД, id задачи артели на `merge_gate`)."""
    store.create_schema(store.db())
    conn = store.db()
    task_id = idgen.new_task_id()
    store.insert_task(conn, task_id, "Задача гейта мержа", "merge_gate",
                      f"task/{task_id.lower()}-form", config.DEFAULT_TARGET,
                      25.0)
    return conn, task_id


def check(conn, task_id: str) -> tuple[bool, str]:
    """(возврат `_test_form_diff_gate`, весь вывод)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = getattr(fsm_merge_gate, CHECK)(conn, task_id, "merge_gate")
    return result, buf.getvalue()


def steps(conn, task_id: str) -> list:
    return [(r["action"], r["detail"] or "")
            for r in store.task_steps(conn, task_id)]


def state(conn, task_id: str) -> str:
    return store.get_task(conn, task_id)["state"]


def escalation_detail(conn, task_id: str) -> str:
    details = [d for a, d in steps(conn, task_id) if ESCALATED in a]
    return details[-1] if details else ""


def form_findings(triples):
    from orchestrator.advance_gates import test_form
    return test_form.form_findings(list(triples))


# ------------------------------------------------------------------ AC-1


def test_ac1_added_sleep_escalates_unchanged_sleep_passes(inputs, task):
    """Функция с `time.sleep(1)`, добавленная в существующий файл `tests/`, эскалирует задачу; пауза в неизменённой функции при чистой добавленной — нет.

    Сценарий 1: запись `M` файла, голова = база + функция с паузой —
    `True`, задача в `escalated`, деталь эскалации несёт имя функции и
    каждую находку `form_findings` на той же тройке (функция и правило).
    Сценарий 2 (второй файл той же задачи заново на `merge_gate`): пауза в
    функции базы, голова добавляет чистую функцию — `False`, задача в
    `merge_gate`, новых записей журнала нет.

    Ловит мутацию: проверка не зовёт гейт формы (`False` в сценарии 1);
    проверяется весь файл вместо изменённых функций (сценарий 2 даёт
    `True`); находка докладывается без эскалации (задача остаётся в
    `merge_gate`).
    """
    conn, task_id = task
    path, slow = inputs.path(), f"test_{inputs.word()}"
    base = HEADER + inputs.clean_fn(f"test_{inputs.word()}")
    head = base + "\n\n" + inputs.slow_fn(slow)
    with Git([("M", path, None)], {path: head}, {path: base}).patched():
        result, out = check(conn, task_id)
    detail = escalation_detail(conn, task_id)
    assert result is True, inputs.note(out)
    assert state(conn, task_id) == "escalated", inputs.note(steps(conn, task_id))
    assert slow in detail, inputs.note(detail)
    findings = form_findings([(path, base, head)])
    assert findings, inputs.note("образец без находки")
    for finding in findings:
        assert finding in detail, inputs.note(f"«{finding}» нет в: {detail}")

    store.update_task(conn, task_id, state="merge_gate")
    before = steps(conn, task_id)
    base = HEADER + inputs.slow_fn(f"test_{inputs.word()}")
    head = base + "\n\n" + inputs.clean_fn(f"test_{inputs.word()}")
    with Git([("M", path, None)], {path: head}, {path: base}).patched():
        result, out = check(conn, task_id)
    assert result is False, inputs.note(f"{out}\n{steps(conn, task_id)}")
    assert state(conn, task_id) == "merge_gate"
    assert steps(conn, task_id) == before, inputs.note(steps(conn, task_id))


# ------------------------------------------------------------------ AC-2


@pytest.mark.parametrize("host_kind, escalates", [("dns", True),
                                                   ("loopback", False)])
def test_ac2_network_address_in_added_file(inputs, task, host_kind, escalates):
    """Файл `tests/`, добавленный веткой с адресом `http(s)://<DNS-имя>`, эскалирует задачу; с `127.0.0.1` — нет.

    Сценарий: запись `A` файла, текст которого чист по форме и несёт
    адрес константой модуля. DNS-адрес — `True`, `escalated`, деталь
    эскалации называет файл и адрес; `127.0.0.1` — `False`, `merge_gate`.

    Ловит мутацию: проверка сетевых адресов не подключена к гейту мержа —
    DNS-адрес не эскалирует; правило применено с ложным срабатыванием на
    loopback.
    """
    conn, task_id = task
    path = inputs.path()
    url = (inputs.dns_url() if host_kind == "dns"
           else f"http{SEP}127.0.0.1:{inputs.rng.randint(1000, 9999)}/x")
    head = (f"URL = {url!r}\n\n\n"
            + inputs.clean_fn(f"test_{inputs.word()}"))
    with Git([("A", path, None)], {path: head}, {}).patched():
        result, out = check(conn, task_id)
    assert result is escalates, inputs.note(f"{out}\n{steps(conn, task_id)}")
    if escalates:
        detail = escalation_detail(conn, task_id)
        assert state(conn, task_id) == "escalated"
        assert path in detail and url in detail, inputs.note(detail)
    else:
        assert state(conn, task_id) == "merge_gate"


# ------------------------------------------------------------------ AC-3


@pytest.mark.parametrize("network_finding", [False, True])
def test_ac3_one_implementation_and_gate_order(inputs, task, network_finding):
    """Подменённые решения гейтов дают эскалацию со своей меткой; находка сетевых адресов останавливает цепочку до гейта формы.

    Сценарий: дифф — добавленный чистый файл `tests/`. Подмена
    `test_form.form_findings` отдаёт метку формы. Вариант «форма»: guard
    сетевых адресов настоящий (адреса нет) — эскалация, деталь несёт
    действие гейта формы и метку формы. Вариант «сеть»: подмена
    `guard.network_address_errors_from_files` отдаёт свою метку —
    эскалация, деталь несёт действие гейта сетевых адресов и эту метку,
    подменённая `form_findings` не вызвана, метки формы в детали нет. В
    обоих вариантах вывод не несёт совета `повтори artel.py advance`.

    Ловит мутацию: копия правил или разбора диффа в модуле гейта мержа
    (подмена решения не влияет на исход); порядок гейтов перевёрнут или
    после отказа первого вызывается второй (`form_findings` вызвана, её
    метка в детали); на находке печатается подсказка гейта с советом
    `advance`.
    """
    from orchestrator.advance_gates import test_form, tests_writing
    conn, task_id = task
    path = inputs.path()
    head = HEADER + inputs.clean_fn(f"test_{inputs.word()}")
    form_mark = f"метка-формы-{inputs.word()}"
    net_mark = f"метка-сети-{inputs.word()}"
    findings = mock.Mock(return_value=[form_mark])
    with contextlib.ExitStack() as stack:
        stack.enter_context(Git([("A", path, None)], {path: head}, {}).patched())
        stack.enter_context(mock.patch(
            "orchestrator.advance_gates.test_form.form_findings", findings))
        if network_finding:
            stack.enter_context(mock.patch(
                "scripts.guard.network_address_errors_from_files",
                return_value=[net_mark]))
        result, out = check(conn, task_id)
    detail = escalation_detail(conn, task_id)
    assert result is True, inputs.note(out)
    assert state(conn, task_id) == "escalated", inputs.note(steps(conn, task_id))
    assert ADVANCE_HINT not in out, inputs.note(out)
    if network_finding:
        assert net_mark in detail, inputs.note(detail)
        assert tests_writing.NETWORK_ADDRESS_ACTION in detail, inputs.note(detail)
        assert not findings.called, inputs.note("гейт формы вызван после отказа")
        assert form_mark not in detail, inputs.note(detail)
    else:
        assert form_mark in detail, inputs.note(detail)
        assert test_form.FORM_REFUSAL_ACTION in detail, inputs.note(detail)


# ------------------------------------------------------------------ AC-4


@pytest.mark.parametrize("failure, names", [
    ("diff_base", "проверка сетевых адресов tests/"),
    ("diff_name_status", "проверка сетевых адресов tests/"),
    ("head", "проверка сетевых адресов tests/"),
    ("base", "проверка формы tests/"),
])
def test_ac4_git_failure_refuses_without_escalation(inputs, task, failure, names):
    """Сбой git любого из двух гейтов — отказ без эскалации одной записью журнала; после починки — проверка заново.

    Сценарий: дифф — `M` файла `tests/`, голова добавляет чистую функцию.
    Сбой задаётся только подменами `gitcmd`: (а) `diff_base` — `None`; (б)
    `diff_name_status` — `None`; (в) `show` не читает файл на голове; (г)
    `show` читает голову, но не базу (гейт сетевых адресов голову прочитал
    и прошёл). Итог: `True`, задача в `merge_gate`, ровно одна новая
    запись — действие «approve отклонён: проверка формы невозможна: git не
    ответил», деталь называет отказавшую проверку (в (г) — и путь); вывод
    несёт тот же текст и не несёт совета `advance`; в (а)–(в) `diff_base`
    вызван один раз. Затем ветка чистая — `False`, новых записей нет.

    Ловит мутацию: сбой git пропускается (`False`, ветка уходит в `main`
    непроверенной); сбой git эскалирует задачу; отказ не пишет журнал или
    пишет две записи; на гейте мержа печатается совет `advance`; порядок
    гейтов перевёрнут или после отказа первого вызывается второй
    (`diff_base` дважды); сбой одного гейта неотличим от сбоя другого.
    """
    conn, task_id = task
    path = inputs.path()
    base = HEADER + inputs.clean_fn(f"test_{inputs.word()}")
    head = base + "\n\n" + inputs.clean_fn(f"test_{inputs.word()}")
    head_side = {} if failure == "head" else {path: head}
    base_side = {} if failure == "base" else {path: base}
    git = Git([("M", path, None)], head_side, base_side,
              base_rev=None if failure == "diff_base" else BASE_REV,
              entries_ok=failure != "diff_name_status")
    before = steps(conn, task_id)
    with git.patched():
        result, out = check(conn, task_id)
    new = steps(conn, task_id)[len(before):]
    assert result is True, inputs.note(f"{failure}: {out}")
    assert state(conn, task_id) == "merge_gate", inputs.note(new)
    assert len(new) == 1, inputs.note(f"{failure}: записи {new}")
    action, detail = new[0]
    assert action == GIT_ACTION, inputs.note(new)
    assert names in detail, inputs.note(f"{failure}: {detail}")
    if failure == "base":
        assert path in detail, inputs.note(detail)
    else:
        assert git.base_calls == 1, inputs.note(f"{failure}: diff_base "
                                                f"{git.base_calls} раз")
    assert GIT_ACTION in out and ADVANCE_HINT not in out, inputs.note(out)

    before = steps(conn, task_id)
    with Git([("M", path, None)], {path: head}, {path: base}).patched():
        result, out = check(conn, task_id)
    assert result is False, inputs.note(f"после починки: {out}")
    assert steps(conn, task_id) == before, inputs.note(steps(conn, task_id))


# ------------------------------------------------------------------ AC-5


@pytest.mark.parametrize("case", ["внешний проект", "канарейка"])
def test_ac5_out_of_scope_skips_git(inputs, task, case):
    """Задача внешнего проекта и канареечная задача — `False` без обращения к `diff_base`.

    Сценарий: дифф подмены несёт добавленный файл с паузой — дошедшая до
    git проверка отказала бы. Внешний проект — колонка `target` задачи
    другого имени; канарейка — `is_canary=1` у задачи артели.

    Ловит мутацию: снято условие артели или канарейки — проверка зовёт
    `diff_base` и эскалирует задачу, к которой правило не относится.
    """
    conn, task_id = task
    if case == "канарейка":
        store.update_task(conn, task_id, is_canary=1)
    else:
        store.update_task(conn, task_id, target=f"vnesh{inputs.word()}")
    path = inputs.path()
    head = HEADER + inputs.slow_fn(f"test_{inputs.word()}")
    git = Git([("A", path, None)], {path: head}, {})
    with git.patched():
        result, out = check(conn, task_id)
    assert result is False, inputs.note(f"{case}: {out}")
    assert git.base_calls == 0, inputs.note(f"{case}: diff_base вызван")


# ------------------------------------------------------------------ AC-8


def test_ac8_body_reads_task_row_not_branch_only_argument(inputs, task):
    """Тело гейта мержа с `t={"branch": …}` эскалирует ветку с паузой без `KeyError`, на чистой ветке доходит до публикации головы.

    Сценарий: `_cmd_approve_merge_gate(conn, id, "merge_gate", {"branch":
    <ветка>})`; шаги тела до новой проверки подменены проходом, следующий
    шаг `_ensure_branch_head_published` подменён и отвечает отказом.
    Ветка с добавленной функцией `time.sleep(1)` — исключения нет, задача
    в `escalated`, деталь называет функцию. Чистая ветка — в журнале нет
    эскалации и записи «approve отклонён: проверка формы невозможна: git
    не ответил», задача не в `escalated`, подменённый следующий шаг вызван.

    Ловит мутацию: гейтам передаётся аргумент `t` тела гейта мержа —
    `KeyError: 'is_canary'`; на чистой ветке маршрут обрывается после
    новых проверок (следующий шаг не вызван).
    """
    conn, task_id = task
    branch = store.get_task(conn, task_id)["branch"]
    path, slow = inputs.path(), f"test_{inputs.word()}"
    base = HEADER + inputs.clean_fn(f"test_{inputs.word()}")
    dirty = base + "\n\n" + inputs.slow_fn(slow)
    clean = base + "\n\n" + inputs.clean_fn(f"test_{inputs.word()}")

    def run(head: str):
        publish = mock.Mock(return_value="refused")
        with contextlib.ExitStack() as stack:
            stack.enter_context(Git([("M", path, None)], {path: head},
                                    {path: base}).patched())
            for name, value in EARLIER_STEPS:
                stack.enter_context(mock.patch.object(
                    fsm_merge_gate, name, return_value=value))
            stack.enter_context(mock.patch.object(fsm_merge_gate, NEXT_STEP,
                                                  publish))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                getattr(fsm_merge_gate, BODY)(conn, task_id, "merge_gate",
                                              {"branch": branch})
        return publish, buf.getvalue()

    publish, out = run(dirty)
    assert state(conn, task_id) == "escalated", inputs.note(
        f"{out}\n{steps(conn, task_id)}")
    assert slow in escalation_detail(conn, task_id), inputs.note(steps(conn, task_id))

    store.update_task(conn, task_id, state="merge_gate")
    before = len(steps(conn, task_id))
    publish, out = run(clean)
    new = steps(conn, task_id)[before:]
    assert state(conn, task_id) != "escalated", inputs.note(new)
    assert not [a for a, _d in new if ESCALATED in a or a == GIT_ACTION], \
        inputs.note(new)
    assert publish.called, inputs.note(f"{NEXT_STEP} не вызван: {out}\n{new}")
