"""Команда на учебной ревизии: карта, полный замер и продолжение.

Группа: разовый
Красен до реализации: cmd_measure отсутствует; каждый тест начинает с assert наличия команды.
"""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import pickle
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


def shared():
    """Ленивые факты; ожидания не вычисляются, частичный результат не кешируется."""
    global _SHARED
    if _SHARED is not None:
        owner, data = _SHARED
        return pickle.loads(data)
    owner = tempfile.TemporaryDirectory(prefix="measure-acceptance-")
    root = Path(owner.name)
    repo, first, second, declared = prepare(root)
    event_path = root / "process-events.jsonl"
    # Журнал охватывает и ошибки сбора: границы процесса pytest, а не только call.
    observer = """import json, os, time
from pathlib import Path
EVENTS = Path(%r)
def event(kind):
    with EVENTS.open("a") as out:
        out.write(json.dumps([kind, os.getpid(), time.monotonic()]) + "\\n")
def pytest_sessionstart(session):
    event("start")
def pytest_sessionfinish(session, exitstatus):
    event("end")
""" % str(event_path)
    # Наблюдатель включается в обе учебные ревизии до замера.
    (repo / "conftest.py").write_text(observer)
    git(repo, "add", "conftest.py")
    git(repo, "commit", "-qm", "process observer")
    first = git(repo, "rev-parse", "HEAD").strip()
    calc = repo / "orchestrator/calc.py"
    calc.write_text(calc.read_text() + "# second revision\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "second observed revision")
    second = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "checkout", "-q", first)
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
        measured = invoke(args)
        files = snapshot(full)
        status = git(repo, "status", "--porcelain")
        worktrees = git(repo, "worktree", "list", "--porcelain")
        lock_exists = suite_lock.path().exists()
        events = [json.loads(line) for line in event_path.read_text().splitlines()]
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
    for name in files:
        if name.startswith("patches/"):
            git(data["repo"], "apply", "--check", str(data["full"] / name))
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
    active = set()
    for kind, pid, stamp in sorted(data["events"], key=lambda row: row[2]):
        if kind == "start":
            active.add(pid)
        else:
            active.remove(pid)
        assert len(active) <= 4
    assert not active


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
    (forbidden / "mutation-001.diff").write_text("--- a/tests/test_calc.py\n+++ b/tests/test_calc.py\n@@ -1 +1 @@\n-import subprocess\n+import subprocess # changed\n")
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
    for path in statuses[:3]:
        path.unlink()
    for name in ("passport.json", "passport.md"):
        (full / name).unlink()
    plan_before = (full / "plan.json").read_bytes()
    map_before = data["map_file"].read_bytes()
    with environment(data["root"], data["repo"]):
        with patch.object(measure, "run_job", wraps=measure.run_job) as run:
            result = invoke(data["args"])
        assert result[0] == 0, result
        assert run.call_count == 3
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


def controlled(root, sources, entries, respond, extra=()):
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
                        outside_tests={}, outside_files={}, general_order_files=[])))
    out = root / "out"
    calls, queues, passports = [], [], []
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
        return original_queue(jobs, *args, **kwargs)
    def passport(plan, records):
        passports.append(pickle.loads(pickle.dumps((plan, records))))
        return original_passport(plan, records)
    with environment(root, repo), patch.object(measure, "make_copies", return_value=[root / "copy"]), patch.object(measure, "lock_windows", windows), patch.object(measure, "run_job", run), patch.object(measure, "run_queue", queue), patch.object(measure, "passport", passport):
        result = invoke([CALC, "--no-declared", "--rev", revision, "--map", mapping,
                         "--out", out, *extra])
    return dict(result=result, files=snapshot(out), calls=calls, queues=queues,
                passports=passports, revision=revision)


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
        assert tid in text and str(max(7, mapped_processes)) in text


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
        assert numbers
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


def test_ac7_parameter_changes_and_allowed_execution_options(tmp_path):
    """Копии завершённого замера различают параметры данных и параметры исполнения.

    Ловит мутацию: сравнение только per-function пропускает зёрна/патчи;
    сравнение всей CLI отклоняет допустимые procs и wait-lock.
    """
    assert hasattr(measure, "cmd_measure"), "команды ещё нет"
    data = shared()
    cases = [
        ("--seeds", "a,b,c", "seed"),
        ("--sample-seed", "20261205", "seed"),
        ("--per-function", "9", "per"),
        ("file", "tests/test_other.py", "файл"),
        ("--rev", data["second"], "ревиз"),
        ("declared-add", "", "declared"),
        ("declared-remove", "", "declared"),
        ("declared-bytes", "", "declared"),
        ("no-declared", "", "declared"),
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
            assert diagnostic in result[2], result
            if key == "--rev":
                assert "ревиз" in result[2] and "карт" not in result[2]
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
            with patch.object(measure, "run_job", wraps=measure.run_job) as run:
                result = invoke(args)
            assert result[0] == 0, result
            run.assert_not_called()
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
        assert suite_lock.acquire(None, reason="занято тестом") is None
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
