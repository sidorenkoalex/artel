"""Решение гейта «тесты красные до кода» о долгоживущем тесте критерия раздела «Зелёный с рождения» и остановка автогейта приёмки (AC-1…AC-5, AC-7).

Группа: долгоживущий
Красен до реализации: публичных `tests_writing.criterion_findings`, `tests_writing.green_list`, `tests_writing.green_long_lived_nodes`, константы `tests_writing.GREEN_LONG_LIVED_COUNTED_ACTION` и `fsm_autogate.green_birth_stop_reason` в базе нет — первая строка каждого теста («имя есть») падает утверждением.

Малые тесты — на публичных функциях модуля гейта с фиксированными входами:
элементы `CriterionFile` и записи исхода `outcome.CaseResult` строятся в
тесте, профиль компонента — простой объект с полями `component`, `report`
и `failure_errors`. Имена компонента, путей и функций, номера критериев —
от зерна `random` (зерно печатается и входит в текст провала).

`green_birth_stop_reason` (AC-7) читает журнал задачи лёгкой песочницы
переходов (`light_transition`); подключение в автогейт держит связку
«`advance` из `review` — вход в `acceptance` — автогейт — журнал»: политика
гейта приёмки подменена на `auto`, узел прогона полного набора
`acceptance.acceptance_suite` подменён и не должен вызываться, планки на
входе нет.
Зерно закреплено литералом в фикстуре `rng` (правило А5 поправки ADR-0033).
"""
import random
from typing import NamedTuple
from unittest import mock

import pytest

from orchestrator import acceptance, fsm, fsm_autogate, gates, models, store
from orchestrator.advance_gates import acceptance as gate_files
from orchestrator.advance_gates import tests_writing
from orchestrator.reporters import outcome

LETTERS = "abcdefghijkmnpqrstuvwxyz"
PASSED_ON_BASE = "не провал проверки на базе — прошёл"
LONG_NOT_PASSED = ("не прошёл на базе — тест долгоживущего файла критерия "
                   "раздела «Зелёный с рождения» — ")
MARKER_OUTSIDE = ("маркер «Зелёный с рождения:» у файла с тестом критерия вне "
                  "раздела")
MARKER_NOT_PASSED = "не прошёл на базе у файла с маркером «Зелёный с рождения:»"
NO_RECORD = "теста нет в отчёте"
TRANSITION = "state -> tests_writing"
AUTOGATE_REFUSED = "автогейт acceptance не пройден"

REVIEW_APPROVED = """---
task: {task}
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 2
---

# REVIEW: песочница
"""


@pytest.fixture
def rng():
    """Генератор входов теста; зерно печатается."""
    gen = random.Random(20261203)
    gen.seed_value = 20261203
    print(f"зерно: {gen.seed_value}")
    return gen


def word(gen, size: int = 6) -> str:
    return "".join(gen.choice(LETTERS) for _ in range(size))


def note(gen, text) -> str:
    return f"зерно: {gen.seed_value}; {text}"


class Profile(NamedTuple):
    """Профиль компонента: простой неизменяемый объект (элемент
    `CriterionFile` хешируется вместе с ним)."""
    component: str
    report: str
    failure_errors: tuple


def profile(gen):
    return Profile(f"c{word(gen)}", "junit-xml", ("AssertionError",))


def long_file(gen, prof, n: int):
    """Новый долгоживущий файл задачи с тестом критерия `n`."""
    rel = f"tests/test_{word(gen)}_{word(gen)}.py"
    return gate_files.CriterionFile(rel, rel, prof, False, frozenset({n}),
                                     False)


def node_file(gen, prof, n: int, name: str):
    """Функция `name`, дописанная в существующий файл модуля."""
    rel = f"tests/test_{word(gen)}.py"
    return gate_files.CriterionFile(rel, f"{rel}::{name}", prof, False,
                                    frozenset({n}), False)


