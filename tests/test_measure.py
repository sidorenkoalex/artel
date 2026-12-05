"""Чистые функции замера `orchestrator/measure.py`: места мутаций и патчи, заявленные патчи, выборка функций и мутаций, исход теста и паспорт файла тестов.

Группа: долгоживущий
Красен до реализации: модуля `orchestrator.measure` нет — первая проверка каждого теста `importlib.util.find_spec("orchestrator.measure") is not None` падает утверждением.

Малые тесты на фиксированных входах-литералах: без git, без песочницы
пульта, без дочерних процессов и без прогонов pytest; модуль импортируется
внутри теста. Записи паспорта собирают помощники этого файла из
литеральных зёрен `SEEDS`.
"""
import importlib
import importlib.util

import pytest

pytestmark = pytest.mark.size("small")

MODULE = "orchestrator.measure"

# Три зерна паспорта; первое — `seeds[0]` для записей прочих файлов.
SEEDS = ["s1", "s2", "s3"]

FUNC_F = ("orchestrator/a.py", "f")


def load():
    """Модуль замера, импортированный по имени."""
    return importlib.import_module(MODULE)


def rec(mutation, scope, seed, run, tid, outcome):
    """Одна запись прогона в форме требования 7."""
    return {"mutation": mutation, "scope": scope, "seed": seed, "run": run,
            "id": tid, "outcome": outcome}


def control(m, tid):
    """Шесть зелёных записей контроля теста файла: три зерна, прогоны 1 и 2."""
    return [rec(m.CONTROL, m.SCOPE_FILE, seed, run, tid, m.PASSED)
            for seed in SEEDS for run in (1, 2)]


def caught_on(m, num, tid, seeds):
    """Тест красен в прогонах 1 и 2 на зёрнах `seeds`, на прочих зёрнах зелен
    в прогоне 1."""
    out = []
    for seed in SEEDS:
        if seed in seeds:
            out.append(rec(num, m.SCOPE_FILE, seed, 1, tid, m.FAILED))
            out.append(rec(num, m.SCOPE_FILE, seed, 2, tid, m.FAILED))
        else:
            out.append(rec(num, m.SCOPE_FILE, seed, 1, tid, m.PASSED))
    return out


def entry(cost, functions, python_processes):
    """Запись теста файла в `plan["tests"]`."""
    return {"cost": cost, "functions": set(functions),
            "python_processes": python_processes}


def mutation(tests):
    """Запись мутации в `plan["mutations"]` с функцией `orchestrator/a.py::f`."""
    return {"functions": [FUNC_F], "tests": list(tests), "declared": False,
            "kind": "вызов удалён", "site": "orchestrator/a.py:3"}


def drop(records, mutation_num, tid, seed, run):
    """Записи без одной записи прогона файла (`SCOPE_FILE`)."""
    return [r for r in records
            if not (r["mutation"] == mutation_num and r["id"] == tid
                    and r["seed"] == seed and r["run"] == run)]


A = "tests/test_f.py::test_a"
B = "tests/test_f.py::test_b"
C = "tests/test_f.py::test_c"
D = "tests/test_f.py::test_d"


def redundancy_case(m):
    """Базовый случай AC-8: A (цена 5) и B (цена 1) ловят на всех зёрнах
    мутации 1–10, B исполняет все функции A, C (цена 3) единственный ловит
    мутацию 11. Каждый вызов строит новые словари."""
    plan = {
        "path": "tests/test_f.py",
        "seeds": list(SEEDS),
        "tests": {
            A: entry(5, [FUNC_F], 0),
            B: entry(1, [FUNC_F, ("orchestrator/a.py", "g")], 0),
            C: entry(3, [("orchestrator/a.py", "h")], 0),
        },
        "unmapped": {},
        "mutations": {num: mutation([A, B]) for num in range(1, 11)},
        "others": {},
    }
    plan["mutations"][11] = mutation([C])
    records = control(m, A) + control(m, B) + control(m, C)
    for num in range(1, 11):
        records += caught_on(m, num, A, SEEDS) + caught_on(m, num, B, SEEDS)
    records += caught_on(m, 11, C, SEEDS)
    return plan, records


