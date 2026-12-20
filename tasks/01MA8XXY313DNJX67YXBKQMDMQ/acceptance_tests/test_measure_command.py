"""Команда на учебной ревизии: карта, полный замер и продолжение.

Группа: разовый
Красен до реализации: cmd_measure отсутствует; каждый тест начинает с assert наличия команды.
"""
import contextlib
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import pickle
import re
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

from orchestrator import config, measure, runner, suite_lock, workspace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _measure_stand import prepare, git

_SHARED = None
CALC = "tests/test_calc.py"
IDS = tuple(CALC + "::" + name for name in (
    "test_price_fast", "test_price_slow", "test_label", "test_note[a b]", "test_child"))


@contextlib.contextmanager
def environment(root, repo):
    with contextlib.ExitStack() as stack:
        for obj, name, value in (
            (runner, "in_role_environment", lambda: False),
            (workspace, "repo", lambda *a, **kw: repo),
            (config, "ROOT", repo),
            (config, "LOGS", root / "logs"),
            (config, "FULL_SUITE_LOCK_WAIT_SEC", 1200),
            (config, "FULL_SUITE_TIMEOUT_SEC", 600),
            (measure, "LOCK_YIELD_SEC", 0.2),
            (measure, "LOCK_OWN_PAUSE_SEC", 0.5),
            (measure, "LOCK_POLL_SEC", 0.2),
        ):
            stack.enter_context(patch.object(obj, name, value))
        yield


