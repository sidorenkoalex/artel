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
import argparse
import re
import statistics
import sys
import ast
import contextlib
import dataclasses
import difflib
import hashlib
import json
import math
import shlex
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

from . import (config, runner, workspace, acceptance, gitcmd, liveness, measure_plug, stack, suite_hold,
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



def _queue_children(entry, result, taken, top):
    """Потомки реальной снятой попытки; общий путь чтения и исполнения."""
    if result["status"] != JOB_CUT or entry.retry:
        return []
    job = entry.job
    cut = job_status(job.ids, result["records"], True)
    if cut["running"] is None and not any(
            r.get("kind") == "start" for r in result["records"]):
        return []
    children = []
    if cut["running"] is not None:
        children.append(_Entry(dataclasses.replace(
            job, key=_derived_key(job.key, "retry", taken),
            ids=(cut["running"],),
            limit=min(stack.PER_TEST_TIMEOUT_SEC + JOB_LIMIT_PAD_SEC, top)),
            entry.origin, True))
    if cut["unstarted"]:
        rest = dataclasses.replace(job, ids=tuple(cut["unstarted"]))
        children.append(_Entry(dataclasses.replace(
            rest, key=_derived_key(job.key, "rest", taken),
            limit=job_limit(rest.cost)), entry.origin))
    return children


def _queue_job_data(job):
    data = dataclasses.asdict(job)
    data["overlay"] = {p: b.hex() if b is not None else None
                       for p, b in job.overlay.items()}
    for key in ("paths", "ids", "select_paths"):
        if data[key] is not None:
            data[key] = list(data[key])
    return data


def _queue_job_from_data(data):
    if not isinstance(data, dict) or not isinstance(data.get("ids"), list):
        raise ValueError("опись: неверное задание или отсутствует ids")
    try:
        return _queue_decode_job(data)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"опись: неверное задание {data.get('key')}: {exc}") from None


def _queue_inventory(path):
    data = json.loads(path.read_text())
    if not isinstance(data, list):
        raise ValueError(f"{path.name}: ожидается список заданий")
    for item in data:
        _queue_job_from_data(item)
    return data


def _queue_decode_job(data):
    data = dict(data)
    data["overlay"] = {p: bytes.fromhex(b) if b is not None else None
                       for p, b in data["overlay"].items()}
    for key in ("paths", "ids", "select_paths"):
        if data[key] is not None:
            data[key] = tuple(data[key])
    return Job(**data)


class _QueueHistory:
    """Подтверждённые попытки и актуальный отбор, без исполнителя процессов."""

    def __init__(self, jobs, revision, state, resume):
        self.jobs, self.revision, self.state = jobs, revision, state
        self.resume = resume
        self.manifest = state / "queue-history.json"
        self.history = []
        self.used = {}
        self.attempted = set()
        self.values, self.records, self.available = {}, {}, []
        self.last = {}
        self.inventory = []
        self.check()
        expected = {g: [] for g in resume["groups"]}
        for job in jobs:
            if job.group not in expected:
                raise ValueError("неизвестная группа " + job.key)
            expected[job.group].extend(job.ids)
        for group, ids in expected.items():
            if ids != resume["groups"][group]["ids"] or len(ids) != len(set(ids)):
                raise ValueError("несогласованный отбор " + group)
        if self.manifest.exists():
            self.inventory = _queue_inventory(self.manifest)
            self.history = [_queue_job_from_data(d) for d in self.inventory]
        else:
            for path in sorted(state.glob("*.jobs.json")):
                doc = json.loads(path.read_text())
                self.used[path.name] = self.digest(path.name)
                entries = doc if isinstance(doc, list) else doc["jobs"]
                self.history.extend(_queue_job_from_data(d) for d in entries)
                if isinstance(doc, dict):
                    for source in doc["sources"] + doc["seeds"]:
                        job = _queue_job_from_data(source["job"])
                        result = _saved(state, revision, job)
                        if result is None or result["records"] != source["result"]["records"]:
                            raise ValueError("изменён источник " + job.key)
                        if job.key not in {j.key for j in self.history}:
                            self.history.append(job)
        for job in jobs:
            if job.key not in {j.key for j in self.history}:
                self.history.append(job)
        self.scan()

    def digest(self, name):
        path = self.state / name
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None

    def check(self):
        reason = self.resume["check_inputs"]()
        if reason:
            raise ValueError(reason)
        inventories = [self.inventory]
        for basis in self.resume["basis"]:
            inventories.append(basis["inventory"])
            if basis["revision"] != self.revision or basis["state"] != str(self.state.resolve()):
                raise ValueError("основание другого каталога или ревизии")
            for name, digest in basis["files"].items():
                if self.digest(name) != digest:
                    raise ValueError("изменено основание " + name)
        for name, digest in self.used.items():
            if self.digest(name) != digest:
                raise ValueError("изменено основание " + name)
        if any(inventories):
            if not self.manifest.exists():
                raise ValueError("исчезла опись происхождения")
            current = _queue_inventory(self.manifest)
            for inventory in inventories:
                if current[:len(inventory)] != inventory:
                    raise ValueError("изменена опись происхождения")

    def scan(self):
        self.check()
        if self.manifest.exists():
            inventory = _queue_inventory(self.manifest)
            known = [_queue_job_from_data(d) for d in inventory]
            keys = {j.key for j in known}
            self.history = known + [j for j in self.history if j.key not in keys]
            self.inventory = inventory
        values, records, available, last = {}, {}, [], {}
        pending = [_Entry(job, job.key) for job in self.history]
        taken = {j.key for j in self.history}
        seen = set()
        top = max_job_limit(suite_hold.limit_bound())
        while pending:
            entry = pending.pop(0)
            job = entry.job
            if job.key in seen:
                raise ValueError("конфликт ключа " + job.key)
            seen.add(job.key)
            status_file = self.state / (job.key + ".status.json")
            if status_file.exists():
                raw_status = _measure_json(status_file)
                if raw_status.get("status") == JOB_DONE:
                    record_file = self.state / (job.key + ".records.jsonl")
                    try:
                        raw_records = [json.loads(line) for line in record_file.read_text().splitlines()]
                        valid = all(isinstance(r, dict) and
                                    ("id" not in r or r["id"] in job.ids)
                                    for r in raw_records)
                        valid = valid and job_status(job.ids, raw_records, False)["status"] == JOB_DONE
                    except (OSError, ValueError, TypeError):
                        valid = False
                    if not valid:
                        raise ValueError("противоречивые records DONE " + job.key)
            result = _saved(self.state, self.revision, job)
            status_path = self.state / (job.key + ".status.json")
            if status_path.exists() and (result is None or result["status"] not in
                    (JOB_DONE, JOB_CUT, JOB_NO_RECORDS, JOB_COLLECT_ERROR, JOB_STOPPED)):
                raise ValueError("несовпавшее сохранённое задание " + job.key)
            if result is None:
                available.append(entry)
                continue
            for suffix in (".status.json", ".records.jsonl"):
                name = job.key + suffix
                self.used[name] = self.digest(name)
            for tid in job.ids:
                key = (job.group, tid)
                last[key] = result["status"]
                fate = result["tests"].get(tid, NOT_RUN)
                if entry.retry and result["status"] == JOB_CUT:
                    fate = TIMEOUT
                if fate != NOT_RUN:
                    value = (fate, not (entry.retry and result["status"] == JOB_CUT))
                    if key in values and values[key] != value:
                        raise ValueError("несовместимые результаты " + job.key)
                    values[key] = value
                    records[key] = [r for r in result["records"] if r.get("id") == tid]
                elif result["status"] == JOB_COLLECT_ERROR:
                    records[key] = result["records"]
            children = _queue_children(entry, result, taken, top)
            pending[0:0] = children
        for path in self.state.glob("*.status.json"):
            key = path.name.removesuffix(".status.json")
            if key not in seen and any(key.startswith(j.key + "~") for j in self.history):
                raise ValueError("осиротевшая попытка " + key)
        self.values, self.records, self.available, self.last = values, records, available, last

    def stopped(self, group):
        order = dict.fromkeys(t for j in self.history if j.group == group for t in j.ids)
        count = 0
        for tid in order:
            fate, finished = self.values.get((group, tid), (NOT_RUN, False))
            if finished:
                count = count + 1 if fate == TIMEOUT else 0
                if count >= GROUP_TIMEOUT_STOP:
                    return True
        return False

    def pending(self):
        self.scan()
        pending, occupied = [], set()
        taken = {j.key for j in self.history}
        for job in self.jobs:
            if self.stopped(job.group):
                continue
            ids = []
            for tid in job.ids:
                key = (job.group, tid)
                if key in self.values or key in occupied or key in self.attempted:
                    continue
                old = key in self.last
                if old and self.last[key] != JOB_CUT:
                    if (not self.resume["groups"][job.group]["continue_incomplete"]
                            or key in self.resume["continued"]):
                        continue
                occupied.add(key)
                candidate = next((e for e in self.available if e.retry and
                                  e.job.group == job.group and tid in e.job.ids), None)
                if candidate:
                    pending.append(candidate)
                else:
                    ids.append(tid)
            if not ids:
                continue
            part = dataclasses.replace(job, ids=tuple(ids))
            candidate = next((e for e in self.available if e.job.group == job.group
                              and e.job.ids == part.ids), None)
            if candidate:
                pending.append(candidate)
                continue
            part = dataclasses.replace(part, key=_derived_key(job.key, "extend", taken))
            pending.extend(_Entry(p, p.key) for p in split_job(part, suite_hold.limit_bound()))
        return pending

    def register(self, entry):
        self.check()
        if entry.job.key not in {e.job.key for e in self.available}:
            self.history.append(entry.job)
        self.state.mkdir(parents=True, exist_ok=True)
        tmp = self.manifest.with_suffix(".tmp")
        inventory = [_queue_job_data(j) for j in self.history]
        tmp.write_text(json.dumps(inventory, ensure_ascii=False))
        tmp.replace(self.manifest)
        self.inventory = inventory
        for tid in entry.job.ids:
            key = (entry.job.group, tid)
            if key in self.last and self.last[key] != JOB_CUT:
                self.resume["continued"].add(key)

    def apply(self, entry, result):
        if (result["status"] != JOB_CUT or entry.retry
                or not any(r.get("kind") == "start" for r in result["records"])):
            self.attempted.update((entry.job.group, t) for t in entry.job.ids)

    def result(self, windows, seconds):
        self.scan()
        results = {}
        for job in self.jobs:
            tests = {t: self.values.get((job.group, t), (NOT_RUN, False))[0] for t in job.ids}
            status = (JOB_DONE if all(v != NOT_RUN for v in tests.values()) else
                      JOB_STOPPED if self.stopped(job.group) else
                      next((self.last[(job.group, t)] for t in job.ids
                            if (job.group, t) in self.last), JOB_NO_RECORDS))
            records = [r for t in job.ids for r in self.records.get((job.group, t), [])]
            results[job.key] = dict(status=status, tests=tests, records=records)
        files = {}
        for basis in self.resume["basis"]:
            files.update(basis["files"])
        files.update(self.used)
        self.check()
        return dict(results=results, windows=windows, lock_seconds=seconds,
                    basis=dict(revision=self.revision, state=str(self.state.resolve()),
                               files=files, inventory=self.inventory))