AC1_SOURCE = '''\
def deco(arg):
    return lambda fn: fn


@deco(1)
def f(a, b, x, flag=True):
    if a == b:
        ok = a < b
    return x
    return None
    g(a)
    y = True

    def inner(c, d):
        if c:
            pass
        elif d:
            return

    k = lambda: a > b


def f():
    h(2)
'''


def test_ac1_mutation_sites_kinds_and_exclusions():
    """Места мутаций функции `f`: по одному месту каждого вида, вложенное и чужое — не места.

    В тексте первое определение `f` (строки 6–20, декоратор на строке 5)
    несёт ровно пять мест; вложенная `inner`, лямбда, декоратор, значение
    параметра по умолчанию, `return None`, сравнение — условие `if` и
    второе определение `f` (строка 24, `h(2)`) мест не дают. По имени
    «f.<locals>.inner» — два условия `if`/`elif`, по отсутствующему имени —
    пустой перечень.

    Ловит мутацию: обход входит во вложенную функцию (у `f` появятся места
    `if c:`/`elif d:` — мест больше пяти); значение по умолчанию `True`
    считается местом (второе место «константа наоборот»); `return None`
    считается местом (второе «возврат None»); сравнение в условии `if` даёт
    место «сравнение наоборот» (два места вида); сравнение заменяется не
    противоположным оператором (замена не «(a >= b)»); берутся места
    последнего определения (место `h(2)` на строке 24); `elif` не место
    (у inner одно место); `return` без значения — место (у inner три места).
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()

    sites = measure.mutation_sites(AC1_SOURCE, "f")
    assert len(sites) == 5
    assert sorted(s["kind"] for s in sites) == sorted(measure.MUTATION_KINDS)
    # Первое определение `f`: строка `def` — 6, последняя строка тела — 20.
    assert all(6 <= s["line"] <= 20 for s in sites)
    replacements = {s["kind"]: s["replacement"] for s in sites}
    assert replacements == {
        "условие наоборот": "not (a == b)",
        "сравнение наоборот": "(a >= b)",
        "возврат None": "None",
        "вызов удалён": "pass",
        "константа наоборот": "False",
    }

    inner = measure.mutation_sites(AC1_SOURCE, "f.<locals>.inner")
    assert [s["kind"] for s in inner] == ["условие наоборот",
                                          "условие наоборот"]
    assert sorted(s["replacement"] for s in inner) == ["not (c)", "not (d)"]

    assert measure.mutation_sites(AC1_SOURCE, "absent") == []


AC2_SOURCE = ("def f(a, b):\n"
              "    if (a and\n"
              "            b):\n"
              "        return 1\n"
              "    имя = 'жук'; ok = a < b\n"
              "    return ok\n")


def test_ac2_apply_mutation_and_patch():
    """Замена места байтами, прочие строки прежние; патч с заголовками a/ и b/ и строкой о переводе строки.

    Место условия занимает строки 2–3 (столбцы `ast`: с 8 по 13). Место
    сравнения `a < b` в строке 5 начинается в столбце 28 в байтах UTF-8 —
    левее него шесть кириллических букв, в знаках столбец был бы 22.
    Патч пути «orchestrator/x.py» несёт заголовки и строки «-»/«+»; у текста
    без перевода строки в конце и места в последней строке — строку
    «\\ No newline at end of file».

    Ловит мутацию: заменяется только первая строка многострочного места
    (в тексте остаётся хвост «b):» — текст не равен ожидаемому); столбец
    считается в знаках, а не в байтах (замена съедает «жук'; ok = » не там —
    строка 5 иная); заголовок без `a/` и `b/` (нет «--- a/orchestrator/x.py»);
    нет строки «\\ No newline at end of file».
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()

    cond = {"kind": "условие наоборот", "line": 2, "col": 8, "end_line": 3,
            "end_col": 13, "replacement": "not (a and\n            b)",
            "original": "a and\n            b", "def_offset": 1}
    mutated = measure.apply_mutation(AC2_SOURCE, cond)
    assert mutated == ("def f(a, b):\n"
                       "    if (not (a and\n"
                       "            b)):\n"
                       "        return 1\n"
                       "    имя = 'жук'; ok = a < b\n"
                       "    return ok\n")
    compile(mutated, "<mutated>", "exec")

    # Столбцы в байтах UTF-8: «    имя = 'жук'; ok = » — 22 знака, 28 байт.
    cmp_site = {"kind": "сравнение наоборот", "line": 5, "col": 28,
                "end_line": 5, "end_col": 33, "replacement": "(a >= b)",
                "original": "a < b", "def_offset": 4}
    mutated = measure.apply_mutation(AC2_SOURCE, cmp_site)
    assert mutated == AC2_SOURCE.replace("ok = a < b", "ok = (a >= b)")
    compile(mutated, "<mutated>", "exec")

    patch = measure.mutation_patch("orchestrator/x.py", AC2_SOURCE, cmp_site)
    lines = patch.splitlines()
    assert "--- a/orchestrator/x.py" in lines
    assert "+++ b/orchestrator/x.py" in lines
    assert "-    имя = 'жук'; ok = a < b" in lines
    assert "+    имя = 'жук'; ok = (a >= b)" in lines

    tail = "def f(a, b):\n    return a < b"
    tail_site = {"kind": "сравнение наоборот", "line": 2, "col": 11,
                 "end_line": 2, "end_col": 16, "replacement": "(a >= b)",
                 "original": "a < b", "def_offset": 1}
    tail_mutated = measure.apply_mutation(tail, tail_site)
    assert tail_mutated == "def f(a, b):\n    return (a >= b)"
    compile(tail_mutated, "<mutated>", "exec")
    tail_patch = measure.mutation_patch("orchestrator/x.py", tail, tail_site)
    assert "\\ No newline at end of file" in tail_patch.splitlines()


