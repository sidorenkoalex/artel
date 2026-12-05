"""Плагин замера `orchestrator/measure_plug.py` на простых объектах договора с pytest: отбор и зерно, файл записей и признак предела времени, карта функций и счёт процессов, включение карты.

Группа: долгоживущий
Красен до реализации: модуля `orchestrator.measure_plug` нет — первая проверка каждого теста `importlib.util.find_spec("orchestrator.measure_plug") is not None` падает утверждением.

Обработчики вызываются напрямую в процессе теста: вход — простые объекты
`types.SimpleNamespace` ровно с атрибутами договора требования 8, выход —
изменённый перечень, вызовы шпионов и строки файла записей во временном
каталоге `tmp_path`. Функции `sys.monitoring` и `sys.addaudithook`
в тестах карты подменены шпионами (`monkeypatch.setattr`) — настоящий
номер инструмента и настоящий обработчик аудита не занимаются.
"""
import importlib
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import types

import pytest

pytestmark = pytest.mark.size("small")

MODULE = "orchestrator.measure_plug"


def load(monkeypatch):
    """Модуль плагина; переменные окружения плагина сняты."""
    plug = importlib.import_module(MODULE)
    for name in ("ARTEL_MEASURE_IDS", "ARTEL_MEASURE_PATHS",
                 "ARTEL_MEASURE_RECORDS", "ARTEL_MEASURE_SEED",
                 "ARTEL_MEASURE_MAP"):
        monkeypatch.delenv(name, raising=False)
    return plug


class Spy:
    """Шпион: запоминает аргументы каждого вызова, возвращает `result`."""

    def __init__(self, result):
        self.calls = []
        self.result = result

    def __call__(self, *args, **kwargs):
        self.calls.append(args)
        return self.result


class RaisingSpy(Spy):
    """Шпион, бросающий `ValueError` — номер инструмента занят.

    Текст исключения без цифр: «4» в тексте исключения `pytest_configure`
    обязан назвать сам плагин."""

    def __call__(self, *args, **kwargs):
        self.calls.append(args)
        raise ValueError("tool is already in use")


def make_config(root, deselected):
    """Простой объект config: `rootpath` и `hook.pytest_deselected`."""
    return types.SimpleNamespace(
        rootpath=pathlib.Path(root),
        hook=types.SimpleNamespace(pytest_deselected=deselected))


def items_of(*nodeids):
    """Элементы сбора — объекты с единственным атрибутом `nodeid`."""
    return [types.SimpleNamespace(nodeid=nodeid) for nodeid in nodeids]


def deselected_ids(spy):
    """id элементов, переданных шпиону `pytest_deselected` ключом `items`."""
    return [item.nodeid for call in spy.calls for item in call[0]]


def kw_spy():
    """Шпион `pytest_deselected`, вызываемый ключом `items=`."""
    calls = []

    def hook(**kwargs):
        calls.append((kwargs["items"],))

    hook.calls = calls
    return hook


def read_lines(path):
    """Строки файла записей без перевода строки в конце."""
    return pathlib.Path(path).read_text(encoding="utf-8").splitlines()


def install_spies(monkeypatch, use_tool_id):
    """Шпионы на `sys.monitoring` и `sys.addaudithook`; имя → шпион."""
    spies = {"use_tool_id": use_tool_id,
             "register_callback": Spy(None),
             "set_events": Spy(None),
             "restart_events": Spy(None)}
    for name, spy in spies.items():
        monkeypatch.setattr(sys.monitoring, name, spy)
    spies["addaudithook"] = Spy(None)
    monkeypatch.setattr(sys, "addaudithook", spies["addaudithook"])
    return spies


