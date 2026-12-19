# AC-8. Окна, прерывание и продолжение замера

ТБ1а-3, 01MA7GDBPHA5AFBXNKGEHQ4E18. Сессия при Операторе, 19.12.2026. Результат ручного опыта AC-8 — пройден на указанной версии. Общая приёмка заблокирована отдельным дефектом продолжения после JOB_CUT.

- Коммит кода — `02d02065ab7ac8e3c0964c0801b19855ce8dbe0a`.
- Документы — `a722be0b07229233ec95edb1f84c5a5f082f8eb2`. Приёмочные тесты закреплены на `965de0cd88b3163d127b895e34d270f6ab46b69a`.
- Первая ревизия временного репозитория — `fbaa554211e17789739423ccf233b0a50b9c2684`.
- SHA-256 файла `test_measure_command.py` — `87a19369a89e8eae7355c219581a59c850988b860c70644af424279738eba84d`.
- SHA-256 файла опыта `ac8.py` — `fc224b16faa7e3ee0fc6dd89e71a54a8c4c3d16b20eb1440de6674b3d7a30882`.

## Результат

Контрольный замер AC-5 получен на той же учебной ревизии и с той же картой. В плане 13 механических и одна заявленная мутация. Замок и каталог копий изолированы. Для AC-8 предел окна 15 с, JOB_LIMIT_MIN_SEC 4, JOB_LIMIT_PAD_SEC 2, WINDOW_MARGIN_SEC 1, MAP_JOB_LIMIT_SEC 4. Константы пауз штатные. Наблюдатель опрашивал файл замка с шагом 0,2 с.

1. Процесс 52937 занял семь окон. От первого зафиксированного освобождения до появления стороннего владельца прошло 16,93 с при штатной паузе 16 с. Отдельный процесс 53334 держал замок 5,01 с, захват перекрыл ожидаемый следующий вход. Команда с `--wait-lock 1` дождалась освобождения и продолжила. Код выхода 0. Из 87 наблюдавшихся групп pytest не осталось ни одной, копий и замка нет.
2. Процессу команды 55775 отправлен SIGTERM во время четырёх заданий с четырьмя копиями. Возврат 143. Все наблюдавшиеся группы pytest завершены, временных копий и замка нет, у репозитория одна исходная рабочая копия.
3. Повтор с тем же `--out` завершился с кодом 0 за семь окон. Исходный контроль AC-5, опыт со сторонним процессом и результат возобновления имеют равный `passport.json.result` целиком. SHA-256 сериализации `json.dumps(result, sort_keys=True).encode()` во всех трёх случаях равен `4b24a3eba20b4aa9dbcdd68465117e30a06d861a7c5f2a3e217cad7188e4d1b6`.

Проверка SIGTERM не покрывает особый случай с сохранённым статусом JOB_CUT и отсутствующим производным заданием. Для новой версии кода нужен повтор опыта.

## Команды

Запуск из главной копии. Файл опыта приведён ниже. Рабочие каталоги одноразовые, при воспроизведении использовать новый временный каталог вне репозиториев.

```sh
id=01MA7GDBPHA5AFBXNKGEHQ4E18
repo=.artel/projects/artel/repo
rev=02d02065ab7ac8e3c0964c0801b19855ce8dbe0a
docs=a722be0b07229233ec95edb1f84c5a5f082f8eb2
tmp=$(mktemp -d /tmp/artel-ac8.XXXXXXXX)
mkdir "$tmp/code" "$tmp/checks" "$tmp/run1"
git -C "$repo" archive "$rev" orchestrator scripts tests/fixtures.py tests/__init__.py | tar -xf - -C "$tmp/code"
git -C "$repo" archive "${docs}:tasks/$id/acceptance_tests" | tar -xf - -C "$tmp/checks"
cp ac8.py "$tmp/run1/ac8.py"
.artel/venv/bin/python -B -u "$tmp/run1/ac8.py" "$tmp/code" "$tmp/checks" "$tmp/run1"
```

## Журнал наблюдений

Время в секундах монотонных часов. Строка own_after_other отмечает последующий захват основным процессом. Интервалы без замка приведены с поправкой на один шаг опроса.