AC3_PATCH = """\
--- a/orchestrator/x.py
+++ b/orchestrator/x.py
@@ -4,7 +4,7 @@
 a4 = 4
 a5 = 5
 a6 = 6
-a7 = 7
+a7 = 70
 a8 = 8
 a9 = 9
 a10 = 10
--- a/orchestrator/y.py
+++ b/orchestrator/y.py
@@ -1,6 +1,7 @@
 b1 = 1
 b2 = 2
 b3 = 3
+bn = 0
 b4 = 4
 b5 = 5
 b6 = 6
"""

AC3_SOURCE = """\
import os
def f(a):
    x = 1
    y = 2
    def inner():
        return x
    z = inner()
    w = z + y
    return w


q = 1
"""


def test_ac3_patch_targets_and_functions_at():
    """Строки старой стороны патча с контекстом и самая внутренняя функция строки.

    Патч двух файлов формы `git diff` (три строки контекста): замена строки
    7 у `orchestrator/x.py` и вставка после строки 3 у `orchestrator/y.py`.
    `functions_at`: строка 7 лежит в `f` (строки 2–9), строка 5 — в
    `inner` (строки 5–6), строка 12 — вне функций.

    Ловит мутацию: номер берётся из начала ханка без учёта строк контекста
    (дал бы `[4]` и `[1]`); вставка без удаления теряется (у y.py пустой
    перечень либо пути нет); вместо внутренней функции берётся внешняя
    (строка 5 — «f»).
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()

    assert measure.patch_targets(AC3_PATCH) == {"orchestrator/x.py": [7],
                                                "orchestrator/y.py": [3]}
    assert measure.functions_at(AC3_SOURCE, [7, 5, 12]) == {
        7: "f", 5: "f.<locals>.inner", 12: measure.MODULE_LEVEL}


def test_ac4_select_functions_conditions():
    """Выборка: функции тестов файла из `orchestrator/`/`scripts/` с не более чем 60 тестами, без лямбд.

    Тест файла `tests/test_x.py` исполняет `f` (всего 60 тестов набора), `g`
    (61), `tests/sandbox.py::h`, `scripts/s.py::k` (1) и лямбду в `f`;
    `orchestrator/b.py::q` исполняет только тест другого файла. Прочие
    тесты набора — в файле `tests/test_o.py`, их число задано так, чтобы
    счёт `f` был ровно 60, `g` — 61.

    Ловит мутацию: порог «меньше 60» вместо «не больше» (`f` выпадет из
    выборки); функции `tests/` в выборке (`h` в "selected"); функции чужих
    тестов в выборке (`q` в "selected"); лямбда не пропущена (её нет в
    "skipped" либо она в "selected").
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()

    lam = ("orchestrator/a.py", "f.<locals>.<lambda>")
    suite_map = {"tests/test_x.py::t1": {
        ("orchestrator/a.py", "f"), ("orchestrator/a.py", "g"),
        ("tests/sandbox.py", "h"), ("scripts/s.py", "k"), lam}}
    # 59 тестов другого файла исполняют f и g, ещё один — только g:
    # с тестом файла счёт f — 60 (на пороге), g — 61 (за порогом).
    for n in range(59):
        suite_map[f"tests/test_o.py::o{n}"] = {("orchestrator/a.py", "f"),
                                               ("orchestrator/a.py", "g")}
    suite_map["tests/test_o.py::o59"] = {("orchestrator/a.py", "g")}
    suite_map["tests/test_y.py::only"] = {("orchestrator/b.py", "q")}

    out = measure.select_functions(suite_map, "tests/test_x.py")
    assert [tuple(p) for p in out["selected"]] == [("orchestrator/a.py", "f"),
                                                   ("scripts/s.py", "k")]
    lam_skipped = [s for s in out["skipped"] if (s[0], s[1]) == lam]
    assert len(lam_skipped) == 1
    assert isinstance(lam_skipped[0][2], str) and lam_skipped[0][2]