def test_ac12_collection_filter_and_seed(tmp_path, monkeypatch):
    """Отбор по перечню id и путей строкой файла как есть; засев зерном и id теста.

    Перечень id из трёх строк: с пробелом в конце, с шестью знаками ASCII
    `\\u0437` в скобках и с кириллическим именем функции — из семи
    элементов остаются ровно три, четыре соседних снимаются одним вызовом
    `pytest_deselected`. Перечень путей «tests/y.py» оставляет элементы
    этого файла и снимает `tests/y.py.txt::c`. Обе переменные — элемент
    проходит оба отбора. Без переменных и с пустыми значениями перечень
    прежний. Зерно «s2» — `random.seed` получает «s2:tests/x.py::t».

    Ловит мутацию: отбор по подстроке id («tests/x.py::t» остаётся);
    обрезка пробелов строки файла перечня (остаётся «t[a b]» без пробела);
    раскрытие шести знаков ASCII в букву (остаётся «t[з]»); отбор по пути
    сравнивает начало строки, а не часть до «::» (остаётся
    `tests/y.py.txt::c`); засев одним зерном без id теста (шпион получил
    «s2»); при ENV_IDS перечень путей не применяется (остаётся
    «tests/x.py::t»); пустое значение переменной считается заданным
    (перечень пуст либо вызван `pytest_deselected`).
    """
    assert importlib.util.find_spec("orchestrator.measure_plug") is not None
    plug = load(monkeypatch)

    keep = ["tests/x.py::t[a b] ", "tests/x.py::t[\\u0437]", "tests/x.py::т"]
    ids_file = tmp_path / "ids.txt"
    ids_file.write_text("\n".join(keep) + "\n", encoding="utf-8")
    monkeypatch.setenv(plug.ENV_IDS, str(ids_file))
    items = items_of("tests/x.py::t[a b]", keep[0], "tests/x.py::t[з]",
                     keep[1], "tests/x.py::t", keep[2], "tests/x.py::t[a b] x")
    hook = kw_spy()
    plug.pytest_collection_modifyitems(make_config(tmp_path, hook), items)
    assert [item.nodeid for item in items] == keep
    assert len(hook.calls) == 1
    assert sorted(deselected_ids(hook)) == sorted([
        "tests/x.py::t[a b]", "tests/x.py::t[з]", "tests/x.py::t",
        "tests/x.py::t[a b] x"])

    monkeypatch.delenv(plug.ENV_IDS)
    paths_file = tmp_path / "paths.txt"
    paths_file.write_text("tests/y.py\n", encoding="utf-8")
    monkeypatch.setenv(plug.ENV_PATHS, str(paths_file))
    items = items_of("tests/y.py::a", "tests/y.py.txt::c", "tests/y.py::b[1]")
    hook = kw_spy()
    plug.pytest_collection_modifyitems(make_config(tmp_path, hook), items)
    assert [item.nodeid for item in items] == ["tests/y.py::a",
                                               "tests/y.py::b[1]"]
    assert deselected_ids(hook) == ["tests/y.py.txt::c"]

    both_ids = tmp_path / "both_ids.txt"
    both_ids.write_text("tests/x.py::t\ntests/y.py::a\n", encoding="utf-8")
    monkeypatch.setenv(plug.ENV_IDS, str(both_ids))
    items = items_of("tests/x.py::t", "tests/y.py::a", "tests/y.py::b[1]")
    hook = kw_spy()
    plug.pytest_collection_modifyitems(make_config(tmp_path, hook), items)
    assert [item.nodeid for item in items] == ["tests/y.py::a"]
    assert sorted(deselected_ids(hook)) == ["tests/x.py::t",
                                            "tests/y.py::b[1]"]

    for value in (None, ""):
        if value is None:
            monkeypatch.delenv(plug.ENV_IDS)
            monkeypatch.delenv(plug.ENV_PATHS)
        else:
            monkeypatch.setenv(plug.ENV_IDS, value)
            monkeypatch.setenv(plug.ENV_PATHS, value)
        items = items_of("tests/x.py::t", "tests/y.py::a")
        hook = kw_spy()
        plug.pytest_collection_modifyitems(make_config(tmp_path, hook), items)
        assert [item.nodeid for item in items] == ["tests/x.py::t",
                                                   "tests/y.py::a"]
        assert hook.calls == []

    seed_spy = Spy(None)
    monkeypatch.setattr("random.seed", seed_spy)
    monkeypatch.setenv(plug.ENV_SEED, "s2")
    plug.pytest_runtest_setup(types.SimpleNamespace(nodeid="tests/x.py::t"))
    assert seed_spy.calls == [("s2:tests/x.py::t",)]

    monkeypatch.delenv(plug.ENV_SEED)
    seed_spy.calls.clear()
    plug.pytest_runtest_setup(types.SimpleNamespace(nodeid="tests/x.py::t"))
    assert seed_spy.calls == []


def report(nodeid, when, outcome, duration, longreprtext, longrepr):
    """Простой объект отчёта этапа с атрибутами договора."""
    return types.SimpleNamespace(nodeid=nodeid, when=when, outcome=outcome,
                                 duration=duration, longreprtext=longreprtext,
                                 longrepr=longrepr)


