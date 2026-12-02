# Метод замера

Полный замер одного файла тестов по п.9 черновика решения о составе набора тестов (02.12.2026, пин a9909ccc). Замер шёл в восьми отдельных клонах на пине; главная копия не менялась.

1. `plan_pilot.py` по карте исполнения «тест → функции» (запись одного полного прогона набора плагином `sys.monitoring`) выбирает функции, которые исполняют тесты файла и которые исполняет не больше 60 тестов набора, и до восьми механических мутаций на функцию (`mutlib.py`: условие наоборот, сравнение наоборот, возврат `None`, вызов удалён, константа наоборот), сначала по одному месту каждого вида.
2. `run_pilot.py` накладывает мутацию на файл клона и прогоняет тесты файла, исполняющие функцию, на трёх зёрнах; `pilotplug.py` засевает глобальный `random` зерном и идентификатором теста перед каждым тестом (песочница берёт своё зерно из глобального `random`) и пишет исход каждого этапа и признак предела времени. Предел теста — 120 с, как в CI.
3. Контроль без мутаций — шесть прогонов файла (три зерна по два раза).
4. `passport.py` и сводный расчёт: вывод «избыточен» на каждом зерне отдельно (тест исполнил не меньше десяти мутаций; каждую пойманную ловит более дешёвый остающийся тест того же файла; остающиеся держатели исполняют все функции удаляемого теста по карте); принимается, если на всех трёх зёрнах один и тот же и удаление перечня не теряет мутаций ни на одном зерне.
5. Мутации, не пойманные тестами файла, прогнаны против тестов прочих файлов, исполняющих функцию (`run_others.py`, зерно s1).

Карта исполнения (10 МБ) и сырые исходы в репозиторий не входят; таблица `outcomes.tsv` содержит все исходы в сжатом виде.

## `mutlib.py`

```python
import ast, collections, os
REPO = None
OPP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt, ast.Gt: ast.LtE, ast.LtE: ast.Gt,
       ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}
src_cache = {}
def tree_of(path):
    if path not in src_cache:
        raw = open(os.path.join(REPO, path), "rb").read(); tree = ast.parse(raw)
        table = {}
        def walk(node, prefix):
            for ch in ast.iter_child_nodes(node):
                if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    table[prefix + ch.name] = ch; walk(ch, prefix + ch.name + ".<locals>.")
                elif isinstance(ch, ast.ClassDef): walk(ch, prefix + ch.name + ".")
                else: walk(ch, prefix)
        walk(tree, ""); src_cache[path] = (raw, table)
    return src_cache[path]
def own_nodes(fn):
    stack = list(fn.body)
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)): continue
        yield n; stack.extend(ast.iter_child_nodes(n))
def span(n): return [n.lineno, n.col_offset, n.end_lineno, n.end_col_offset]
def seg(raw, n):
    lines = raw.split(b"\n")
    if n.lineno == n.end_lineno: return lines[n.lineno-1][n.col_offset:n.end_col_offset].decode()
    parts = [lines[n.lineno-1][n.col_offset:]] + lines[n.lineno:n.end_lineno-1] + [lines[n.end_lineno-1][:n.end_col_offset]]
    return b"\n".join(parts).decode()
def mutations(raw, fn):
    out = collections.defaultdict(list); first = True
    for n in own_nodes(fn):
        if isinstance(n, ast.If): out["условие наоборот"].append((span(n.test), "not (" + seg(raw, n.test) + ")"))
        elif isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in OPP:
            new = ast.Compare(n.left, [OPP[type(n.ops[0])]()], n.comparators); out["сравнение наоборот"].append((span(n), "(" + ast.unparse(new) + ")"))
        elif isinstance(n, ast.Return) and n.value is not None and not (isinstance(n.value, ast.Constant) and n.value.value is None):
            out["возврат None"].append((span(n.value), "None"))
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call): out["вызов удалён"].append((span(n), "pass"))
        elif isinstance(n, ast.Constant) and isinstance(n.value, bool): out["константа наоборот"].append((span(n), str(not n.value)))
    return out
def apply(raw, sp, text):
    lines = raw.split(b"\n"); l0, c0, l1, c1 = sp
    lines[l0-1:l1] = [lines[l0-1][:c0] + text.encode() + lines[l1-1][c1:]]
    return b"\n".join(lines)
```

## `plan_pilot.py`