def test_ac5_pick_mutations_round_robin():
    """Выбор мутаций: по кругу видов в перемешанном порядке, свой генератор на ключ функции.

    Двенадцать мест — по три вида «константа наоборот» (строки 1–3),
    «вызов удалён» (4–6), «сравнение наоборот» (7–9), «условие наоборот»
    (10–12): вид, первым встречающийся в тексте, в `MUTATION_KINDS` не
    первый. Три места при пределе 8 — все три; предел 3 — `ValueError`.

    Ловит мутацию: выбор первых по порядку без чередования видов (первые
    четыре — одного вида); второй круг в ином порядке видов; один генератор
    на все функции (вызов с ключом g между вызовами меняет выбор f);
    предел меньше 4 принят; генератор без key (выбор для g равен выбору
    для f); нет перемешивания внутри вида; начальный порядок видов —
    порядок первого появления в тексте (перечень `[2, 4, 7, 11, 1, 6, 8, 10]`
    вместо закреплённого).
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()

    kinds = (["константа наоборот"] * 3 + ["вызов удалён"] * 3
             + ["сравнение наоборот"] * 3 + ["условие наоборот"] * 3)

    def twelve():
        return [{"kind": kind, "line": n + 1} for n, kind in enumerate(kinds)]

    three = [{"kind": "вызов удалён", "line": 1},
             {"kind": "константа наоборот", "line": 2},
             {"kind": "вызов удалён", "line": 3}]
    picked = measure.pick_mutations(three, 8, "20261204",
                                    "orchestrator/a.py::f")
    assert sorted(s["line"] for s in picked) == [1, 2, 3]

    first = measure.pick_mutations(twelve(), 8, "20261204",
                                   "orchestrator/a.py::f")
    lines = [s["line"] for s in first]
    # Литерал вычислен алгоритмом требования 5 вне теста:
    # random.Random("20261204:orchestrator/a.py::f") перемешивает места
    # каждого вида в порядке MUTATION_KINDS, затем перечень видов,
    # начальный порядок которого — MUTATION_KINDS; места берутся по кругу.
    assert lines == [11, 7, 4, 2, 10, 9, 5, 1]
    picked_kinds = [s["kind"] for s in first]
    assert len(set(picked_kinds[:4])) == 4
    assert picked_kinds[4:] == picked_kinds[:4]

    again = measure.pick_mutations(twelve(), 8, "20261204",
                                   "orchestrator/a.py::f")
    assert [s["line"] for s in again] == lines
    other_key = measure.pick_mutations(twelve(), 8, "20261204",
                                       "orchestrator/a.py::g")
    after_g = measure.pick_mutations(twelve(), 8, "20261204",
                                     "orchestrator/a.py::f")
    assert [s["line"] for s in after_g] == lines
    assert [s["line"] for s in other_key] != lines

    other_seed = measure.pick_mutations(twelve(), 8, "20261205",
                                        "orchestrator/a.py::f")
    assert [s["line"] for s in other_seed] != lines

    with pytest.raises(ValueError, match="4"):
        measure.pick_mutations(twelve(), 3, "20261204",
                               "orchestrator/a.py::f")


def stage(tid, name, outcome, timeout):
    """Запись этапа плагина в форме требования 8."""
    return {"kind": "stage", "id": tid, "stage": name, "outcome": outcome,
            "timeout": timeout, "duration": 0.01}


def test_ac6_test_outcome_from_stage_records():
    """Исход теста по записям этапов плагина: предел времени, красный, пропуск, зелёный, не исполнен.

    Ловит мутацию: отсутствие записей даёт `passed` (пустой перечень,
    перечень из записи начала и «setup passed» без `call` — не `None`);
    предел времени засчитан обычным красным (`failed` вместо `timeout`);
    падение завершения теста не красное («call passed, teardown failed» —
    `passed`); passed при любом этапе passed («setup passed» — `passed`).
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()
    t = "tests/x.py::t"

    assert measure.test_outcome([stage(t, "setup", "passed", False),
                                 stage(t, "call", "passed", False),
                                 stage(t, "teardown", "passed", False)]
                                ) == measure.PASSED
    assert measure.test_outcome([stage(t, "setup", "passed", False),
                                 stage(t, "call", "failed", False),
                                 stage(t, "teardown", "passed", False)]
                                ) == measure.FAILED
    assert measure.test_outcome([stage(t, "setup", "passed", False),
                                 stage(t, "call", "passed", False),
                                 stage(t, "teardown", "failed", False)]
                                ) == measure.FAILED
    assert measure.test_outcome([stage(t, "setup", "passed", False),
                                 stage(t, "call", "failed", True),
                                 stage(t, "teardown", "passed", False)]
                                ) == measure.TIMEOUT
    assert measure.test_outcome([stage(t, "setup", "skipped", False),
                                 stage(t, "teardown", "passed", False)]
                                ) == measure.SKIPPED
    assert measure.test_outcome([]) is None
    assert measure.test_outcome([{"kind": "start", "id": t}]) is None
    assert measure.test_outcome([stage(t, "setup", "passed", False)]) is None


