"""Замер файла тестов мутациями — чистые функции (SPEC
01M90M6KC2NZYE60J7VGYSK2H7; ADR-0033, поправка 03.12.2026, пункт Б2):
места мутаций и патчи, заявленные патчи, выборка функций и мутаций, исход
теста по записям плагина `measure_plug` и паспорт файла.

Без процессов, git, замка и файлов: входы — аргументы, выходы — значения.
Пара «путь, имя функции» — кортеж `(путь, имя)`, имя — как `co_qualname`.
"""
import ast
import difflib
import random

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