```python
"""Полный замер одного файла по п.9 черновика ADR-0035 (четвёртая редакция): все функции, которые исполняют тесты
файла и исполняет не больше 60 тестов набора; мутации — все места до MAXM на функцию (не меньше четырёх, если мест
хватает); прогон — против тестов файла, исполняющих функцию."""
import collections, json, os, random, sys
sys.path.insert(0, sys.argv[1]); from fm_load import load
import mutlib
T = load(sys.argv[2]); mutlib.REPO = sys.argv[3]; OUT = sys.argv[4]; F = sys.argv[5]
MAXM = int(os.environ.get("MAXM", "8")); rnd = random.Random(20261204)
execs = collections.defaultdict(set)
for k, v in T.items():
    for fn in v[4]: execs[fn].add(k)
mine = sorted(k for k in T if k.split("::")[0] == F)
allf = sorted(set().union(*[T[k][4] for k in mine]))
sel = [fn for fn in allf if len(execs[fn]) <= 60]
muts = []; skipped = collections.defaultdict(list); funcs_out = []
for fn in sel:
    if "<" in fn[1].split(".")[-1]: skipped["выражение-генератор или лямбда"].append(fn); continue
    try: raw, table = mutlib.tree_of(fn[0])
    except Exception: skipped["не разобран"].append(fn); continue
    node = table.get(fn[1])
    if node is None: skipped["не найдена"].append(fn); continue
    sites = [(k, sp, t) for k, lst in mutlib.mutations(raw, node).items() for sp, t in lst]
    good = []
    for kind, sp, text in sites:
        try: compile(mutlib.apply(raw, sp, text), fn[0], "exec"); good.append((kind, sp, text))
        except SyntaxError: pass
    if not good: skipped["нет места мутации"].append(fn); continue
    rnd.shuffle(good)
    # сначала по одному месту каждого вида, затем остальные
    by = collections.OrderedDict()
    for g in good: by.setdefault(g[0], []).append(g)
    order = []
    while any(by.values()):
        for k in list(by):
            if by[k]: order.append(by[k].pop())
    picked = order[:MAXM]
    tests = sorted(execs[fn] & set(mine))
    cost = sum(T[k][0] for k in tests)
    funcs_out.append({"file": fn[0], "qual": fn[1], "sites": len(good), "picked": len(picked), "suite_execs": len(execs[fn]), "file_tests": len(tests)})
    for kind, sp, text in picked:
        muts.append({"id": len(muts), "file": fn[0], "qual": fn[1], "kind": kind, "span": sp, "text": text, "tests": tests, "cost": round(cost, 1)})
json.dump({"file": F, "tests": mine, "test_sec": {k: T[k][0] for k in mine}, "test_funcs": {k: sorted(map(list, T[k][4])) for k in mine},
           "functions": funcs_out, "skipped": {k: [list(x) for x in v] for k, v in skipped.items()}, "mutants": muts}, open(OUT, "w"), ensure_ascii=False)
print(f"тестов файла {len(mine)} ({sum(T[k][0] for k in mine):.0f} с); функций исполняется {len(allf)}, из них ≤60 тестов набора {len(sel)}")
print(f"функций с мутациями {len(funcs_out)}; пропущено {({k: len(v) for k, v in skipped.items()})}")
print(f"мутаций {len(muts)}; мест меньше четырёх у {sum(1 for f in funcs_out if f['sites'] < 4)} функций; цена одного прогона {sum(m['cost'] for m in muts):.0f} с")
```

## `run_pilot.py`