def plank_file(gen, prof, n: int, green: bool):
    """Файл планки с тестом критерия `n`; `green` — маркер «Зелёный с
    рождения:»."""
    name = f"test_{word(gen)}.py"
    return gate_files.CriterionFile(f".pl{word(gen)}/{name}", name, prof,
                                    False, frozenset({n}), True, green)


def record(cfile, name: str, result: str = outcome.PASSED, **fields):
    rel = cfile.rel
    return outcome.CaseResult(
        f"{cfile.profile.component}:{rel}::{name}", result, **fields)


def numbers(gen, count: int) -> list:
    return gen.sample(range(1, 60), count)


def require(module, name: str) -> None:
    assert hasattr(module, name), f"{module.__name__}.{name} ещё нет"


# ---------------------------------------------------------------- AC-1

def test_ac1_passed_long_lived_records_accepted_only_for_green_pult_task(rng):
    """Прошедшие записи долгоживущего файла и дописанной функции критерия из раздела у задачи пульта — без находок.

    Сценарий: критерий `n`, два элемента — новый долгоживущий файл и узел
    `путь::функция` дописанной функции, у каждого по прошедшей записи
    `test_ac<n>_…`. При `long_lived_green=True` и `n` в `green` находок
    нет; при `n` вне `green` и при `long_lived_green=False` (с `n` в
    `green`) — по находке «<идентификатор>: не провал проверки на базе —
    прошёл» на каждую запись.

    Ловит мутацию: признак `long_lived_green` не читается (прошедшая
    долгоживущая запись по-прежнему находка — первый случай дал бы две
    находки); раздел не сверяется (критерий вне `green` принят — во втором
    случае находок нет); приём включён без признака задачи пульта
    (третий случай без находок).
    """
    require(tests_writing, "criterion_findings")
    n, other = numbers(rng, 2)
    prof = profile(rng)
    long = long_file(rng, prof, n)
    func = f"test_ac{n}_{word(rng)}"
    node = node_file(rng, prof, n, func)
    records = {long: [record(long, f"test_ac{n}_{word(rng)}")],
               node: [record(node, func)]}
    files = [long, node]
    ids = [r.id for rs in records.values() for r in rs]

    accepted = tests_writing.criterion_findings(
        {n}, files, records, {n}, frozenset(), long_lived_green=True)
    assert accepted == [], note(rng, accepted)

    for green, flag in (({other}, True), ({n}, False)):
        found = tests_writing.criterion_findings(
            {n}, files, records, green, frozenset(), long_lived_green=flag)
        for rid in ids:
            assert any(f.startswith(f"{rid}: {PASSED_ON_BASE}") for f in found), \
                note(rng, f"green={green}, флаг={flag}: {found}")


# ---------------------------------------------------------------- AC-2

@pytest.mark.parametrize("case, words", [
    ("assertion", "AssertionError"),
    ("skip", "пропуск"),
    ("retry", "повтор"),
    ("repeat", "повтор имени"),
])
def test_ac2_not_passed_long_lived_green_record_is_finding_with_kind(rng, case, words):
    """Непрошедшая запись долгоживущего файла критерия из раздела — находка требования 1 с идентификатором и видом.

    Сценарий: критерий `n` в `green`, `long_lived_green=True`, у
    долгоживущего файла одна запись `test_ac<n>_…` с исходом случая:
    провал `AssertionError`, пропуск, повтор внутри прогона, повтор имени
    `#2` (вместе с прошедшим первым вхождением). Находка — «<идентификатор
    записи>: не прошёл на базе — тест долгоживущего файла критерия раздела
    «Зелёный с рождения» — <вид>», вид называет исход.

    Ловит мутацию: долгоживущая запись раздела судится как провал проверки
    (провал `AssertionError` молча принят, находки нет); вид исхода
    берётся без проверки повторов (`retries`/`#2` прошедшей записи приняты);
    находка выдаётся текстом файла с маркером, а не своим.
    """
    require(tests_writing, "criterion_findings")
    n = numbers(rng, 1)[0]
    prof = profile(rng)
    long = long_file(rng, prof, n)
    name = f"test_ac{n}_{word(rng)}"
    if case == "assertion":
        bad = record(long, name, outcome.FAILED, failure="AssertionError")
        recs = [bad]
    elif case == "skip":
        bad = record(long, name, outcome.SKIPPED, skip_reason=word(rng))
        recs = [bad]
    elif case == "retry":
        bad = record(long, name, outcome.PASSED, retries=rng.randint(1, 3))
        recs = [bad]
    else:
        first = record(long, name)
        bad = outcome.CaseResult(first.id + "#2", outcome.PASSED)
        recs = [first, bad]
    found = tests_writing.criterion_findings(
        {n}, [long], {long: recs}, {n}, frozenset(), long_lived_green=True)
    hits = [f for f in found if f.startswith(f"{bad.id}: {LONG_NOT_PASSED}")]
    assert hits, note(rng, found)
    assert words in hits[0][len(f"{bad.id}: {LONG_NOT_PASSED}"):], \
        note(rng, hits)
    assert not any(MARKER_NOT_PASSED in f for f in found), note(rng, found)


