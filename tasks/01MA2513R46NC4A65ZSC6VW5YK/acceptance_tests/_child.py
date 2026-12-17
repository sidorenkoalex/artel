"""Дочерний исполнитель: копия теста, журнал наблюдений и управляемые поломки.

Подмена bind отсутствует. Изменяется только копия FAKE_DOCKER и внешний
наблюдатель subprocess; продукт и часы не меняются. Искусственная задержка
составляет предмет опыта, а не способ ожидания события тестом.
"""
import ast
import functools
import json
import hashlib
import os
from pathlib import Path
import signal
import shutil
import threading
import subprocess
import sys
import tempfile
import time

CFG = {}
REAL_POPEN = subprocess.Popen
REAL_CLOCK = time.monotonic
OBJECTS = []
ALIASED_PID = 424242
ALIAS_TARGET = None


def emit(event, **fields):
    data = json.dumps(dict(event=event, time=REAL_CLOCK(), **fields), default=str) + "\n"
    fd = os.open(CFG["registry"], os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, data.encode())
    finally:
        os.close(fd)


def stage(argv):
    args = list(map(str, argv)) if isinstance(argv, (list, tuple)) else [str(argv)]
    if "context" in args:
        return "context"
    if "config" in args:
        return "config_ni" if "--no-interpolate" in args else "config"
    return "other"


def fake_source(source):
    """Добавляет наблюдение возле прежних семантических границ main."""
    source = source.replace("@PYTHON@", sys.executable)
    # PLACEHOLDER выражения превращаем в валидные AST-имена и возвращаем.
    for token in ("STATE", "SLEEP", "VALUED"):
        source = source.replace("@" + token + "@", "PROBE_PLACEHOLDER_" + token)
    tree = ast.parse(source)
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    lines = source.splitlines(keepends=True)
    entries = []
    parse_node = next(n for n in ast.walk(main) if isinstance(n, ast.Assign)
                      and isinstance(n.value, ast.Call)
                      and isinstance(n.value.func, ast.Name) and n.value.func.id == "parse")
    code = """if PROBE_CFG['fault'] == 'control_plain':
    sys.exit(0)
if args and args[0] == 'context':
    if PROBE_CFG['delay']:
        time.sleep(PROBE_CFG['delay'])
    if PROBE_CFG['fault'] in ('no_ready', 'unbounded_prepare'):
        os.execv(SLEEP, [SLEEP, '600'])
    if PROBE_CFG['fault'] == 'early_exit':
        sys.exit(73)
if PROBE_CFG['fault'] == 'earlier':
    sc.setdefault('acts', {})['context'] = {'code': 71, 'stderr': 'EARLY_CONTEXT'}
if PROBE_CFG['fault'] == 'wrong_cause':
    sc.setdefault('acts', {})['config'] = {'code': 79, 'stderr': 'OTHER_CAUSE'}
if PROBE_CFG['fault'] == 'code_to_json':
    sc.setdefault('acts', {})['config'] = {'stdout': 'services: wrong', 'code': 0}
if PROBE_CFG['fault'] == 'json_to_code':
    sc.setdefault('acts', {})['config'] = {'code': 79, 'stderr': 'OTHER_CAUSE'}
"""
    entries.append((parse_node.lineno - 1, code))
    journal = next(n for n in ast.walk(main) if isinstance(n, ast.With)
                   and any(isinstance(v, ast.Constant) and v.value == "calls.jsonl"
                           for v in ast.walk(n)))
    entries.append((journal.end_lineno, "probe_emit('journal', pid=probe_real_pid(), argv=sys.argv[1:])\n"))
    action = next(n for n in ast.walk(main) if isinstance(n, ast.If)
                  and isinstance(n.test, ast.Call)
                  and isinstance(n.test.func, ast.Attribute)
                  and isinstance(n.test.func.value, ast.Name)
                  and n.test.func.value.id == "act"
                  and any(isinstance(a, ast.Constant) and a.value == "hang" for a in n.test.args))
    entries.append((action.lineno - 1, "probe_emit('action', pid=probe_real_pid(), argv=sys.argv[1:], record={k: v for k, v in record.items() if k not in ('env', 'files')}, act=act)\n"))
    if CFG["fault"] == "order":
        line, text = entries[-1]
        entries[-1] = (line, text + "os.read(int(os.environ['CPX_ACTION_FD']), 1)\nos.close(int(os.environ['CPX_ACTION_FD']))\n")
    for line, text in sorted(entries, reverse=True):
        lines[line:line] = ["    " + s + "\n" for s in text.rstrip().splitlines()]
    source = "".join(lines)
    header = ("import json, os\nPROBE_CFG = " + repr(CFG) + "\n" +
              "def probe_emit(event, **fields):\n"
              "    fd = os.open(PROBE_CFG['registry'], os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)\n"
              "    try:\n"
              "        os.write(fd, (json.dumps(dict(event=event, **fields)) + '\\n').encode())\n"
              "    finally:\n"
              "        os.close(fd)\n")
    # Шебанг оставляем первым; новые imports не зависят от реализации readiness.
    header += Path(__file__).with_name("_replay.py").read_text()
    source = source.split("\n", 1)[0] + "\n" + header + source.split("\n", 1)[1]
    for token in ("STATE", "SLEEP", "VALUED"):
        source = source.replace("PROBE_PLACEHOLDER_" + token, "@" + token + "@")
    return source