def crash(message):
    """`longrepr` с сообщением падения `reprcrash.message`."""
    return types.SimpleNamespace(
        reprcrash=types.SimpleNamespace(message=message))


def test_ac13_records_file_and_timeout_flag(tmp_path, monkeypatch):
    """Файл записей построчно равен литералу; признак предела — только по сообщению падения.

    Ход: начало теста с кириллицей в id, три отчёта этапов (`call` красен
    по пределу времени) и ошибка сбора. Затем пять отчётов `failed`/`passed`
    разной формы во второй файл: признак `true` — у сообщения падения
    «… from pytest-timeout.» и у отчёта без `reprcrash`, в тексте которого
    эта фраза; `false` — у сообщения «AssertionError: ждали иное» при фразе
    в тексте, у текста «except subprocess.TimeoutExpired:» и у `passed`.
    Без переменной файла записей файл не создаётся.

    Ловит мутацию: признак предела по слову «Timeout» (у «TimeoutExpired»
    `true`); признак предела по всему тексту отчёта при наличии сообщения
    падения (у «AssertionError» `true`); признак предела у любого `failed`;
    ключи в ином порядке (строки не равны литералу).
    """
    assert importlib.util.find_spec("orchestrator.measure_plug") is not None
    plug = load(monkeypatch)
    tid = "tests/x.py::тест[1]"
    phrase = "Failed: Timeout (>120.0s) from pytest-timeout."

    records = tmp_path / "records.jsonl"
    monkeypatch.setenv(plug.ENV_RECORDS, str(records))
    plug.pytest_runtest_logstart(tid, ("tests/x.py", 0, "тест[1]"))
    plug.pytest_runtest_logreport(report(tid, "setup", "passed", 0.123456,
                                         "", None))
    plug.pytest_runtest_logreport(report(tid, "call", "failed", 120.0071,
                                         "E   " + phrase, crash(phrase)))
    plug.pytest_runtest_logreport(report(tid, "teardown", "passed", 0.001,
                                         "", None))
    plug.pytest_collectreport(types.SimpleNamespace(nodeid="tests/broken.py",
                                                    outcome="failed"))
    assert read_lines(records) == [
        '{"kind": "start", "id": "tests/x.py::тест[1]"}',
        '{"kind": "stage", "id": "tests/x.py::тест[1]", "stage": "setup", '
        '"outcome": "passed", "timeout": false, "duration": 0.12}',
        '{"kind": "stage", "id": "tests/x.py::тест[1]", "stage": "call", '
        '"outcome": "failed", "timeout": true, "duration": 120.01}',
        '{"kind": "stage", "id": "tests/x.py::тест[1]", "stage": "teardown", '
        '"outcome": "passed", "timeout": false, "duration": 0.0}',
        '{"kind": "collect-error", "path": "tests/broken.py"}',
    ]

    flags = tmp_path / "flags.jsonl"
    monkeypatch.setenv(plug.ENV_RECORDS, str(flags))
    no_crash = types.SimpleNamespace()  # `longrepr` без атрибута `reprcrash`
    cases = [
        (report("t::m", "call", "failed", 1.0, "E   " + phrase,
                crash(phrase)), True),
        (report("t::n", "call", "failed", 1.0, "E   " + phrase, no_crash),
         True),
        (report("t::a", "call", "failed", 1.0,
                "AssertionError: ждали иное\n" + phrase,
                crash("AssertionError: ждали иное")), False),
        (report("t::e", "call", "failed", 1.0,
                "except subprocess.TimeoutExpired:", no_crash), False),
        (report("t::p", "call", "passed", 1.0, "", None), False),
    ]
    for rep, _ in cases:
        plug.pytest_runtest_logreport(rep)
    got = {json.loads(line)["id"]: json.loads(line)["timeout"]
           for line in read_lines(flags)}
    assert got == {rep.nodeid: flag for rep, flag in cases}

    monkeypatch.delenv(plug.ENV_RECORDS)
    quiet = tmp_path / "quiet"
    quiet.mkdir()
    monkeypatch.chdir(quiet)
    plug.pytest_runtest_logstart(tid, ("tests/x.py", 0, "тест[1]"))
    plug.pytest_runtest_logreport(report(tid, "call", "passed", 0.5, "", None))
    assert list(quiet.iterdir()) == []
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "flags.jsonl", "quiet", "records.jsonl"]