def test_ac2_green_long_lived_criterion_without_record_is_finding(rng):
    """Критерий из раздела, покрытый долгоживущим файлом без записи в отчёте, — находка «теста нет в отчёте».

    Сценарий: критерий `n` в `green`, `long_lived_green=True`,
    долгоживущий файл с критерием `n` без единой записи. Находка
    «AC-<n>: теста нет в отчёте».

    Ловит мутацию: долгоживущие файлы раздела исключены из сверки до
    подсчёта записей (отсутствие теста принято молча, находок нет).
    """
    require(tests_writing, "criterion_findings")
    n = numbers(rng, 1)[0]
    long = long_file(rng, profile(rng), n)
    found = tests_writing.criterion_findings(
        {n}, [long], {long: []}, {n}, frozenset(), long_lived_green=True)
    assert any(f.startswith(f"AC-{n}: {NO_RECORD}") for f in found), \
        note(rng, found)


# ---------------------------------------------------------------- AC-3

GREEN_CASES = [
    ("AC-2 — держит прежний вывод\n- AC-4\n* AC-5: причина\n", {2, 4, 5}),
    ("AC-3, AC-8 — причина\n", {3, 8}),
    ("AC-6 — как AC-7, но без флага\n", {6}),
    ("AC-3 AC-4 — причина\n", {3}),
    ("Пояснение раздела про AC-9 и AC-11.\n- AC-12\n", {12}),
]


def spec_with_green(body: str | None, extra: str = "") -> str:
    """SPEC с критериями AC-1…AC-20 в своём разделе (и `extra` после
    раздела «Зелёный с рождения»); `body` — тело раздела, `None` — раздела
    нет."""
    items = "\n\n".join(f"AC-{n}. Критерий {n}." for n in range(1, 21))
    section = "" if body is None else f"## Зелёный с рождения\n\n{body}\n"
    return ("---\ntask: X\ntype: spec\nstatus: ready\n---\n\n# SPEC: фикстура\n\n"
            "## Требования\n\nAC-13 в тексте требований.\n\n"
            f"## Критерии приёмки\n\n{items}\n\n{section}"
            f"## Не входит\n\n{extra}AC-14 — вне раздела.\n")


@pytest.mark.parametrize("body, expected", GREEN_CASES)
def test_ac3_green_list_counts_only_numbers_heading_the_line(body, expected):
    """Перечень раздела — только номера в начале строки и сразу после запятой.

    Сценарий: SPEC с разделом «## Зелёный с рождения» случая; критерии и
    номера в других разделах (требования, «Не входит») присутствуют.
    `green_list` даёт ровно номера, стоящие в начале строки (после «- » или
    «* ») и каждый следующий сразу после запятой.

    Ловит мутацию: разбор берёт любое вхождение `AC-<n>` в теле раздела
    (как база: «как AC-7» и «AC-3 AC-4» дали бы лишние 7 и 4); перечень
    через запятую обрывается на первом номере (нет 8); маркер списка не
    снимается (нет 4 и 5); раздел ищется по всему тексту SPEC (номера
    13, 14 и критериев 1…20).
    """
    require(tests_writing, "green_list")
    assert tests_writing.green_list(spec_with_green(body)) == expected


