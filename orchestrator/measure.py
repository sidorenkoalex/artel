"""Замер файла тестов мутациями — чистые функции (SPEC
01M90M6KC2NZYE60J7VGYSK2H7; ADR-0033, поправка 03.12.2026, пункт Б2):
места мутаций и патчи, заявленные патчи, выборка функций и мутаций, исход
теста по записям плагина `measure_plug` и паспорт файла.

Чистые функции — без процессов, git, замка и файлов: входы — аргументы,
выходы — значения. Пара «путь, имя функции» — кортеж `(путь, имя)`, имя —
как `co_qualname`.

Исполнитель замера (SPEC 01M937CKM7PQARC36DT4VAC25E) — открытые узлы в
конце модуля: окна замка полных прогонов со сторожем срока
(`lock_windows`, `Window`), временные копии клона и наложение
(`make_copies`, `reset_copy`), одно задание pytest (`run_job`), очередь
заданий с каталогом состояния (`run_queue`), сигналы и уборка (`guarded`),
оценка времени под замком (`estimate`). Их зовут команды `measure` и
`tests-proof`; иной реализации этих узлов в пульте нет.
"""
import ast
import contextlib
import dataclasses
import difflib
import hashlib
import json
import os
import queue
import random
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from . import (acceptance, gitcmd, liveness, measure_plug, stack, suite_hold,
               suite_lock, suite_run)

MUTATION_KINDS = ("условие наоборот", "сравнение наоборот", "возврат None",
                  "вызов удалён", "константа наоборот")

MAX_SUITE_TESTS = 60
MIN_PER_FUNCTION = 4
DEFAULT_PER_FUNCTION = 8
MIN_EXECUTED = 10

MODULE_LEVEL = "уровень модуля"

PASSED = "passed"
FAILED = "failed"
TIMEOUT = "timeout"
SKIPPED = "skipped"

ONLY_CATCHER = "единственный ловит"
REDUNDANT = "избыточен"
NOT_JUDGED = "не судим"

CONTROL = "control"
SCOPE_FILE = "file"
SCOPE_OTHERS = "others"

MEASURED_PREFIXES = ("orchestrator/", "scripts/")

_COND, _CMP, _RET, _CALL, _CONST = MUTATION_KINDS

_OPPOSITE = {
    ast.Eq: "!=", ast.NotEq: "==", ast.Lt: ">=", ast.GtE: "<",
    ast.Gt: "<=", ast.LtE: ">", ast.Is: "is not", ast.IsNot: "is",
    ast.In: "not in", ast.NotIn: "in",
}

_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def _defs(tree) -> list:
    """(квалифицированное имя, узел `def`) всех функций текста в порядке
    обхода от корня: имена — по правилам `co_qualname`."""
    out = []

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                qual = prefix + child.name
                out.append((qual, child))
                walk(child, qual + ".<locals>.")
            elif isinstance(child, ast.ClassDef):
                walk(child, prefix + child.name + ".")
            else:
                walk(child, prefix)

    walk(tree, "")
    return out


class _Text:
    """Текст файла в байтах UTF-8 с началами строк: столбцы `ast` — в байтах."""

    def __init__(self, source: str):
        self.data = source.encode("utf-8")
        self.starts = [0]
        for i, byte in enumerate(self.data):
            if byte == 0x0A:
                self.starts.append(i + 1)

    def offset(self, line: int, col: int) -> int:
        return self.starts[line - 1] + col

    def segment(self, node) -> str:
        start = self.offset(node.lineno, node.col_offset)
        end = self.offset(node.end_lineno, node.end_col_offset)
        return self.data[start:end].decode("utf-8")


def mutation_sites(source: str, qualname: str) -> list:
    """Места мутаций функции `qualname` в порядке текста (требование 2)."""
    tree = ast.parse(source)
    matches = [node for qual, node in _defs(tree) if qual == qualname]
    if not matches:
        return []
    func = min(matches, key=lambda n: (n.lineno, n.col_offset))
    text = _Text(source)
    if_tests = set()
    sites = []

    def add(kind, node, replacement):
        sites.append({
            "kind": kind, "line": node.lineno, "col": node.col_offset,
            "end_line": node.end_lineno, "end_col": node.end_col_offset,
            "replacement": replacement, "original": text.segment(node),
            "def_offset": node.lineno - func.lineno,
        })

    def visit(node):
        if isinstance(node, ast.If):
            if_tests.add(id(node.test))
            add(_COND, node.test, f"not ({text.segment(node.test)})")
        elif (isinstance(node, ast.Compare) and len(node.ops) == 1
              and type(node.ops[0]) in _OPPOSITE
              and id(node) not in if_tests):
            add(_CMP, node, "({} {} {})".format(
                text.segment(node.left), _OPPOSITE[type(node.ops[0])],
                text.segment(node.comparators[0])))
        elif (isinstance(node, ast.Return) and node.value is not None
              and not (isinstance(node.value, ast.Constant)
                       and node.value.value is None)):
            add(_RET, node.value, "None")
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            add(_CALL, node, "pass")
        elif (isinstance(node, ast.Constant)
              and isinstance(node.value, bool)):
            add(_CONST, node, "False" if node.value else "True")
        for name, value in ast.iter_fields(node):
            if name == "annotation":
                continue
            children = value if isinstance(value, list) else [value]
            for child in children:
                if isinstance(child, ast.AST) and not isinstance(child,
                                                                 _SCOPES):
                    visit(child)

    for stmt in func.body:
        if not isinstance(stmt, _SCOPES):
            visit(stmt)
    sites.sort(key=lambda s: (s["line"], s["col"]))
    return sites


def apply_mutation(source: str, site: dict) -> str:
    """Текст файла с байтами места, заменёнными текстом `"replacement"`."""
    text = _Text(source)
    start = text.offset(site["line"], site["col"])
    end = text.offset(site["end_line"], site["end_col"])
    return (text.data[:start] + site["replacement"].encode("utf-8")
            + text.data[end:]).decode("utf-8")


def _lines(source: str) -> tuple:
    """Строки без перевода строки и признак «нет перевода в конце»."""
    if not source:
        return [], False
    if source.endswith("\n"):
        return source[:-1].split("\n"), False
    return source.split("\n"), True