def run_queue(jobs: list, copies: list, revision: str, state_dir,
              windows, *, resume=None) -> dict:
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
    state_dir = Path(state_dir)
    history = _QueueHistory(jobs, revision, state_dir, resume) if resume is not None else None
    if history is not None and not jobs:
        return history.result(0, 0)
    if not copies:
        raise ValueError("нет копий")
    if history is None:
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
        if history is not None:
            history.apply(entry, result)
            return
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
        pending[0:0] = _queue_children(entry, result, taken, top)

    def stop(entry: _Entry) -> None:
        last_status[entry.origin] = JOB_STOPPED
        for tid in entry.job.ids:
            fates[(entry.origin, tid)] = (NOT_RUN, False)

    def settle() -> None:
        """Задания остановленных групп и задания с итогом в каталоге
        состояния — без окна."""
        if history is not None:
            pending[:] = [e for e in history.pending() if e.job.key not in active_keys]
            return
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

    active_keys = set()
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
                    if history is not None:
                        history.register(entry)
                    active_keys.add(entry.job.key)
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
                active_keys.discard(entry.job.key)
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
        if history is not None:
            history.scan()
        closed_at = window.clock()
        window.close()
        if history is not None:
            history.check()
        lock_seconds += closed_at - got
        if not began and (history is None or pending):
            raise QueueStalled(
                f"в окне не началось ни одно из {len(pending)} заданий")
    if history is not None:
        return history.result(window_count, lock_seconds)
    results = {}
    for job in jobs:
        tests = {tid: fates[(job.key, tid)][0] for tid in job.ids}
        status = (JOB_DONE if all(fate != NOT_RUN for fate in tests.values())
                  else last_status.get(job.key, JOB_NO_RECORDS))
        results[job.key] = {"status": status, "records": records[job.key],
                            "tests": tests}
    return {"results": results, "lock_seconds": lock_seconds,
            "windows": window_count}


EXIT_REFUSAL = 2
EXIT_LOCK_BUSY = 3
MAP_JOB_LIMIT_SEC = 300


def mutation_outcomes(ids, result: dict, collected_files) -> dict:
    """Исходы мутации, включая сорванный импорт известного контролю файла."""
    records = result.get("records", [])
    errors = {r.get("path") for r in records
              if r.get("kind") == "collect-error"} & set(collected_files)
    outcomes = {}
    for tid in ids:
        rows = _measure_attempts(records).get(tid, [])
        value = result.get("tests", {}).get(tid)
        if tid not in result.get("tests", {}):
            value = test_outcome(rows) if _measure_finished(rows) else None
        if value not in (PASSED, FAILED, TIMEOUT, SKIPPED):
            value = (FAILED if _test_path(tid) in errors else
                     TIMEOUT if result["status"] == JOB_STOPPED else None)
        if value is not None:
            outcomes[tid] = value
    return outcomes