class ObservedPopen(REAL_POPEN):
    def __getattribute__(self, name):
        value = super().__getattribute__(name)
        if name == "pid" and CFG.get("fault") == "old_pid":
            caller = sys._getframe(1).f_code.co_filename
            # Только идентификатор, видимый стенду. ОС, subprocess и надзор
            # продолжают работать с настоящим PID, без чужих сигналов.
            if caller.endswith(CFG["module"]):
                return ALIASED_PID
        return value

    def __init__(self, args, *pos, **kw):
        argv = list(args) if isinstance(args, (list, tuple)) else args
        own = (isinstance(argv, list) and argv and Path(str(argv[0])).name == "docker"
               and str(Path(argv[0]).resolve()).startswith(CFG["temp"] + "/"))
        if own and CFG["fault"] == "first_for_second" and "--no-interpolate" in argv:
            argv = [s for s in argv if s != "--no-interpolate"]
        kw.setdefault("start_new_session", True)
        self.probe_gate = None
        read_gate = None
        if own and CFG["fault"] == "order":
            read_gate, self.probe_gate = os.pipe()
            kw["env"] = dict(kw.get("env") or os.environ, CPX_ACTION_FD=str(read_gate))
            kw["pass_fds"] = (*kw.get("pass_fds", ()), read_gate)
        try:
            super().__init__(argv, *pos, **kw)
        except BaseException:
            if self.probe_gate is not None:
                os.close(self.probe_gate)
            raise
        finally:
            if read_gate is not None:
                os.close(read_gate)
        self.probe_own = own
        self.probe_first = True
        self.probe_args = argv
        global ALIAS_TARGET
        if own:
            ALIAS_TARGET = self.pid
        emit("spawn", pid=self.pid, argv=argv, own=own)
        self.probe_group = os.getpgid(self.pid)
        OBJECTS.append(self)
        if own and CFG["fault"] in ("unbounded_prepare", "wait_completion"):
            # Опыт неисправного ожидания ниже стенда: внешний watchdog обязан
            # сработать даже до возврата Popen, когда fixture ещё не знает PID.
            emit("fault_entered", fault=CFG["fault"], pid=self.pid)
            REAL_POPEN.wait(self)

    def communicate(self, input=None, timeout=None):
        effective = timeout
        if self.probe_first:
            if self.probe_own and CFG["fault"] == "limit_none" and stage(self.probe_args) == CFG["stage"]:
                emit("fault_entered", fault=CFG["fault"], pid=self.pid)
            if self.probe_gate is not None:
                os.write(self.probe_gate, b"x")
                os.close(self.probe_gate)
                self.probe_gate = None
            emit("communicate", pid=self.pid, argv=self.probe_args,
                 requested=timeout, timeout=effective, own=self.probe_own)
            self.probe_first = False
        return super().communicate(input, effective)