def test_ac3_green_list_without_section_is_empty():
    """Раздела «## Зелёный с рождения» нет — пустое множество, номера других разделов не берутся.

    Ловит мутацию: без раздела разбор идёт по всему тексту SPEC — перечень
    несёт номера критериев и требований.
    """
    require(tests_writing, "green_list")
    assert tests_writing.green_list(spec_with_green(None)) == set()


def test_ac3_green_list_random_comma_lists(rng):
    """Случайный перечень номеров через запятую с разным числом пробелов — все номера; номер без запятой после конца перечня — нет.

    Сценарий: строки раздела вида «AC-a,AC-b,  AC-c — причина AC-d» с
    маркером списка или без; ожидается объединение номеров перечней без
    номеров пояснений.

    Ловит мутацию: после запятой допускается ровно один пробел (номер
    после двух пробелов или без пробела потерян); номер пояснения после
    тире засчитан.
    """
    require(tests_writing, "green_list")
    expected = set()
    lines = []
    pool = rng.sample(range(1, 90), 30)
    for _ in range(rng.randint(2, 4)):
        listed = [pool.pop() for _ in range(rng.randint(1, 4))]
        tail = pool.pop()
        expected.update(listed)
        seps = [rng.choice(["", " ", "  "]) for _ in listed]
        head = rng.choice(["", "- ", "* "])
        text = head + "".join(
            ("" if i == 0 else "," + seps[i]) + f"AC-{n}"
            for i, n in enumerate(listed))
        lines.append(f"{text}{rng.choice([' — ', ': ', ' '])}причина AC-{tail}")
    got = tests_writing.green_list(spec_with_green("\n".join(lines) + "\n"))
    assert got == expected, note(rng, f"{lines} -> {got}")


# ---------------------------------------------------------------- AC-4

def test_ac4_plank_rules_unchanged_with_long_lived_green(rng):
    """Правила файла планки при `long_lived_green=True` — прежние.

    Сценарий (критерии из `green`, кроме оговорённого): (1) файл планки
    без маркера с прошедшей записью — находка «<идентификатор>: не провал
    проверки на базе — прошёл»; (2) файл с маркером и критерием вне
    `green` — находка «<файл>: маркер «Зелёный с рождения:» у файла с
    тестом критерия вне раздела …»; (3) файл с маркером и проваленной
    записью — находка «<идентификатор>: не прошёл на базе у файла с
    маркером «Зелёный с рождения:» — …».

    Ловит мутацию: приём зелёного по разделу распространён на файлы
    планки без маркера (случай 1 без находок); с признаком задачи пульта
    маркер файла сверяется не с разделом (случай 2 без находки); запись
    файла с маркером получает текст находки долгоживущего файла (случай 3).
    """
    require(tests_writing, "criterion_findings")
    n, other = numbers(rng, 2)
    prof = profile(rng)

    plain = plank_file(rng, prof, n, False)
    rec = record(plain, f"test_ac{n}_{word(rng)}")
    found = tests_writing.criterion_findings(
        {n}, [plain], {plain: [rec]}, {n}, frozenset(), long_lived_green=True)
    assert any(f.startswith(f"{rec.id}: {PASSED_ON_BASE}") for f in found), \
        note(rng, found)

    marked = plank_file(rng, prof, n, True)
    rec = record(marked, f"test_ac{n}_{word(rng)}")
    found = tests_writing.criterion_findings(
        {n}, [marked], {marked: [rec]}, {other}, frozenset(),
        long_lived_green=True)
    assert any(f.startswith(f"{marked.name}: {MARKER_OUTSIDE}") for f in found), \
        note(rng, found)

    rec = record(marked, f"test_ac{n}_{word(rng)}", outcome.FAILED,
                 failure="AssertionError")
    found = tests_writing.criterion_findings(
        {n}, [marked], {marked: [rec]}, {n}, frozenset(),
        long_lived_green=True)
    assert any(f.startswith(f"{rec.id}: {MARKER_NOT_PASSED}") for f in found), \
        note(rng, found)
    assert not any(LONG_NOT_PASSED in f for f in found), note(rng, found)