def mutations_diff(mutations: list) -> str:
    """Все патчи с метаданными в числовом порядке."""
    return "".join(
        f"# mutation-{m['number']:03d} {m['file']}::{m['function']} {m['kind']}"
        + (" " + m["declared_file"] if m["kind"] == "заявленная" and m.get("declared_file") else "")
        + "\n"
        + m["patch"] for m in sorted(mutations, key=lambda m: m["number"]))


def outcomes_text(records: list) -> str:
    """Короткие имена назначаются в порядке первого появления теста."""
    names = {tid: f"t{i}" for i, tid in enumerate(
        dict.fromkeys(r["id"] for r in records), 1)}
    return ("".join(f"# {name}\t{tid}\n" for tid, name in names.items())
            + "".join("\t".join(str(value) for value in (
                r["mutation"], r["scope"], r["seed"], r["run"],
                names[r["id"]], r["outcome"])) + "\n" for r in records))



def _measure_args(argv):
    parser = argparse.ArgumentParser(prog="artel.py measure")
    parser.add_argument("test_file", nargs="?")
    parser.add_argument("--map-only", action="store_true")
    parser.add_argument("--declared")
    parser.add_argument("--no-declared", action="store_true")
    parser.add_argument("--rev")
    parser.add_argument("--map")
    parser.add_argument("--seeds", default="s1,s2,s3")
    parser.add_argument("--sample-seed", type=int, default=20261204)
    parser.add_argument("--per-function", type=int, default=DEFAULT_PER_FUNCTION)
    parser.add_argument("--procs", type=int, default=MAX_PROCS)
    parser.add_argument("--out")
    parser.add_argument("--wait-lock", type=int, default=0)
    args = parser.parse_args(argv)
    if args.map_only:
        if args.test_file or args.map or args.declared or args.no_declared:
            parser.error("--map-only несовместим с файлом, --map и --declared/--no-declared")
    elif not args.test_file or not re.fullmatch(r"tests/test_[^/]+\.py", args.test_file):
        parser.error("нужен файл tests/test_*.py либо --map-only")
    elif bool(args.declared) == args.no_declared:
        parser.error("нужен ровно один --declared либо --no-declared")
    args.seeds = args.seeds.split(",")
    if len(args.seeds) != 3 or len(set(args.seeds)) != 3 or not all(args.seeds):
        parser.error("--seeds: ровно три различных непустых зерна")
    if not 1 <= args.procs <= MAX_PROCS:
        parser.error(f"--procs: от 1 до {MAX_PROCS}")
    if args.per_function < MIN_PER_FUNCTION:
        parser.error(f"--per-function: не меньше {MIN_PER_FUNCTION}")
    if not 0 <= args.wait_lock <= WAIT_LOCK_MAX_MIN:
        parser.error(f"--wait-lock: от 0 до {WAIT_LOCK_MAX_MIN}")
    if args.out:
        out, root = Path(args.out).resolve(), config.ROOT.resolve()
        if out.is_relative_to(root) and not out.is_relative_to(root / ".artel"):
            parser.error("--out внутри главной копии разрешён только в .artel/")
    return args



def _measure_read(clone, *args, env=None):
    try:
        result = (gitcmd.read_env(clone, env, *args, timeout=GIT_TIMEOUT_SEC)
                  if env is not None else
                  gitcmd.read(clone, *args, timeout=GIT_TIMEOUT_SEC, text=True))
    except gitcmd.Timeout:
        raise GitTimeout("git " + " ".join(args), clone) from None
    if result.returncode:
        raise ValueError((result.stderr or "git: ошибка чтения").strip())
    return result.stdout


def _measure_json(path):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{Path(path).name}: {exc}") from None
    if not isinstance(value, dict):
        raise ValueError(f"{Path(path).name}: ожидается объект JSON")
    return value


def _measure_write(path, value):
    path = Path(path)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    temp.replace(path)


def _measure_digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()



def _measure_validate_map(mapping, revision):
    if not isinstance(mapping, dict) or mapping.get("revision") != revision:
        raise ValueError("ревизия карты не совпадает")
    if not isinstance(mapping.get("seed"), str):
        raise ValueError("нет зерна карты")
    for key in ("tests", "outside_tests", "outside_files"):
        if not isinstance(mapping.get(key), dict):
            raise ValueError(f"нет словаря {key}")
    overlap = mapping["tests"].keys() & mapping["outside_tests"].keys()
    if overlap:
        raise ValueError("пересечение tests и outside_tests: " + ", ".join(sorted(overlap)))
    general = mapping.get("general_order_files")
    if not isinstance(general, list) or not all(isinstance(p, str) for p in general):
        raise ValueError("нет перечня общего порядка")
    for tid, row in mapping["tests"].items():
        if not isinstance(tid, str) or not isinstance(row, dict):
            raise ValueError("неверная запись теста")
        cost = row.get("cost")
        if (not isinstance(cost, (float, int)) or isinstance(cost, bool)
                or not math.isfinite(cost) or cost < 0):
            raise ValueError(f"неверная цена {tid}")
        functions = row.get("functions")
        if not isinstance(functions, list) or any(
                not isinstance(pair, (list, tuple)) or len(pair) != 2
                or not all(isinstance(p, str) for p in pair) for pair in functions):
            raise ValueError(f"неверные функции {tid}")
        for key in ("processes", "python_processes"):
            if not isinstance(row.get(key), int) or row[key] < 0:
                raise ValueError(f"неверное число процессов {tid}")
        if row.get("outcome") not in (PASSED, FAILED, TIMEOUT, SKIPPED):
            raise ValueError(f"неверный исход {tid}")


def _measure_declared_sites(path, source, replacement, patch_text):
    """Координаты берутся из хунков, а не из неоднозначного выравнивания строк."""
    old = source.splitlines(keepends=True)
    definitions = {qual: node.lineno for qual, node in _defs(ast.parse(source))}
    lines = patch_text.splitlines(keepends=True)
    blocks, rebuilt, cursor = [], [], 0
    selected = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('--- '):
            before = line[4:].strip().split('\t')[0]
            after = lines[i + 1][4:].strip().split('\t')[0]
            selected = before == 'a/' + path or after == 'b/' + path
            i += 2
            continue
        match = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', line)
        if not selected or not match:
            i += 1
            continue
        start, count, new_start, new_count = (int(match[1]), int(match[2] or 1),
                                             int(match[3]), int(match[4] or 1))
        start = start - 1 if count else start
        if start < cursor:
            raise ValueError('перекрывающиеся хунки declared')
        rebuilt.extend(old[cursor:start])
        cursor = start
        if len(rebuilt) != (new_start - 1 if new_count else new_start):
            raise ValueError('координаты declared не совпадают с результатом')
        consumed = produced = 0
        block_start, removed, added = cursor, [], []
        def flush():
            if removed or added:
                blocks.append((block_start, cursor, ''.join(removed), ''.join(added)))
        i += 1
        while consumed < count or produced < new_count:
            if i >= len(lines) or lines[i][:1] not in (' ', '-', '+'):
                raise ValueError('неполный хунк declared')
            mark, text = lines[i][0], lines[i][1:]
            i += 1
            if i < len(lines) and lines[i].startswith('\\ No newline'):
                text = text.removesuffix('\n')
                i += 1
            if mark == ' ':
                flush()
                removed, added = [], []
            if mark != '+':
                if cursor >= len(old) or old[cursor] != text:
                    raise ValueError('хунк declared не совпадает с исходником')
                cursor += 1
                consumed += 1
            if mark != '-':
                rebuilt.append(text)
                produced += 1
            if mark == '-':
                removed.append(text)
            elif mark == '+':
                added.append(text)
            else:
                block_start = cursor
        flush()
        if consumed != count or produced != new_count:
            raise ValueError('неверный размер хунка declared')
    rebuilt.extend(old[cursor:])
    if ''.join(rebuilt) != replacement:
        raise ValueError('хунки declared не совпадают с результатом наложения')
    sites = []
    for start, end, original, changed in blocks:
        targets = list(range(start + 1, end + 1)) if end > start else [start]
        for name in sorted(set(functions_at(source, targets).values())):
            site = dict(file=path, function=name, line=start + 1, col=0,
                        end_line=end + 1, end_col=0,
                        original=original, replacement=changed)
            if name != MODULE_LEVEL:
                site['def_offset'] = site['line'] - definitions[name]
            sites.append(site)
    return sites