def pytest_collection_modifyitems(items):
    for module in {item.module for item in items}:
        if hasattr(module, "FAKE_DOCKER"):
            module.FAKE_DOCKER = fake_source(module.FAKE_DOCKER)
            emit("copy", module=module.__file__,
                 source_sha256=hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(),
                 fake_sha256=hashlib.sha256(module.FAKE_DOCKER.encode()).hexdigest())
            module.REAL_POPEN = ObservedPopen


def wrong_argv(result, calls):
    """Меняет только refusal реального ReportRun и подтверждает мутацию.

    Ошибка постановки опыта — RuntimeError, чтобы её нельзя было принять
    за ожидаемый assertion существующего теста о неправильном argv.
    """
    from orchestrator.acceptance import ReportRun
    if not isinstance(result, ReportRun):
        raise RuntimeError(f"wrong_argv: неожиданный тип {type(result)!r}")
    first = next((c for c in calls if c.get("key") == "config"), None)
    second = next((c for c in calls if c.get("key") == "config_ni"), None)
    if first is None or second is None:
        raise RuntimeError("wrong_argv: не достигнуты оба config")
    first_argv, second_argv = " ".join(first["argv"]), " ".join(second["argv"])
    before = result.refusal
    if first_argv == second_argv or second_argv not in before:
        raise RuntimeError("wrong_argv: нет различимого argv второго config в отказе")
    after = before.replace(second_argv, first_argv)
    mutated = result._replace(refusal=after)
    if after == before or second_argv in after or first_argv not in after:
        raise RuntimeError("wrong_argv: текст отказа не изменился ожидаемым образом")
    emit("fault_applied", fault="wrong_argv", result_type=type(result).__name__,
         before=before, after=mutated.refusal, first_argv=first_argv,
         second_argv=second_argv)
    return mutated


