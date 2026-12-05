"""Плагин замера для pytest (SPEC 01M90M6KC2NZYE60J7VGYSK2H7, требование 8):
отбор тестов по перечням, засев `random` зерном и id теста, файл записей
этапов и карта функций `orchestrator/`/`scripts/` с числом дочерних
процессов каждого теста.

Загружается в процесс pytest одним файлом (`-p measure_plug`): только
стандартная библиотека, без импорта `orchestrator` и `pytest`. Параметры —
переменные окружения, читаются при вызове обработчика; переменная задана,
если она есть и непуста. При прежнем наборе переменных строки файла
записей прежние байт в байт: новые виды записей и ключи — только при новых
переменных.
"""
import inspect
import json
import os
import random
import sys

ENV_IDS = "ARTEL_MEASURE_IDS"
ENV_PATHS = "ARTEL_MEASURE_PATHS"
ENV_RECORDS = "ARTEL_MEASURE_RECORDS"
ENV_SEED = "ARTEL_MEASURE_SEED"
ENV_MAP = "ARTEL_MEASURE_MAP"

TIMEOUT_PHRASE = "from pytest-timeout"

# Номера 0, 1, 2, 5 sys.monitoring заняты отладчиком, покрытием,
# профилировщиком и оптимизатором.
TOOL_ID = 4
TOOL_NAME = "artel-measure"

MEASURED_PREFIXES = ("orchestrator/", "scripts/")

_state = {}


def _env(name):
    value = os.environ.get(name)
    return value if value else None


def _write(obj) -> None:
    path = _env(ENV_RECORDS)
    if path is None:
        return
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")
        fh.flush()


def _reset_test(nodeid) -> None:
    _state["test"] = nodeid
    _state["pairs"] = set()
    _state["processes"] = 0
    _state["python_processes"] = 0


def pytest_configure(config):
    _state["root"] = os.path.realpath(str(config.rootpath))
    _state["map_on"] = False
    _reset_test(None)
    if _env(ENV_MAP) is None:
        return
    try:
        sys.monitoring.use_tool_id(TOOL_ID, TOOL_NAME)
    except Exception as exc:
        raise RuntimeError(f"номер инструмента sys.monitoring {TOOL_ID} "
                           f"занят, карта замера невозможна: {exc}") from exc
    sys.monitoring.register_callback(TOOL_ID, sys.monitoring.events.PY_START,
                                     on_start)
    sys.monitoring.set_events(TOOL_ID, sys.monitoring.events.PY_START)
    sys.addaudithook(on_audit)
    _state["map_on"] = True


def pytest_unconfigure(config):
    if _state.get("map_on"):
        sys.monitoring.set_events(TOOL_ID, 0)
    _state["map_on"] = False
    _reset_test(None)


def _lines_of(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return set(fh.read().split("\n"))


def pytest_collection_modifyitems(config, items):
    ids_path, paths_path = _env(ENV_IDS), _env(ENV_PATHS)
    if ids_path is None and paths_path is None:
        return
    ids = _lines_of(ids_path) if ids_path is not None else None
    paths = _lines_of(paths_path) if paths_path is not None else None
    keep, removed = [], []
    for item in items:
        nodeid = item.nodeid
        ok = ((ids is None or nodeid in ids)
              and (paths is None or nodeid.split("::", 1)[0] in paths))
        (keep if ok else removed).append(item)
    items[:] = keep
    if removed:
        config.hook.pytest_deselected(items=removed)


def pytest_runtest_logstart(nodeid, location):
    _write({"kind": "start", "id": nodeid})


def pytest_runtest_setup(item):
    seed = _env(ENV_SEED)
    if seed is not None:
        random.seed(f"{seed}:{item.nodeid}")
    if _env(ENV_MAP) is not None:
        _reset_test(item.nodeid)
        sys.monitoring.restart_events()


def _failure_message(report) -> str:
    reprcrash = getattr(report.longrepr, "reprcrash", None)
    message = getattr(reprcrash, "message", None)
    return message if message is not None else report.longreprtext


def pytest_runtest_logreport(report):
    if _env(ENV_RECORDS) is None:
        return
    timeout = (report.outcome == "failed"
               and TIMEOUT_PHRASE in _failure_message(report))
    _write({"kind": "stage", "id": report.nodeid, "stage": report.when,
            "outcome": report.outcome, "timeout": timeout,
            "duration": round(report.duration, 2)})


def pytest_collectreport(report):
    if report.outcome == "failed":
        _write({"kind": "collect-error", "path": report.nodeid})


def pytest_runtest_logfinish(nodeid, location):
    if _env(ENV_MAP) is not None and _env(ENV_RECORDS) is not None:
        _write({"kind": "map", "id": nodeid,
                "functions": [list(pair) for pair in
                              sorted(_state.get("pairs", ()))],
                "processes": _state.get("processes", 0),
                "python_processes": _state.get("python_processes", 0)})
    _reset_test(None)


def on_start(code, offset):
    """Обработчик `PY_START`: пара функции теста; всегда `DISABLE` — до
    `restart_events` следующего теста место больше не сообщается."""
    if _state.get("test") is not None:
        _add_pair(code)
    return sys.monitoring.DISABLE


def _add_pair(code) -> None:
    if not code.co_flags & inspect.CO_OPTIMIZED:
        return
    filename = code.co_filename
    if not os.path.isabs(filename):
        return
    root = _state.get("root")
    real = os.path.realpath(filename)
    if not root or not real.startswith(root + os.sep):
        return
    rel = real[len(root) + 1:].replace(os.sep, "/")
    if rel.startswith(MEASURED_PREFIXES):
        _state["pairs"].add((rel, code.co_qualname))


def on_audit(event, args):
    """Обработчик аудита: счёт процессов `subprocess.Popen` и `os.system`
    теста; не бросает исключений ни на каком событии."""
    if _state.get("test") is None:
        return
    if event not in ("subprocess.Popen", "os.system"):
        return
    _state["processes"] += 1
    try:
        python = _is_python(event, args)
    except Exception:
        python = False
    if python:
        _state["python_processes"] += 1


def _is_python(event, args) -> bool:
    if event == "os.system":
        words = os.fsdecode(args[0]).split()
        executable, first = (words[0], words[0]) if words else (None, None)
    else:
        executable, command = args[0], args[1]
        if isinstance(command, (str, bytes, os.PathLike)):
            command = [command]
        first = os.fsdecode(command[0]) if command else None
        executable = (os.fsdecode(executable) if executable is not None
                      else first)
    if executable is None:
        return False
    return (os.path.basename(executable).startswith("python")
            or os.path.realpath(executable) == os.path.realpath(sys.executable)
            or (first is not None and first.endswith(".py")))