def _measure_declared(clone, revision, directory):
    """Частный индекс и объекты: проверка патчей не меняет клон и его ссылки."""
    patches = []
    if directory is None:
        return patches
    directory = Path(directory)
    if not directory.is_dir():
        raise ValueError("--declared: нет каталога патчей")
    objects = _measure_read(clone, "rev-parse", "--path-format=absolute",
                            "--git-path", "objects").strip()
    with tempfile.TemporaryDirectory(prefix="measure-index-") as scratch:
        root = Path(scratch)
        (root / "objects").mkdir()
        env = dict(os.environ, GIT_INDEX_FILE=str(root / "index"),
                   GIT_OBJECT_DIRECTORY=str(root / "objects"),
                   GIT_ALTERNATE_OBJECT_DIRECTORIES=objects)
        for path in sorted(directory.glob("mutation-*.diff")):
            if not re.fullmatch(r"mutation-\d+\.diff", path.name):
                raise ValueError(f"--declared: неверное имя {path.name}")
            data = path.read_bytes()
            text = data.decode("utf-8")
            _measure_read(clone, "read-tree", revision, env=env)
            snapshot = root / "patch.diff"
            snapshot.write_bytes(data)
            _measure_read(clone, "apply", "--cached", str(snapshot), env=env)
            changed = _measure_read(clone, "diff", "--cached", "--no-renames", "--name-only",
                                    "-z", revision, env=env).split("\0")
            changed = [name for name in changed if name]
            if not changed or any(not _measured(name) for name in changed):
                raise ValueError(f"--declared {path.name}: путь вне orchestrator/ и scripts/")
            overlay = {}
            functions = []
            sites = []
            targets = patch_targets(text)
            for name in changed:
                try:
                    overlay[name] = _measure_read(clone, "show", ":" + name,
                                                  env=env).encode("utf-8")
                except ValueError:
                    overlay[name] = None
                try:
                    source = _measure_read(clone, "show", revision + ":" + name)
                except ValueError:
                    source = ""
                names = functions_at(source, targets.get(name, [0])).values()
                functions.extend((name, qual) for qual in sorted(set(names)))
                sites.extend(_measure_declared_sites(
                    name, source, (overlay[name] or b"").decode("utf-8"), text))
            patches.append(dict(name=path.name, patch=text, functions=functions,
                                sites=sites, overlay=overlay,
                                sha256=hashlib.sha256(data).hexdigest()))
    return patches


def _measure_attempts(records):
    by_id = {}
    for record in records:
        if "id" not in record:
            continue
        tid = record["id"]
        if record.get("kind") == "start":
            by_id[tid] = []
        by_id.setdefault(tid, []).append(record)
    return by_id


def _measure_finished(rows):
    return any(r.get("kind") == "stage" and r.get("stage") == "teardown"
               for r in rows)


def _measure_map_rows(records):
    by_id = _measure_attempts(records)
    tests = {}
    for tid, rows in by_id.items():
        outcome = test_outcome(rows) if _measure_finished(rows) else None
        if outcome is None:
            continue
        maps = [r for r in rows if r.get("kind") == "map"]
        tests[tid] = dict(outcome=outcome,
                         cost=sum(r.get("duration", 0) for r in rows
                                  if r.get("kind") == "stage"),
                         functions=sorted({tuple(pair) for r in maps
                                           for pair in r.get("functions", [])}),
                         processes=max([r.get("processes", 0) for r in maps] or [0]),
                         python_processes=max([r.get("python_processes", 0)
                                               for r in maps] or [0]))
    return tests