def pytest_runtest_call(item):
    obj = item.funcargs.get("bench") or item.funcargs.get("stand")
    if obj is None:
        return
    installed = subprocess.Popen
    original_communicate = installed.communicate
    seen = set()
    def mutated_communicate(proc, input=None, timeout=None):
        if id(proc) not in seen:
            seen.add(id(proc))
            if stage(proc.args) == CFG["stage"]:
                if CFG["fault"] == "limit_two":
                    timeout = 2.0
                elif CFG["fault"] == "limit_none":
                    timeout = None
        return original_communicate(proc, input, timeout)
    installed.communicate = mutated_communicate
    name = "run" if "bench" in item.funcargs else "report_run"
    original = getattr(obj, name)
    @functools.wraps(original)
    def observed(*args, **kwargs):
        if CFG["fault"] == "control_foreign":
            other = Path(CFG["temp"]) / "foreign" / "docker"
            other.parent.mkdir(exist_ok=True)
            other.write_text("#!" + sys.executable + "\nraise SystemExit(0)\n")
            other.chmod(0o755)
            proc = subprocess.Popen([str(other)], stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, start_new_session=True)
            proc.communicate(timeout=2)
            emit("control_result", code=proc.returncode)
            other.unlink()
            other.parent.rmdir()
        try:
            result = original(*args, **kwargs)
        except BaseException as exc:
            emit("run_error", kind=type(exc).__name__, message=str(exc), calls=[{k: v for k, v in c.items() if k not in ("env", "files")} for c in obj.calls()])
            raise
        if CFG["fault"] == "wrong_argv":
            result = wrong_argv(result, obj.calls())
        emit("run_result", refusal=result.refusal, calls=[{k: v for k, v in c.items() if k not in ("env", "files")} for c in obj.calls()])
        return result
    setattr(obj, name, observed)
    if CFG["fault"] == "control_plain":
        def plain(**unused):
            proc = subprocess.Popen([str(obj.bindir / "docker"), "context", "inspect"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    start_new_session=True)
            proc.communicate(timeout=2)
            emit("control_result", code=proc.returncode)
            assert proc.returncode == 0
        item.obj = plain


def pytest_runtest_makereport(item, call):
    if call.excinfo:
        emit("report", when=call.when, outcome="failed",
             assertion=call.excinfo.errisinstance(AssertionError),
             kind=call.excinfo.typename, message=str(call.excinfo.value),
             source=str(call.excinfo.traceback[-1].statement))
    else:
        emit("report", when=call.when, outcome="passed", assertion=False)


def parent_lifeline():
    """EOF канала родителя снимает свой опыт даже при SIGKILL внешнего pytest."""
    fd = int(os.environ["CPX_PARENT_FD"])
    try:
        os.read(fd, 1)
    finally:
        os.close(fd)
    deadline = REAL_CLOCK() + 8.0
    try:
        for proc in list(OBJECTS):
            try:
                if proc.probe_group != os.getpgrp():
                    os.killpg(proc.probe_group, signal.SIGKILL)
                elif proc.poll() is None:
                    proc.kill()
            except ProcessLookupError:
                pass
        for proc in list(OBJECTS):
            remaining = deadline - REAL_CLOCK()
            if remaining <= 0:
                break
            try:
                REAL_POPEN.wait(proc, timeout=remaining)
            except (subprocess.TimeoutExpired, ChildProcessError):
                pass
        shutil.rmtree(Path(CFG["temp"]).parent, ignore_errors=True)
    finally:
        os._exit(137)


def main():
    global CFG
    CFG = json.loads(Path(sys.argv[1]).read_text())
    threading.Thread(target=parent_lifeline, daemon=True).start()
    original_temp = tempfile.mkdtemp
    def temporary(suffix=None, prefix=None, dir=None):
        # Шаблоны sandbox принадлежат его каталогу atexit. Перенос их в
        # общий temp теряет штатную уборку и создаёт ложный отказ планки.
        parent = Path(CFG["temp"] if dir is None else os.fsdecode(dir)).resolve()
        perimeter = Path(CFG["temp"]).resolve()
        if not parent.is_relative_to(perimeter):
            # Например, короткий /tmp для Unix-сокета compose_run: как и
            # раньше, такой внешний запрос остаётся внутри дерева опыта.
            parent = perimeter
        path = original_temp(suffix=suffix, prefix=prefix, dir=parent)
        emit("temp", path=str(path))
        return path
    tempfile.mkdtemp = temporary
    tempfile.tempdir = CFG["temp"]
    subprocess.Popen = ObservedPopen
    if CFG["fault"] == "old_pid":
        original_getpgid = os.getpgid
        original_kill = os.kill
        original_killpg = os.killpg
        def actual(pid):
            return ALIAS_TARGET if pid == ALIASED_PID else pid
        os.getpgid = lambda pid: original_getpgid(actual(pid))
        os.kill = lambda pid, sig: original_kill(actual(pid), sig)
        os.killpg = lambda pid, sig: original_killpg(actual(pid), sig)
    import pytest
    sys.argv = ["pytest", CFG["module"] + "::" + CFG["node"]]
    code = pytest.main([CFG["module"] + "::" + CFG["node"],
                        "-q", "-s", "-p", "no:cacheprovider", "-p", "timeout",
                        "-o", "timeout=110"], plugins=[sys.modules[__name__]])
    emit("finished", code=int(code))
    raise SystemExit(code)