def _hunk_range(start: int, stop: int) -> str:
    begin, length = start + 1, stop - start
    if length == 1:
        return str(begin)
    if not length:
        begin -= 1
    return f"{begin},{length}"


def mutation_patch(path: str, source: str, site: dict) -> str:
    """Патч единого формата от `source` к мутированному тексту для `git
    apply`; строка `\\ No newline at end of file` — у последней строки
    файла без перевода строки в конце."""
    old, old_noeol = _lines(source)
    new, new_noeol = _lines(apply_mutation(source, site))
    out = [f"--- a/{path}", f"+++ b/{path}"]

    def emit(mark, lines, i, noeol):
        out.append(mark + lines[i])
        if noeol and i == len(lines) - 1:
            out.append("\\ No newline at end of file")

    matcher = difflib.SequenceMatcher(None, old, new, autojunk=False)
    for group in matcher.get_grouped_opcodes(3):
        first, last = group[0], group[-1]
        out.append("@@ -{} +{} @@".format(_hunk_range(first[1], last[2]),
                                          _hunk_range(first[3], last[4])))
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                for i in range(i1, i2):
                    emit(" ", old, i, old_noeol)
                continue
            for i in range(i1, i2):
                emit("-", old, i, old_noeol)
            for j in range(j1, j2):
                emit("+", new, j, new_noeol)
    return "\n".join(out) + "\n"


def patch_targets(patch_text: str) -> dict:
    """Путь старой стороны → номера строк, которые меняет патч (требование
    3): удалённые строки и, у вставки без удаления, строка, после которой
    вставлено. Номер считается от начала ханка по строкам контекста и
    удалённым строкам."""
    targets = {}
    path = None
    old_left = new_left = 0
    old_no = 0
    deleted_in_block = inserted_in_block = False
    for line in patch_text.split("\n"):
        if old_left > 0 or new_left > 0:
            mark = line[:1]
            if mark == " " or line == "":
                old_no += 1
                old_left -= 1
                new_left -= 1
                deleted_in_block = inserted_in_block = False
            elif mark == "-":
                if path is not None:
                    targets[path].add(old_no)
                old_no += 1
                old_left -= 1
                deleted_in_block = True
            elif mark == "+":
                if not deleted_in_block and not inserted_in_block:
                    if path is not None:
                        targets[path].add(old_no - 1)
                    inserted_in_block = True
                new_left -= 1
            continue
        if line.startswith("--- "):
            name = line[4:].split("\t")[0]
            path = name[2:] if name.startswith("a/") else None
            if path is not None:
                targets.setdefault(path, set())
        elif line.startswith("@@ "):
            old_part, new_part = line.split(" ")[1:3]
            old_no, old_left = _hunk_header(old_part)
            _, new_left = _hunk_header(new_part)
            if old_left == 0:
                # Ханк без контекста и удаления: начало — строка, после
                # которой вставлено.
                old_no += 1
            deleted_in_block = inserted_in_block = False
    return {p: sorted(nums) for p, nums in targets.items()}


def _hunk_header(part: str) -> tuple:
    """(начало, число строк) стороны заголовка ханка `-s,n` / `+s`."""
    start, _, count = part[1:].partition(",")
    return int(start), int(count) if count else 1


def functions_at(source: str, lines: list) -> dict:
    """Номер строки → самая внутренняя функция, в строки которой (от `def`
    до последней строки тела) он попадает; вне функций — `MODULE_LEVEL`."""
    spans = [(node.lineno, node.end_lineno, qual)
             for qual, node in _defs(ast.parse(source))]
    out = {}
    for line in lines:
        inside = [span for span in spans if span[0] <= line <= span[1]]
        out[line] = (max(inside, key=lambda s: (s[0], -s[1]))[2]
                     if inside else MODULE_LEVEL)
    return out


def _measured(path: str) -> bool:
    return path.startswith(MEASURED_PREFIXES)


def _test_path(test_id: str) -> str:
    return test_id.split("::", 1)[0]


def select_functions(suite_map: dict, test_file: str) -> dict:
    """Выборка функций замеряемого файла тестов по карте набора (требование
    4): `"selected"` — пары, `"skipped"` — `(путь, имя, причина)`."""
    counts = {}
    for pairs in suite_map.values():
        for pair in pairs:
            counts[pair] = counts.get(pair, 0) + 1
    own = set()
    for test_id, pairs in suite_map.items():
        if _test_path(test_id) == test_file:
            own |= set(pairs)
    selected, skipped = [], []
    for path, name in sorted(own):
        if not _measured(path) or counts[(path, name)] > MAX_SUITE_TESTS:
            continue
        last = name.rsplit(".", 1)[-1]
        if "<" in last:
            skipped.append((path, name, f"последнее звено имени {last} — "
                            "лямбда, выражение-генератор или включение"))
        else:
            selected.append((path, name))
    return {"selected": selected, "skipped": skipped}


def pick_mutations(sites: list, per_function: int, sample_seed: str,
                   key: str) -> list:
    """Не больше `per_function` мест одной функции по кругу видов
    (требование 5); генератор свой на каждый ключ функции."""
    if per_function < MIN_PER_FUNCTION:
        raise ValueError(f"предел мест на функцию {per_function} меньше "
                         f"{MIN_PER_FUNCTION}")
    rng = random.Random(f"{sample_seed}:{key}")
    groups = {kind: [s for s in sites if s["kind"] == kind]
              for kind in MUTATION_KINDS}
    kinds = [kind for kind in MUTATION_KINDS if groups[kind]]
    for kind in kinds:
        rng.shuffle(groups[kind])
    rng.shuffle(kinds)
    picked = []
    while len(picked) < per_function and any(groups[k] for k in kinds):
        for kind in kinds:
            if groups[kind] and len(picked) < per_function:
                picked.append(groups[kind].pop(0))
    return picked


def test_outcome(stage_records: list):
    """Исход теста по записям этапов плагина; `None` — тест не исполнен."""
    stages = [r for r in stage_records if r.get("kind") == "stage"]
    failed = [r for r in stages if r.get("outcome") == "failed"]
    if any(r.get("timeout") is True for r in failed):
        return TIMEOUT
    if failed:
        return FAILED
    if any(r.get("outcome") == "skipped" for r in stages):
        return SKIPPED
    if any(r.get("stage") == "call" and r.get("outcome") == "passed"
           for r in stages):
        return PASSED
    return None