class _Measurement:
    """Связь этапов; ресурсы принадлежат guarded и штатным исполнителям."""

    def __init__(self, args, clone, revision, paths, out, parameters, declared):
        self.args, self.clone, self.revision = args, clone, revision
        self.paths, self.out = paths, out
        self.parameters, self.declared = parameters, declared
        self.state = out / "jobs"
        self.copies = None
        self.windows = iter(lock_windows(
            f"measure {args.test_file or 'карта'} {revision}", args.wait_lock))
        self.records, self.details = [], []
        self.bases = []
        self.lock_seconds, self.window_count = 0, 0
        self.mapping = None
        self.out_snapshot = self.snapshot_out()
        if self.out_snapshot is not None:
            saved = self.out / "parameters.json"
            if saved.exists():
                if any(self.parameters.get(k) != v for k, v in _measure_json(saved).items()):
                    raise ValueError("--out: параметры изменены после предварительной сверки")
            elif self.out_snapshot[2]:
                raise ValueError("--out без параметров предыдущего замера")
        self.resumed_jobs = set()

    def snapshot_out(self):
        if not self.out.exists():
            return None
        stat = self.out.stat()
        files = {str(p.relative_to(self.out)): _measure_digest(p)
                 for p in self.out.rglob("*") if p.is_file()
                 and not p.is_relative_to(self.state)}
        return (stat.st_dev, stat.st_ino, files)

    def check_out(self):
        if self.args.declared:
            directory = Path(self.args.declared)
            current = {p.name: _measure_digest(p) for p in directory.glob("mutation-*.diff")}
            if not directory.is_dir() or current != self.parameters["declared"]:
                raise ValueError("изменён --declared: состав или сумма патчей")
        if self.args.map and self.parameters.get("map_sha256"):
            if _measure_digest(Path(self.args.map)) != self.parameters["map_sha256"]:
                raise ValueError("изменена карта")
        self.reconcile_attempts(getattr(self, "map_attempts", []), [])
        current = self.snapshot_out()
        if current == self.out_snapshot:
            return
        # Другой совпадающий замер мог создать каталог, пока мы ждали окно.
        if self.out_snapshot is None and current is not None:
            path = self.out / "parameters.json"
            if path.exists():
                self.accept_arrived_map()
                for key, name in (("map_sha256", "map"), ("plan_sha256", "plan")):
                    if key in self.parameters:
                        file = Path(self.args.map) if name == "map" and self.args.map else self.out / (name + ".json")
                        if not file.exists():
                            file = self.out / (name + ".pending.json")
                        if _measure_digest(file) != self.parameters[key]:
                            raise ValueError(f"--out: расхождение суммы {name}")
                self.out_snapshot = current
                return
        raise ValueError("--out изменён во время замера; чужие данные сохранены")

    def written(self, path, removed=None):
        current = self.snapshot_out()
        old = self.out_snapshot
        files = dict(old[2]) if old is not None else {}
        if removed is not None:
            files.pop(str(removed.relative_to(self.out)), None)
        files[str(path.relative_to(self.out))] = _measure_digest(path)
        expected = (current[0], current[1], files)
        if current != expected or (old is not None and current[:2] != old[:2]):
            raise ValueError("--out изменён во время записи; чужие данные сохранены")
        self.out_snapshot = expected
        self.check_out()

    def verify_basis(self):
        run_queue([], [], self.revision, self.state, (), resume=dict(
            groups={}, basis=self.bases, continued=self.resumed_jobs,
            check_inputs=self.check_out))

    def write_json(self, path, value):
        self.check_out()
        _measure_write(path, value)
        self.written(path, path.with_name(path.name + ".tmp"))

    def write_text(self, path, value):
        self.check_out()
        path.write_text(value, encoding="utf-8")
        self.written(path)

    def publish(self, pending, target):
        self.check_out()
        pending.replace(target)
        self.written(target, pending)

    def copies_for_jobs(self):
        self.check_out()
        if self.copies is None:
            self.copies = make_copies(self.clone, self.revision, self.args.procs)
        return self.copies

    def save_parameters(self):
        self.check_out()
        self.out.mkdir(parents=True, exist_ok=True)
        path = self.out / "parameters.json"
        initial = not path.exists()
        try:
            _measure_write(path, self.parameters)
        except BaseException:
            # До первой публикации никаких jobs ещё нет; пустой out возобновим.
            if initial and not path.exists():
                path.with_name(path.name + ".tmp").unlink(missing_ok=True)
            raise
        self.written(path, path.with_name(path.name + ".tmp"))
        self.state.mkdir(exist_ok=True)

    def accept_arrived_map(self):
        current = self.snapshot_out()
        if self.out_snapshot is not None:
            if current[:2] != self.out_snapshot[:2]:
                raise ValueError("--out заменён во время ожидания")
            for name, digest in self.out_snapshot[2].items():
                if name != "parameters.json" and current[2].get(name) != digest:
                    raise ValueError(f"--out: изменён {name}")
        saved_path = self.out / "parameters.json"
        checksums = {}
        if saved_path.exists():
            saved = _measure_json(saved_path)
            for key, value in self.parameters.items():
                if saved.get(key) != value:
                    label = "--per-function" if key == "per_function" else key
                    raise ValueError(f"расхождение параметра {label}")
            for key, name in (("map_sha256", "map"), ("plan_sha256", "plan")):
                path = Path(self.args.map) if name == "map" and self.args.map else self.out / (name + ".json")
                if key not in saved:
                    if path.exists():
                        raise ValueError(f"{name}.json без сохранённой суммы")
                    continue
                if not path.exists():
                    path = self.out / (name + ".pending.json")
                if not path.exists() or _measure_digest(path) != saved[key]:
                    raise ValueError(f"расхождение суммы {name}.json")
                checksums[key] = saved[key]
        elif (set(current[2]) != {"map.json"}
              or (self.out_snapshot is not None and "parameters.json" in self.out_snapshot[2])
              or (self.state.exists() and any(self.state.iterdir()))):
            raise ValueError("--out без параметров предыдущего замера")
        # Снимок становится нашим только после проверки всех появившихся входов.
        self.parameters.update(checksums)
        self.out_snapshot = current

    def collect_map(self):
        window = next(self.windows)
        path = self.out / "map.json"
        if path.exists():
            try:
                mapping = _measure_json(path)
                _measure_validate_map(mapping, self.revision)
                self.accept_arrived_map()
                self.arrived_map = True
                return mapping
            finally:
                window.close()
        remaining = self.windows
        def windows():
            try:
                yield window
                yield from remaining
            finally:
                window.close()
                remaining.close()
        self.windows = windows()
        jobs = [Job(key=f"map-{i}", paths=(path,), select_paths=(path,),
                    record_map=True, seed=self.args.seeds[0], limit=MAP_JOB_LIMIT_SEC)
                for i, path in enumerate(self.paths)]
        results = self.map_jobs(jobs)
        errors = [path for job, path in zip(jobs, self.paths)
                  if results[job.key]["status"] == JOB_COLLECT_ERROR]
        known_ids = {path: set(results[job.key].get("tests", {})) |
                     set(_measure_attempts(results[job.key]["records"]))
                     for job, path in zip(jobs, self.paths)}
        general = []
        if errors:
            job = Job(key="map-repeat", paths=tuple(self.paths),
                      select_paths=tuple(errors), record_map=True,
                      seed=self.args.seeds[0],
                      limit=max_job_limit(suite_hold.limit_bound()))
            repeated = self.map_jobs([job])[job.key]
            for original, path in zip(jobs, self.paths):
                if path in errors:
                    results[original.key] = repeated
                    known = set(repeated.get("tests", {})) | set(_measure_attempts(repeated["records"]))
                    if any(_test_path(t) == path for t in known):
                        general.append(path)
        tests, outside, outside_tests = {}, {}, {}
        for job, path in zip(jobs, self.paths):
            result = results[job.key]
            rows = _measure_map_rows(result["records"])
            own = {tid: row for tid, row in rows.items() if _test_path(tid) == path}
            tests.update(own)
            failed_collection = any(r.get("kind") == "collect-error" and r.get("path") == path
                                    for r in result["records"])
            reason = ("ошибка сбора и при повторе" if failed_collection else
                      "предел времени" if result["status"] in (JOB_CUT, JOB_STOPPED)
                      else "нет записей")
            known = (known_ids[path] | set(result.get("tests", {})) |
                     set(_measure_attempts(result["records"])))
            for tid in known:
                if _test_path(tid) == path and tid not in own:
                    outside_tests[tid] = reason
            if not own:
                outside[path] = reason
        return dict(revision=self.revision, seed=self.args.seeds[0], tests=tests,
                    outside_files=outside, outside_tests=outside_tests, general_order_files=general)

    def checked_saved(self, job):
        saved = _saved(self.state, self.revision, job)
        if saved is None and (self.state / (job.key + ".status.json")).exists():
            raise ValueError("несовпавшее сохранённое задание: " + job.key)
        return saved


    def reconcile_attempts(self, previous, current):
        """Сохранённый результат — основание уже подготовленной работы."""
        for job, _, _, saved in previous:
            if saved is not None and self.checked_saved(job) != saved:
                raise ValueError(
                    "изменён результат подготовленного задания: " + job.key
                    + " — цепочка после ожидания окна не совпадает со срезом очереди")
        return current


    def map_jobs(self, jobs):
        observed = getattr(self, "map_attempts", [])
        self.reconcile_attempts(observed, [])
        results = {}
        pending = []
        observed = list(observed)
        for job in jobs:
            saved = self.checked_saved(job)
            observed.append((job, job.key, False, saved))
            if saved is None:
                pending.append(job)
            else:
                results[job.key] = saved
        self.map_attempts = observed
        while pending:
            window = next(self.windows)
            began = window.clock()
            self.window_count += 1
            try:
                current = [(job, origin, retry, self.checked_saved(job))
                           for job, origin, retry, _ in observed]
                observed = self.reconcile_attempts(observed, current)
                self.map_attempts = observed
                for job, _, _, saved in observed:
                    if saved is not None and job in jobs:
                        results[job.key] = saved
                pending = [job for job in pending if job.key not in results]
                if not pending:
                    break
                self.save_parameters()
                copies = self.copies_for_jobs()
                # Неизвестные id сохраняются после каждого завершения;
                # прерванный этап никогда не публикует полную карту.
                started = False
                while pending and can_start(window.clock(), window.deadline,
                                            _limit_of(pending[0])):
                    job = pending.pop(0)
                    result = run_job(copies[0], self.revision, job, window)
                    self.check_out()
                    _save(self.state, self.revision, job, result)
                    results[job.key] = result
                    observed = [(item, origin, retry,
                                 self.checked_saved(item) if item.key == job.key else saved)
                                for item, origin, retry, saved in observed]
                    self.map_attempts = observed
                    started = True
                    print(f"карта: сделано {len(results)}, осталось {len(pending)}, окно {self.window_count}")
                if not started:
                    raise QueueStalled("в окне не началось задание карты")
            finally:
                self.lock_seconds += window.clock() - began
                window.close()
            self.reconcile_attempts(observed, [])
        self.reconcile_attempts(observed, [])
        return results




    def execute(self, ids, mutation, scope, seed, run, costs, overlay=None, record_map=False):
        return self.execute_batch([(ids, mutation, scope, seed, run, costs,
                                    overlay, record_map)])[0]


    def execute_batch(self, requests):
        jobs, owners, groups = [], {}, {}
        for index, (ids, mutation, scope, seed, run, costs, overlay, record_map) in enumerate(requests):
            group = f"{scope}-{mutation}-{seed}-{run}"
            groups[group] = dict(ids=list(ids), continue_incomplete=scope == SCOPE_OTHERS)
            if not ids:
                continue
            paths = sorted({_test_path(t) for t in ids})
            if set(paths) & set(self.mapping["general_order_files"]):
                paths = self.paths
            key = group.replace("/", "_") + "-" + hashlib.sha256(group.encode()).hexdigest()[:12]
            job = Job(key=key, paths=tuple(paths), ids=tuple(ids), group=group,
                      seed=seed, test_costs=costs, overlay=overlay or {}, record_map=record_map)
            parts = split_job(job, suite_hold.limit_bound())
            jobs.extend(parts)
            owners.update((p.key, index) for p in parts)
        def windows():
            while True:
                window = next(self.windows)
                self.save_parameters()
                yield window
        measurement = self
        class Copies:
            def __len__(self):
                return measurement.args.procs
            def __iter__(self):
                return iter(measurement.copies_for_jobs())
            def index(self, copy):
                return measurement.copies_for_jobs().index(copy)
        batch = run_queue(jobs, Copies(), self.revision, self.state, windows(), resume=dict(
            groups=groups, basis=self.bases, continued=self.resumed_jobs, check_inputs=self.check_out))
        self.bases = [batch["basis"]]
        self.window_count += batch["windows"]
        self.lock_seconds += batch["lock_seconds"]
        rows = [{} for _ in requests]
        for job in jobs:
            index = owners[job.key]
            ids, mutation, scope, seed, run, *_ = requests[index]
            result = batch["results"][job.key]
            self.details.append(dict(mutation=mutation, scope=scope, seed=seed, run=run,
                                     group=job.group, key=job.key, status=result["status"], tests=result["tests"]))
            rows[index].update(_measure_map_rows(result["records"]))
            self.records.extend(dict(mutation=mutation, scope=scope, seed=seed, run=run,
                                     id=tid, outcome=value) for tid, value in
                                mutation_outcomes(job.ids, result, {_test_path(t) for t in ids}).items())
        print(f"сделано {len(jobs)}, осталось 0, окно {self.window_count}")
        return rows

    def build_plan(self, own, controls):
        tests = {}
        for tid, original in own.items():
            rows = [result[tid] for result in controls if tid in result]
            tests[tid] = dict(original)
            tests[tid]["cost"] = statistics.median([r["cost"] for r in rows]) if rows else 0
            tests[tid]["functions"] = sorted({tuple(f) for r in [original, *rows]
                                             for f in r["functions"]})
            tests[tid]["python_processes"] = max(r["python_processes"] for r in [original, *rows])
        suite = {tid: {tuple(f) for f in row["functions"]}
                 for tid, row in self.mapping["tests"].items()}
        suite.update({tid: set(row["functions"]) for tid, row in tests.items()})
        selected = select_functions(suite, self.args.test_file)
        plan = dict(seeds=self.args.seeds, tests=tests, mutations={},
                    functions=[], skipped=selected["skipped"], others={},
                    unmapped={tid: reason for tid, reason in self.mapping["outside_tests"].items()
                              if _test_path(tid) == self.args.test_file})
        excluded = passport(plan, self.records)["excluded"]
        def add(fields, functions):
            number = len(plan["mutations"]) + 1
            ids = [tid for tid in tests if tid not in excluded and
                   (any(name == MODULE_LEVEL for _, name in functions)
                    or set(functions) & suite[tid])]
            plan["mutations"][number] = dict(fields, number=number,
                functions=functions, tests=ids, cost=sum(tests[t]["cost"] for t in ids))
        for path, name in selected["selected"]:
            source = _measure_read(self.clone, "show", self.revision + ":" + path)
            sites = mutation_sites(source, name)
            if not sites:
                reason = "нет мест мутаций" if name in dict(_defs(ast.parse(source))) else "функция не найдена"
                plan["skipped"].append((path, name, reason))
                continue
            plan["functions"].append((path, name))
            for site in pick_mutations(sites, self.args.per_function,
                                       str(self.args.sample_seed), path + "::" + name):
                add(dict(site, file=path, function=name,
                         patch=mutation_patch(path, source, site),
                         overlay={path: apply_mutation(source, site)}), [(path, name)])
        for patch in self.declared:
            path, name = patch["functions"][0]
            add(dict(file=path, function=name, kind="заявленная", declared_file=patch["name"],
                     sites=patch["sites"], patch=patch["patch"],
                     overlay={p: b.decode("utf-8") if b is not None else None
                                                   for p, b in patch["overlay"].items()}),
                patch["functions"])
        for number, mutation in plan["mutations"].items():
            functions = set(mutation["functions"])
            plan["others"][number] = [tid for tid, pairs in suite.items()
                                     if _test_path(tid) != self.args.test_file and functions & pairs]
        return plan

    def mutations(self, plan, numbers, scope, seeds, fit=None):
        costs = {tid: row["cost"] for tid, row in self.mapping["tests"].items()}
        costs.update({tid: row["cost"] for tid, row in plan["tests"].items()})
        requests = []
        for number in numbers:
            mutation = plan["mutations"][number]
            ids = mutation["tests"] if scope == SCOPE_FILE else plan["others"][number]
            if fit is not None:
                ids = [tid for tid in ids if tid in fit]
            overlay = {p: text.encode("utf-8") if text is not None else None
                       for p, text in mutation["overlay"].items()}
            for seed in seeds:
                requests.append((ids, number, scope, seed, 1, costs, overlay, False))
        start = len(self.records)
        self.execute_batch(requests)
        failed = {}
        for record in self.records[start:]:
            if record["outcome"] == FAILED:
                failed.setdefault((record["mutation"], record["seed"]), []).append(record["id"])
        repeats = [(failed.get((number, seed), []), number, scope, seed, 2, costs, overlay, False)
                   for _, number, scope, seed, _, costs, overlay, _ in requests]
        self.execute_batch(repeats)

    def full(self, plan):
        own = {tid: row for tid, row in self.mapping["tests"].items()
               if _test_path(tid) == self.args.test_file}
        if not own:
            raise ValueError("ни одного исполненного теста замеряемого файла")
        costs = {tid: row["cost"] for tid, row in own.items()}
        controls = self.execute_batch([
            (list(own), CONTROL, SCOPE_FILE, seed, run, costs, None, True)
            for seed in self.args.seeds for run in (1, 2)])
        if plan is None and "plan_sha256" in self.parameters:
            self.check_out()
            path = self.out / "plan.json"
            if not path.exists():
                path = self.out / "plan.pending.json"
            plan = _measure_json(path)
            for key in ("mutations", "others"):
                plan[key] = {int(k): v for k, v in plan[key].items()}
            for test in plan["tests"].values():
                test["functions"] = [tuple(pair) for pair in test["functions"]]
        if plan is None:
            plan = self.build_plan(own, controls)
            pending = self.out / "plan.pending.json"
            self.write_json(pending, plan)
            self.parameters["plan_sha256"] = _measure_digest(pending)
            self.save_parameters()
            self.publish(pending, self.out / "plan.json")
        patches = self.out / "patches"
        self.check_out()
        patches.mkdir(exist_ok=True)
        for number, mutation in plan["mutations"].items():
            self.write_text(patches / f"mutation-{number:03d}.diff", mutation["patch"])
        self.mutations(plan, plan["mutations"], SCOPE_FILE, self.args.seeds)
        missing = passport(plan, self.records)["not_caught_by_file"]
        others = sorted({tid for number in missing for tid in plan["others"].get(number, [])})
        costs = {tid: row["cost"] for tid, row in self.mapping["tests"].items()}
        first = len(self.records)
        self.execute(others, CONTROL, SCOPE_OTHERS, self.args.seeds[0], 1, costs)
        fit = {r["id"] for r in self.records[first:] if r["outcome"] == PASSED}
        self.mutations(plan, missing, SCOPE_OTHERS, self.args.seeds[:1], fit)
        final_plan = dict(plan, others={n: plan["others"].get(n, []) for n in missing})
        return plan, passport(final_plan, self.records)