AC14_SOURCE = """\
class C:
    def m(self):
        return lambda: 1
"""


def codes_of(code):
    """Объект кода и все вложенные объекты кода в его константах."""
    out = [code]
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            out += codes_of(const)
    return out


def function_code(source, filename):
    """Объект кода единственной функции из текста `source`."""
    module = compile(source, filename, "exec")
    return [c for c in module.co_consts if isinstance(c, types.CodeType)][0]


def map_round(plug, monkeypatch, root, tmp_path, outside, records):
    """Один ход карты: configure → setup → on_start → on_audit → logfinish.

    Возвращает записи карты из файла и значения, которые вернул `on_start`.
    """
    monkeypatch.setenv(plug.ENV_RECORDS, str(records))
    tid = "tests/test_a.py::t"
    plug.pytest_configure(make_config(root, kw_spy()))
    plug.pytest_runtest_setup(types.SimpleNamespace(nodeid=tid))

    codes = codes_of(compile(AC14_SOURCE, str(tmp_path / "orchestrator"
                                              / "a.py"), "exec"))
    codes.append(function_code("def t():\n    pass\n",
                               str(tmp_path / "tests" / "test_a.py")))
    codes.append(function_code("def s():\n    pass\n", "<string>"))
    codes.append(function_code("def o():\n    pass\n",
                               str(outside / "orchestrator" / "o.py")))
    codes.append(function_code("def e():\n    pass\n",
                               str(tmp_path / "orchestrator" / "ext.py")))
    returned = [plug.on_start(code, 0) for code in codes]

    plug.on_audit("subprocess.Popen", (None, ["git", "status"], None, None))
    plug.on_audit("subprocess.Popen",
                  (None, ["python3", "-c", "pass"], None, None))
    plug.on_audit("subprocess.Popen", (None, ["tools/run.py"], None, None))
    plug.on_audit("subprocess.Popen",
                  (pathlib.Path(sys.executable),
                   [pathlib.Path(sys.executable), pathlib.Path("x")],
                   None, None))
    plug.on_audit("subprocess.Popen",
                  (str(tmp_path / "interp"), ["interp"], None, None))
    plug.on_audit("subprocess.Popen", ())
    plug.on_audit("os.system", (b"true",))
    plug.on_audit("open", (str(tmp_path / "f"), "r", 0))

    plug.pytest_runtest_logfinish(tid, ("tests/test_a.py", 0, "t"))
    plug.pytest_unconfigure(make_config(root, kw_spy()))
    maps = [json.loads(line) for line in read_lines(records)
            if json.loads(line)["kind"] == "map"]
    return maps, returned


def test_ac14_function_map_and_process_count(tmp_path, monkeypatch):
    """Карта функций теста и счёт процессов по событиям аудита.

    Объекты кода: тело модуля, тело класса `C`, метод `C.m` и лямбда в нём
    из `orchestrator/a.py`; функция `tests/test_a.py`; функция с именем
    `<string>` (рабочий каталог — `orchestrator/` под корнем, поэтому
    отсекает её только правило имён `<…>`); функция файла вне корня;
    функция `orchestrator/ext.py` — символической ссылки на файл вне
    корня. События: три команды `subprocess.Popen`, интерпретатор теста
    объектами пути, ссылка `interp` на интерпретатор, пустой кортеж,
    `os.system` с байтами и постороннее `open`. Тот же ход с корнем —
    символической ссылкой на `tmp_path` — даёт ту же запись.

    Ловит мутацию: тело класса в карте (`C` в функциях); функция `tests/`
    в карте; имена вида `<…>` не отсекаются (`orchestrator/<string>` в
    карте); `os.path.realpath` только у корня (`ext.py` в карте); пути
    сравниваются без `os.path.realpath` (при корне-ссылке карта пуста);
    процесс python только по имени (`python_processes` 3 вместо 4); байты
    либо объект пути роняют обработчик (исключение); постороннее событие
    считается процессом (`processes` 8).
    """
    assert importlib.util.find_spec("orchestrator.measure_plug") is not None
    plug = load(monkeypatch)
    install_spies(monkeypatch, Spy(None))
    monkeypatch.setenv(plug.ENV_MAP, "1")

    with tempfile.TemporaryDirectory() as outside_dir:
        outside = pathlib.Path(outside_dir)
        (outside / "ext.py").write_text("def e():\n    pass\n",
                                        encoding="utf-8")
        (tmp_path / "orchestrator").mkdir()
        (tmp_path / "tests").mkdir()
        os.symlink(outside / "ext.py", tmp_path / "orchestrator" / "ext.py")
        os.symlink(sys.executable, tmp_path / "interp")
        os.symlink(tmp_path, outside / "root")
        monkeypatch.chdir(tmp_path / "orchestrator")

        expected = {"kind": "map", "id": "tests/test_a.py::t",
                    "functions": [["orchestrator/a.py", "C.m"],
                                  ["orchestrator/a.py",
                                   "C.m.<locals>.<lambda>"]],
                    "processes": 7, "python_processes": 4}

        maps, returned = map_round(plug, monkeypatch, tmp_path, tmp_path,
                                   outside, tmp_path / "records.jsonl")
        assert maps == [expected]
        assert all(r is sys.monitoring.DISABLE for r in returned)

        maps, returned = map_round(plug, monkeypatch, outside / "root",
                                   tmp_path, outside,
                                   tmp_path / "records_link.jsonl")
        assert maps == [expected]
        assert all(r is sys.monitoring.DISABLE for r in returned)