def _nums(values) -> str:
    return ", ".join(str(n) for n in sorted(values))


def passport(plan: dict, records: list) -> dict:
    """Паспорт файла тестов по плану и записям прогонов (требование 7)."""
    seeds = list(plan["seeds"])
    tests = plan["tests"]
    mutations = plan["mutations"]
    outcome = {(r["mutation"], r["scope"], r["seed"], r["run"], r["id"]):
               r["outcome"] for r in records}

    def get(mutation, scope, seed, run, tid):
        return outcome.get((mutation, scope, seed, run, tid))

    excluded = {}
    for tid in tests:
        control = [get(CONTROL, SCOPE_FILE, seed, run, tid)
                   for seed in seeds for run in (1, 2)]
        if FAILED in control or TIMEOUT in control:
            excluded[tid] = "красный в контроле"
        elif SKIPPED in control:
            excluded[tid] = "пропущен в контроле"
        elif None in control:
            excluded[tid] = "нет записи в контроле"
    active = [tid for tid in tests if tid not in excluded]
    active_set = set(active)

    executed = set()
    for num, mut in mutations.items():
        ok = True
        for tid in mut["tests"]:
            if tid not in active_set:
                continue
            for seed in seeds:
                first = get(num, SCOPE_FILE, seed, 1, tid)
                if first is None or (first == FAILED and get(
                        num, SCOPE_FILE, seed, 2, tid) is None):
                    ok = False
        if ok:
            executed.add(num)

    caught_by_seed = {seed: {tid: set() for tid in active} for seed in seeds}
    timeout_by_test = {tid: set() for tid in active}
    for num in executed:
        for tid in mutations[num]["tests"]:
            if tid not in active_set:
                continue
            for seed in seeds:
                runs = [get(num, SCOPE_FILE, seed, run, tid) for run in (1, 2)]
                if TIMEOUT in runs:
                    timeout_by_test[tid].add(num)
                if runs == [FAILED, FAILED]:
                    caught_by_seed[seed][tid].add(num)
    caught = {}
    partial_by_test = {}
    for tid in active:
        per_seed = [caught_by_seed[seed][tid] for seed in seeds]
        caught[tid] = set.intersection(*per_seed) if per_seed else set()
        partial_by_test[tid] = set.union(set(), *per_seed) - caught[tid]

    def listed(tid):
        return [num for num, mut in mutations.items() if tid in mut["tests"]]

    order = sorted(active, key=lambda t: (tests[t]["cost"], t))
    calcs = [None] + seeds
    redundant_in = {tid: set() for tid in active}
    holders_in = {calc: {tid: {} for tid in active} for calc in calcs}
    first_failure = {}
    for calc in calcs:
        sets = caught if calc is None else caught_by_seed[calc]
        redundant = set()
        for tid in order:
            mine = listed(tid)
            done = [n for n in mine if n in executed]
            undone = [n for n in mine if n not in executed]
            holders = holders_in[calc][tid]
            for num in sorted(sets[tid]):
                for other in order:
                    if (tests[other]["cost"] < tests[tid]["cost"]
                            and other not in redundant
                            and num in sets[other]):
                        holders[num] = other
                        break
            held = set()
            for other in set(holders.values()):
                held |= set(tests[other]["functions"])
            unheld = sorted(pair for pair in tests[tid]["functions"]
                            if _measured(pair[0]) and pair not in held)
            no_holder = [n for n in sorted(sets[tid]) if n not in holders]
            failure = None
            if len(done) < MIN_EXECUTED:
                failure = (f"исполненных мутаций {len(done)}, нужно не "
                           f"меньше {MIN_EXECUTED}")
            elif undone:
                failure = f"неисполненные мутации перечня: {_nums(undone)}"
            elif not sets[tid]:
                failure = "пойманное пусто"
            elif partial_by_test[tid]:
                failure = f"поймана частично: {_nums(partial_by_test[tid])}"
            elif timeout_by_test[tid]:
                failure = f"предел времени: {_nums(timeout_by_test[tid])}"
            elif no_holder:
                failure = f"нет держателя: {_nums(no_holder)}"
            elif unheld:
                failure = "функции без держателя: " + ", ".join(
                    f"{path}::{name}" for path, name in unheld)
            if calc is None:
                first_failure[tid] = failure
            if failure is None:
                redundant.add(tid)
                redundant_in[tid].add(calc)

    verdicts = {}
    for tid in tests:
        mark = ("карта неполна: дочерние процессы python"
                if tests[tid].get("python_processes", 0) > 0 else "")
        verdicts[tid] = {"verdict": NOT_JUDGED, "reason": "", "mark": mark,
                         "holders": {}, "holders_by_seed": {s: {} for s in seeds}}
    removal = []
    for tid in active:
        entry = verdicts[tid]
        entry["holders"] = dict(holders_in[None][tid])
        entry["holders_by_seed"] = {seed: dict(holders_in[seed][tid])
                                    for seed in seeds}
        others_caught = set()
        for other in active:
            if other != tid:
                for seed in seeds:
                    others_caught |= caught_by_seed[seed][other]
        only = caught[tid] - others_caught
        if only:
            entry["verdict"] = ONLY_CATCHER
            entry["reason"] = f"единственный ловит: {_nums(only)}"
        elif len(redundant_in[tid]) == len(calcs):
            entry["verdict"] = REDUNDANT
            entry["reason"] = "избыточен во всех расчётах"
            removal.append(tid)
        elif redundant_in[tid]:
            missing = ["все зёрна" if calc is None else calc
                       for calc in calcs if calc not in redundant_in[tid]]
            entry["reason"] = ("вывод зависит от зерна; не избыточен в "
                               "расчётах: " + ", ".join(missing))
        else:
            entry["reason"] = first_failure[tid]
    for tid, reason in excluded.items():
        verdicts[tid]["reason"] = reason
    for tid, reason in plan.get("unmapped", {}).items():
        verdicts[tid] = {"verdict": NOT_JUDGED, "reason": f"вне карты: {reason}",
                         "mark": "", "holders": {},
                         "holders_by_seed": {s: {} for s in seeds}}

    # Защитная проверка удаления перечня избыточных (решение 9 гейта SPEC).
    rest = [tid for tid in active if tid not in removal]
    lost = set()
    for sets in [caught] + [caught_by_seed[seed] for seed in seeds]:
        before = set.union(set(), *(sets[t] for t in active))
        after = set.union(set(), *(sets[t] for t in rest))
        lost |= before - after
    if removal and lost:
        for tid in removal:
            verdicts[tid]["verdict"] = NOT_JUDGED
            verdicts[tid]["reason"] = ("удаление перечня теряет мутации: "
                                       + _nums(lost))

    caught_by_file = set.union(set(), *caught.values())
    not_caught_by_file = sorted(executed - caught_by_file)
    partial_any = set.union(set(), *partial_by_test.values())
    timeout_any = set.union(set(), *timeout_by_test.values())

    first_seed = seeds[0]
    others = plan.get("others", {})
    other_ids = {tid for ids in others.values() for tid in ids}
    fit = {tid for tid in other_ids
           if get(CONTROL, SCOPE_OTHERS, first_seed, 1, tid) == PASSED}
    not_executed_vs_others = []
    not_caught_by_anyone = []
    for num in not_caught_by_file:
        hit = undone = False
        for tid in others.get(num, []):
            if tid not in fit:
                continue
            first = get(num, SCOPE_OTHERS, first_seed, 1, tid)
            second = get(num, SCOPE_OTHERS, first_seed, 2, tid)
            if first is None or (first == FAILED and second is None):
                undone = True
            elif first == FAILED and second == FAILED:
                hit = True
        if undone:
            not_executed_vs_others.append(num)
        elif not hit:
            not_caught_by_anyone.append(num)

    return {
        "tests": verdicts,
        "caught": {tid: sorted(nums) for tid, nums in caught.items()},
        "caught_by_seed": {seed: {tid: sorted(nums)
                                  for tid, nums in by_test.items()}
                           for seed, by_test in caught_by_seed.items()},
        "partial_by_test": {tid: sorted(nums)
                            for tid, nums in partial_by_test.items()},
        "timeout_by_test": {tid: sorted(nums)
                            for tid, nums in timeout_by_test.items()},
        "not_caught_by_file": not_caught_by_file,
        "partial": [n for n in not_caught_by_file if n in partial_any],
        "timeout": [n for n in not_caught_by_file if n in timeout_any],
        "not_executed": sorted(set(mutations) - executed),
        "not_executed_vs_others": not_executed_vs_others,
        "not_caught_by_anyone": not_caught_by_anyone,
        "excluded": sorted(excluded),
        "unfit_others": sorted(other_ids - fit),
    }