def _measure_report(measurement, plan, result):
    args = measurement.args
    lines = [f"# Паспорт {args.test_file}", f"Ревизия: {measurement.revision}",
             f"Зёрна: {', '.join(args.seeds)}", f"Зерно выборки: {args.sample_seed}",
             f"Число тестов: {len(plan['tests'])}",
             f"Сумма цен: {sum(t['cost'] for t in plan['tests'].values()):.2f}",
             f"Функций в выборке: {len(plan['functions'])}",
             f"Пропущенных: {len(plan['skipped'])}",
             f"Механических: {sum(m['kind'] != 'заявленная' for m in plan['mutations'].values())}",
             f"Заявленных: {sum(m['kind'] == 'заявленная' for m in plan['mutations'].values())}",
             "Контрольных прогонов: 6", f"Число окон: {measurement.window_count}",
             f"Секунд под замком: {measurement.lock_seconds:.2f}"]
    if args.no_declared:
        lines.append("заявленные мутации не поданы (ключ `--no-declared`)")
    for verdict in (ONLY_CATCHER, REDUNDANT, NOT_JUDGED):
        ids = [tid for tid, row in result["tests"].items() if row["verdict"] == verdict]
        line = f"{verdict}: {len(ids)}, {sum(plan['tests'].get(t, {}).get('cost', 0) for t in ids):.2f} с"
        lines.append(line)
        print(line)
    lines += ["", "| Тест | Вывод | Цена, с | Держатели | Пометки | Python |", "|---|---|---|---|---|---|"]
    for tid, row in result["tests"].items():
        test = plan["tests"].get(tid, {})
        lines.append(f"| {tid} | {row['verdict']} | {test.get('cost', 0):.2f} | {row['holders']} | {row['reason']} {row['mark']} | {test.get('python_processes', 0)} |")
    incomplete = len(result["not_executed_vs_others"])
    if incomplete:
        lines.append(f"для {incomplete} мутаций проверка против прочих файлов не завершена — довести повтором команды")
    for title, key in [("не пойманы никем", "not_caught_by_anyone"),
                       ("пойманы частично", "partial"), ("предел времени", "timeout"),
                       ("не исполнены", "not_executed"),
                       ("против прочих не исполнены", "not_executed_vs_others"),
                       ("негодные тесты прочих файлов", "unfit_others")]:
        lines += ["", "## " + title]
        if key == "unfit_others":
            lines.extend(result[key] or ["Нет."])
        else:
            reason_column = key == "not_executed"
            lines += ["| Мутация | Файл и функции | Вид |" + (" Причина |" if reason_column else ""),
                      "|---|---|---|" + ("---|" if reason_column else "")]
            for number in result[key]:
                mutation = plan["mutations"][number]
                functions = ", ".join(f"{p}::{n}" for p, n in mutation["functions"])
                reason = ""
                if reason_column:
                    details = [d for d in measurement.details if d["mutation"] == number]
                    reasons = sorted({d["status"] for d in details if d["status"] != JOB_DONE})
                    if not mutation["tests"]:
                        reasons.append("нет пригодных тестов после контроля")
                    reason = " " + "; ".join(reasons or ["неполные исходы необходимых прогонов"]) + " |"
                lines.append(f"| {number} | {functions} | {mutation['kind']} |" + reason)
    lines += ["", "## Группы, остановленные по пределу", "| Группа | Причина |", "|---|---|"]
    stopped = sorted({d.get("group", f"{d['scope']}-{d['mutation']}-{d['seed']}-{d['run']}")
                      for d in measurement.details if d["status"] == JOB_STOPPED})
    lines.extend([f"| {group} | {JOB_STOPPED} |" for group in stopped] or ["Нет."])
    lines += ["", "## Причины исполнения и остановки групп", json.dumps(measurement.details, ensure_ascii=False),
              "", "## Вне карты", json.dumps(dict(tests=measurement.mapping["outside_tests"],
              files=measurement.mapping["outside_files"]), ensure_ascii=False),
              "", "## Пропущенные функции", str(plan["skipped"])]
    return "\n".join(lines) + "\n"