T = "tests/test_f.py::test_t"
U = "tests/test_f.py::test_u"
X = "tests/test_f.py::test_x"
Y = "tests/test_f.py::test_y"
Z = "tests/test_f.py::test_z"
N = "tests/test_f.py::test_n"


def test_ac7_passport_control_execution_and_catch():
    """Паспорт: поимка по двум прогонам на всех зёрнах, контроль шести записей, неисполненные мутации.

    Тест T: мутация 1 — красен в прогонах 1 и 2 на трёх зёрнах; 2 — красен
    только в прогоне 1 зерна s1; 3 — пойман на s1 и s2; 4 — `timeout` на
    s1, пойман на s2 и s3. X красен только во втором контрольном прогоне
    s2 (и ловит мутацию 1 на всех зёрнах); Y пропущен в одном контрольном
    прогоне; у Z нет записи одного контрольного прогона; N — вне карты.
    Мутация 5: у U нет записи первого прогона на s3; мутация 6: у T
    `failed` первого прогона s1 без записи второго.

    Ловит мутацию: «пойман» по одному прогону (2 в caught T); предел времени
    засчитан красным (4 в caught T); контроль проверяется только в первом
    прогоне (X не исключён, мутация 1 в caught X); отсутствие записи
    читается как зелёный (Z судим; 5 и 6 исполнены и пойманы); тест вне
    карты пропадает из паспорта (N нет в "tests").
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()
    m = measure

    plan = {
        "path": "tests/test_f.py",
        "seeds": list(SEEDS),
        "tests": {tid: entry(cost, [FUNC_F], 0) for tid, cost in
                  ((T, 1), (U, 2), (X, 3), (Y, 4), (Z, 5))},
        "unmapped": {N: "нет в карте набора"},
        "mutations": {1: mutation([T, X]), 2: mutation([T]),
                      3: mutation([T]), 4: mutation([T]),
                      5: mutation([T, U]), 6: mutation([T, U])},
        "others": {},
    }
    records = control(m, T) + control(m, U)
    records += [r for r in control(m, X)
                if not (r["seed"] == "s2" and r["run"] == 2)]
    records.append(rec(m.CONTROL, m.SCOPE_FILE, "s2", 2, X, m.FAILED))
    records += [r for r in control(m, Y)
                if not (r["seed"] == "s1" and r["run"] == 1)]
    records.append(rec(m.CONTROL, m.SCOPE_FILE, "s1", 1, Y, m.SKIPPED))
    records += [r for r in control(m, Z)
                if not (r["seed"] == "s3" and r["run"] == 2)]

    records += caught_on(m, 1, T, SEEDS) + caught_on(m, 1, X, SEEDS)
    records += [rec(2, m.SCOPE_FILE, "s1", 1, T, m.FAILED),
                rec(2, m.SCOPE_FILE, "s1", 2, T, m.PASSED),
                rec(2, m.SCOPE_FILE, "s2", 1, T, m.PASSED),
                rec(2, m.SCOPE_FILE, "s3", 1, T, m.PASSED)]
    records += caught_on(m, 3, T, ["s1", "s2"])
    records += [rec(4, m.SCOPE_FILE, "s1", 1, T, m.TIMEOUT)]
    records += [r for r in caught_on(m, 4, T, ["s2", "s3"])
                if r["seed"] != "s1"]
    records += caught_on(m, 5, T, SEEDS)
    records += drop(caught_on(m, 5, U, ["s1", "s2"]), 5, U, "s3", 1)
    records += drop(caught_on(m, 6, T, SEEDS), 6, T, "s1", 2)
    records += caught_on(m, 6, U, SEEDS)

    out = measure.passport(plan, records)

    assert 1 in out["caught"][T]
    assert 2 not in out["caught"][T]
    assert 2 not in out["partial_by_test"].get(T, [])
    assert 3 in out["partial_by_test"][T]
    assert 4 in out["timeout_by_test"][T]
    assert 4 not in out["caught"][T]

    assert out["tests"][X]["verdict"] == measure.NOT_JUDGED
    assert "контрол" in out["tests"][X]["reason"]
    assert X in out["excluded"]
    assert not out["caught"].get(X)
    for seed in SEEDS:
        assert not out["caught_by_seed"].get(seed, {}).get(X)

    assert out["tests"][Y]["verdict"] == measure.NOT_JUDGED
    assert "пропущен" in out["tests"][Y]["reason"]
    assert out["tests"][Z]["verdict"] == measure.NOT_JUDGED
    assert "нет записи" in out["tests"][Z]["reason"]
    assert out["tests"][N]["verdict"] == measure.NOT_JUDGED
    assert "вне карты" in out["tests"][N]["reason"]

    assert 5 in out["not_executed"]
    assert 6 in out["not_executed"]
    for nums in out["caught"].values():
        assert 5 not in nums and 6 not in nums
    for by_test in out["caught_by_seed"].values():
        for nums in by_test.values():
            assert 5 not in nums and 6 not in nums


def test_ac8_passport_redundant_holder_and_reasons():
    """Избыточный тест A с держателем B; каждое отступление даёт A «не судим» с причиной условия.

    База: A (цена 5) и B (цена 1) ловят мутации 1–10 на всех зёрнах, B
    исполняет все функции A, C (цена 3) единственный ловит мутацию 11.
    Отступления по одному: A исполняет `orchestrator/z.py::w`, которой нет
    у B и нет в выборке; мутация 10 у A не исполнена на зерне s3; цена B
    равна цене A; мутация 12 в перечнях A и B не исполнена у B на s2.
    Добавленный D (цена 2) ловит мутации 1–10 и исполняет функцию, которой
    нет у B, — держатель мутаций A всё равно B.

    Ловит мутацию: держатель той же цены (A избыточен при равной цене B);
    покрытие функций сверяется только по выборке (A избыточен при `w`);
    порог «не меньше 10» не проверяется либо считается по длине перечня
    (причина не «исполненных мутаций 9 …»); неисполненная мутация перечня
    не мешает выводу (A избыточен при мутации 12); держателем берётся не
    самый дешёвый (держатель D); причина без условия (строка иная).
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()
    m = measure
    ten = {num: B for num in range(1, 11)}

    plan, records = redundancy_case(m)
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.REDUNDANT
    assert out["tests"][A]["holders"] == ten
    for seed in SEEDS:
        assert out["tests"][A]["holders_by_seed"][seed] == ten
    assert out["tests"][C]["verdict"] == measure.ONLY_CATCHER
    assert out["tests"][B]["verdict"] != measure.REDUNDANT

    plan, records = redundancy_case(m)
    plan["tests"][A]["functions"].add(("orchestrator/z.py", "w"))
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.NOT_JUDGED
    assert out["tests"][A]["reason"] == (
        "функции без держателя: orchestrator/z.py::w")

    plan, records = redundancy_case(m)
    records = drop(records, 10, A, "s3", 1)
    records = drop(records, 10, A, "s3", 2)
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.NOT_JUDGED
    assert out["tests"][A]["reason"] == (
        "исполненных мутаций 9, нужно не меньше 10")

    plan, records = redundancy_case(m)
    plan["tests"][B]["cost"] = 5
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.NOT_JUDGED
    assert out["tests"][A]["reason"] == (
        "нет держателя: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10")

    plan, records = redundancy_case(m)
    plan["mutations"][12] = mutation([A, B])
    records += caught_on(m, 12, A, [])
    records += drop(caught_on(m, 12, B, []), 12, B, "s2", 1)
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.NOT_JUDGED
    assert out["tests"][A]["reason"] == "неисполненные мутации перечня: 12"

    plan, records = redundancy_case(m)
    plan["tests"][D] = entry(2, [FUNC_F, ("orchestrator/a.py", "d")], 0)
    for num in range(1, 11):
        plan["mutations"][num]["tests"].append(D)
        records += caught_on(m, num, D, SEEDS)
    records += control(m, D)
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.REDUNDANT
    assert out["tests"][A]["holders"] == ten