# ------------------------------------------------------------ исполнитель
#
# Числа — уроки практики (SPEC 01M937CKM7PQARC36DT4VAC25E, «Контекст»):
# пауза 3 с между окнами отдавала замок ожидающему с опросом раз в 10 с
# лишь с вероятностью 3/10, отсюда уступка при взятии и пауза после своего
# окна длиннее шага опроса плюс двух уступок.

LOCK_YIELD_SEC = 3 * suite_lock.POLL_SEC
LOCK_POLL_SEC = 10
LOCK_OWN_PAUSE_SEC = LOCK_POLL_SEC + 2 * LOCK_YIELD_SEC
WAIT_LOCK_MAX_MIN = 60
WINDOW_MARGIN_SEC = 20
WINDOW_RELEASE_SLACK_SEC = liveness.GROUP_TERMINATE_GRACE_SEC + 2
GIT_TIMEOUT_SEC = 60
MAX_PROCS = 4
JOB_LIMIT_MIN_SEC = 180
JOB_LIMIT_FACTOR = 1
JOB_LIMIT_PAD_SEC = 100
JOB_START_COST_SEC = 8
DEFAULT_TEST_COST_SEC = 3
GROUP_TIMEOUT_STOP = 2

JOB_DONE = "исполнено"
JOB_CUT = "снято по пределу"
JOB_COLLECT_ERROR = "ошибка сбора"
JOB_NO_RECORDS = "нет записей"
JOB_STOPPED = "остановлено по пределу времени"
NOT_RUN = "не исполнен"

_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
# Шаг, с которым `run_job` сверяет предел задания и срок окна.
_JOB_POLL_SEC = 0.1


class LockBusy(Exception):
    """Замок полных прогонов занят дольше срока ожидания."""


class QueueStalled(Exception):
    """В окне не началось ни одно задание: очередь остановлена, состояние
    сохранено."""


class Interrupted(BaseException):
    """Работа прервана сигналом; `signum` — номер сигнала. Наследник
    `BaseException`: широкий `except Exception` по пути не должен его
    проглотить."""

    def __init__(self, signum: int):
        super().__init__(f"прервано сигналом {signum}")
        self.signum = signum


class GitTimeout(Exception):
    """Срок git-команды под замком истёк."""

    def __init__(self, command: str, copy):
        super().__init__(f"{command}: срок {GIT_TIMEOUT_SEC} с истёк "
                         f"(копия {copy})")
        self.command = command
        self.copy = copy


class DirtyCopy(Exception):
    """После сброса копия не чиста; `paths` — файлы `status --porcelain`."""

    def __init__(self, paths: list):
        super().__init__("копия не чиста после сброса: " + ", ".join(paths))
        self.paths = paths


class CopyFailed(Exception):
    """Временная копия клона не заведена либо не сброшена; текст — причина
    git."""


@dataclasses.dataclass(frozen=True, kw_only=True)
class Job:
    """Задание: один процесс pytest в одной временной копии."""

    key: str
    paths: tuple
    ids: tuple | None = None
    select_paths: tuple | None = None
    group: str | None = None
    seed: str | None = None
    record_map: bool = False
    env: dict = dataclasses.field(default_factory=dict)
    test_costs: dict = dataclasses.field(default_factory=dict)
    limit: float | None = None
    overlay: dict = dataclasses.field(default_factory=dict)

    def __post_init__(self):
        # Ключ — основа имён файлов каталога состояния.
        if not isinstance(self.key, str) or not self.key or "/" in self.key:
            raise ValueError(f"ключ задания — непустая строка без «/»: "
                             f"{self.key!r}")

    @property
    def tests(self) -> tuple:
        return (tuple(self.ids) if self.ids is not None
                else tuple(self.test_costs))

    @property
    def cost(self) -> float:
        """Цена задания: сумма цен его тестов плюс цена старта pytest."""
        return sum(self.test_costs.get(tid, DEFAULT_TEST_COST_SEC)
                   for tid in self.tests) + JOB_START_COST_SEC