```python
"""Исполнитель пробного замера: один рабочий, своя копия кода; мутация накладывается на файл копии, тесты файла,
исполняющие функцию, прогоняются на каждом зерне из SEEDS; мутация снимается после прогонов."""
import json, os, signal, subprocess, sys, time
PLAN, CLONE, WORKER, NWORK, OUT, PLUG, PY = sys.argv[1:8]
WORKER, NWORK = int(WORKER), int(NWORK); OUT, PLAN, CLONE = map(os.path.abspath, (OUT, PLAN, CLONE))
SEEDS = os.environ.get("SEEDS", "s1,s2,s3").split(",")
plan = json.load(open(PLAN)); os.makedirs(OUT, exist_ok=True)
loads = [0.0] * NWORK; mine = []
for m in sorted(plan["mutants"], key=lambda m: -m["cost"]):
    w = loads.index(min(loads)); loads[w] += m["cost"] + 5
    if w == WORKER: mine.append(m)
def apply(raw, sp, text):
    lines = raw.split(b"\n"); l0, c0, l1, c1 = sp
    lines[l0-1:l1] = [lines[l0-1][:c0] + text.encode() + lines[l1-1][c1:]]
    return b"\n".join(lines)
env = dict(os.environ, PYTHONPATH=PLUG, PYTHONDONTWRITEBYTECODE="1"); env.pop("ARTEL_SESSION_ID", None)
for m in mine:
    path = os.path.join(CLONE, m["file"])
    orig = subprocess.run(["git", "-C", CLONE, "show", "HEAD:" + m["file"]], capture_output=True, check=True).stdout
    ids = os.path.join(OUT, f"m{m['id']}.ids"); open(ids, "w").write("\n".join(m["tests"]))
    try:
        open(path, "wb").write(apply(orig, m["span"], m["text"])); stamp = 1_900_000_000 + m["id"] * 10; os.utime(path, (stamp, stamp))
        for seed in SEEDS:
            res = os.path.join(OUT, f"m{m['id']}-{seed}.tsv")
            if os.path.exists(res): os.remove(res)
            t0 = time.time(); rc = None; timed = False
            proc = subprocess.Popen([PY, "-m", "pytest", plan["file"], "-p", "pilotplug", "-p", "no:cacheprovider", "-q", "-p", "timeout", "-o", "timeout=120"],
                                    cwd=CLONE, env=dict(env, PILOT_IDS=ids, PILOT_OUT=res, PILOT_SEED=seed), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                tail = proc.communicate(timeout=max(400, 3 * m["cost"] + 300))[0][-400:]; rc = proc.returncode
            except subprocess.TimeoutExpired:
                timed = True; os.killpg(proc.pid, signal.SIGKILL); tail = proc.communicate()[0][-400:]
            last = tail.decode(errors="replace").strip().splitlines()[-1] if tail.strip() else ""
            with open(os.path.join(OUT, f"meta-{WORKER}.tsv"), "a") as h:
                h.write(f"{m['id']}\t{seed}\t{rc}\t{int(timed)}\t{time.time() - t0:.1f}\t{last}\n")
    finally:
        open(path, "wb").write(orig); stamp = 1_800_000_000 + m["id"] * 10; os.utime(path, (stamp, stamp))
status = subprocess.run(["git", "-C", CLONE, "status", "--short"], capture_output=True, text=True).stdout.strip()
open(os.path.join(OUT, f"done-{WORKER}.txt"), "w").write(f"мутаций {len(mine)}; остаток правок в копии: {status or 'нет'}\n")
```

## `pilotplug.py`

```python
"""Плагин пробного замера: только тесты из перечня; глобальный random засевается зерном PILOT_SEED и идентификатором
теста перед каждым тестом (песочница берёт своё зерно из глобального random); исход каждого этапа и признак
превышения предела времени пишутся в PILOT_OUT. Код тестов и пульта не меняется."""
import os, random

_IDS = os.environ.get("PILOT_IDS"); _OUT = os.environ.get("PILOT_OUT"); _SEED = os.environ.get("PILOT_SEED")
_ids = set(open(_IDS).read().split("\n")) if _IDS else None


def pytest_collection_modifyitems(config, items):
    if _ids is None:
        return
    keep = [i for i in items if i.nodeid in _ids]; drop = [i for i in items if i.nodeid not in _ids]
    if drop:
        config.hook.pytest_deselected(items=drop); items[:] = keep


def pytest_runtest_setup(item):
    if _SEED is not None:
        random.seed(f"{_SEED}:{item.nodeid}")


def pytest_runtest_logreport(report):
    if _OUT and (report.outcome != "passed" or report.when == "call"):
        timeout = int("Timeout" in str(report.longrepr)) if report.outcome == "failed" else 0
        with open(_OUT, "a") as handle:
            handle.write(f"{report.nodeid}\t{report.when}\t{report.outcome}\t{timeout}\n")
```

## `passport.py`