def invoke(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = measure.cmd_measure([str(x) for x in args])
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def snapshot(directory):
    return {str(p.relative_to(directory)): p.read_bytes()
            for p in directory.rglob("*") if p.is_file()}


def decoded(files, name):
    return json.loads(files[name])


def outcomes(files):
    names, rows = {}, []
    for line in files["outcomes.tsv"].decode().splitlines():
        if line.startswith("# "):
            short, full = line[2:].split("\t", 1)
            names[short] = full
        elif line:
            mutation, scope, seed, run, name, outcome = line.split("\t")
            rows.append((mutation, scope, seed, int(run), names[name], outcome))
    return rows


def report_number(text, labels):
    """Число рядом с названием поля; допускаются двоеточие, таблица и единицы."""
    for label in labels:
        match = re.search(label + r"[^\d\n]*([0-9]+(?:[.,][0-9]+)?)", text, re.IGNORECASE)
        if match:
            return float(match.group(1).replace(",", "."))
    raise AssertionError(f"нет числового поля {labels}: {text}")


def shared():
    """Ленивые факты; ожидания не вычисляются, частичный результат не кешируется."""
    global _SHARED
    if _SHARED is not None:
        owner, data = _SHARED
        return pickle.loads(data)
    owner = tempfile.TemporaryDirectory(prefix="measure-acceptance-")
    root = Path(owner.name)
    event_path = root / "process-events.jsonl"
    repo, first, second, declared = prepare(root, event_path)
    full = root / "full"
    map_dir = root / "logs/measure" / ("map-" + first[:12])
    map_file = map_dir / "map.json"
    args = [CALC, "--rev", first, "--map", str(map_file), "--declared",
            str(declared), "--wait-lock", "1", "--procs", "4", "--out", str(full)]
    jobs, windows = [], []
    original_job = measure.run_job
    original_acquire, original_release = suite_lock.acquire, suite_lock.release
    def job(copy, revision, job, window):
        jobs.append(job)
        return original_job(copy, revision, job, window)
    def acquire(*a, **kw):
        result = original_acquire(*a, **kw)
        if result is None:
            windows.append([time.monotonic(), None])
        return result
    def release():
        if windows and windows[-1][1] is None:
            windows[-1][1] = time.monotonic()
        return original_release()
    with environment(root, repo), patch.object(measure, "run_job", job), patch.object(suite_lock, "acquire", acquire), patch.object(suite_lock, "release", release):
        mapped = invoke(["--map-only", "--rev", first, "--procs", "4"])
        map_files = snapshot(map_dir)
        map_jobs = tuple(jobs)
        jobs.clear()
        windows.clear()
        event_start = len(event_path.read_text().splitlines())
        measured = invoke(args)
        files = snapshot(full)
        status = git(repo, "status", "--porcelain")
        worktrees = git(repo, "worktree", "list", "--porcelain")
        lock_exists = suite_lock.path().exists()
        events = [json.loads(line) for line in event_path.read_text().splitlines()[event_start:]]
        alive = []
        for pid in {row[1] for row in events}:
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                continue
            alive.append(pid)
    data = dict(root=root, repo=repo, first=first, second=second, declared=declared,
                full=full, map_file=map_file, args=args, mapped=mapped,
                measured=measured, files=files, map_files=map_files,
                jobs=tuple(jobs), map_jobs=map_jobs, windows=tuple(windows),
                status=status, worktrees=worktrees, lock_exists=lock_exists,
                events=events, alive=alive)
    _SHARED = (owner, pickle.dumps(data))
    return pickle.loads(_SHARED[1])


def test_ac5_real_measure():
    """Три функции и заявленный патч проходят полный путь с настоящим исполнителем.

    Ловит мутацию: включённый test_child, потерянный declared или ошибочный
    контроль прочих меняют перечни плана и паспорта; забытая уборка видна в снимке.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    assert data["measured"][0] == 0, data["measured"]
    files = data["files"]
    plan = decoded(files, "plan.json")
    passport = decoded(files, "passport.json")
    result = passport["result"]
    mutations = plan["mutations"]
    mechanical = {int(n): m for n, m in mutations.items() if m["kind"] != "заявленная"}
    declared = {int(n): m for n, m in mutations.items() if m["kind"] == "заявленная"}
    assert len(mechanical) == 13
    assert len(declared) == 1
    assert all(job.ids is not None for job in data["jobs"])
    fast, slow, label, note, child = IDS
    for n, mutation in mechanical.items():
        function = mutation["functions"][0][1]
        expected = {"price": {fast, slow}, "label": {fast, slow, label},
                    "note": {fast, slow, label, note}}[function]
        assert set(mutation["tests"]) == expected
        assert child not in mutation["tests"]
    assert result["tests"][slow]["verdict"] == "избыточен"
    for tid in (label, note):
        assert result["tests"][tid]["verdict"] == "единственный ловит"
    for tid in (fast, child):
        assert result["tests"][tid]["verdict"] == "не судим"
    for tid in IDS:
        assert plan["tests"][tid]["python_processes"] == (1 if tid == child else 0)
    required = {(m["functions"][0][1], m["kind"]) for m in mechanical.values()}
    assert {("note", "возврат None"), ("note", "константа наоборот"),
            ("price", "вызов удалён"), ("label", "вызов удалён")} <= required
    price_caught = {n for n, m in mechanical.items()
                    if m["functions"][0][1] == "price" and m["kind"] != "вызов удалён"}
    assert len(price_caught) == 4
    assert all(result["tests"][slow]["holders"][str(n)] == fast for n in price_caught)
    for n, mutation in mechanical.items():
        function = mutation["functions"][0][1]
        if function == "note" and mutation["kind"] in ("возврат None", "константа наоборот"):
            assert all(n in result["caught"][tid] for tid in (fast, slow, label, note))
            assert n not in result["not_executed"]
        if mutation["kind"] == "вызов удалён" and function in ("price", "label"):
            assert n in result["not_caught_by_file"]
            assert (n in result["not_caught_by_anyone"]) == (function == "label")
    assert "tests/test_red.py::test_always_red" in result["unfit_others"]
    number = next(iter(declared))
    assert all(number in result["caught"][tid] for tid in (fast, slow))
    rows = outcomes(files)
    assert sorted((r[2], r[3], r[5]) for r in rows if r[0] == "control" and r[1] == "file" and r[4] == note) == [
        ("s1", 1, "passed"), ("s1", 2, "passed"), ("s2", 1, "passed"),
        ("s2", 2, "passed"), ("s3", 1, "passed"), ("s3", 2, "passed")]
    expected_patches = {f"patches/mutation-{int(n):03d}.diff" for n in mutations}
    assert {name for name in files if name.startswith("patches/")} == expected_patches
    with tempfile.TemporaryDirectory(prefix="measure-patches-") as directory:
        independent = Path(directory)
        git(independent, "init", "-q")
        git(independent, "fetch", "-q", str(data["repo"]), data["first"])
        git(independent, "checkout", "-q", "FETCH_HEAD")
        for name in sorted(expected_patches):
            patch_file = independent / "snapshot.diff"
            patch_file.write_bytes(files[name])
            git(independent, "apply", "--check", str(patch_file))
    for name in ("plan.json", "outcomes.tsv", "passport.json", "passport.md", "mutations.diff"):
        assert files[name]
        lines = [line for line in data["measured"][1].splitlines() if "doc-commit" in line]
        assert sum(str(data["full"] / name) in line and "docs/research/test-consolidation/test_calc/" + name in line for line in lines) == 1
    assert len(lines) == 5
    assert str(os.getpid()) in data["measured"][1]
    assert data["status"] == ""
    assert data["worktrees"].count("worktree ") == 1
    assert not data["lock_exists"]
    assert not data["alive"]
    assert data["events"], "наблюдатель не записал ни одного процесса полного замера"
    active = set()
    for kind, pid, stamp in sorted(data["events"], key=lambda row: row[2]):
        if kind == "start":
            active.add(pid)
        else:
            active.remove(pid)
        assert len(active) <= 4
    assert not active
    report = files["passport.md"].decode()
    assert report_number(report, ("число окон", "окна", "окон")) == len(data["windows"])
    observed_seconds = sum(end - start for start, end in data["windows"])
    reported_seconds = report_number(report, ("секунд под замком", "под замком", "lock_seconds"))
    assert abs(reported_seconds - observed_seconds) <= 1 + len(data["windows"]) * 0.1
    assert report_number(report, ("заявленных", "заявленные мутации")) == 1
    for tid in IDS:
        rows = [line.split(tid, 1)[1] for line in report.splitlines() if tid in line]
        assert any(result["tests"][tid]["verdict"] in line for line in rows)
        assert any(any(abs(float(value.replace(",", ".")) - plan["tests"][tid]["cost"]) <= 0.01
                       for value in re.findall(r"\d+(?:[.,]\d+)?", line)) for line in rows)


def test_ac6_real_map_and_read_refusals(tmp_path):
    """Сбор кольца повторяется общим порядком; плохой вход не берёт замок.

    Ловит мутацию: потеря общего сбора убирает test_ring; ранние отказы,
    перенесённые после acquire, оставляют обращение к замку либо каталог.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    assert data["mapped"][0] == 0, data["mapped"]
    mapping = decoded(data["map_files"], "map.json")
    expected = set(IDS) | {"tests/test_other.py::test_note_logged", "tests/test_red.py::test_always_red", "tests/test_ring.py::test_ring"}
    assert expected <= set(mapping["tests"])
    assert "tests/test_ring.py" in mapping["general_order_files"]
    assert mapping["tests"]["tests/test_red.py::test_always_red"]["outcome"] == "failed"
    assert mapping["tests"][IDS[-1]]["python_processes"] == 1
    assert "passport.json" not in data["map_files"]
    malformed = tmp_path / "bad.json"
    malformed.write_text("not json")
    bad_patch = tmp_path / "bad-patch"
    bad_patch.mkdir()
    (bad_patch / "mutation-001.diff").write_text("invalid patch")
    forbidden = tmp_path / "forbidden-patch"
    forbidden.mkdir()
    source = git(data["repo"], "show", data["first"] + ":" + CALC)
    forbidden_diff = "".join(difflib.unified_diff(
        source.splitlines(True), source.replace("import subprocess", "import subprocess # changed", 1).splitlines(True),
        fromfile="a/" + CALC, tofile="b/" + CALC))
    (forbidden / "mutation-001.diff").write_text(forbidden_diff)
    git(data["repo"], "apply", "--check", str(forbidden / "mutation-001.diff"))
    cases = [
        [CALC, "--no-declared", "--rev", data["second"], "--map", data["map_file"]],
        [CALC, "--no-declared", "--rev", data["first"], "--map", malformed],
        [CALC, "--no-declared", "--rev", "f" * 40],
        ["tests/test_none.py", "--no-declared", "--rev", data["first"]],
        [CALC, "--declared", bad_patch, "--rev", data["first"]],
        [CALC, "--declared", forbidden, "--rev", data["first"]],
    ]
    with environment(data["root"], data["repo"]):
        for index, args in enumerate(cases):
            out = tmp_path / str(index)
            with patch.object(suite_lock, "acquire", wraps=suite_lock.acquire) as acquire:
                result = invoke([*args, "--out", out])
            assert result[0] == measure.EXIT_REFUSAL == 2, result
            assert result[2].strip()
            acquire.assert_not_called()
            assert not out.exists()
            assert not suite_lock.path().exists()


def test_ac7_resume_three_jobs(tmp_path):
    """Удаление трёх статусов восстанавливает только три задания и тот же паспорт.

    Ловит мутацию: игнорирование сохранённых результатов повторяет лишние
    задания, пересчёт плана меняет его байты, сверка только параметров
    принимает испорченный план или карту.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    full = data["full"]
    # Формат статуса — существующий исполнитель ТБ1а-2, не устройство cmd_measure.
    statuses = sorted((full / "jobs").glob("*.status.json"))
    assert len(statuses) >= 3
    removed_keys = {path.name.removesuffix(".status.json") for path in statuses[:3]}
    for path in statuses[:3]:
        path.unlink()
    for name in ("passport.json", "passport.md"):
        (full / name).unlink()
    watched = (full / "plan.json", data["map_file"])
    before_stats = [(p.stat().st_ino, p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in watched]
    plan_before = (full / "plan.json").read_bytes()
    map_before = data["map_file"].read_bytes()
    with environment(data["root"], data["repo"]):
        with patch.object(measure, "run_job", wraps=measure.run_job) as run:
            result = invoke(data["args"])
        assert result[0] == 0, result
        assert run.call_count == 3
        assert {call.args[2].key for call in run.call_args_list} == removed_keys
        assert [(p.stat().st_ino, p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in watched] == before_stats
        assert (full / "plan.json").read_bytes() == plan_before
        assert data["map_file"].read_bytes() == map_before
        assert json.loads((full / "passport.json").read_bytes())["result"] == decoded(data["files"], "passport.json")["result"]
        for target in ("plan.json", "map.json"):
            copied = tmp_path / target.replace(".", "-")
            shutil.copytree(full, copied)
            map_copy = tmp_path / ("external-" + target)
            map_copy.write_bytes(map_before)
            changed = copied / target if target == "plan.json" else map_copy
            changed.write_bytes(changed.read_bytes() + b" ")
            args = list(data["args"])
            args[args.index("--out") + 1] = str(copied)
            args[args.index("--map") + 1] = str(map_copy)
            before = snapshot(copied)
            with patch.object(suite_lock, "acquire", wraps=suite_lock.acquire) as acquire:
                refused = invoke(args)
            assert refused[0] == measure.EXIT_REFUSAL, refused
            assert ("plan.json" if target == "plan.json" else "карт") in refused[2]
            acquire.assert_not_called()
            assert snapshot(copied) == before


def controlled(root, sources, entries, respond, extra=(), declared_patches=None, outside_tests=None, queue_result=None, outside_files=None):
    """Настоящие правила и очередь с управляемым исполнением публичного run_job."""
    repo = root / "repo"
    repo.mkdir(parents=True)
    for name, text in {"orchestrator/__init__.py": "", CALC: "def test_placeholder(): pass\n", **sources}.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Controlled stand")
    git(repo, "config", "user.email", "stand@example.invalid")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "controlled")
    revision = git(repo, "rev-parse", "HEAD").strip()
    mapping = root / "map.json"
    mapping.write_text(json.dumps(dict(revision=revision, seed="s1", tests=entries,
                        outside_tests=outside_tests or {}, outside_files=outside_files or {}, general_order_files=[])))
    out = root / "out"
    declaration = ["--no-declared"]
    if declared_patches is not None:
        declared_dir = root / "declared"
        declared_dir.mkdir()
        for name, content in declared_patches.items():
            path = declared_dir / name
            path.write_bytes(content)
            git(repo, "apply", "--check", str(path))
        declaration = ["--declared", declared_dir]
    calls, queues, passports, accounting = [], [], [], []
    ticks = [0]
    counts = {}
    def run(copy, rev, job, window):
        calls.append(job)
        records = []
        for tid in job.ids:
            key = (bool(job.overlay), tuple(sorted(job.overlay.items())), job.seed, tid)
            counts[key] = counts.get(key, 0) + 1
            facts = respond(job, tid, counts[key])
            if facts is None:
                continue
            outcome, cost, functions, processes = facts
            records.append({"kind": "start", "id": tid})
            for stage in ("setup", "call", "teardown"):
                records.append(dict(kind="stage", id=tid, stage=stage,
                    outcome=outcome if stage == "call" else "passed",
                    duration=cost if stage == "call" else 0, timeout=False))
            records.append(dict(kind="map", id=tid, functions=functions,
                                processes=processes, python_processes=processes))
        ticks[0] += 1
        status = measure.job_status(job.ids, records, False)
        return dict(status=status["status"], tests=status["tests"], records=records, seconds=1)
    class Window:
        def __init__(self):
            self.taken_at = ticks[0]
            self.deadline = ticks[0] + 600
            self.released_at = None
        def clock(self):
            return ticks[0]
        def close(self):
            self.released_at = ticks[0]
    def windows(*a, **kw):
        while True:
            yield Window()
    original_queue, original_passport = measure.run_queue, measure.passport
    def queue(jobs, *args, **kwargs):
        queues.append(tuple(jobs))
        result = original_queue(jobs, *args, **kwargs)
        result = queue_result(jobs, result) if queue_result else result
        accounting.append((result["windows"], result["lock_seconds"]))
        return result
    def passport(plan, records):
        passports.append(pickle.loads(pickle.dumps((plan, records))))
        return original_passport(plan, records)
    with environment(root, repo), patch.object(measure, "make_copies", return_value=[root / "copy"]), patch.object(measure, "lock_windows", windows), patch.object(measure, "run_job", run), patch.object(measure, "run_queue", queue), patch.object(measure, "passport", passport):
        result = invoke([CALC, *declaration, "--rev", revision, "--map", mapping,
                         "--out", out, *extra])
    return dict(result=result, files=snapshot(out), calls=calls, queues=queues,
                passports=passports, revision=revision, accounting=accounting)


def test_ac5_control_union_median_process_maximum(tmp_path):
    """Промежуточный контроль добавляет G, исходная карта сохраняет F.

    Ловит мутацию: замена объединения последним контролем теряет F/G,
    среднее вместо медианы даёт 8, максимум только контролей теряет 9.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    tid = IDS[0]
    f, g = ["orchestrator/a.py", "F"], ["orchestrator/a.py", "G"]
    source = "def F(n):\n    return n > 1\n\ndef G(n):\n    return n < 2\n"
    for mapped_processes in (1, 9):
        entries = {tid: dict(outcome="passed", cost=100, functions=[f],
                   processes=mapped_processes, python_processes=mapped_processes)}
        def respond(job, test, occurrence):
            if job.overlay:
                return "passed", 1, [], 0
            index = ("s1", "s2", "s3").index(job.seed) * 2 + occurrence - 1
            return "passed", [1, 7, 3, 5, 9, 23][index], ([g] if index == 2 else []), [0, 1, 7, 2, 1, 0][index]
        data = controlled(tmp_path / str(mapped_processes), {"orchestrator/a.py": source}, entries, respond)
        assert data["result"][0] == 0, data["result"]
        plan = decoded(data["files"], "plan.json")
        assert set(map(tuple, plan["tests"][tid]["functions"])) == {tuple(f), tuple(g)}
        assert plan["tests"][tid]["cost"] == 6
        assert plan["tests"][tid]["python_processes"] == max(7, mapped_processes)
        assert set(map(tuple, plan["functions"])) == {tuple(f), tuple(g)}
        assert all(m["tests"] == [tid] for m in plan["mutations"].values())
        actual_plan, records = data["passports"][-1]
        assert actual_plan["tests"][tid]["cost"] == 6
        assert actual_plan["tests"][tid]["python_processes"] == max(7, mapped_processes)
        assert decoded(data["files"], "passport.json")["result"] == json.loads(json.dumps(measure.passport(actual_plan, records)))
        text = data["files"]["passport.md"].decode()
        lines = [line for line in text.splitlines() if tid in line]
        assert any(str(max(7, mapped_processes)) in line.split(tid, 1)[1] for line in lines), text


def test_ac5_sample_selection_and_missing_functions(tmp_path):
    """Выборка H различает зерно и ключ, E и Z остаются пропусками с причинами.

    Ловит мутацию: все места вместо четырёх, потерянное зерно/ключ либо
    фиктивная мутация для pass расходятся с выборкой и перечнем пропусков.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    source = "def H(n):\n    a = n > 1\n    b = n > 2\n    c = n > 3\n    d = n > 4\n    e = n > 5\n    return True\n\ndef E():\n    pass\n"
    for index, (seed, path) in enumerate(((20261204, "orchestrator/a.py"), (20261205, "orchestrator/a.py"), (20261204, "orchestrator/b.py"))):
        functions = [[path, name] for name in ("H", "E", "Z")]
        entries = {IDS[0]: dict(outcome="passed", cost=1, functions=functions, processes=0, python_processes=0)}
        def respond(job, tid, occurrence):
            return "passed", 1, functions, 0
        data = controlled(tmp_path / str(index), {path: source}, entries, respond,
                          ["--per-function", "4", "--sample-seed", str(seed)])
        assert data["result"][0] == 0, data["result"]
        plan = decoded(data["files"], "plan.json")
        sites = measure.mutation_sites(source, "H")
        expected = measure.pick_mutations(sites, 4, str(seed), path + "::H")
        mutations = sorted(plan["mutations"].values(), key=lambda m: m["number"])
        assert len(mutations) == 4
        for actual, site in zip(mutations, expected):
            for field in ("kind", "line", "col", "end_line", "end_col", "replacement", "original", "def_offset"):
                assert actual[field] == site[field]
        skipped = {name: reason for p, name, reason in plan["skipped"] if p == path}
        assert skipped["E"] and skipped["Z"] and skipped["E"] != skipped["Z"]


def test_ac5_split_jobs_and_collect_all_parts(tmp_path):
    """Порог 560 секунд разделяет только два дорогих входа и сохраняет оба исхода.

    Ловит мутацию: урезание limit вместо деления оставляет два id в одной
    части; сбор одного результата теряет passed второго теста в TSV/паспорте.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    t1, t2 = IDS[:2]
    function = ["orchestrator/a.py", "F"]
    for cost, limits in ((226, [560]), (227, [335, 335]), (300, [408, 408])):
        entries = {tid: dict(outcome="passed", cost=cost, functions=[function], processes=0, python_processes=0) for tid in (t1, t2)}
        def respond(job, tid, occurrence):
            return ("failed" if job.overlay and tid == t1 else "passed"), cost, [function], 0
        data = controlled(tmp_path / str(cost), {"orchestrator/a.py": "def F(n):\n    return n > 1\n"}, entries, respond)
        assert data["result"][0] == 0, data["result"]
        mutation_jobs = [job for batch in data["queues"] for job in batch if job.overlay and job.seed == "s1"]
        first_overlay = mutation_jobs[0].overlay
        matching = [job for job in mutation_jobs if job.overlay == first_overlay]
        first_group = matching[0].group
        first = [job for job in matching if job.group == first_group]
        assert [tid for job in first for tid in job.ids] == [t1, t2]
        assert [job.limit if job.limit is not None else measure.job_limit(job.cost) for job in first] == limits
        assert len({job.key for job in first}) == len(first)
        assert all(job.seed == "s1" and job.group == first_group for job in first)
        assert all((job.limit if job.limit is not None else measure.job_limit(job.cost)) <= 560 for job in mutation_jobs)
        repeat = [job for job in matching if job.group != first_group]
        assert [tid for job in repeat for tid in job.ids] == [t1]
        rows = outcomes(data["files"])
        numbers = {r[0] for r in rows if r[0] != "control" and r[1:4] == ("file", "s1", 1)}
        plan_numbers = set(decoded(data["files"], "plan.json")["mutations"])
        assert numbers == plan_numbers
        assert len({tuple(sorted(job.overlay.items())) for job in mutation_jobs}) == len(plan_numbers)
        for number in numbers:
            assert sorted((r[4], r[5]) for r in rows if r[:4] == (number, "file", "s1", 1)) == sorted([(t1, "failed"), (t2, "passed")])
            plan, records = data["passports"][-1]
            selected = [r for r in records if str(r["mutation"]) == number and r["scope"] == "file" and r["seed"] == "s1" and r["run"] == 1]
            assert sorted((r["id"], r["outcome"]) for r in selected) == sorted([(t1, "failed"), (t2, "passed")])


def test_ac6_general_order_controls_without_mutations(tmp_path):
    """Сохранённая карта кольца запускает шесть контролей общим порядком.

    Ловит мутацию: отдельный сбор кольца снова красен, новый сбор карты
    либо мутационный этап добавляют исполнения сверх шести контролей.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    out = tmp_path / "ring"
    jobs = []
    original = measure.run_job
    def run(copy, revision, job, window):
        jobs.append(job)
        return original(copy, revision, job, window)
    with environment(data["root"], data["repo"]), patch.object(measure, "run_job", run):
        result = invoke(["tests/test_ring.py", "--no-declared", "--rev", data["first"], "--map", data["map_file"], "--out", out])
    assert result[0] == 0, result
    assert len(jobs) == 6
    for job in jobs:
        assert list(job.paths) == ["tests/test_calc.py", "tests/test_other.py", "tests/test_red.py", "tests/test_ring.py"]
        assert list(job.ids) == ["tests/test_ring.py::test_ring"]
        assert not job.overlay
    files = snapshot(out)
    assert decoded(files, "plan.json")["mutations"] == {}
    assert decoded(files, "passport.json")["result"]["tests"]["tests/test_ring.py::test_ring"]["verdict"] == "не судим"
    assert "заявленные мутации не поданы" in files["passport.md"].decode()
    assert "--no-declared" in files["passport.md"].decode()
    with environment(data["root"], data["repo"]), patch.object(suite_lock, "acquire", wraps=suite_lock.acquire) as acquire, patch.object(measure, "run_job", wraps=original) as repeated:
        result = invoke(["tests/test_ring.py", "--no-declared", "--rev", data["first"],
                         "--map", data["map_file"], "--out", out])
    assert result[0] == 0, result
    acquire.assert_not_called()
    repeated.assert_not_called()


def test_ac7_parameter_changes_and_allowed_execution_options(tmp_path):
    """Копии завершённого замера различают параметры данных и параметры исполнения.

    Ловит мутацию: сравнение только per-function пропускает зёрна/патчи;
    сравнение всей CLI отклоняет допустимые procs и wait-lock.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    cases = [
        ("--seeds", "a,b,c", ("seeds", "зёр", "зер")),
        ("--sample-seed", "20261205", ("sample", "выборк")),
        ("--per-function", "9", ("per-function", "на функцию")),
        ("file", "tests/test_other.py", ("test_file", "файл")),
        ("--rev", data["second"], ("revision", "--rev", "ревиз")),
        ("declared-add", "", ("declared", "заявлен")),
        ("declared-remove", "", ("declared", "заявлен")),
        ("declared-bytes", "", ("declared", "заявлен")),
        ("no-declared", "", ("declared", "заявлен")),
    ]
    with environment(data["root"], data["repo"]):
        for index, (key, value, diagnostic) in enumerate(cases):
            root = tmp_path / str(index)
            root.mkdir()
            out = root / "out"
            out.mkdir()
            for name, content in data["files"].items():
                target = out / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            map_file = root / "map.json"
            map_file.write_bytes(data["map_files"]["map.json"])
            declared = root / "declared"
            shutil.copytree(data["declared"], declared)
            args = list(data["args"])
            args[args.index("--out") + 1] = str(out)
            args[args.index("--map") + 1] = str(map_file)
            args[args.index("--declared") + 1] = str(declared)
            if key == "file":
                args[0] = value
            elif key.startswith("declared-"):
                original = declared / "mutation-001.diff"
                if key == "declared-add":
                    (declared / "mutation-002.diff").write_bytes(original.read_bytes())
                elif key == "declared-remove":
                    original.unlink()
                else:
                    original.write_text(original.read_text().replace("n * 8", "n * 7"))
            elif key == "no-declared":
                offset = args.index("--declared")
                args[offset:offset+2] = ["--no-declared"]
            else:
                if key in args:
                    args[args.index(key) + 1] = value
                else:
                    args.extend([key, value])
                if key == "--rev":
                    mapping = json.loads(map_file.read_bytes())
                    mapping["revision"] = value
                    map_file.write_text(json.dumps(mapping))
            before = snapshot(out)
            with patch.object(suite_lock, "acquire", wraps=suite_lock.acquire) as acquire:
                result = invoke(args)
            assert result[0] == measure.EXIT_REFUSAL, result
            assert any(word in result[2] for word in diagnostic), result
            if key == "--rev":
                assert any(word in result[2] for word in ("ревиз", "revision", "--rev")), result
                assert "карт" not in result[2] and "map" not in result[2], result
            acquire.assert_not_called()
            assert snapshot(out) == before
        for index, changes in enumerate((("--procs", "1"), ("--wait-lock", "0"), ("--procs", "1", "--wait-lock", "0"))):
            out = tmp_path / ("allowed-" + str(index))
            out.mkdir()
            for name, content in data["files"].items():
                path = out / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            args = list(data["args"])
            args[args.index("--out") + 1] = str(out)
            for key, value in zip(changes[::2], changes[1::2]):
                args[args.index(key) + 1] = value
            statuses = sorted((out / "jobs").glob("*.status.json"))
            assert statuses
            missing_key = statuses[0].name.removesuffix(".status.json")
            statuses[0].unlink()
            watched = (out / "plan.json", data["map_file"])
            before_stats = [(p.stat().st_ino, p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in watched]
            with patch.object(measure, "run_job", wraps=measure.run_job) as run:
                result = invoke(args)
            assert result[0] == 0, result
            assert [call.args[2].key for call in run.call_args_list] == [missing_key]
            assert [(p.stat().st_ino, p.stat().st_mtime_ns, p.stat().st_ctime_ns) for p in watched] == before_stats
            assert (out / "plan.json").read_bytes() == data["files"]["plan.json"]
            assert data["map_file"].read_bytes() == data["map_files"]["map.json"]


def test_ac7_busy_lock_is_not_released(tmp_path):
    """Чужой для команды замок остаётся на месте после отказа без ожидания.

    Ловит мутацию: безусловная уборка снимает замок, которого команда не брала;
    после освобождения тестом отказ не должен мешать продолжению.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    out = tmp_path / "locked"
    args = ["tests/test_ring.py", "--no-declared", "--rev", data["first"], "--map", data["map_file"], "--out", out]
    with environment(data["root"], data["repo"]):
        assert suite_lock.acquire(None, kind=suite_lock.KIND_EXTERNAL, reason="занято тестом") is None
        try:
            before = suite_lock.path().read_bytes()
            result = invoke(args)
            assert result[0] == measure.EXIT_LOCK_BUSY == 3, result
            assert "занято тестом" in result[2]
            assert "--out" in result[2] and str(out) in result[2]
            assert suite_lock.path().read_bytes() == before
        finally:
            suite_lock.release()
        assert invoke(args)[0] == 0


def test_ac5_declared_multiple_files_and_module_level(tmp_path):
    """Два патча связываются со всеми затронутыми функциями и пригодными тестами.

    Ловит мутацию: чтение лишь первого файла теряет T2, игнорирование
    уровня модуля теряет T3, отсутствие фильтра контроля добавляет T4.
    Обратный порядок создания файлов различает нумерацию по именам.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    a, b = "orchestrator/a.py", "orchestrator/b.py"
    sources = {
        a: "FLAG = 1\n\ndef F(n):\n    return n > 1\n\ndef H(n):\n    return n < 4\n",
        b: "def G(n):\n    return n < 2\n",
    }
    t1, t2, t3, t4 = IDS[:4]
    functions = {t1: [[a, "F"]], t2: [[b, "G"]],
                 t3: [[a, "H"]], t4: [[a, "F"]]}
    entries = {tid: dict(outcome="passed", cost=1, functions=value,
                        processes=0, python_processes=0)
               for tid, value in functions.items()}
    def difference(path, before, after):
        return "".join(difflib.unified_diff(before.splitlines(True),
                      after.splitlines(True), fromfile="a/" + path,
                      tofile="b/" + path)).encode()
    multifile = (difference(a, sources[a], sources[a].replace("n > 1", "n >= 1"))
                 + difference(b, sources[b], sources[b].replace("n < 2", "n <= 2")))
    module = difference(a, sources[a], sources[a].replace("FLAG = 1", "FLAG = 2"))
    patches = {"mutation-020.diff": module, "mutation-010.diff": multifile}
    def respond(job, tid, occurrence):
        return ("failed" if tid == t4 else "passed"), 1, functions[tid], 0
    data = controlled(tmp_path, sources, entries, respond, declared_patches=patches)
    assert data["result"][0] == 0, data["result"]
    plan = decoded(data["files"], "plan.json")
    mutations = sorted(plan["mutations"].values(), key=lambda m: m["number"])
    declared = [m for m in mutations if m["kind"] == "заявленная"]
    mechanical = [m for m in mutations if m["kind"] != "заявленная"]
    assert [m["declared_file"] for m in declared] == ["mutation-010.diff", "mutation-020.diff"]
    assert [m["number"] for m in declared] == [len(mechanical) + 1, len(mechanical) + 2]
    assert set(declared[0]["tests"]) == {t1, t2}
    assert set(map(tuple, declared[0]["functions"])) == {(a, "F"), (b, "G")}
    assert set(declared[1]["tests"]) == {t1, t2, t3}
    assert (a, measure.MODULE_LEVEL) in set(map(tuple, declared[1]["functions"]))
    f_mutations = [m for m in mechanical if [a, "F"] in m["functions"]]
    assert f_mutations
    assert all(set(m["tests"]) == {t1} for m in f_mutations)
    assert all(t4 not in m["tests"] for m in mutations)
    for mutation in declared:
        name = f"patches/mutation-{mutation['number']:03d}.diff"
        assert data["files"][name] == patches[mutation["declared_file"]]
    assert t4 in decoded(data["files"], "passport.json")["result"]["excluded"]


def test_ac6_incomplete_map_and_interrupted_resume(tmp_path):
    """Сохранённое A переживает прерывание, причины B/C/D не смешиваются.

    Ловит мутацию: повторное исполнение A видно в журнале продолжения;
    повтор только B вместо общего порядка меняет paths, потеря причин
    или выдача частичной карты за полную меняет карту и код завершения.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    import signal
    repo = tmp_path / "repo"
    repo.mkdir()
    paths = ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py", "tests/test_d.py"]
    for path in paths:
        target = repo / path
        target.parent.mkdir(exist_ok=True)
        target.write_text("def test_value():\n    pass\n")
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "Map stand")
    git(repo, "config", "user.email", "stand@example.invalid")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "map inputs")
    revision = git(repo, "rev-parse", "HEAD").strip()
    calls = []
    interruption = [False]
    a_id = paths[0] + "::test_value"
    def run(copy, rev, job, window):
        calls.append(job)
        selected = list(job.select_paths or job.paths)
        if interruption[0] and paths[1] in selected:
            interruption[0] = False
            raise measure.Interrupted(signal.SIGTERM)
        records = []
        if paths[0] in selected:
            records.append(dict(kind="start", id=a_id))
            records.extend(dict(kind="stage", id=a_id, stage=stage,
                           outcome="passed", duration=1, timeout=False)
                           for stage in ("setup", "call", "teardown"))
            records.append(dict(kind="map", id=a_id, functions=[], processes=0, python_processes=0))
        if paths[1] in selected:
            records.append({"kind": "collect-error", "path": paths[1]})
        result = measure.job_status(None, records, paths[3] in selected)
        return dict(status=result["status"], tests=result["tests"], records=records, seconds=1)
    with environment(tmp_path, repo), patch.object(measure, "run_job", run):
        complete = tmp_path / "complete"
        baseline = invoke(["--map-only", "--rev", revision, "--procs", "1", "--out", complete])
        assert baseline[0] == 0, baseline
        mapping = json.loads((complete / "map.json").read_bytes())
        assert a_id in mapping["tests"]
        for path, reason in zip(paths[1:], ("ошибка сбора и при повторе", "нет записей", "предел времени")):
            assert mapping["outside_files"][path] == reason
        assert len(calls) == 5
        repeats = [job for job in calls if len(job.paths) > 1]
        assert len(repeats) == 1
        assert list(repeats[0].paths) == paths
        assert list(repeats[0].select_paths) == [paths[1]]
        from orchestrator import suite_hold
        assert repeats[0].limit == measure.max_job_limit(suite_hold.limit_bound())
        assert all(job.ids is None and job.record_map for job in calls)
        for job in calls:
            if len(job.paths) == 1:
                assert job.limit == measure.MAP_JOB_LIMIT_SEC
        resumed = tmp_path / "resumed"
        args = ["--map-only", "--rev", revision, "--procs", "1", "--out", resumed]
        calls.clear()
        interruption[0] = True
        stopped = invoke(args)
        assert stopped[0] == 143, stopped
        a_jobs = [job for job in calls if list(job.paths) == [paths[0]]]
        assert len(a_jobs) == 1
        a_status = resumed / "jobs" / (a_jobs[0].key + ".status.json")
        assert a_status.exists()
        status_before = a_status.read_bytes()
        calls.clear()
        result = invoke(args)
        assert result[0] == 0, result
        assert all(list(job.paths) != [paths[0]] for job in calls)
        assert a_status.read_bytes() == status_before
        final = json.loads((resumed / "map.json").read_bytes())
        for key in ("tests", "outside_files", "outside_tests", "general_order_files"):
            assert final[key] == mapping[key]
        for path in paths[1:]:
            out = tmp_path / ("empty-" + Path(path).stem)
            result = invoke([path, "--no-declared", "--rev", revision,
                             "--map", complete / "map.json", "--out", out])
            assert result[0] == measure.EXIT_REFUSAL, result
            assert result[2].strip()
            assert not (out / "passport.json").exists()


def test_ac7_no_declared_to_declared_refuses_before_lock(tmp_path):
    """Завершённый замер кольца без патчей не принимает появившийся declared.

    Ловит мутацию: односторонняя сверка признака no_declared разрешает
    новые патчи и меняет сохранённое состояние вместо отказа до замка.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    out = tmp_path / "no-declared"
    args = ["tests/test_ring.py", "--no-declared", "--rev", data["first"],
            "--map", data["map_file"], "--out", out]
    with environment(data["root"], data["repo"]):
        initial = invoke(args)
        assert initial[0] == 0, initial
        before = snapshot(out)
        offset = args.index("--no-declared")
        args[offset:offset + 1] = ["--declared", data["declared"]]
        with patch.object(suite_lock, "acquire", wraps=suite_lock.acquire) as acquire:
            refused = invoke(args)
        assert refused[0] == measure.EXIT_REFUSAL, refused
        assert any(word in refused[2] for word in ("declared", "заявлен")), refused
        acquire.assert_not_called()
        assert snapshot(out) == before


def test_ac7_executor_errors_preserve_status_and_clean_resources(tmp_path):
    """После сохранённого контроля ошибка следующего задания проходит настоящую уборку.

    Ловит мутацию: необработанная ошибка теряет код 2; удалённый статус
    повторяет завершённый контроль; пропущенная уборка оставляет копию или замок.
    До ошибки наблюдаются настоящий процесс pytest, копии и взятый замок.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    for index, error in enumerate((measure.QueueStalled("очередь остановлена"),
                                   measure.DirtyCopy(["unexpected.py"]),
                                   measure.GitTimeout("status", "stand-copy"))):
        out = tmp_path / str(index)
        args = ["tests/test_ring.py", "--no-declared", "--rev", data["first"],
                "--map", data["map_file"], "--out", out, "--procs", "1"]
        calls, saved, resources = [], {}, []
        original = measure.run_job
        def run(copy, revision, job, window):
            calls.append(job.key)
            if len(calls) == 2:
                saved.update(snapshot(out / "jobs"))
                resources.append((Path(copy), Path(copy).exists(), suite_lock.path().exists()))
                raise error
            return original(copy, revision, job, window)
        events_path = data["root"] / "process-events.jsonl"
        event_offset = len(events_path.read_text().splitlines())
        with environment(data["root"], data["repo"]), patch.object(measure, "run_job", run):
            result = invoke(args)
            assert result[0] == measure.EXIT_REFUSAL, result
            assert str(error) in result[2], result
            assert len(calls) == 2
            assert any(name.endswith(".status.json") for name in saved)
            assert snapshot(out / "jobs").items() >= saved.items()
            assert resources and all(existed and locked for _, existed, locked in resources)
            assert all(not copy.exists() for copy, _, _ in resources)
            assert not suite_lock.path().exists()
        events = [json.loads(line) for line in events_path.read_text().splitlines()[event_offset:]]
        assert any(kind == "start" for kind, pid, stamp in events)
        for pid in {row[1] for row in events}:
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                pass
            else:
                raise AssertionError(f"группа pytest {pid} осталась после отказа")
        finished_key = calls[0]
        with environment(data["root"], data["repo"]), patch.object(measure, "run_job", wraps=original) as resumed:
            result = invoke(args)
        assert result[0] == 0, result
        assert finished_key not in [call.args[2].key for call in resumed.call_args_list]
        assert snapshot(out / "jobs").items() >= saved.items()


def test_ac5_seeds_failed_only_repeats_and_other_control(tmp_path):
    """Разные красные тесты на a/b не расширяют повторы и контроль прочих.

    Ловит мутацию: повтор passed добавляет T2 на a/T1 на b; пропуск
    контроля прочих запускает O3, выбор всех прочих добавляет O4.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    t1, t2 = IDS[:2]
    others = ["tests/test_other.py::test_o" + str(n) for n in (1, 2, 3, 4)]
    o1, o2, o3, o4 = others
    f = ["orchestrator/a.py", "F"]
    g = ["orchestrator/a.py", "G"]
    entries = {tid: dict(outcome="passed", cost=1, functions=[g if tid == o4 else f],
                        processes=0, python_processes=0) for tid in [t1, t2, *others]}
    def respond(job, tid, occurrence):
        if not job.overlay:
            outcome = "failed" if tid == o3 else "passed"
        elif tid in others:
            outcome = "failed" if tid == o1 else "passed"
        else:
            outcome = "failed" if (job.seed, tid) in (("a", t1), ("b", t2)) else "passed"
        return outcome, 1, entries[tid]["functions"], 0
    data = controlled(tmp_path, {"orchestrator/a.py": "def F(n):\n    return n > 1\n\ndef G(n):\n    return n < 4\n"},
                      entries, respond, extra=("--seeds", "a,b,c"))
    assert data["result"][0] == 0, data["result"]
    plan = decoded(data["files"], "plan.json")
    rows = outcomes(data["files"])
    for number in plan["mutations"]:
        for seed, expected in (("a", [t1]), ("b", [t2]), ("c", [])):
            first = [r for r in rows if r[:4] == (number, "file", seed, 1)]
            assert sorted(r[4] for r in first) == sorted([t1, t2])
            repeated = [r for r in rows if r[:4] == (number, "file", seed, 2)]
            assert sorted(r[4] for r in repeated) == expected
        first_other = [r for r in rows if r[:4] == (number, "others", "a", 1)]
        assert sorted((r[4], r[5]) for r in first_other) == [(o1, "failed"), (o2, "passed")]
        assert [r[4] for r in rows if r[:4] == (number, "others", "a", 2)] == [o1]
    control = [r for r in rows if r[:2] == ("control", "others")]
    assert sorted((r[2], r[3], r[4], r[5]) for r in control) == [
        ("a", 1, o1, "passed"), ("a", 1, o2, "passed"), ("a", 1, o3, "failed")]
    jobs = data["calls"]
    other_controls = [i for i, job in enumerate(jobs) if not job.overlay and set(job.ids) & set(others)]
    other_mutations = [i for i, job in enumerate(jobs) if job.overlay and set(job.ids) & set(others)]
    assert other_controls and other_mutations and max(other_controls) < min(other_mutations)
    assert sorted(tid for i in other_controls for tid in jobs[i].ids) == [o1, o2, o3]
    overlays = {tuple(sorted(job.overlay.items())) for job in jobs if job.overlay}
    assert len(overlays) == len(plan["mutations"])
    for overlay in overlays:
        selected = [job for job in jobs if tuple(sorted(job.overlay.items())) == overlay and set(job.ids) & {t1, t2}]
        assert len(selected) == 5
        assert len({job.group for job in selected}) == 5
        for seed, expected in (("a", [[t1, t2], [t1]]), ("b", [[t1, t2], [t2]]), ("c", [[t1, t2]])):
            assert [list(job.ids) for job in selected if job.seed == seed] == expected
    actual_plan, records = data["passports"][-1]
    assert {(str(r["mutation"]), r["scope"], r["seed"], r["run"], r["id"], r["outcome"]) for r in records} == set(rows)
    assert o3 in decoded(data["files"], "passport.json")["result"]["unfit_others"]


def test_ac6_known_tests_outside_map_reach_plan(tmp_path):
    """Исполненный тест допускает замер, соседний известный id сохраняет причину.

    Ловит мутацию: перенос только исполненных записей теряет unmapped,
    подмена причины делает ошибку сбора неотличимой от предела времени.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    tid, missing = IDS[:2]
    entries = {tid: dict(outcome="passed", cost=1, functions=[], processes=0, python_processes=0)}
    for index, reason in enumerate(("нет записей", "предел времени")):
        data = controlled(tmp_path / str(index), {}, entries,
                          lambda job, test, occurrence: ("passed", 1, [], 0),
                          outside_tests={missing: reason})
        assert data["result"][0] == 0, data["result"]
        assert decoded(data["files"], "plan.json")["unmapped"][missing] == reason


def test_ac5_incomplete_results_and_report(tmp_path):
    """Четыре разные судьбы мутаций доходят до паспорта и его пояснений.

    Ловит мутацию: потеря результата остановленной группы убирает timeout;
    незавершённая проверка прочих, признанная завершённой, теряет строку N=1
    и ошибочно попадает в непойманные никем. При N=0 предупреждения нет.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    t = IDS[0]
    o1, o3 = "tests/test_other.py::test_good", "tests/test_other.py::test_red"
    f = ["orchestrator/a.py", "H"]
    source = "def H(n):\n    a = n > 1\n    b = n > 2\n    c = n > 3\n    d = n > 4\n    e = n > 5\n    return True\n"
    entries = {tid: dict(outcome="passed", cost=2, functions=[f],
                        processes=0, python_processes=0) for tid in (t, o1, o3)}
    for incomplete in (True, False):
        variants = []
        def respond(job, tid, occurrence):
            return ("failed" if tid == o3 and not job.overlay else "passed"), 2, [f], 0
        def results(jobs, result):
            for job in jobs:
                if not job.overlay:
                    continue
                overlay = tuple(sorted(job.overlay.items()))
                if overlay not in variants:
                    variants.append(overlay)
                kind = variants.index(overlay)
                row = result["results"][job.key]
                if t in job.ids and kind in (1, 2):
                    row.update(status=measure.JOB_STOPPED if kind == 1 else measure.JOB_NO_RECORDS,
                               records=[], tests={tid: measure.NOT_RUN for tid in job.ids})
                elif o1 in job.ids and kind == 3 and incomplete:
                    row.update(status=measure.JOB_NO_RECORDS, records=[],
                               tests={tid: measure.NOT_RUN for tid in job.ids})
                elif t in job.ids and kind == 0 and job.seed == "s1":
                    row["tests"][t] = "failed"
                    for record in row["records"]:
                        if record.get("stage") == "call":
                            record["outcome"] = "failed"
            return result
        data = controlled(tmp_path / str(incomplete), {"orchestrator/a.py": source},
                          entries, respond, extra=("--per-function", "4"),
                          outside_tests={IDS[1]: "нет записей"}, queue_result=results,
                          outside_files={"tests/test_absent.py": "предел времени"})
        assert data["result"][0] == 0, data["result"]
        plan, records = data["passports"][-1]
        actual = decoded(data["files"], "passport.json")["result"]
        expected = json.loads(json.dumps(measure.passport(plan, records)))
        assert actual == expected
        assert len(variants) == 4
        assert len(actual["partial"]) == 1
        assert len(actual["timeout"]) == 1
        assert len(actual["not_executed"]) == 1
        assert len(actual["not_executed_vs_others"]) == int(incomplete)
        assert not set(actual["not_executed_vs_others"]) & set(actual["not_caught_by_anyone"])
        assert o3 in actual["unfit_others"]
        text = data["files"]["passport.md"].decode()
        warning = "для 1 мутаций проверка против прочих файлов не завершена — довести повтором команды"
        assert (warning in text) == incomplete
        assert "для 0 мутаций проверка против прочих файлов не завершена" not in text
        for phrase in ("пойманы частично", "предел времени", "не исполнены", "нет записей", "групп"):
            assert phrase in text.lower(), text
        assert o3 in text and IDS[1] in text and "tests/test_absent.py" in text


def test_ac5_header_parameters_and_queue_accounting(tmp_path):
    """Нетривиальные числа шапки относятся к своему полю и сумме двух окон.

    Ловит мутацию: последнее окно вместо суммы даёт 1/3 вместо 2/5;
    включение паузы даёт 12 секунд, потеря поля или неверный агрегат
    нарушают шапку и параметры JSON. Управляемые итоги очередей задают
    интервалы 2 и 3 секунды; прочие очереди используют сохранённые итоги.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    tid = IDS[0]
    functions = [["orchestrator/a.py", name] for name in ("F", "E", "Z")]
    source = "def F(n):\n    return n > 1\n\ndef E():\n    pass\n"
    entries = {tid: dict(outcome="passed", cost=11, functions=functions,
                        processes=3, python_processes=3)}
    intervals = []
    def queue_result(jobs, result):
        # Два исполненных этапа, затем только чтение готовых итогов.
        index = len(intervals)
        duration = (2, 3)[index] if index < 2 else 0
        result.update(windows=int(index < 2), lock_seconds=duration)
        intervals.append((0, 2) if index == 0 else (9, 12) if index == 1 else None)
        return result
    data = controlled(tmp_path, {"orchestrator/a.py": source}, entries,
                      lambda job, test, occurrence: ("passed", 11, functions, 3),
                      extra=("--seeds", "a,b,c", "--sample-seed", "20261205"),
                      queue_result=queue_result)
    assert data["result"][0] == 0, data["result"]
    assert len(intervals) >= 2
    plan = decoded(data["files"], "plan.json")
    report = data["files"]["passport.md"].decode()
    for value in (CALC, data["revision"], "20261205"):
        assert value in report
    assert re.search(r"a\W+b\W+c", report)
    fields = [
        (("число тестов", "тестов"), 1),
        (("сумма цен", "цена тестов"), 11),
        (("функций в выборке",), len(plan["functions"])),
        (("пропущенных",), len(plan["skipped"])),
        (("механических",), len(plan["mutations"])),
        (("контрольных прогонов",), 6),
        (("число окон", "окон", "окна"), 2),
        (("секунд под замком", "под замком", "lock_seconds"), 5),
    ]
    for labels, expected in fields:
        assert report_number(report, labels) == expected, (labels, report)
    assert "заявленные мутации не поданы" in report and "--no-declared" in report
    passport = decoded(data["files"], "passport.json")
    # Расположение параметров не задаётся: ищем запись со значениями вызова.
    mappings = [passport, *[v for v in passport.values() if isinstance(v, dict)]]
    assert any(data["revision"] in row.values() and CALC in row.values()
               and ["a", "b", "c"] in row.values() and 20261205 in row.values()
               for row in mappings)
    rows = [line for line in report.splitlines() if tid in line]
    assert any(re.search(r"\b11(?:[.,]0+)?\b", line.split(tid, 1)[1]) for line in rows)