def job_limit(cost: float) -> float:
    return max(JOB_LIMIT_MIN_SEC, JOB_LIMIT_FACTOR * cost + JOB_LIMIT_PAD_SEC)


def max_job_limit(bound: float) -> float:
    return bound - 2 * WINDOW_MARGIN_SEC


def can_start(now: float, deadline: float, limit: float) -> bool:
    """Единственное правило начала задания для очереди и оценки."""
    return now + limit + WINDOW_MARGIN_SEC <= deadline


def _limit_of(job: Job) -> float:
    return job.limit if job.limit is not None else job_limit(job.cost)


def _derived_key(base: str, suffix: str, taken: set) -> str:
    key = f"{base}~{suffix}"
    while key in taken:
        key += "~"
    taken.add(key)
    return key


def split_job(job: Job, bound) -> list:
    """Части задания по тестам в их порядке; у каждой части предел от её
    цены не больше наибольшего предела окна `bound`."""
    top = max_job_limit(bound)
    if job.ids is None or job_limit(job.cost) <= top:
        return [job]
    groups, current = [], []
    for tid in job.ids:
        trial = dataclasses.replace(job, ids=tuple(current + [tid]))
        if current and job_limit(trial.cost) > top:
            groups.append(current)
            current = []
        current.append(tid)
    groups.append(current)
    taken = {job.key}
    parts = []
    for number, ids in enumerate(groups, 1):
        part = dataclasses.replace(job, key=job.key, ids=tuple(ids))
        parts.append(dataclasses.replace(
            part, key=_derived_key(job.key, f"part{number}", taken),
            limit=min(job_limit(part.cost), top)))
    return parts


def job_status(ids, records: list, cut: bool) -> dict:
    """Статус задания и судьба тестов по записям плагина."""
    started, by_id, finished = [], {}, set()
    collect_error = False
    for record in records:
        kind = record.get("kind")
        if kind == "collect-error":
            collect_error = True
        elif kind == "start":
            if record.get("id") not in by_id:
                started.append(record.get("id"))
            by_id.setdefault(record.get("id"), [])
        elif kind == "stage":
            by_id.setdefault(record.get("id"), []).append(record)
            if record.get("stage") == "teardown":
                finished.add(record.get("id"))
    order = list(ids) if ids is not None else started
    tests = {}
    for tid in order:
        outcome = (test_outcome(by_id.get(tid, []))
                   if tid in finished else None)
        tests[tid] = outcome if outcome is not None else NOT_RUN
    begun = [tid for tid in order if tid in by_id]
    running = next((tid for tid in begun if tid not in finished), None)
    if ids is not None:
        unstarted = [tid for tid in ids if tid not in by_id]
        if all(tid in finished for tid in ids):
            status = JOB_DONE
        elif cut:
            status = JOB_CUT
        elif collect_error:
            status = JOB_COLLECT_ERROR
        else:
            status = JOB_NO_RECORDS
    else:
        unstarted = None
        if cut:
            status = JOB_CUT
        elif collect_error:
            status = JOB_COLLECT_ERROR
        elif not started or running is not None:
            status = JOB_NO_RECORDS
        else:
            status = JOB_DONE
    return {"status": status, "tests": tests,
            "running": running if cut else None, "unstarted": unstarted}


def estimate(jobs: list, procs: int, bound) -> dict:
    """Секунды под замком и число окон: длительность задания — его цена,
    порядок и правило начала — как у очереди."""
    top = max_job_limit(bound)
    for job in jobs:
        if _limit_of(job) > top:
            raise ValueError(f"предел задания {job.key} больше наибольшего "
                             f"{top} с")
    remaining = list(jobs)
    lock_seconds, windows = 0.0, 0
    while remaining:
        windows += 1
        free = [0.0] * procs
        end, began = 0.0, False
        while True:
            open_copies = [n for n, t in enumerate(free) if t is not None]
            if not open_copies:
                break
            copy = min(open_copies, key=lambda n: free[n])
            now = free[copy]
            pick = next((job for job in remaining
                         if can_start(now, bound, _limit_of(job))), None)
            if pick is None:
                free[copy] = None
                continue
            remaining.remove(pick)
            free[copy] = now + pick.cost
            end, began = max(end, free[copy]), True
        if not began:
            raise ValueError(f"в окне {bound} с при {procs} копиях не "
                             f"начинается ни одно задание")
        lock_seconds += end
    return {"lock_seconds": lock_seconds, "windows": windows}


# Учёт исполнителя: группы процессов идущих заданий, временные каталоги,
# копии (`ExitStack` открытого `guarded()`), окно со своим замком и
# состояние сигналов. Сторож окна и уборка `guarded()` снимают группы по
# нему, в каком бы потоке ни шло задание.
class _Ledger:
    def __init__(self):
        self.lock = threading.Lock()
        self.groups = set()
        self.killed = set()
        self.temps = set()
        self.copies = None
        self.window = None
        self.interrupted = False
        self.cleaning = False
        self.spawning = False
        self.pending = None


_LEDGER = _Ledger()


def _running_groups() -> list:
    with _LEDGER.lock:
        return sorted(_LEDGER.groups)


@contextlib.contextmanager
def _signals_deferred():
    """Запуск процесса и внесение группы в учёт сигналом не разрываются:
    сигнал на это время откладывается и поднимается после. Обработчик
    исполняется в главном потоке — отсрочка нужна только ему."""
    main = threading.current_thread() is threading.main_thread()
    if main:
        _LEDGER.spawning = True
    try:
        yield
    finally:
        if main:
            _LEDGER.spawning = False
            signum, _LEDGER.pending = _LEDGER.pending, None
            if signum is not None:
                _LEDGER.interrupted = True
                raise Interrupted(signum)