# ---------------------------------------------------------------- AC-5

def test_ac5_nodes_of_passed_green_long_lived_records(rng):
    """Узлы прошедших долгоживущих записей критериев раздела — без хвоста варианта, без повторов, в порядке появления.

    Сценарий: долгоживущий файл критерия `n` из `green` с тремя прошедшими
    вариантами `test_ac<n>_x[a]`, `[b]`, `[c]`, дописанная функция
    критерия `n` с прошедшей записью; рядом — файл планки с маркером и
    прошедшей записью критерия `n`, долгоживущий файл критерия вне
    `green` с прошедшей записью и долгоживущий файл критерия `n` с
    проваленной записью. Узлы — `<компонент>:<путь>::test_ac<n>_x` и
    идентификатор дописанной функции, ровно в этом порядке.

    Ловит мутацию: хвост `[…]` не снимается (три узла вместо одного);
    повторы не убираются; в перечень попадает запись планки, запись
    критерия вне раздела или непрошедшая запись.
    """
    require(tests_writing, "green_long_lived_nodes")
    n, other = numbers(rng, 2)
    prof = profile(rng)
    long = long_file(rng, prof, n)
    base = f"test_ac{n}_{word(rng)}"
    variants = [record(long, f"{base}[{v}]") for v in ("a", "b", "c")]
    func = f"test_ac{n}_{word(rng)}"
    node = node_file(rng, prof, n, func)
    plank = plank_file(rng, prof, n, True)
    outside = long_file(rng, prof, other)
    failed = long_file(rng, prof, n)
    by_file = {
        plank: [record(plank, f"test_ac{n}_{word(rng)}")],
        long: variants,
        outside: [record(outside, f"test_ac{other}_{word(rng)}")],
        node: [record(node, func)],
        failed: [record(failed, f"test_ac{n}_{word(rng)}", outcome.FAILED,
                        failure="AssertionError")],
    }
    files = list(by_file)
    nodes = tests_writing.green_long_lived_nodes(files, by_file, {n})
    assert nodes == [f"{prof.component}:{long.rel}::{base}",
                     f"{prof.component}:{node.rel}::{func}"], note(rng, nodes)

    rest = [plank, outside, failed]
    empty = tests_writing.green_long_lived_nodes(
        rest, {f: by_file[f] for f in rest}, {n})
    assert empty == [], note(rng, empty)


# ---------------------------------------------------------------- AC-7

def journal_nodes(gen) -> list:
    return [f"default:tests/test_{word(gen)}.py::test_ac{gen.randint(1, 30)}_"
            f"{word(gen)}" for _ in range(gen.randint(1, 3))]