def test_ac9_passport_verdict_by_seeds():
    """Итог по зёрнам: держатель на каждом зерне по отдельности не делает тест избыточным.

    Случай 1: как в AC-8, но мутацию 7 B не ловит, а ловят три теста
    дешевле A, каждый только на своём зерне — в расчёте каждого зерна
    держатель есть, в расчёте «все зёрна» нет. Случай 2: как в AC-8, но на
    зерне s3 мутацию 7 ловит только A (B ловит её на s1 и s2).

    Ловит мутацию: держатель принимается по одному зерну (случай 1 — A
    избыточен); вывод берётся по первому зерну (случай 2 — A избыточен,
    причина без «зерн»).
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()
    m = measure

    plan, records = redundancy_case(m)
    records = [r for r in records if not (r["mutation"] == 7 and r["id"] == B)]
    records += caught_on(m, 7, B, [])
    for n, seed in enumerate(SEEDS):
        tid = f"tests/test_f.py::test_e{n}"
        plan["tests"][tid] = entry(2 + n, [FUNC_F], 0)
        plan["mutations"][7]["tests"].append(tid)
        records += control(m, tid) + caught_on(m, 7, tid, [seed])
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.NOT_JUDGED

    plan, records = redundancy_case(m)
    records = [r for r in records if not (r["mutation"] == 7 and r["id"] == B)]
    records += caught_on(m, 7, B, ["s1", "s2"])
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.NOT_JUDGED
    assert "зерн" in out["tests"][A]["reason"]
    assert 7 in out["partial_by_test"][B]


def test_ac10_passport_python_child_process_mark():
    """Тест с дочерним процессом python: условие функций применяется, вывод несёт пометку «карта неполна».

    Как в AC-8 с отступлением «A исполняет `orchestrator/z.py::w`, которую
    B не исполняет»: при `"python_processes": 1` и 0 A не судим, пометка —
    только при 1. A с одним дочерним процессом, все функции которого
    исполняет B, избыточен с пометкой.

    Ловит мутацию: пометка не ставится (`"mark"` пуст при 1); условие
    функций пропускается у теста с дочерним процессом (A избыточен при
    `w` и `"python_processes": 1`).
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()
    m = measure

    plan, records = redundancy_case(m)
    plan["tests"][A]["functions"].add(("orchestrator/z.py", "w"))
    plan["tests"][A]["python_processes"] = 1
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.NOT_JUDGED
    assert "карта неполна" in out["tests"][A]["mark"]

    plan, records = redundancy_case(m)
    plan["tests"][A]["functions"].add(("orchestrator/z.py", "w"))
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.NOT_JUDGED
    assert out["tests"][A]["mark"] == ""

    plan, records = redundancy_case(m)
    plan["tests"][A]["python_processes"] = 1
    out = measure.passport(plan, records)
    assert out["tests"][A]["verdict"] == measure.REDUNDANT
    assert "карта неполна" in out["tests"][A]["mark"]