class Window:
    """Окно замка: момент взятия, срок, часы и `close()`. Окно с
    настоящими часами держит сторожа — поток, который в срок снимает
    группы всех идущих заданий и затем замок."""

    def __init__(self, taken_at: float, deadline: float, clock,
                 watch: bool = False):
        self.taken_at = taken_at
        self.deadline = deadline
        self.clock = clock
        self.released_at = None
        self._closed = False
        self._guard = threading.Lock()
        self._stop = threading.Event()
        if watch:
            threading.Thread(target=self._watch, daemon=True,
                             name="measure-window-watch").start()

    def _watch(self) -> None:
        if self._stop.wait(max(0.0, self.deadline - time.monotonic())):
            return
        # Группы снимаются одновременно: по очереди упрямые группы заняли
        # бы по отсрочке каждая, и замок пережил бы срок.
        killers = [threading.Thread(target=self._kill, args=(pgid,),
                                    daemon=True)
                   for pgid in _running_groups()]
        for killer in killers:
            killer.start()
        for killer in killers:
            killer.join()
        self.close()

    def _kill(self, pgid: int) -> None:
        with _LEDGER.lock:
            _LEDGER.killed.add(pgid)
        liveness.terminate_process_group(pgid)

    def close(self) -> None:
        with self._guard:
            if self._closed:
                return
            self._closed = True
            self._stop.set()
            self.released_at = self.clock()
            suite_lock.release()
            with _LEDGER.lock:
                if _LEDGER.window is self:
                    _LEDGER.window = None


def lock_windows(reason: str, wait_minutes: int, clock=None, pause=None):
    """Итератор окон замка вида `suite_lock.KIND_EXTERNAL`; запрос
    следующего окна закрывает предыдущее."""
    if (isinstance(wait_minutes, bool) or not isinstance(wait_minutes, int)
            or not 0 <= wait_minutes <= WAIT_LOCK_MAX_MIN):
        raise ValueError(f"срок ожидания замка — целое от 0 до "
                         f"{WAIT_LOCK_MAX_MIN} минут: {wait_minutes!r}")
    watch = clock is None
    clock = clock or time.monotonic
    pause = pause or time.sleep
    window = None
    try:
        while True:
            if window is not None:
                window.close()
                rest = window.released_at + LOCK_OWN_PAUSE_SEC - clock()
                if rest > 0:
                    pause(rest)
            first_seen = None
            while True:
                now = clock()
                if first_seen is None:
                    first_seen = now
                holder = suite_lock.holder()
                if holder is None or not liveness._pid_alive(
                        _pid(holder.get("pid"))):
                    pause(LOCK_YIELD_SEC)
                    holder = suite_lock.acquire(
                        None, kind=suite_lock.KIND_EXTERNAL, reason=reason)
                    if holder is None:
                        break
                if clock() - first_seen >= wait_minutes * 60:
                    raise LockBusy(f"замок полных прогонов держит "
                                   f"{suite_lock.describe(holder)}")
                pause(LOCK_POLL_SEC)
            taken = clock()
            window = Window(taken, taken + suite_hold.limit_bound(), clock,
                            watch=watch)
            with _LEDGER.lock:
                _LEDGER.window = window
            yield window
    finally:
        if window is not None:
            window.close()