def cmd_measure(argv):
    """Замер файла тестов; отказ роли предшествует разбору и любому вводу-выводу."""
    if runner.in_role_environment():
        print("measure недоступна процессу роли", file=sys.stderr)
        raise SystemExit(EXIT_REFUSAL)
    args = _measure_args(argv)
    measurement = None
    try:
        clone = workspace.repo(config.DEFAULT_TARGET)
        requested = args.rev or _measure_read(config.ROOT, "rev-parse", "HEAD").strip()
        revision = _measure_read(clone, "rev-parse", "--verify", "--end-of-options", requested + "^{commit}").strip()
        paths = sorted(p for p in _measure_read(clone, "ls-tree", "-r", "--name-only", revision, "tests/").splitlines()
                       if re.fullmatch(r"tests/test_[^/]+\.py", p))
        if not args.map_only and args.test_file not in paths:
            raise ValueError(f"файла {args.test_file} нет на ревизии")
        stem = "map" if args.map_only else Path(args.test_file).stem
        out = Path(args.out).resolve() if args.out else config.LOGS / "measure" / f"{stem}-{revision[:12]}"
        mapping = None
        map_digest = None
        map_path = Path(args.map) if args.map else out / "map.json"
        if args.map or map_path.exists():
            try:
                map_bytes = map_path.read_bytes()
                mapping = json.loads(map_bytes)
                map_digest = hashlib.sha256(map_bytes).hexdigest()
                _measure_validate_map(mapping, revision)
            except (KeyError, TypeError, ValueError, OSError) as exc:
                raise ValueError(f"карта: {exc}") from None
        declared = _measure_declared(clone, revision, args.declared)
        parameters = dict(revision=revision, test_file=args.test_file, seeds=args.seeds,
                          sample_seed=args.sample_seed, per_function=args.per_function,
                          declared={p["name"]: p["sha256"] for p in declared},
                          no_declared=args.no_declared, map_only=args.map_only)
        saved_path = out / "parameters.json"
        plan = None
        pending_map = out / "map.pending.json"
        plan_path = out / "plan.json"
        pending_plan = out / "plan.pending.json"
        if saved_path.exists():
            saved = _measure_json(saved_path)
            for key, value in parameters.items():
                if saved.get(key) != value:
                    label = "--per-function" if key == "per_function" else key
                    raise ValueError(f"расхождение параметра {label}")
            if not args.map and not map_path.exists() and "map_sha256" in saved:
                map_path = pending_map
            if mapping is not None and "map_sha256" not in saved and not args.map:
                raise ValueError("карта без сохранённой суммы")
            if not plan_path.exists() and "plan_sha256" in saved:
                plan_path = pending_plan
            for key, path, name in [("map_sha256", map_path, "карта"),
                                    ("plan_sha256", plan_path, "plan.json")]:
                if key in saved:
                    if not path.exists() or _measure_digest(path) != saved[key]:
                        raise ValueError(f"расхождение суммы {name}")
                    parameters[key] = saved[key]
            if plan_path.exists() and (plan_path != pending_plan or "plan_sha256" in saved):
                if "plan_sha256" not in saved:
                    raise ValueError("plan.json без сохранённой суммы")
                plan = _measure_json(plan_path)
                for key in ("mutations", "others"):
                    plan[key] = {int(k): v for k, v in plan[key].items()}
                for test in plan["tests"].values():
                    test["functions"] = [tuple(pair) for pair in test["functions"]]
        elif out.exists() and any(out.iterdir()):
            raise ValueError("--out без параметров предыдущего замера")
        if mapping is None and "map_sha256" in parameters:
            mapping = _measure_json(map_path)
            _measure_validate_map(mapping, revision)
        if map_digest is not None and _measure_digest(map_path) != map_digest:
            raise ValueError("изменена карта после чтения")
        if map_digest is not None:
            parameters["map_sha256"] = map_digest
        measurement = _Measurement(args, clone, revision, paths, out, parameters, declared)
        print(f"measure: процесс {os.getpid()}")
        with guarded():
            if plan is not None and plan_path == pending_plan:
                measurement.publish(pending_plan, out / "plan.json")
            if mapping is None:
                mapping = measurement.collect_map()
                if not getattr(measurement, "arrived_map", False):
                    measurement.write_json(pending_map, mapping)
                    parameters["map_sha256"] = _measure_digest(pending_map)
                    measurement.save_parameters()
                    measurement.publish(pending_map, map_path)
            elif map_path == pending_map:
                measurement.publish(pending_map, out / "map.json")
                map_path = out / "map.json"
            measurement.mapping = mapping
            parameters["map_sha256"] = _measure_digest(map_path)
            if args.map_only:
                measurement.save_parameters()
                print(map_path)
                return 0
            if plan is None and "plan_sha256" in parameters:
                plan_path = out / "plan.json"
                if not plan_path.exists():
                    plan_path = pending_plan
                plan = _measure_json(plan_path)
                for key in ("mutations", "others"):
                    plan[key] = {int(k): v for k, v in plan[key].items()}
                for test in plan["tests"].values():
                    test["functions"] = [tuple(pair) for pair in test["functions"]]
                if plan_path == pending_plan:
                    measurement.publish(pending_plan, out / "plan.json")
            plan, result = measurement.full(plan)
            run_queue([], [], revision, measurement.state, (), resume=dict(
                groups={}, basis=measurement.bases, continued=measurement.resumed_jobs,
                check_inputs=measurement.check_out))
            measurement.save_parameters()
            measurement.write_text(out / "outcomes.tsv", outcomes_text(measurement.records))
            measurement.write_text(out / "mutations.diff", mutations_diff(list(plan["mutations"].values())))
            measurement.verify_basis()
            measurement.write_json(out / "passport.json", dict(parameters=parameters, result=result))
            measurement.write_text(out / "passport.md", _measure_report(measurement, plan, result))
            measurement.verify_basis()
            for name in ("plan.json", "outcomes.tsv", "passport.json", "passport.md", "mutations.diff"):
                source = out / name
                print(source)
                print(f'doc-commit docs/research/test-consolidation/{stem}/{name} --from {shlex.quote(str(source))} --message "Замер {stem}: {name}"')
        return 0
    except Interrupted as exc:
        print(str(exc), file=sys.stderr)
        return 128 + exc.signum
    except LockBusy as exc:
        print(f"{exc}; повторите с тем же --out {out}", file=sys.stderr)
        return EXIT_LOCK_BUSY
    except (ValueError, OSError, QueueStalled, DirtyCopy, GitTimeout, CopyFailed) as exc:
        print(str(exc), file=sys.stderr)
        return EXIT_REFUSAL
    finally:
        if measurement is not None:
            measurement.windows.close()