```python
"""Паспорт файла по п.9 черновика ADR-0035 (четвёртая редакция) из исходов полного замера."""
import collections, glob, json, os, sys
D = sys.argv[1]; plan = json.load(open(os.path.join(D, "plan.json")))
SEEDS = ["s1", "s2", "s3"]; tests = plan["tests"]; sec = plan["test_sec"]; tf = {k: set(map(tuple, v)) for k, v in plan["test_funcs"].items()}
def read(path):
    rows = collections.defaultdict(list)
    if os.path.exists(path):
        for line in open(path):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 4: rows[p[0]].append((p[1], p[2], p[3]))
    return rows
# контроль: шесть прогонов
ctrl_red = set(); ctrl_runs = 0
for path in sorted(glob.glob(os.path.join(D, "control-*.tsv"))):
    ctrl_runs += 1
    for t, recs in read(path).items():
        if any(o == "failed" or o == "error" for _, o, _ in recs) or not any(w == "call" and o == "passed" for w, o, _ in recs):
            ctrl_red.add(t)
meta = {}
for path in glob.glob(os.path.join(D, "out", "meta-*.tsv")):
    for line in open(path):
        p = line.rstrip("\n").split("\t"); meta[(int(p[0]), p[1])] = p
caught = collections.defaultdict(set); partial = collections.defaultdict(set); timeouts = collections.defaultdict(set)
ran = collections.defaultdict(set); unexec = []
for m in plan["mutants"]:
    i = m["id"]; per = {s: read(os.path.join(D, "out", f"m{i}-{s}.tsv")) for s in SEEDS}
    if any(not per[s] for s in SEEDS):
        unexec.append(i); continue
    for t in m["tests"]:
        if t in ctrl_red: continue
        ran[t].add(i)
        red = []
        for s in SEEDS:
            recs = per[s].get(t, [])
            if any(to == "1" for _, _, to in recs): timeouts[t].add(i); red.append(None); continue
            red.append(any(o in ("failed", "error") for _, o, _ in recs))
        if None in red: continue
        if all(red): caught[t].add(i)
        elif any(red): partial[t].add(i)
mut_ok = [m["id"] for m in plan["mutants"] if m["id"] not in unexec]
catchers = collections.defaultdict(set)
for t, ms in caught.items():
    for i in ms: catchers[i].add(t)
uncaught = [i for i in mut_ok if not catchers[i] and not any(i in partial[t] for t in tests)]
unstable = sorted({i for t in tests for i in partial[t]})
order = sorted(tests, key=lambda t: (sec[t], t)); kept = []; verdict = {}; holders = {}
for t in order:
    why = None
    if t in ctrl_red: why = "не судим: красный в контроле"
    elif len(ran[t]) < 10: why = f"не судим: исполнил {len(ran[t])} мутаций (<10)"
    elif not caught[t]: why = "не судим: пустое множество пойманного"
    elif partial[t]: why = f"не удаляется: неустойчив на {len(partial[t])} мутациях"
    elif timeouts[t]: why = f"не удаляется: предел времени на {len(timeouts[t])} мутациях"
    if why is None:
        hold = {}
        for i in caught[t]:
            cand = [k for k in kept if i in caught[k] and sec[k] < sec[t]]
            if not cand: break
            hold[i] = min(cand, key=lambda k: sec[k])
        if len(hold) < len(caught[t]):
            only = [i for i in caught[t] if catchers[i] == {t}]
            why = "единственный ловец" if only else "оставлен: не все его мутации ловит более дешёвый остающийся тест"
        else:
            hs = set(hold.values()); cover = set().union(*[tf[k] for k in hs])
            miss = tf[t] - cover
            if miss: why = f"оставлен: держатели не исполняют {len(miss)} его функций"
            else: why = "избыточен"; holders[t] = hold
    verdict[t] = why
    if why != "избыточен": kept.append(t)
res = {"verdict": verdict, "holders": {t: {str(i): k for i, k in h.items()} for t, h in holders.items()},
       "caught": {t: sorted(v) for t, v in caught.items()}, "partial": {t: sorted(v) for t, v in partial.items()},
       "timeouts": {t: sorted(v) for t, v in timeouts.items()}, "ran": {t: len(v) for t, v in ran.items()},
       "uncaught": uncaught, "unstable": unstable, "unexec": unexec, "ctrl_red": sorted(ctrl_red), "ctrl_runs": ctrl_runs}
json.dump(res, open(os.path.join(D, "passport.json"), "w"), ensure_ascii=False, indent=1)
red = [t for t in tests if verdict[t] == "избыточен"]; fn = lambda t: t.split("::")[1].split("[")[0]
print(f"контроль: прогонов {ctrl_runs}, красных тестов {len(ctrl_red)}")
print(f"мутаций {len(plan['mutants'])}, исполнено {len(mut_ok)}, не исполнено {len(unexec)}; не пойманы никем {len(uncaught)}; неустойчивых {len(unstable)}")
print(f"тестов {len(tests)} ({sum(sec.values()):.0f} с), функций {len({fn(t) for t in tests})}")
c = collections.Counter(v.split(":")[0] if v.startswith("не судим") else v.split(":")[0] for v in verdict.values()); print("выводы:", dict(c))
print(f"избыточны {len(red)} ({sum(sec[t] for t in red):.0f} с); функций целиком избыточных {len({fn(t) for t in red} - {fn(t) for t in tests if t not in red})}")
```