def _pid(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return -1


@contextlib.contextmanager
def guarded():
    """Сигналы и уборка исполнителя: первый `SIGINT`/`SIGTERM`/`SIGHUP`
    прерывает работу `Interrupted`, повторный на время уборки не
    принимается; на любом выходе — группы заданий сняты, сторож
    остановлен, свой замок снят, копии и временные каталоги убраны,
    прежние обработчики восстановлены."""
    if threading.current_thread() is not threading.main_thread():
        raise ValueError("guarded() — только в главном потоке: обработчики "
                         "сигналов ставит главный поток")
    if _LEDGER.copies is not None:
        raise ValueError("guarded() уже открыт")
    previous = {signum: signal.getsignal(signum) for signum in _SIGNALS}

    def on_signal(signum, _frame):
        if _LEDGER.interrupted:
            return
        if _LEDGER.spawning:
            _LEDGER.pending = signum
            return
        _LEDGER.interrupted = True
        raise Interrupted(signum)

    copies = contextlib.ExitStack()
    _LEDGER.copies = copies
    _LEDGER.interrupted = False
    _LEDGER.pending = None
    try:
        for signum in _SIGNALS:
            signal.signal(signum, on_signal)
        yield
    finally:
        # Уборка не прерывается: повторный сигнал обработчик пропускает.
        _LEDGER.interrupted = True
        with _LEDGER.lock:
            _LEDGER.cleaning = True
        try:
            def kill(pgid):
                with _LEDGER.lock:
                    _LEDGER.killed.add(pgid)
                liveness.terminate_process_group(pgid)

            killers = [threading.Thread(target=kill, args=(pgid,),
                                        daemon=True)
                       for pgid in _running_groups()]
            for killer in killers:
                killer.start()
            for killer in killers:
                killer.join()
            with _LEDGER.lock:
                window = _LEDGER.window
            if window is not None:
                window.close()
            _LEDGER.copies = None
            copies.close()
            with _LEDGER.lock:
                temps = list(_LEDGER.temps)
                _LEDGER.temps.clear()
            for temp in temps:
                shutil.rmtree(temp, ignore_errors=True)
        finally:
            for signum, handler in previous.items():
                signal.signal(signum, handler)
            _LEDGER.interrupted = False
            _LEDGER.pending = None
            with _LEDGER.lock:
                _LEDGER.cleaning = False


def make_copies(clone, revision: str, count: int) -> list:
    """`count` временных копий клона на ревизии; владелец — учёт открытого
    `guarded()`, убирает их выход из него."""
    if (isinstance(count, bool) or not isinstance(count, int)
            or not 1 <= count <= MAX_PROCS):
        raise ValueError(f"число копий — от 1 до {MAX_PROCS}: {count!r}")
    owner = _LEDGER.copies
    if owner is None:
        raise ValueError("make_copies вне guarded(): копия без владельца "
                         "пережила бы процесс")
    made = []
    with contextlib.ExitStack() as call:
        for _ in range(count):
            copy, reason = call.enter_context(
                suite_run._base_copy(Path(clone), revision))
            if copy is None:
                raise CopyFailed(reason)
            made.append(Path(copy))
        owner.enter_context(call.pop_all())
    return made


def _git(copy: Path, *args: str) -> str:
    """git под замком: только `gitcmd.read` со сроком; вывод строкой."""
    command = "git " + " ".join(args)
    try:
        res = gitcmd.read(copy, *args, timeout=GIT_TIMEOUT_SEC, text=True)
    except gitcmd.Timeout:
        raise GitTimeout(command, copy) from None
    if res.returncode != 0:
        raise CopyFailed(f"{command}: {(res.stderr or '').strip()[:300]}")
    return res.stdout or ""


def reset_copy(copy, revision: str, overlay: dict) -> None:
    """Копия — к ревизии (по образцу `mutation_run._reset`), затем
    наложение: `bytes` — создать или заменить файл, `None` — удалить."""
    copy = Path(copy)
    _git(copy, "reset", "-q", "--hard", revision)
    _git(copy, "clean", "-ffdx")
    dirty = [line[3:] for line in _git(copy, "status", "--porcelain")
             .splitlines() if line.strip()]
    if dirty:
        raise DirtyCopy(dirty)
    for rel, content in overlay.items():
        parts = Path(rel).parts
        if Path(rel).is_absolute() or ".." in parts or not parts:
            raise ValueError(f"путь наложения вне копии: {rel!r}")
        target = copy / rel
        if content is None:
            target.unlink(missing_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)


def _read_records(path: Path) -> list:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    records = []
    for line in text.splitlines():
        # Строка, оборванная снятием процесса посреди записи, — не запись.
        with contextlib.suppress(ValueError):
            record = json.loads(line)
            if isinstance(record, dict):
                records.append(record)
    return records


def run_job(copy, revision: str, job: Job, window) -> dict:
    """Одно задание pytest в копии: сброс с наложением, процесс в своей
    группе, снятие по пределу задания либо в срок окна."""
    copy = Path(copy)
    reset_copy(copy, revision, job.overlay)
    limit = _limit_of(job)
    temp = Path(tempfile.mkdtemp(prefix="artel-measure-job-"))
    with _LEDGER.lock:
        _LEDGER.temps.add(temp)
    try:
        plug = temp / "plug"
        plug.mkdir()
        shutil.copyfile(Path(measure_plug.__file__), plug / "measure_plug.py")
        records_path = temp / "records.jsonl"
        extra = {measure_plug.ENV_RECORDS: str(records_path)}
        if job.ids is not None:
            (temp / "ids.txt").write_text("\n".join(job.ids), encoding="utf-8")
            extra[measure_plug.ENV_IDS] = str(temp / "ids.txt")
        if job.select_paths is not None:
            (temp / "paths.txt").write_text("\n".join(job.select_paths),
                                            encoding="utf-8")
            extra[measure_plug.ENV_PATHS] = str(temp / "paths.txt")
        if job.seed is not None:
            extra[measure_plug.ENV_SEED] = job.seed
        if job.record_map:
            extra[measure_plug.ENV_MAP] = "1"
        argv = acceptance.place_command(
            None, *job.paths, "-p", "no:xdist", "-p", "measure_plug",
            "--continue-on-collection-errors")
        with acceptance.place_env(None, run_dir=copy) as env:
            env = {**env, **extra, **job.env, "PYTHONPATH": str(plug)}
            started = time.monotonic()
            with _signals_deferred():
                proc = subprocess.Popen(argv, cwd=copy, env=env,
                                        stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL,
                                        start_new_session=True)
                with _LEDGER.lock:
                    _LEDGER.groups.add(proc.pid)
                    late = _LEDGER.cleaning
            cut = False
            if late:
                # Процесс потока задания, начатый уже на уборке `guarded()`,
                # её снятие групп не застало.
                cut = True
                liveness.terminate_process_group(proc.pid)
            try:
                while True:
                    try:
                        proc.wait(timeout=_JOB_POLL_SEC)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                    if (time.monotonic() - started >= limit
                            or window.clock() >= window.deadline):
                        cut = True
                        liveness.terminate_process_group(proc.pid)
                        proc.wait()
                        break
            except BaseException:
                # Прерванное задание снимается здесь же: учёт его группы
                # уходит вместе с ним.
                liveness.terminate_process_group(proc.pid)
                with contextlib.suppress(subprocess.TimeoutExpired):
                    proc.wait(timeout=liveness.GROUP_TERMINATE_GRACE_SEC)
                raise
            finally:
                with _LEDGER.lock:
                    _LEDGER.groups.discard(proc.pid)
                    if proc.pid in _LEDGER.killed:
                        _LEDGER.killed.discard(proc.pid)
                        cut = True
            seconds = time.monotonic() - started
        records = _read_records(records_path)
    finally:
        with _LEDGER.lock:
            _LEDGER.temps.discard(temp)
        shutil.rmtree(temp, ignore_errors=True)
    status = job_status(job.ids, records, cut)
    return {"status": status["status"], "records": records,
            "tests": status["tests"], "seconds": seconds}


def _fingerprint(revision: str, job: Job) -> str:
    overlay = {rel: (None if content is None
                     else hashlib.sha256(content).hexdigest())
               for rel, content in sorted(job.overlay.items())}
    data = {"revision": revision, "paths": list(job.paths),
            "ids": list(job.ids) if job.ids is not None else None,
            "select_paths": (list(job.select_paths)
                             if job.select_paths is not None else None),
            "seed": job.seed, "record_map": job.record_map,
            "env": dict(sorted(job.env.items())), "overlay": overlay}
    text = json.dumps(data, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclasses.dataclass
class _Entry:
    job: Job
    origin: str
    retry: bool = False


def _saved(state_dir: Path, revision: str, job: Job) -> dict | None:
    """Собственный итог задания из каталога состояния; `None` — файла
    статуса нет либо отпечаток не совпал."""
    try:
        status = json.loads((state_dir / f"{job.key}.status.json")
                            .read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (not isinstance(status, dict)
            or status.get("fingerprint") != _fingerprint(revision, job)):
        return None
    records = _read_records(state_dir / f"{job.key}.records.jsonl")
    tests = job_status(job.ids, records, status.get("status") == JOB_CUT)
    return {"status": status.get("status"), "records": records,
            "tests": tests["tests"]}


def _save(state_dir: Path, revision: str, job: Job, result: dict) -> None:
    lines = "".join(json.dumps(record, ensure_ascii=False) + "\n"
                    for record in result["records"])
    (state_dir / f"{job.key}.records.jsonl").write_text(lines,
                                                        encoding="utf-8")
    target = state_dir / f"{job.key}.status.json"
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps({"status": result["status"],
                               "seconds": result.get("seconds"),
                               "fingerprint": _fingerprint(revision, job)},
                              ensure_ascii=False), encoding="utf-8")
    tmp.replace(target)


def run_queue(jobs: list, copies: list, revision: str, state_dir,
              windows) -> dict:
    """Очередь заданий: по одному процессу на копию, окна — из итератора
    `windows` по мере надобности, итоги — в каталоге состояния."""
    top = max_job_limit(suite_hold.limit_bound())
    keys = set()
    for job in jobs:
        if job.ids is None:
            raise ValueError(f"задание {job.key} без перечня id: очередь его "
                             f"не продолжит — только run_job напрямую")
        if _limit_of(job) > top:
            raise ValueError(f"предел задания {job.key} больше наибольшего "
                             f"{top} с")
        if job.key in keys:
            raise ValueError(f"ключ задания повторён: {job.key}")
        keys.add(job.key)
    if not copies:
        raise ValueError("нет копий")
    state_dir = Path(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)

    taken = set(keys)
    pending = [_Entry(job, job.key) for job in jobs]
    group_order = {}
    for job in jobs:
        if job.group is not None:
            group_order.setdefault(job.group, []).extend(
                (job.key, tid) for tid in job.ids)
    # (ключ поданного задания, id) -> (судьба, тест завершён).
    fates = {(job.key, tid): (NOT_RUN, False)
             for job in jobs for tid in job.ids}
    records = {job.key: [] for job in jobs}
    last_status = {}

    def stopped(group) -> bool:
        if group is None:
            return False
        row = 0
        for key in group_order[group]:
            fate, finished = fates[key]
            if not finished:
                continue
            row = row + 1 if fate == TIMEOUT else 0
            if row >= GROUP_TIMEOUT_STOP:
                return True
        return False

    def apply(entry: _Entry, result: dict) -> None:
        job, origin = entry.job, entry.origin
        status = result["status"]
        records[origin].extend(result["records"])
        last_status[origin] = status
        for tid in job.ids:
            fate = result["tests"].get(tid, NOT_RUN)
            if entry.retry and status == JOB_CUT:
                # Снятый отдельный повтор окончателен; его TIMEOUT в счёт
                # остановки группы не идёт.
                fates[(origin, tid)] = (TIMEOUT, False)
            else:
                fates[(origin, tid)] = (fate, fate != NOT_RUN)
        if status != JOB_CUT or entry.retry:
            return
        cut = job_status(job.ids, result["records"], True)
        if cut["running"] is None and not any(
                r.get("kind") == "start" for r in result["records"]):
            return
        follow = []
        if cut["running"] is not None:
            follow.append(_Entry(dataclasses.replace(
                job, key=_derived_key(job.key, "retry", taken),
                ids=(cut["running"],),
                limit=min(stack.PER_TEST_TIMEOUT_SEC + JOB_LIMIT_PAD_SEC,
                          top)), origin, retry=True))
        if cut["unstarted"]:
            rest = dataclasses.replace(job, ids=tuple(cut["unstarted"]))
            follow.append(_Entry(dataclasses.replace(
                rest, key=_derived_key(job.key, "rest", taken),
                limit=job_limit(rest.cost)), origin))
        pending[0:0] = follow

    def stop(entry: _Entry) -> None:
        last_status[entry.origin] = JOB_STOPPED
        for tid in entry.job.ids:
            fates[(entry.origin, tid)] = (NOT_RUN, False)

    def settle() -> None:
        """Задания остановленных групп и задания с итогом в каталоге
        состояния — без окна."""
        index = 0
        while index < len(pending):
            entry = pending[index]
            if stopped(entry.job.group):
                del pending[index]
                stop(entry)
                continue
            saved = _saved(state_dir, revision, entry.job)
            if saved is not None:
                del pending[index]
                apply(entry, saved)
                index = 0
                continue
            index += 1

    windows = iter(windows)
    window_count, lock_seconds = 0, 0
    settle()
    while pending:
        window = next(windows)
        window_count += 1
        got = window.clock()
        began = 0
        free = list(copies)
        running = 0
        done = queue.Queue()

        def work(copy, entry, window=window, done=done):
            try:
                done.put((copy, entry, run_job(copy, revision, entry.job,
                                               window), None))
            except BaseException as exc:  # noqa: BLE001 — в главный поток
                done.put((copy, entry, None, exc))

        try:
            while True:
                while free:
                    settle()
                    now = window.clock()
                    entry = next((e for e in pending if can_start(
                        now, window.deadline, _limit_of(e.job))), None)
                    if entry is None:
                        break
                    pending.remove(entry)
                    threading.Thread(target=work, args=(free.pop(0), entry),
                                     daemon=True,
                                     name=f"measure-job-{entry.job.key}"
                                     ).start()
                    running += 1
                    began += 1
                if not running:
                    break
                while True:
                    try:
                        copy, entry, result, error = done.get(timeout=0.5)
                        break
                    except queue.Empty:
                        continue
                running -= 1
                free.append(copy)
                free.sort(key=copies.index)
                if error is not None:
                    raise error
                _save(state_dir, revision, entry.job, result)
                apply(entry, result)
        except BaseException:
            # Идущие задания снимет уборка `guarded()`; окно без идущих
            # закрывается здесь.
            if not running:
                window.close()
            raise
        closed_at = window.clock()
        window.close()
        lock_seconds += closed_at - got
        if not began:
            raise QueueStalled(
                f"в окне не началось ни одно из {len(pending)} заданий")
    results = {}
    for job in jobs:
        tests = {tid: fates[(job.key, tid)][0] for tid in job.ids}
        status = (JOB_DONE if all(fate != NOT_RUN for fate in tests.values())
                  else last_status.get(job.key, JOB_NO_RECORDS))
        results[job.key] = {"status": status, "records": records[job.key],
                            "tests": tests}
    return {"results": results, "lock_seconds": lock_seconds,
            "windows": window_count}