O = "tests/test_o.py::test_o"


def test_ac11_passport_mutation_lists_and_other_files():
    """Перечни мутаций: не пойманные файлом, частично, по пределу времени, против прочих файлов.

    Мутацию 12 тест T ловит только на зерне s1; мутацию 13 у всех тестов
    файла красят только исходы `timeout`. Прочий файл: тест O против
    мутации 12 на зерне s1 — с зелёным контролем прочих и красным дважды;
    с красным контролем; без записи контроля (прогоны 1 и 2 красные);
    годный без записи первого прогона; перечня прочих нет.

    Ловит мутацию: красный и без мутации тест прочего файла считается
    поймавшим (12 не в "not_caught_by_anyone" при красном контроле);
    пойманная частично не идёт в «не пойманные файлом»; неисполненная
    против прочих считается не пойманной никем; timeout засчитан поимкой
    файлом (13 не в "not_caught_by_file"); прочий тест без записи контроля
    годен (O не в "unfit_others").
    """
    assert importlib.util.find_spec("orchestrator.measure") is not None
    measure = load()
    m = measure

    def case(others, other_records):
        plan = {
            "path": "tests/test_f.py",
            "seeds": list(SEEDS),
            "tests": {T: entry(1, [FUNC_F], 0), U: entry(2, [FUNC_F], 0)},
            "unmapped": {},
            "mutations": {12: mutation([T, U]), 13: mutation([T, U])},
            "others": others,
        }
        records = control(m, T) + control(m, U)
        records += caught_on(m, 12, T, ["s1"]) + caught_on(m, 12, U, [])
        records += [rec(13, m.SCOPE_FILE, seed, 1, T, m.TIMEOUT)
                    for seed in SEEDS]
        records += caught_on(m, 13, U, [])
        return measure.passport(plan, records + other_records)

    def other(mutation_num, run, outcome):
        return rec(mutation_num, m.SCOPE_OTHERS, "s1", run, O, outcome)

    red_twice = [other(12, 1, m.FAILED), other(12, 2, m.FAILED)]

    out = case({12: [O]}, [other(m.CONTROL, 1, m.PASSED)] + red_twice)
    assert 12 in out["not_caught_by_file"]
    assert 12 in out["partial"]
    assert 12 not in out["not_caught_by_anyone"]
    assert 13 in out["not_caught_by_file"]
    assert 13 in out["timeout"]

    out = case({12: [O]}, [other(m.CONTROL, 1, m.FAILED)] + red_twice)
    assert O in out["unfit_others"]
    assert 12 in out["not_caught_by_anyone"]

    out = case({12: [O]}, list(red_twice))
    assert O in out["unfit_others"]
    assert 12 in out["not_caught_by_anyone"]

    out = case({12: [O]}, [other(m.CONTROL, 1, m.PASSED)])
    assert 12 in out["not_executed_vs_others"]
    assert 12 not in out["not_caught_by_anyone"]

    out = case({}, [])
    assert 12 in out["not_caught_by_anyone"]