## `run_others.py`

```python
"""Исполнитель пробного замера: один рабочий, своя копия кода; мутация накладывается на файл копии, тесты файла,
исполняющие функцию, прогоняются на каждом зерне из SEEDS; мутация снимается после прогонов."""
import json, os, signal, subprocess, sys, time
PLAN, CLONE, WORKER, NWORK, OUT, PLUG, PY = sys.argv[1:8]
WORKER, NWORK = int(WORKER), int(NWORK); OUT, PLAN, CLONE = map(os.path.abspath, (OUT, PLAN, CLONE))
SEEDS = os.environ.get("SEEDS", "s1,s2,s3").split(",")
plan = json.load(open(PLAN)); os.makedirs(OUT, exist_ok=True)
loads = [0.0] * NWORK; mine = []
for m in sorted(plan["mutants"], key=lambda m: -m["cost"]):
    w = loads.index(min(loads)); loads[w] += m["cost"] + 5
    if w == WORKER: mine.append(m)
def apply(raw, sp, text):
    lines = raw.split(b"\n"); l0, c0, l1, c1 = sp
    lines[l0-1:l1] = [lines[l0-1][:c0] + text.encode() + lines[l1-1][c1:]]
    return b"\n".join(lines)
env = dict(os.environ, PYTHONPATH=PLUG, PYTHONDONTWRITEBYTECODE="1"); env.pop("ARTEL_SESSION_ID", None)
for m in mine:
    path = os.path.join(CLONE, m["file"])
    orig = subprocess.run(["git", "-C", CLONE, "show", "HEAD:" + m["file"]], capture_output=True, check=True).stdout
    ids = os.path.join(OUT, f"m{m['id']}.ids"); open(ids, "w").write("\n".join(m["tests"]))
    try:
        open(path, "wb").write(apply(orig, m["span"], m["text"])); stamp = 1_900_000_000 + m["id"] * 10; os.utime(path, (stamp, stamp))
        for seed in SEEDS:
            res = os.path.join(OUT, f"m{m['id']}-{seed}.tsv")
            if os.path.exists(res): os.remove(res)
            t0 = time.time(); rc = None; timed = False
            proc = subprocess.Popen([PY, "-m", "pytest", *([plan["file"]] if plan["file"] else sorted({t.split("::")[0] for t in m["tests"]})), "-p", "pilotplug", "-p", "no:cacheprovider", "-q", "-p", "timeout", "-o", "timeout=120"],
                                    cwd=CLONE, env=dict(env, PILOT_IDS=ids, PILOT_OUT=res, PILOT_SEED=seed), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
            try:
                tail = proc.communicate(timeout=max(400, 3 * m["cost"] + 300))[0][-400:]; rc = proc.returncode
            except subprocess.TimeoutExpired:
                timed = True; os.killpg(proc.pid, signal.SIGKILL); tail = proc.communicate()[0][-400:]
            last = tail.decode(errors="replace").strip().splitlines()[-1] if tail.strip() else ""
            with open(os.path.join(OUT, f"meta-{WORKER}.tsv"), "a") as h:
                h.write(f"{m['id']}\t{seed}\t{rc}\t{int(timed)}\t{time.time() - t0:.1f}\t{last}\n")
    finally:
        open(path, "wb").write(orig); stamp = 1_800_000_000 + m["id"] * 10; os.utime(path, (stamp, stamp))
status = subprocess.run(["git", "-C", CLONE, "status", "--short"], capture_output=True, text=True).stdout.strip()
open(os.path.join(OUT, f"done-{WORKER}.txt"), "w").write(f"мутаций {len(mine)}; остаток правок в копии: {status or 'нет'}\n")
```