def one_test_run(plug, root, tid):
    """Полный ход одного теста: configure … unconfigure."""
    config = make_config(root, kw_spy())
    plug.pytest_configure(config)
    plug.pytest_runtest_logstart(tid, ("tests/x.py", 0, "t"))
    plug.pytest_runtest_setup(types.SimpleNamespace(nodeid=tid))
    for when in ("setup", "call", "teardown"):
        plug.pytest_runtest_logreport(report(tid, when, "passed", 0.01, "",
                                             None))
    plug.pytest_runtest_logfinish(tid, ("tests/x.py", 0, "t"))
    plug.pytest_unconfigure(config)


def test_ac15_map_switch_and_extensibility(tmp_path, monkeypatch):
    """Карта включается только переменной карты и занимает номер 4; занятый номер — исключение.

    С переменной карты `pytest_configure` регистрирует `on_start` на
    `PY_START` и ставит `on_audit` обработчиком аудита, `pytest_unconfigure`
    выключает события. Без переменной карты полный ход теста не трогает ни
    одной подменённой функции и не пишет строк `"map"`; с переменной — ровно
    одна строка `"map"` с id теста. Шпион `use_tool_id`, бросающий
    `ValueError`, — `pytest_configure` бросает исключение с «4».

    Ловит мутацию: события включаются без переменной карты (шпионы вызваны);
    строка карты пишется без переменной; занятый номер инструмента молча
    выключает карту (исключения нет).
    """
    assert importlib.util.find_spec("orchestrator.measure_plug") is not None
    plug = load(monkeypatch)
    spies = install_spies(monkeypatch, Spy(None))
    tid = "tests/x.py::t"

    monkeypatch.setenv(plug.ENV_MAP, "1")
    plug.pytest_configure(make_config(tmp_path, kw_spy()))
    assert ((plug.TOOL_ID, sys.monitoring.events.PY_START, plug.on_start)
            in spies["register_callback"].calls)
    assert spies["addaudithook"].calls == [(plug.on_audit,)]
    assert plug.TOOL_ID == 4
    assert [call[0] for call in spies["use_tool_id"].calls] == [4]
    plug.pytest_unconfigure(make_config(tmp_path, kw_spy()))
    assert (plug.TOOL_ID, 0) in spies["set_events"].calls

    monkeypatch.delenv(plug.ENV_MAP)
    spies = install_spies(monkeypatch, Spy(None))
    plain = tmp_path / "plain.jsonl"
    monkeypatch.setenv(plug.ENV_RECORDS, str(plain))
    one_test_run(plug, tmp_path, tid)
    assert all(spy.calls == [] for spy in spies.values())
    assert [line for line in read_lines(plain)
            if json.loads(line)["kind"] == "map"] == []

    monkeypatch.setenv(plug.ENV_MAP, "1")
    mapped = tmp_path / "mapped.jsonl"
    monkeypatch.setenv(plug.ENV_RECORDS, str(mapped))
    one_test_run(plug, tmp_path, tid)
    maps = [json.loads(line) for line in read_lines(mapped)
            if json.loads(line)["kind"] == "map"]
    assert [entry["id"] for entry in maps] == [tid]

    install_spies(monkeypatch, RaisingSpy(None))
    with pytest.raises(Exception, match="4"):
        plug.pytest_configure(make_config(tmp_path, kw_spy()))