```jsonl
{"t": 243821.0279, "event": "start", "code": "/private/tmp/artel-ac8.qtcURzuU/code", "tests": "/private/tmp/artel-ac8.qtcURzuU/checks"}
{"t": 243840.517, "event": "AC-5", "sha": "fbaa554211e17789739423ccf233b0a50b9c2684", "result": "4b24a3eba20b4aa9dbcdd68465117e30a06d861a7c5f2a3e217cad7188e4d1b6"}
{"t": 243840.838, "event": "run", "mode": "windows", "pid": 52937, "args": ["tests/test_calc.py", "--rev", "fbaa554211e17789739423ccf233b0a50b9c2684", "--map", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/logs/measure/map-fbaa554211e1/map.json", "--declared", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/declared", "--wait-lock", "1", "--procs", "4", "--out", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/windows"], "pause": 16.0, "limit": 15}
{"t": 243844.0231, "event": "lock", "mode": "windows", "owner": 52937}
{"t": 243846.7199, "event": "lock", "mode": "windows", "owner": null}
{"t": 243863.5574, "event": "other_enter", "pid": 53334}
{"t": 243863.6488, "event": "lock", "mode": "windows", "owner": 53334}
{"t": 243868.5687, "event": "other_exit", "pid": 53334}
{"t": 243868.6214, "event": "lock", "mode": "windows", "owner": null}
{"t": 243878.7395, "event": "lock", "mode": "windows", "owner": 52937}
{"t": 243878.7396, "event": "own_after_other", "mode": "windows"}
{"t": 243882.8739, "event": "lock", "mode": "windows", "owner": null}
{"t": 243901.9227, "event": "lock", "mode": "windows", "owner": 52937}
{"t": 243901.9229, "event": "own_after_other", "mode": "windows"}
{"t": 243903.8092, "event": "lock", "mode": "windows", "owner": null}
{"t": 243922.8932, "event": "lock", "mode": "windows", "owner": 52937}
{"t": 243922.8934, "event": "own_after_other", "mode": "windows"}
{"t": 243926.3894, "event": "lock", "mode": "windows", "owner": null}
{"t": 243945.3224, "event": "lock", "mode": "windows", "owner": 52937}
{"t": 243945.3226, "event": "own_after_other", "mode": "windows"}
{"t": 243945.7436, "event": "lock", "mode": "windows", "owner": null}
{"t": 243964.6741, "event": "lock", "mode": "windows", "owner": 52937}
{"t": 243964.6743, "event": "own_after_other", "mode": "windows"}
{"t": 243965.0876, "event": "lock", "mode": "windows", "owner": null}
{"t": 243983.9937, "event": "lock", "mode": "windows", "owner": 52937}
{"t": 243983.9942, "event": "own_after_other", "mode": "windows"}
{"t": 243984.4061, "event": "lock", "mode": "windows", "owner": null}
{"t": 243984.6381, "event": "exit", "mode": "windows", "rc": 0, "windows": 7, "gaps": [16.728667249990394, 9.91803370800335, 18.84867641699384, 18.884023207996506, 18.73285845897044, 18.73035616701236, 18.705897499981802], "observed": 87, "alive": [], "lock": false, "leftovers": [], "trees": 1}
{"t": 243984.6388, "event": "result", "mode": "windows", "actual": "4b24a3eba20b4aa9dbcdd68465117e30a06d861a7c5f2a3e217cad7188e4d1b6", "baseline": "4b24a3eba20b4aa9dbcdd68465117e30a06d861a7c5f2a3e217cad7188e4d1b6"}
{"t": 243984.9646, "event": "run", "mode": "interrupt", "pid": 55775, "args": ["tests/test_calc.py", "--rev", "fbaa554211e17789739423ccf233b0a50b9c2684", "--map", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/logs/measure/map-fbaa554211e1/map.json", "--declared", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/declared", "--wait-lock", "1", "--procs", "4", "--out", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/interrupted"], "pause": 16.0, "limit": 15}
{"t": 243988.161, "event": "lock", "mode": "interrupt", "owner": 55775}
{"t": 243988.7874, "event": "SIGTERM", "pid": 55775, "active": [55824, 55821, 55822, 55823], "copies": 4}
{"t": 243989.0122, "event": "exit", "mode": "interrupt", "rc": 143, "windows": 1, "gaps": [], "observed": 4, "alive": [], "lock": false, "leftovers": [], "trees": 1}
{"t": 243989.3313, "event": "run", "mode": "resume", "pid": 55850, "args": ["tests/test_calc.py", "--rev", "fbaa554211e17789739423ccf233b0a50b9c2684", "--map", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/logs/measure/map-fbaa554211e1/map.json", "--declared", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/declared", "--wait-lock", "1", "--procs", "4", "--out", "/private/tmp/artel-ac8.qtcURzuU/run1/tmp/measure-acceptance-hjntv68x/interrupted"], "pause": 16.0, "limit": 15}
{"t": 243992.5607, "event": "lock", "mode": "resume", "owner": 55850}
{"t": 243994.2226, "event": "lock", "mode": "resume", "owner": null}
{"t": 244013.2179, "event": "lock", "mode": "resume", "owner": 55850}
{"t": 244017.3649, "event": "lock", "mode": "resume", "owner": null}
{"t": 244036.2463, "event": "lock", "mode": "resume", "owner": 55850}
{"t": 244038.1123, "event": "lock", "mode": "resume", "owner": null}
{"t": 244057.2049, "event": "lock", "mode": "resume", "owner": 55850}
{"t": 244060.733, "event": "lock", "mode": "resume", "owner": null}
{"t": 244079.6476, "event": "lock", "mode": "resume", "owner": 55850}
{"t": 244079.8526, "event": "lock", "mode": "resume", "owner": null}
{"t": 244098.9566, "event": "lock", "mode": "resume", "owner": 55850}
{"t": 244099.3774, "event": "lock", "mode": "resume", "owner": null}
{"t": 244118.3016, "event": "lock", "mode": "resume", "owner": 55850}
{"t": 244118.7418, "event": "exit", "mode": "resume", "rc": 0, "windows": 7, "gaps": [18.79529304197058, 18.68124845798593, 18.892627624969464, 18.71465562499361, 18.90395658297348, 18.72411529198871], "observed": 87, "alive": [], "lock": false, "leftovers": [], "trees": 1}
{"t": 244118.7424, "event": "result", "mode": "resume", "actual": "4b24a3eba20b4aa9dbcdd68465117e30a06d861a7c5f2a3e217cad7188e4d1b6", "baseline": "4b24a3eba20b4aa9dbcdd68465117e30a06d861a7c5f2a3e217cad7188e4d1b6"}
{"t": 244118.7425, "event": "pass"}
```