@pytest.mark.parametrize("case", ["nodes", "later_none", "before_entry", "absent"])
def test_ac7_green_birth_stop_reason_reads_last_record_after_entry(light_transition, rng, case):
    """Причина остановки автогейта — по последней записи требования 5 после последнего входа в `tests_writing`.

    Сценарий (журнал задачи песочницы): `nodes` — вход, запись с узлами A,
    затем запись с узлами B: причина с префиксом «автогейт: », несёт узлы
    B и не несёт A, правило вины `models.autogate_refusal_blame` относит
    её к «не установлена»; `later_none` — после записи с узлами запись
    «нет»: `None`; `before_entry` — запись с узлами, затем новый вход в
    `tests_writing`: `None`; `absent` — записи нет: `None`.

    Ловит мутацию: берётся первая, а не последняя запись (в `nodes` узлы
    A, в `later_none` — причина); граница входа в `tests_writing` не
    учитывается (`before_entry` даёт причину); «нет» прочитано как узел;
    причина начата с пункта перечня вины роли или пульта.
    """
    require(fsm_autogate, "green_birth_stop_reason")
    require(tests_writing, "GREEN_LONG_LIVED_COUNTED_ACTION")
    box = light_transition
    conn = store.db()
    action = tests_writing.GREEN_LONG_LIVED_COUNTED_ACTION
    first, last = journal_nodes(rng), journal_nodes(rng)
    store.journal(conn, box.TASK, "operator", TRANSITION, "вход")
    if case == "nodes":
        store.journal(conn, box.TASK, "fsm", action, "; ".join(first))
        store.journal(conn, box.TASK, "fsm", TRANSITION, "вход")
        store.journal(conn, box.TASK, "fsm", action, "; ".join(last))
    elif case == "later_none":
        store.journal(conn, box.TASK, "fsm", action, "; ".join(first))
        store.journal(conn, box.TASK, "fsm", action, "нет")
    elif case == "before_entry":
        store.journal(conn, box.TASK, "fsm", action, "; ".join(first))
        store.journal(conn, box.TASK, "fsm", TRANSITION, "вход")
    reason = fsm_autogate.green_birth_stop_reason(conn, box.TASK)
    if case != "nodes":
        assert reason is None, note(rng, f"{case}: {reason}")
        return
    assert reason is not None and reason.startswith(models.AUTOGATE_REFUSAL_PREFIX), \
        note(rng, reason)
    assert all(node in reason for node in last), note(rng, reason)
    assert not any(node in reason for node in first), note(rng, reason)
    assert models.autogate_refusal_blame(reason) == models.BLAME_UNKNOWN, \
        note(rng, reason)


def test_ac7_autogate_stops_after_trial_without_full_suite(light_transition, rng, monkeypatch):
    """Задача с записью узлов после входа в `tests_writing` — автогейт оставляет её в `acceptance` с причиной и не запускает полный набор.

    Сценарий: в журнале задачи песочницы вход в `tests_writing` и запись
    требования 5 с узлами; REVIEW approved, политика гейта приёмки
    `auto`, `acceptance.acceptance_suite` подменён, планки нет. `advance`
    из `review`: задача в `acceptance`, запись «автогейт acceptance не
    пройден» с деталью, равной `green_birth_stop_reason` той же задачи,
    подменённый узел прогона не вызван.

    Ловит мутацию: проверка не подключена в условия автогейта (причина —
    «каталог приёмочных тестов пуст» или иная, не наша); проверка стоит
    после прогона полного набора (узел вызван); причина пишется, но задача
    уходит в `merge_gate`.
    """
    require(fsm_autogate, "green_birth_stop_reason")
    require(tests_writing, "GREEN_LONG_LIVED_COUNTED_ACTION")
    box = light_transition
    conn = store.db()
    store.update_task(conn, box.TASK, model_set=None, model_set_members=None)
    store.journal(conn, box.TASK, "operator", TRANSITION, "вход")
    store.journal(conn, box.TASK, "fsm",
                  tests_writing.GREEN_LONG_LIVED_COUNTED_ACTION,
                  "; ".join(journal_nodes(rng)))
    expected = fsm_autogate.green_birth_stop_reason(conn, box.TASK)
    box.tdir.mkdir(parents=True, exist_ok=True)
    (box.tdir / "REVIEW.md").write_text(REVIEW_APPROVED.format(task=box.TASK),
                                        encoding="utf-8")
    box.set_state("review")
    suite = mock.Mock(side_effect=AssertionError("полный набор вызван"))
    real_policy = gates.policy
    monkeypatch.setattr(gates, "policy", lambda gate: gates.AUTO
                        if gate == "acceptance" else real_policy(gate))
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    monkeypatch.setattr(fsm, "guard_refuses", lambda *a, **k: False)
    out = box.capture(fsm.cmd_advance, box.TASK)
    refusals = [r["detail"] for r in store.task_steps(store.db(), box.TASK)
                if r["action"] == AUTOGATE_REFUSED]
    assert box.state() == "acceptance", note(rng, out)
    assert refusals and refusals[-1] == expected, note(rng, f"{refusals}\n{out}")
    assert not suite.called, note(rng, out)