## Сценарий опыта

```python
"""Разовый опыт AC-8. Аргументы: дерево кода, каталог закреплённых тестов, пустой каталог опыта."""
import hashlib, json, os, signal, subprocess, sys, time
from pathlib import Path

code, tests, evidence = map(lambda x: Path(x).resolve(), sys.argv[1:4])
sys.path[:0] = [str(code), str(tests)]
from orchestrator import config, measure, suite_lock, suite_hold, workspace
import test_measure_command as stand
assert Path(measure.__file__).resolve().is_relative_to(code)
assert Path(stand.__file__).resolve().is_relative_to(tests)
assert not os.environ.get("ARTEL_ROLE")
assert not stand.runner.in_role_environment()
clock = time.monotonic
log = evidence / "observations.jsonl"
def write(event, **facts):
    row = json.dumps(dict(t=round(clock(), 4), event=event, **facts), ensure_ascii=False)
    with log.open("a") as f:
        print(row, file=f, flush=True)
    print(row, flush=True)

def checksum(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()

def command(mode, data):
    root = Path(data["root"])
    repo = Path(data["repo"])
    config.ROOT = repo
    config.LOGS = root / "logs"
    workspace.repo = lambda *a, **kw: repo
    config.FULL_SUITE_LOCK_WAIT_SEC = config.FULL_SUITE_TIMEOUT_SEC + 15
    measure.JOB_LIMIT_MIN_SEC = 4
    measure.JOB_LIMIT_PAD_SEC = 2
    measure.WINDOW_MARGIN_SEC = 1
    measure.MAP_JOB_LIMIT_SEC = 4
    assert suite_hold.limit_bound() == 15
    assert suite_lock.path().resolve().is_relative_to(root)
    if mode == "competitor":
        taken = suite_lock.acquire(None, kind=suite_lock.KIND_EXTERNAL, reason="AC-8: второй процесс")
        assert taken is None, taken
        try:
            write("other_enter", pid=os.getpid())
            time.sleep(5)
        finally:
            suite_lock.release()
            write("other_exit", pid=os.getpid())
        return 0
    write("run", mode=mode, pid=os.getpid(), args=data["args"], pause=measure.LOCK_OWN_PAUSE_SEC, limit=suite_hold.limit_bound())
    return measure.cmd_measure(data["args"])

def spawn(mode, data):
    path = evidence / (mode + ".json")
    path.write_text(json.dumps(data))
    with (evidence / (mode + ".log")).open("w") as out:
        return subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), *sys.argv[1:4], mode, str(path)],
                                cwd=code, start_new_session=True, stdout=out, stderr=subprocess.STDOUT)

def cleanup(p):
    if p and p.poll() is None:
        try:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait(timeout=5)
        except ProcessLookupError:
            p.wait(timeout=5)

def group_alive(pid):
    try:
        os.killpg(pid, 0)
        return True
    except ProcessLookupError:
        return False

def observe(mode, data, expected):
    root, repo = map(Path, (data["root"], data["repo"]))
    assert root.is_relative_to(evidence.resolve())
    event_path = root / "process-events.jsonl"
    start = len(event_path.read_bytes())
    lock = root / "logs/suite-run/lock.json"
    assert not lock.exists()
    p = spawn(mode, data)
    other = None
    signal_sent = False
    previous, free, free_start, other_seen, first_rel = None, [], None, False, None
    windows = 0
    ids = set()
    deadline = clock() + 1200
    try:
        while p.poll() is None:
            now = clock()
            if now > deadline:
                raise TimeoutError(mode)
            try:
                owner = json.loads(lock.read_text())["pid"]
            except FileNotFoundError:
                owner = None
            except (ValueError, KeyError):
                time.sleep(0.01)
                continue
            if owner != previous:
                write("lock", mode=mode, owner=owner)
                if owner == p.pid:
                    windows += 1
                    if other_seen:
                        write("own_after_other", mode=mode)
                if owner is None:
                    free_start = now
                    if windows and first_rel is None:
                        first_rel = now
                elif free_start is not None:
                    free.append(now - 0.2 - free_start)
                    free_start = None
                if other and owner == other.pid:
                    other_seen = True
                previous = owner
            if mode == "windows" and first_rel and other is None and owner is None and now - first_rel >= measure.LOCK_OWN_PAUSE_SEC + 0.4:
                other = spawn("competitor", data)
            records = event_path.read_bytes()[start:].splitlines(keepends=True)
            events = [json.loads(line) for line in records if line.endswith(b"\n")]
            ids.update(pid for k,pid,_ in events if k == "start")
            if mode == "interrupt" and not signal_sent and owner == p.pid and ids:
                active = [pid for pid in ids if group_alive(pid)]
                if active:
                    copies = list(Path(os.environ["TMPDIR"]).glob("artel-suite-base-*/base"))
                    if copies:
                        write("SIGTERM", pid=p.pid, active=active, copies=len(copies))
                        p.send_signal(signal.SIGTERM)
                        signal_sent = True
            time.sleep(0.2)
        if other:
            assert other.wait(timeout=12) == 0
    finally:
        cleanup(p)
        cleanup(other)
    ids.update(pid for k,pid,_ in map(json.loads,event_path.read_bytes()[start:].splitlines()) if k=="start")
    alive = [pid for pid in ids if group_alive(pid)]
    leftovers = [x.name for x in Path(os.environ["TMPDIR"]).glob("artel-*")]
    trees = stand.git(repo, "worktree", "list", "--porcelain").count("worktree ")
    write("exit", mode=mode, rc=p.returncode, windows=windows, gaps=free, observed=len(ids), alive=alive, lock=lock.exists(), leftovers=leftovers, trees=trees)
    assert not alive and not lock.exists() and not leftovers and trees == 1
    if mode == "interrupt":
        assert signal_sent and p.returncode == 143
        return
    assert p.returncode == 0, mode
    result = json.loads((Path(data["args"][-1]) / "passport.json").read_bytes())["result"]
    write("result", mode=mode, actual=checksum(result), baseline=checksum(expected))
    assert result == expected
    if mode == "windows":
        assert windows >= 2 and other_seen
        assert max(free) >= measure.LOCK_OWN_PAUSE_SEC
        rows = list(map(json.loads, log.read_text().splitlines()))
        t1, t2 = [r["t"] for r in rows if r["event"] in ("other_enter","other_exit")]
        assert t2 - t1 >= 4.999
        assert any(r["event"]=="own_after_other" and r["t"]>t2 for r in rows)
        assert t1 < first_rel + measure.LOCK_OWN_PAUSE_SEC + measure.LOCK_YIELD_SEC < t2

def run():
    assert not log.exists()
    temp = (evidence / "tmp").resolve()
    temp.mkdir()
    os.environ["TMPDIR"] = str(temp)
    import tempfile
    tempfile.tempdir = str(temp)
    write("start", code=str(code), tests=str(tests))
    base = stand.shared()
    assert base["measured"][0] == base["mapped"][0] == 0
    assert not base["alive"] and not base["lock_exists"]
    assert len(stand.decoded(base["files"], "plan.json")["mutations"]) == 14
    for name in ("plan.json", "passport.json", "passport.md", "outcomes.tsv", "mutations.diff"):
        (evidence / name).write_bytes(base["files"][name])
    (evidence / "map.json").write_bytes(base["map_file"].read_bytes())
    expected = stand.decoded(base["files"],"passport.json")["result"]
    write("AC-5", sha=base["first"], result=checksum(expected))
    data = dict(root=str(base["root"]), repo=str(base["repo"]), args=[str(v) for v in base["args"]])
    assert data["args"][-2] == "--out"
    data["args"][-1] = str(base["root"] / "windows")
    observe("windows", data, expected)
    data["args"][-1] = str(base["root"] / "interrupted")
    observe("interrupt", data, expected)
    observe("resume", data, expected)
    write("pass")

if __name__ == "__main__":
    if len(sys.argv) == 6:
        sys.exit(command(sys.argv[4], json.loads(Path(sys.argv[5]).read_text())))
    run()

```
