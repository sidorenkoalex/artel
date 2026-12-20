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


def test_ac1_executor_job_cost_limit_and_split_job():
    """Цена задания, предел задания и деление по тестам на фиксированных заданиях.

    Группа: долгоживущий

    Задание «k» из четырёх тестов ценой 100, 95, 100 и 400 при окне 340
    делится на четыре части по одному тесту: первые два вместе не
    помещаются (195 + 8 + 100 = 303 > 300), последняя часть урезана до
    наибольшего предела 300; части наследуют поля задания, ключи частей
    различны. Задание из двух тестов по 10 и задание с путями отбора
    возвращаются целиком.

    Ловит мутацию: «помещается целиком» по нулевому полю цены, а не по
    сумме цен тестов (задание «k» возвращается одной частью); конструктор
    принимает `cost`; тест без цены считается нулевым (`job.cost` 38 вместо
    41); деление без `JOB_START_COST_SEC` (частей три — 100 и 95 сходятся
    в 295); тест, не помещающийся один, отбрасывается (частей три);
    наибольший предел без вычета двух запасов окна (`max_job_limit(340)` =
    340 или 320); части теряют группу или наложение; все части под одним
    ключом.
    """
    measure = importlib.import_module("orchestrator.measure")
    assert hasattr(measure, "split_job"), "узла split_job ещё нет"
    assert hasattr(measure, "Job"), "описания задания Job ещё нет"

    assert measure.job_limit(10) == measure.JOB_LIMIT_MIN_SEC
    assert measure.job_limit(200) == 300
    assert measure.max_job_limit(340) == 300

    ids = ("tests/test_a.py::t1", "tests/test_a.py::t2",
           "tests/test_a.py::t3", "tests/test_a.py::t4")
    costs = {ids[0]: 100, ids[1]: 95, ids[2]: 100, ids[3]: 400}
    job = measure.Job(key="k", paths=("tests/test_a.py",), ids=ids,
                      group="g", seed="7", env={"E": "1"}, test_costs=costs,
                      overlay={"x.py": b"1"})
    assert job.cost == 703

    # Цена третьего теста не известна — DEFAULT_TEST_COST_SEC = 3.
    three = measure.Job(key="k3", paths=("tests/test_a.py",),
                        ids=("tests/test_a.py::a", "tests/test_a.py::b",
                             "tests/test_a.py::c"),
                        test_costs={"tests/test_a.py::a": 10,
                                    "tests/test_a.py::b": 20})
    assert three.cost == 10 + 20 + 3 + 8

    with pytest.raises(TypeError):
        measure.Job(key="k", paths=("p",), ids=("p::t",), cost=5)

    parts = measure.split_job(job, 340)
    assert [tuple(part.ids) for part in parts] == [(tid,) for tid in ids]
    assert parts[3].limit == 300
    for part in parts[:3]:
        assert part.limit is not None and part.limit <= 300
    for part in parts:
        assert part.paths == job.paths
        assert part.group == "g"
        assert part.seed == "7"
        assert part.env == {"E": "1"}
        assert part.record_map is False
        assert part.test_costs == costs
        assert part.overlay == {"x.py": b"1"}
    assert len({part.key for part in parts}) == 4

    small = measure.Job(key="s", paths=("tests/test_a.py",),
                        ids=("tests/test_a.py::t1", "tests/test_a.py::t2"),
                        test_costs={"tests/test_a.py::t1": 10,
                                    "tests/test_a.py::t2": 10})
    assert measure.split_job(small, 340) == [small]
    selected = measure.Job(key="sel", paths=("tests/test_a.py",),
                           select_paths=("tests/test_a.py",))
    assert measure.split_job(selected, 340) == [selected]


def test_ac2_executor_job_status_from_plugin_records():
    """Статус и судьба тестов задания по записям плагина — литералам.

    Группа: долгоживущий

    Перечень из трёх id: все завершены; снятие посреди второго теста
    (`call passed` без `teardown`); снятие между тестами; ошибка сбора;
    записей нет. Задание с путями отбора (`ids` = `None`): снятие, ошибка
    сбора, исполнение одного теста, второй тест только с записью начала.

    Ловит мутацию: тест без записей считается зелёным; тест с `call passed`
    без `teardown` считается завершённым (второй id в случае снятия);
    шедшим назван первый тест без записей (третий вместо второго); снятие
    между тестами названо исполнением; ошибка сбора не отличается от
    отсутствия записей; у задания с путями отбора снятое задание и задание
    с ошибкой сбора получают `JOB_DONE`.
    """
    measure = importlib.import_module("orchestrator.measure")
    assert hasattr(measure, "job_status"), "узла job_status ещё нет"

    a, b, c = "tests/test_s.py::a", "tests/test_s.py::b", "tests/test_s.py::c"

    def st(tid, name, outcome):
        return {"kind": "stage", "id": tid, "stage": name,
                "outcome": outcome, "timeout": False, "duration": 0.01}

    def full(tid):
        return [{"kind": "start", "id": tid}, st(tid, "setup", "passed"),
                st(tid, "call", "passed"), st(tid, "teardown", "passed")]

    done = measure.job_status([a, b, c], full(a) + full(b) + full(c), False)
    assert done["status"] == measure.JOB_DONE
    assert done["tests"] == {a: "passed", b: "passed", c: "passed"}

    mid = full(a) + [{"kind": "start", "id": b}, st(b, "setup", "passed"),
                     st(b, "call", "passed")]
    cut = measure.job_status([a, b, c], mid, True)
    assert cut["status"] == measure.JOB_CUT
    assert cut["running"] == b
    assert cut["tests"][a] == "passed"
    assert cut["tests"][b] == measure.NOT_RUN
    assert cut["tests"][c] == measure.NOT_RUN
    assert cut["unstarted"] == [c]

    between = measure.job_status([a, b, c], full(a), True)
    assert between["status"] == measure.JOB_CUT
    assert between["running"] is None
    assert between["unstarted"] == [b, c]

    broken = full(a) + [{"kind": "collect-error", "path": "tests/test_t.py"}]
    collect = measure.job_status([a, b, c], broken, False)
    assert collect["status"] == measure.JOB_COLLECT_ERROR
    assert collect["tests"][b] == measure.NOT_RUN
    assert collect["tests"][c] == measure.NOT_RUN

    empty = measure.job_status([a, b, c], [], False)
    assert empty["status"] == measure.JOB_NO_RECORDS
    assert empty["tests"] == {a: measure.NOT_RUN, b: measure.NOT_RUN,
                              c: measure.NOT_RUN}

    one = [{"kind": "start", "id": "t1"}, st("t1", "setup", "passed"),
           st("t1", "call", "passed"), st("t1", "teardown", "passed")]
    assert measure.job_status(None, one, True)["status"] == measure.JOB_CUT
    with_error = one + [{"kind": "collect-error", "path": "tests/test_t.py"}]
    assert (measure.job_status(None, with_error, False)["status"]
            == measure.JOB_COLLECT_ERROR)
    selected = measure.job_status(None, one, False)
    assert selected["status"] == measure.JOB_DONE
    assert selected["tests"] == {"t1": "passed"}
    assert selected["unstarted"] is None
    unfinished = measure.job_status(
        None, one + [{"kind": "start", "id": "t2"}], False)
    assert unfinished["status"] == measure.JOB_NO_RECORDS
    assert unfinished["tests"]["t2"] == measure.NOT_RUN


def test_ac3_executor_lock_windows_take_wait_and_pause(monkeypatch):
    """Окна замка на подставных часах и шпионах канала замка `suite_lock`.

    Группа: долгоживущий

    Время идёт только вызовом подставной паузы (начало 1000); окно
    `suite_hold.limit_bound()` = 100 − 30 = 70. Сценарии: замок свободен;
    занят живым процессом при `wait_minutes` = 0; занят 25 с; замок взял
    другой между наблюдением и взятием; занят всё время; пауза после
    своего окна; `wait_minutes` вне 0…60; срок ожидания на каждое взятие.

    Ловит мутацию: взятие сразу при свободном замке (`acquire` в момент
    первого `holder`); пауза после своего окна короче 16 с; срок окна не от
    момента взятия либо равен `FULL_SUITE_TIMEOUT_SEC` (`deadline` =
    `taken_at` + 30); один срок ожидания на весь итератор (`LockBusy` около
    1060 вместо второго окна); отказ снимает чужой замок (`release`
    вызван); отказ «замок взял другой» принят за взятие (одно `acquire`);
    опрос чаще шага; отказ позже срока плюс шаг; `wait_minutes` вне 0…60
    принимается.
    """
    measure = importlib.import_module("orchestrator.measure")
    assert hasattr(measure, "lock_windows"), "узла lock_windows ещё нет"
    suite_lock = importlib.import_module("orchestrator.suite_lock")
    config = importlib.import_module("orchestrator.config")
    monkeypatch.setattr(config, "FULL_SUITE_LOCK_WAIT_SEC", 100)
    monkeypatch.setattr(config, "FULL_SUITE_TIMEOUT_SEC", 30)

    import os
    live = {"pid": os.getpid(), "kind": suite_lock.KIND_EXTERNAL,
            "reason": "x", "task_id": None}

    class Lock:
        """Подставные часы, пауза и шпионы канала замка одного сценария."""

        def __init__(self, busy, acquire_answers):
            self.now = [1000.0]
            self.busy = busy
            self.answers = list(acquire_answers)
            self.holder_calls = []
            self.acquire_calls = []
            self.release_calls = []
            monkeypatch.setattr(suite_lock, "holder", self.holder)
            monkeypatch.setattr(suite_lock, "acquire", self.acquire)
            monkeypatch.setattr(suite_lock, "release", self.release)

        def clock(self):
            return self.now[0]

        def pause(self, seconds):
            self.now[0] += seconds
            if self.now[0] > 1000 + 10000:
                raise RuntimeError("подставное время ушло за 11000")

        def holder(self):
            answer = live if self.busy(self) else None
            self.holder_calls.append((self.now[0], answer))
            return answer

        def acquire(self, *args, **kwargs):
            kind = kwargs.get("kind", args[2] if len(args) > 2 else None)
            reason = kwargs.get("reason", args[3] if len(args) > 3 else None)
            self.acquire_calls.append((self.now[0], kind, reason))
            return self.answers.pop(0) if self.answers else None

        def release(self, *args, **kwargs):
            self.release_calls.append(self.now[0])

        def windows(self, wait_minutes):
            return iter(measure.lock_windows("проба", wait_minutes,
                                             clock=self.clock,
                                             pause=self.pause))

    def finish(it):
        close = getattr(it, "close", None)
        if close is not None:
            close()

    # (а) Замок свободен с начала.
    lock = Lock(lambda s: False, [])
    it = lock.windows(1)
    w = next(it)
    first_holder = lock.holder_calls[0][0]
    assert len(lock.acquire_calls) == 1
    taken, kind, reason = lock.acquire_calls[0]
    assert kind == suite_lock.KIND_EXTERNAL
    assert reason == "проба"
    assert taken >= first_holder + measure.LOCK_YIELD_SEC
    assert w.taken_at == taken
    assert w.deadline == taken + 70
    finish(it)

    # (б) Замок держит живой процесс, ожидания нет.
    lock = Lock(lambda s: True, [])
    with pytest.raises(measure.LockBusy) as busy:
        next(lock.windows(0))
    assert "x" in str(busy.value)
    assert lock.acquire_calls == []
    assert lock.release_calls == []

    # (в) Замок занят 25 с, затем свободен.
    lock = Lock(lambda s: s.now[0] < 1025, [])
    it = lock.windows(1)
    next(it)
    busy_times = [t for t, answer in lock.holder_calls if answer is not None]
    assert len(busy_times) >= 2
    for earlier, later in zip(busy_times, busy_times[1:]):
        assert later - earlier == pytest.approx(measure.LOCK_POLL_SEC)
    first_free = next(t for t, answer in lock.holder_calls if answer is None)
    assert lock.acquire_calls[0][0] >= first_free + measure.LOCK_YIELD_SEC
    finish(it)

    # (г) Замок взял другой между наблюдением и взятием.
    def taken_by_other(s):
        if not s.acquire_calls:
            return False
        return s.now[0] < s.acquire_calls[0][0] + 20

    lock = Lock(taken_by_other, [live, None])
    it = lock.windows(1)
    w = next(it)
    assert len(lock.acquire_calls) == 2
    assert w.taken_at == lock.acquire_calls[1][0]
    finish(it)

    # (г) Замок занят всё время — отказ в срок ожидания.
    lock = Lock(lambda s: True, [])
    with pytest.raises(measure.LockBusy):
        next(lock.windows(1))
    assert 60 <= lock.now[0] - 1000 <= 60 + measure.LOCK_POLL_SEC
    assert lock.release_calls == []

    # (д) Пауза после своего окна.
    lock = Lock(lambda s: False, [])
    it = lock.windows(1)
    w1 = next(it)
    w1.close()
    assert len(lock.release_calls) == 1
    next(it)
    assert len(lock.acquire_calls) == 2
    assert (lock.acquire_calls[1][0]
            >= lock.release_calls[0] + measure.LOCK_OWN_PAUSE_SEC)
    finish(it)

    # (е) wait_minutes вне 0…60.
    for wrong in (-1, 61):
        lock = Lock(lambda s: False, [])
        with pytest.raises(ValueError):
            next(lock.windows(wrong))
        assert lock.acquire_calls == []
    lock = Lock(lambda s: False, [])
    it = lock.windows(60)
    assert next(it) is not None
    finish(it)

    # (ж) Срок ожидания — на каждое взятие.
    def two_waits(s):
        if not s.release_calls:
            return s.now[0] < 1040
        if not s.second:
            s.second.append(s.now[0])
        return s.now[0] < s.second[0] + 30

    lock = Lock(two_waits, [])
    lock.second = []
    it = lock.windows(1)
    next(it)
    w2 = next(it)
    assert len(lock.acquire_calls) == 2
    assert w2.taken_at > 1060
    finish(it)


def test_ac4_executor_can_start_and_estimate():
    """Правило начала задания и оценка секунд под замком и числа окон.

    Группа: долгоживущий

    Две копии, окно 100, четыре задания ценой 30 (тест ценой 22 плюс 8):
    при пределе 50 все четыре помещаются в одно окно (60 с), при пределе 60
    третье и четвёртое переходят во второе окно (30 + 60 + 20 > 100);
    предел 70 и вычисленный предел 180 — отказ.

    Ловит мутацию: правило начала без запаса окна (`can_start(1, 100, 80)`
    истинно); строгое «раньше срока» (`can_start(0, 100, 80)` ложно); окно
    занято до срока, а не до завершения заданий (130 вместо 60); пауза
    между окнами входит в секунды под замком; длительность задания без цены
    старта либо по нулевому полю (44 или 0 вместо 60); вычисленный предел
    не сверяется с наибольшим (задание с `limit` = `None` принято).
    """
    measure = importlib.import_module("orchestrator.measure")
    assert hasattr(measure, "estimate"), "узла estimate ещё нет"

    assert measure.can_start(0, 100, 80) is True
    assert measure.can_start(1, 100, 80) is False

    def jobs(limit):
        return [measure.Job(key=f"j{n}", paths=("tests/test_a.py",),
                            ids=(f"tests/test_a.py::t{n}",),
                            test_costs={f"tests/test_a.py::t{n}": 22},
                            limit=limit)
                for n in range(1, 5)]

    assert all(job.cost == 30 for job in jobs(50))
    one = measure.estimate(jobs(50), 2, 100)
    assert one["windows"] == 1
    assert one["lock_seconds"] == 60
    two = measure.estimate(jobs(60), 2, 100)
    assert two["windows"] == 2
    assert two["lock_seconds"] == 60
    with pytest.raises(ValueError):
        measure.estimate(jobs(70), 2, 100)
    computed = measure.Job(key="c", paths=("tests/test_a.py",),
                           ids=("p::t",), test_costs={"p::t": 22})
    assert computed.cost == 30
    with pytest.raises(ValueError):
        measure.estimate([computed], 2, 100)


def test_ac5_executor_run_queue_refusals_and_empty_window(monkeypatch, tmp_path):
    """Отказ очереди до замка и пустое окно.

    Группа: долгоживущий

    Окно `suite_hold.limit_bound()` = 250 − 100 = 150, наибольший предел
    задания 110 (при окне, равном `FULL_SUITE_TIMEOUT_SEC`, был бы 60).
    Предел 120, задание с путями отбора и задание с вычисленным пределом
    180 — `ValueError` без продвижения итератора окон и без вызова
    `suite_lock.acquire`; задание предела 100 с окном, срок которого уже
    прошёл, — `QueueStalled`, окно закрыто, второе не запрошено.

    Ловит мутацию: задание, не помещающееся ни в одно окно, принимается;
    наибольший предел от `FULL_SUITE_TIMEOUT_SEC` (задание предела 100 —
    `ValueError` вместо `QueueStalled`); проверка предела после запроса
    окна; с наибольшим сверяется только явное поле `limit` (итератор окон
    продвинут); задание с путями отбора принимается очередью; после пустого
    окна берётся следующее; пустое окно не закрывается.
    """
    measure = importlib.import_module("orchestrator.measure")
    assert hasattr(measure, "run_queue"), "узла run_queue ещё нет"
    suite_lock = importlib.import_module("orchestrator.suite_lock")
    config = importlib.import_module("orchestrator.config")
    monkeypatch.setattr(config, "FULL_SUITE_LOCK_WAIT_SEC", 250)
    monkeypatch.setattr(config, "FULL_SUITE_TIMEOUT_SEC", 100)
    acquired = []
    monkeypatch.setattr(suite_lock, "acquire",
                        lambda *a, **k: acquired.append((a, k)))
    started = []
    monkeypatch.setattr(measure, "run_job",
                        lambda *a: started.append(a) or {})
    closes = []

    class Window:
        """Окно, срок которого по своим часам уже прошёл."""

        deadline = 0

        def clock(self):
            return 10

        def close(self):
            closes.append(self)

    class Windows:
        """Подставной итератор окон со счётом запросов."""

        def __init__(self):
            self.requests = 0

        def __iter__(self):
            return self

        def __next__(self):
            self.requests += 1
            return Window()

    copies = [tmp_path / "copy"]
    state = tmp_path / "state"
    tid = "tests/test_a.py::t1"

    windows = Windows()
    too_long = measure.Job(key="a", paths=("tests/test_a.py",), ids=(tid,),
                           limit=120)
    with pytest.raises(ValueError):
        measure.run_queue([too_long], copies, "r1", state, windows)
    assert windows.requests == 0
    assert acquired == []

    windows = Windows()
    selected = measure.Job(key="a", paths=("tests/test_a.py",),
                           select_paths=("tests/test_a.py",), limit=5)
    with pytest.raises(ValueError):
        measure.run_queue([selected], copies, "r1", state, windows)
    assert windows.requests == 0

    windows = Windows()
    computed = measure.Job(key="a", paths=("tests/test_a.py",), ids=(tid,),
                           test_costs={tid: 5})
    assert computed.cost == 13
    with pytest.raises(ValueError):
        measure.run_queue([computed], copies, "r1", state, windows)
    assert windows.requests == 0
    assert acquired == []

    windows = Windows()
    fits = measure.Job(key="a", paths=("tests/test_a.py",), ids=(tid,),
                       limit=100)
    with pytest.raises(measure.QueueStalled):
        measure.run_queue([fits], copies, "r1", state, windows)
    assert len(closes) == 1
    assert windows.requests == 1
    assert started == []
    assert not (state / "a.status.json").exists()


def test_ac6_executor_constants_and_copy_count(tmp_path):
    """Значения констант исполнителя и отказ `make_copies` на входе.

    Группа: долгоживущий

    Константы сверяются литералами требований и связями между собой;
    `make_copies` с 0 и 5 копиями и вне `measure.guarded()` — `ValueError`
    до вызова git (`tmp_path` — не репозиторий).

    Ловит мутацию: `LOCK_YIELD_SEC` = 0 при литеральной паузе 16; шаг опроса
    не 10; паузы 45 или 3 вместо 16; запас окна, отсрочка снятия, срок git,
    пределы задания и цены не те, что в требованиях; `make_copies`
    принимает 0 или 5 копий; `make_copies` вне `measure.guarded()` заводит
    копию без владельца (`CopyFailed` от git вместо `ValueError`).
    """
    measure = importlib.import_module("orchestrator.measure")
    assert hasattr(measure, "make_copies"), "узла make_copies ещё нет"
    suite_lock = importlib.import_module("orchestrator.suite_lock")
    liveness = importlib.import_module("orchestrator.liveness")

    assert measure.LOCK_YIELD_SEC == 3
    assert measure.LOCK_YIELD_SEC == 3 * suite_lock.POLL_SEC
    assert measure.LOCK_POLL_SEC == 10
    assert measure.LOCK_OWN_PAUSE_SEC == 16
    assert measure.LOCK_OWN_PAUSE_SEC == (measure.LOCK_POLL_SEC
                                          + 2 * measure.LOCK_YIELD_SEC)
    assert measure.WAIT_LOCK_MAX_MIN == 60
    assert measure.WINDOW_MARGIN_SEC == 20
    assert measure.WINDOW_RELEASE_SLACK_SEC == 5
    assert measure.WINDOW_RELEASE_SLACK_SEC == (
        liveness.GROUP_TERMINATE_GRACE_SEC + 2)
    assert measure.GIT_TIMEOUT_SEC == 60
    assert measure.MAX_PROCS == 4
    assert measure.JOB_LIMIT_MIN_SEC == 180
    assert measure.JOB_LIMIT_FACTOR == 1
    assert measure.JOB_LIMIT_PAD_SEC == 100
    assert measure.JOB_START_COST_SEC == 8
    assert measure.DEFAULT_TEST_COST_SEC == 3
    assert measure.GROUP_TIMEOUT_STOP == 2
    assert measure.JOB_DONE == "исполнено"
    assert measure.JOB_CUT == "снято по пределу"
    assert measure.JOB_COLLECT_ERROR == "ошибка сбора"
    assert measure.JOB_NO_RECORDS == "нет записей"
    assert measure.JOB_STOPPED == "остановлено по пределу времени"
    assert measure.NOT_RUN == "не исполнен"

    for count in (0, 5):
        with pytest.raises(ValueError):
            measure.make_copies(tmp_path, "0" * 40, count)
    with pytest.raises(ValueError):
        measure.make_copies(tmp_path, "0" * 40, 1)


def test_ac7_executor_run_queue_state_continuations_and_group_stop(
        monkeypatch, tmp_path):
    """Очередь со шпионом задания: каталог состояния, продолжения, остановка группы, порядок.

    Группа: долгоживущий

    `measure.run_job` подменён шпионом: он записывает `(revision, job)`,
    к каждой записи добавляет ключ `"call"` с номером своего вызова и
    отдаёт статус и судьбу `measure.job_status` на записях сценария. Окна —
    бесконечный итератор со сроком 1000 и часами 0 (подпункт (ж) — общий
    счётчик времени). Окно 1900 − 900 = 1000, наибольший предел задания
    960. Подпункты (а)…(ж) критерия — отдельные блоки ниже.

    Ловит мутацию: отпечаток без одного из полей — ревизии, путей, id,
    зерна, признака карты, окружения, наложения (изменённое задание взято
    из каталога, шпион не вызван); прежние записи дописываются (в файле
    номер старого вызова); сохранённый `JOB_CUT` принят за окончательный
    итог; задание неначатых раньше повтора шедшего; продолжения без группы
    или наложения, итог под ключами продолжений; продолжение задания,
    снятого до первой записи начала, и повтор окончательных статусов
    (лишний вызов шпиона); остановка группы только внутри задания («g3»
    исполнено); отдельный повтор повторяется снова (четвёртый вызов);
    снятый повтор даёт `NOT_RUN`, а не `TIMEOUT`; «два любых `TIMEOUT`»
    вместо соседних («n4» остановлено); `TIMEOUT` снятого повтора идёт в
    счёт (задание `t3` группы «q» остановлено); правило остановки не
    применяется к повтору (группа «s»: третий вызов); строгая очередь
    «первое по порядку или закрыть окно» (порядок j1, j2, j3); число окон
    или секунды под замком не те (`windows` = 2, `lock_seconds` = 600).
    """
    measure = importlib.import_module("orchestrator.measure")
    assert hasattr(measure, "run_queue"), "узла run_queue ещё нет"
    stack = importlib.import_module("orchestrator.stack")
    config = importlib.import_module("orchestrator.config")
    monkeypatch.setattr(config, "FULL_SUITE_LOCK_WAIT_SEC", 1900)
    monkeypatch.setattr(config, "FULL_SUITE_TIMEOUT_SEC", 900)

    import dataclasses
    import json

    copy = tmp_path / "copy"
    copy.mkdir()
    copies = [copy]

    def st(tid, name, outcome, timeout):
        return {"kind": "stage", "id": tid, "stage": name,
                "outcome": outcome, "timeout": timeout, "duration": 0.01}

    def full(tid):
        return [{"kind": "start", "id": tid}, st(tid, "setup", "passed", False),
                st(tid, "call", "passed", False),
                st(tid, "teardown", "passed", False)]

    def hung(tid):
        return [{"kind": "start", "id": tid}, st(tid, "setup", "passed", False),
                st(tid, "call", "failed", True),
                st(tid, "teardown", "passed", False)]

    def start(tid):
        return [{"kind": "start", "id": tid}]

    class Spy:
        """Шпион `run_job`: ответ `respond(job, номер)` — (записи, снятие)
        либо исключение."""

        def __init__(self, respond):
            self.respond = respond
            self.calls = []
            self.tick = None
            monkeypatch.setattr(measure, "run_job", self)

        def __call__(self, copy, revision, job, window):
            self.calls.append((revision, job))
            n = len(self.calls)
            answer = self.respond(job, n)
            if isinstance(answer, BaseException):
                raise answer
            records, cut = answer
            if self.tick is not None:
                self.tick[0] += 200
            status = measure.job_status(job.ids, records, cut)
            return {"status": status["status"],
                    "records": [dict(r, call=n) for r in records],
                    "tests": status["tests"],
                    "seconds": 200 if self.tick is not None else 1}

    closes = []

    class Window:
        """Окно со сроком 1000 и часами 0."""

        deadline = 1000

        def clock(self):
            return 0

        def close(self):
            closes.append(self)

    def windows():
        while True:
            yield Window()

    def by_key(table):
        def respond(job, n):
            answer = table.get(job.key)
            if answer is None:
                return AssertionError(f"лишний вызов шпиона: {job.key}")
            return answer
        return respond

    def lines(path):
        return [json.loads(line)
                for line in path.read_text(encoding="utf-8").splitlines()
                if line.strip()]

    # (а) Отпечаток.
    a1 = "tests/test_a.py::t1"
    base = measure.Job(key="a", paths=("tests/test_a.py",), ids=(a1,),
                       seed="1", record_map=False, env={"E": "1"},
                       overlay={"x.py": b"1"})
    spy = Spy(lambda job, n: (full(job.ids[0]), False))
    state = tmp_path / "fp"
    first = measure.run_queue([base], copies, "r1", state, windows())
    assert len(spy.calls) == 1
    again = measure.run_queue([base], copies, "r1", state, windows())
    assert len(spy.calls) == 1
    assert again["results"]["a"] == first["results"]["a"]

    changes = [
        ("r2", base),
        ("r1", dataclasses.replace(base, paths=("tests/test_b.py",))),
        ("r1", dataclasses.replace(base, ids=("tests/test_a.py::t2",))),
        ("r1", dataclasses.replace(base, seed="2")),
        ("r1", dataclasses.replace(base, record_map=True)),
        ("r1", dataclasses.replace(base, env={"E": "2"})),
        ("r1", dataclasses.replace(base, overlay={"x.py": b"2"})),
        ("r1", dataclasses.replace(base, overlay={"x.py": None})),
    ]
    for number, (revision, changed) in enumerate(changes):
        state = tmp_path / f"fp{number}"
        measure.run_queue([base], copies, "r1", state, windows())
        before = len(spy.calls)
        out = measure.run_queue([changed], copies, revision, state, windows())
        assert len(spy.calls) == before + 1, f"изменение {number} не замечено"
        assert spy.calls[-1] == (revision, changed)
        assert {r["call"] for r in out["results"]["a"]["records"]} == {
            before + 1}
        assert {r["call"] for r in lines(state / "a.records.jsonl")} == {
            before + 1}

    # (б) Продолжение после обрыва.
    t1, t2, t3 = "tests/test_c.py::t1", "tests/test_c.py::t2", "tests/test_c.py::t3"
    job_c = measure.Job(key="c", paths=("tests/test_c.py",), ids=(t1, t2, t3),
                        group="g", overlay={"y.py": b"1"})
    first_records = full(t1) + [{"kind": "start", "id": t2},
                                st(t2, "setup", "passed", False)]

    def respond_c(job, n):
        if n == 1:
            return first_records, True
        if n == 2:
            return RuntimeError("обрыв")
        return full(job.ids[0]), False

    spy = Spy(respond_c)
    state = tmp_path / "cont"
    with pytest.raises(RuntimeError):
        measure.run_queue([job_c], copies, "r1", state, windows())
    out = measure.run_queue([job_c], copies, "r1", state, windows())
    later = [job for _rev, job in spy.calls[2:]]
    assert len(later) == 2
    assert all(job.key != "c" for job in later)
    assert tuple(later[0].ids) == (t2,)
    assert later[0].limit == min(
        stack.PER_TEST_TIMEOUT_SEC + measure.JOB_LIMIT_PAD_SEC, 960)
    assert tuple(later[1].ids) == (t3,)
    assert later[1].limit == measure.job_limit(
        measure.DEFAULT_TEST_COST_SEC + measure.JOB_START_COST_SEC)
    for job in later:
        assert job.group == "g"
        assert job.overlay == {"y.py": b"1"}
    assert later[0].key != later[1].key
    assert set(out["results"]) == {"c"}
    result = out["results"]["c"]
    assert result["status"] == measure.JOB_DONE
    assert result["tests"] == {t1: "passed", t2: "passed", t3: "passed"}
    assert result["records"] == (
        [dict(r, call=1) for r in first_records]
        + [dict(r, call=3) for r in full(t2)]
        + [dict(r, call=4) for r in full(t3)])

    # (в) Окончательные статусы.
    d = ("tests/test_d.py::t1", "tests/test_d.py::t2")
    spy = Spy(by_key({
        "d": ([], True),
        "e": ([{"kind": "collect-error", "path": "tests/test_e.py"}], False),
        "f": ([], False),
    }))
    jobs = [measure.Job(key=key, paths=(f"tests/test_{key}.py",),
                        ids=tuple(tid.replace("_d.", f"_{key}.") for tid in d))
            for key in ("d", "e", "f")]
    out = measure.run_queue(jobs, copies, "r1", tmp_path / "final", windows())
    assert sorted(job.key for _rev, job in spy.calls) == ["d", "e", "f"]
    assert out["results"]["d"]["status"] == measure.JOB_CUT
    assert out["results"]["e"]["status"] == measure.JOB_COLLECT_ERROR
    assert out["results"]["f"]["status"] == measure.JOB_NO_RECORDS
    for key in ("d", "e", "f"):
        assert set(out["results"][key]["tests"].values()) == {measure.NOT_RUN}

    # (г) Остановка группы по заданиям.
    spy = Spy(lambda job, n: (hung(job.ids[0]), False))
    jobs = [measure.Job(key=f"g{n}", paths=("tests/test_h.py",),
                        ids=(f"tests/test_h.py::t{n}",), group="h")
            for n in (1, 2, 3)]
    out = measure.run_queue(jobs, copies, "r1", tmp_path / "stop", windows())
    assert [job.key for _rev, job in spy.calls] == ["g1", "g2"]
    assert out["results"]["g3"]["status"] == measure.JOB_STOPPED
    assert out["results"]["g3"]["tests"] == {
        "tests/test_h.py::t3": measure.NOT_RUN}

    # (д) Отдельный повтор окончателен — снят после записи начала и до неё.
    r1, r2, r3 = "tests/test_r.py::t1", "tests/test_r.py::t2", "tests/test_r.py::t3"
    def retry_cut(retry_records):
        def respond_r(job, n):
            if n == 1:
                return full(r1) + start(r2), True
            if n == 2:
                return list(retry_records), True
            if n == 3:
                return full(r3), False
            return AssertionError("четвёртый вызов шпиона")
        return respond_r

    for retry_records in (start(r2), []):
        spy = Spy(retry_cut(retry_records))
        job_r = measure.Job(key="r", paths=("tests/test_r.py",),
                            ids=(r1, r2, r3))
        out = measure.run_queue([job_r], copies, "r1",
                                tmp_path / f"retry{len(retry_records)}",
                                windows())
        assert len(spy.calls) == 3
        assert out["results"]["r"]["tests"] == {
            r1: "passed", r2: measure.TIMEOUT, r3: "passed"}
        assert out["results"]["r"]["status"] == measure.JOB_DONE

    # (е) «Соседние» и повтор вне счёта: группа «n».
    n_ids = [f"tests/test_n.py::t{n}" for n in (1, 2, 3, 4)]
    spy = Spy(lambda job, n: ((hung if job.ids[0] in (n_ids[0], n_ids[2])
                               else full)(job.ids[0]), False))
    jobs = [measure.Job(key=f"n{n}", paths=("tests/test_n.py",),
                        ids=(n_ids[n - 1],), group="n") for n in (1, 2, 3, 4)]
    out = measure.run_queue(jobs, copies, "r1", tmp_path / "n", windows())
    assert [job.key for _rev, job in spy.calls] == ["n1", "n2", "n3", "n4"]
    assert out["results"]["n4"]["status"] == measure.JOB_DONE

    # Группа «q»: TIMEOUT снятого повтора не считается соседним.
    q1, q2, q3 = "tests/test_q.py::t1", "tests/test_q.py::t2", "tests/test_q.py::t3"

    def respond_q(job, n):
        ids = tuple(job.ids)
        if ids == (q1,):
            return hung(q1), False
        if ids == (q2, q3):
            return start(q2), True
        if ids == (q2,):
            return [], True
        if ids == (q3,):
            return full(q3), False
        return AssertionError(f"лишний вызов шпиона: {ids}")

    spy = Spy(respond_q)
    jobs = [measure.Job(key="q1", paths=("tests/test_q.py",), ids=(q1,),
                        group="q"),
            measure.Job(key="q2", paths=("tests/test_q.py",), ids=(q2, q3),
                        group="q")]
    out = measure.run_queue(jobs, copies, "r1", tmp_path / "q", windows())
    assert any(tuple(job.ids) == (q3,) for _rev, job in spy.calls)
    assert out["results"]["q2"]["tests"][q2] == measure.TIMEOUT
    assert out["results"]["q2"]["tests"][q3] == "passed"

    # Группа «s»: повтор останавливается с группой.
    s1, s2, s3 = "tests/test_s.py::t1", "tests/test_s.py::t2", "tests/test_s.py::t3"

    def respond_s(job, n):
        if n == 1:
            return hung(s1), False
        if n == 2:
            return hung(s2) + start(s3), True
        return AssertionError("третий вызов шпиона")

    spy = Spy(respond_s)
    jobs = [measure.Job(key="s1", paths=("tests/test_s.py",), ids=(s1,),
                        group="s"),
            measure.Job(key="s2", paths=("tests/test_s.py",), ids=(s2, s3),
                        group="s")]
    out = measure.run_queue(jobs, copies, "r1", tmp_path / "s", windows())
    assert [job.key for _rev, job in spy.calls] == ["s1", "s2"]
    assert out["results"]["s2"]["tests"] == {s2: measure.TIMEOUT,
                                             s3: measure.NOT_RUN}
    assert out["results"]["s2"]["status"] == measure.JOB_STOPPED

    # (ж) Порядок очереди и значения возврата.
    now = [0]
    window_closes = []

    class TimedWindow:
        """Окно, созданное при запросе: срок — время запроса плюс 1000."""

        def __init__(self):
            self.deadline = now[0] + 1000

        def clock(self):
            return now[0]

        def close(self):
            window_closes.append(now[0])

    def timed_windows():
        while True:
            yield TimedWindow()

    spy = Spy(lambda job, n: (full(job.ids[0]), False))
    spy.tick = now
    jobs = [measure.Job(key=key, paths=("tests/test_j.py",),
                        ids=(f"tests/test_j.py::{key}",), limit=limit)
            for key, limit in (("j1", 100), ("j2", 900), ("j3", 100))]
    out = measure.run_queue(jobs, copies, "r1", tmp_path / "order",
                            timed_windows())
    assert [job.key for _rev, job in spy.calls] == ["j1", "j3", "j2"]
    assert out["windows"] == 2
    assert out["lock_seconds"] == 600


def test_ac1_measure_command_role_and_dispatch(monkeypatch, tmp_path, capsys):
    """Запрет роли предшествует форме, а Оператор получает обработчик и справку.

    Группа: долгоживущий
    Красен до реализации: cmd_measure отсутствует.
    Ловит мутацию: разбор procs перед запретом меняет диагностику; потеря
    регистрации или аргумента меняет журнал успешного вызова диспетчера.
    """
    assert hasattr(importlib.import_module("orchestrator.measure"), "cmd_measure")
    import sys
    from unittest.mock import Mock
    from orchestrator import measure, runner, suite_lock, config, artel

    monkeypatch.setattr(runner, "in_role_environment", lambda: True)
    acquire, holder = Mock(), Mock()
    monkeypatch.setattr(suite_lock, "acquire", acquire)
    monkeypatch.setattr(suite_lock, "holder", holder)
    out = tmp_path / "m"
    with pytest.raises(SystemExit):
        measure.cmd_measure(["tests/test_x.py", "--no-declared", "--procs", "9",
                             "--out", str(out)])
    error = capsys.readouterr().err
    assert "рол" in error.lower() and "--procs" not in error
    acquire.assert_not_called()
    holder.assert_not_called()
    assert not out.exists()
    monkeypatch.setattr(config, "ROOT", tmp_path)
    handler = Mock(return_value=0)
    monkeypatch.setattr(measure, "cmd_measure", handler)
    monkeypatch.setattr(sys, "argv", ["artel.py", "measure", "tests/test_x.py", "--no-declared"])
    with pytest.raises(SystemExit, match="недоступна процессу роли"):
        artel.main()
    handler.assert_not_called()
    monkeypatch.setattr(runner, "in_role_environment", lambda: False)
    argv = ["tests/test_x.py", "--no-declared", "--procs", "4"]
    monkeypatch.setattr(sys, "argv", ["artel.py", "measure", *argv])
    try:
        artel.main()
    except SystemExit as exc:
        assert exc.code == 0
    handler.assert_called_once_with(argv)
    capsys.readouterr()
    monkeypatch.setattr(sys, "argv", ["artel.py", "--help"])
    try:
        artel.main()
    except SystemExit as exc:
        assert exc.code == 0
    assert "measure" in capsys.readouterr().out


def test_ac2_measure_command_argument_boundaries(monkeypatch, tmp_path, capsys):
    """Ошибочная форма не читает клон, допустимые границы достигают его.

    Группа: долгоживущий
    Красен до реализации: cmd_measure отсутствует.
    Ловит мутацию: расширение границ или игнорирование спутников map-only
    вызывает чтение клона; сужение границ отвергает допустимый вход.
    """
    assert hasattr(importlib.import_module("orchestrator.measure"), "cmd_measure")
    from unittest.mock import Mock
    import subprocess
    from orchestrator import measure, runner, suite_lock, config, workspace

    class ReachedClone(Exception):
        pass

    root = tmp_path / "root"
    root.mkdir()
    monkeypatch.setattr(config, "ROOT", root)
    monkeypatch.setattr(config, "LOGS", root / ".artel" / "logs")
    monkeypatch.setattr(runner, "in_role_environment", lambda: False)
    repo = Mock(side_effect=ReachedClone)
    acquire = Mock()
    process = Mock(side_effect=AssertionError("процесс до проверки формы"))
    monkeypatch.setattr(workspace, "repo", repo)
    monkeypatch.setattr(suite_lock, "acquire", acquire)
    monkeypatch.setattr(subprocess, "Popen", process)
    base = ["tests/test_x.py", "--no-declared"]
    cases = [
        (base + ["--procs", "5"], str(measure.MAX_PROCS)),
        (base + ["--procs", "0"], str(measure.MAX_PROCS)),
        (base + ["--seeds", "s1,s1,s2"], "seeds"),
        (base + ["--per-function", "3"], "4"),
        (["tests/helper.py", "--no-declared"], "test"),
        (base + ["--wait-lock", "61"], "wait"),
        (["tests/test_x.py"], "declared"),
        (base + ["--declared", str(tmp_path / "patches")], "declared"),
        (["--map-only", "tests/test_x.py"], "map"),
        (["--map-only", "--no-declared"], "map"),
        ([], ""),
        (base + ["--seeds", "a,b"], "seeds"),
        (base + ["--seeds", "a,b,c,d"], "seeds"),
        (base + ["--wait-lock", "-1"], "wait"),
        (["--map-only", "--map", str(tmp_path / "map.json")], "map"),
        (["--map-only", "--declared", str(tmp_path / "patches")], "map"),
    ]
    for index, (args, reason) in enumerate(cases):
        out = tmp_path / f"refused-{index}"
        with pytest.raises(SystemExit) as caught:
            measure.cmd_measure([*args, "--out", str(out)])
        assert caught.value.code == measure.EXIT_REFUSAL == 2
        error = capsys.readouterr().err
        assert error.strip() and reason in error
        assert not out.exists()
        repo.assert_not_called()
        acquire.assert_not_called()
        process.assert_not_called()
    out = root / "forbidden"
    with pytest.raises(SystemExit) as caught:
        measure.cmd_measure([*base, "--out", str(out)])
    assert caught.value.code == measure.EXIT_REFUSAL
    assert capsys.readouterr().err.strip()
    assert not out.exists()
    repo.assert_not_called()
    acquire.assert_not_called()
    process.assert_not_called()
    for procs, wait in [(1, 0), (1, 60), (4, 0), (4, 60)]:
        with pytest.raises(ReachedClone):
            measure.cmd_measure([*base, "--seeds", "a,b,c", "--per-function", "4",
                                 "--procs", str(procs), "--wait-lock", str(wait),
                                 "--out", str(tmp_path / "valid")])
    with pytest.raises(ReachedClone):
        measure.cmd_measure(["--map-only", "--out", str(tmp_path / "map")])
    with pytest.raises(ReachedClone):
        measure.cmd_measure([*base, "--out", str(root / ".artel" / "measure")])
    acquire.assert_not_called()
    process.assert_not_called()


def test_ac3_measure_command_output_formats():
    """Два патча и четыре исхода сохраняют метаданные и полный id в шапке.

    Группа: долгоживущий
    Красен до реализации: mutations_diff и outcomes_text ещё отсутствуют.
    Ловит мутацию: порядок подачи патчей вместо числового меняет 001/002;
    сортировка id вместо первого появления переставляет t1/t2; полный id
    в строках данных либо потеря кириллицы расходятся с литералом TSV.
    """
    assert hasattr(importlib.import_module("orchestrator.measure"), "mutations_diff")
    measure = importlib.import_module("orchestrator.measure")
    assert hasattr(measure, "outcomes_text")
    mutations = [
        {"number": 2, "file": "orchestrator/calc.py", "function": "price",
         "kind": "заявленная mutation-001.diff",
         "patch": "--- a/orchestrator/calc.py\n+++ b/orchestrator/calc.py\n@@ -1,2 +1,2 @@\n def price(n):\n-    return n * 9\n+    return n * 8\n"},
        {"number": 1, "file": "orchestrator/calc.py", "function": "price",
         "kind": "возврат None",
         "patch": "--- a/orchestrator/calc.py\n+++ b/orchestrator/calc.py\n@@ -1,2 +1,2 @@\n def price(n):\n-    return n * 9\n+    return None\n"},
    ]
    expected_diff = (
        "# mutation-001 orchestrator/calc.py::price возврат None\n"
        "--- a/orchestrator/calc.py\n+++ b/orchestrator/calc.py\n@@ -1,2 +1,2 @@\n"
        " def price(n):\n-    return n * 9\n+    return None\n"
        "# mutation-002 orchestrator/calc.py::price заявленная mutation-001.diff\n"
        "--- a/orchestrator/calc.py\n+++ b/orchestrator/calc.py\n@@ -1,2 +1,2 @@\n"
        " def price(n):\n-    return n * 9\n+    return n * 8\n"
    )
    assert measure.mutations_diff(mutations) == expected_diff
    z = "tests/test_z.py::test_price[два слова]"
    a = "tests/test_a.py::test_note"
    records = [
        {"mutation": "control", "scope": "file", "seed": "s1", "run": 1,
         "id": z, "outcome": "passed"},
        {"mutation": "control", "scope": "others", "seed": "s1", "run": 1,
         "id": a, "outcome": "passed"},
        {"mutation": 1, "scope": "file", "seed": "s1", "run": 1,
         "id": z, "outcome": "passed"},
        {"mutation": 1, "scope": "others", "seed": "s1", "run": 1,
         "id": a, "outcome": "failed"},
    ]
    expected_tsv = (
        "# t1\ttests/test_z.py::test_price[два слова]\n"
        "# t2\ttests/test_a.py::test_note\n"
        "control\tfile\ts1\t1\tt1\tpassed\n"
        "control\tothers\ts1\t1\tt2\tpassed\n"
        "1\tfile\ts1\t1\tt1\tpassed\n"
        "1\tothers\ts1\t1\tt2\tfailed\n"
    )
    assert measure.outcomes_text(records) == expected_tsv


def test_ac4_measure_command_mutation_outcomes():
    """Ошибка сбора затрагивает только известный контролю файл, обрыв сохраняет исходы.

    Группа: долгоживущий
    Красен до реализации: mutation_outcomes отсутствует.
    Ловит мутацию: синтетический failed для чужого файла или timeout вместо
    завершённого passed меняют словарь; снятое задание не создаёт исходов.
    """
    assert hasattr(importlib.import_module("orchestrator.measure"), "mutation_outcomes")
    from orchestrator import measure

    a, b, c = "tests/test_a.py::test_one", "tests/test_a.py::test_two", "tests/test_b.py::test_three"
    ids = [a, b, c]
    stages = [
        {"kind": "stage", "id": a, "stage": "call", "outcome": "passed"},
        {"kind": "stage", "id": a, "stage": "teardown", "outcome": "passed"},
        {"kind": "stage", "id": b, "stage": "call", "outcome": "failed"},
        {"kind": "stage", "id": b, "stage": "teardown", "outcome": "passed"},
        {"kind": "stage", "id": c, "stage": "setup", "outcome": "skipped"},
        {"kind": "stage", "id": c, "stage": "teardown", "outcome": "passed"},
    ]
    cases = [
        ({"status": measure.JOB_DONE, "records": stages,
          "tests": {a: "passed", b: "failed", c: "skipped"}},
         {"tests/test_a.py", "tests/test_b.py"}, {a: "passed", b: "failed", c: "skipped"}),
        ({"status": measure.JOB_COLLECT_ERROR,
          "records": [{"kind": "collect-error", "path": "tests/test_a.py"}], "tests": {}},
         {"tests/test_a.py"}, {a: measure.FAILED, b: measure.FAILED}),
        ({"status": measure.JOB_COLLECT_ERROR,
          "records": [{"kind": "collect-error", "path": "tests/test_a.py"}], "tests": {}},
         {"tests/test_b.py"}, {}),
        ({"status": measure.JOB_STOPPED, "records": [],
          "tests": {a: measure.TIMEOUT, b: measure.TIMEOUT}},
         {"tests/test_a.py"}, {a: measure.TIMEOUT, b: measure.TIMEOUT, c: measure.TIMEOUT}),
        ({"status": measure.JOB_STOPPED, "records": stages[:2], "tests": {a: "passed"}},
         {"tests/test_a.py"}, {a: "passed", b: measure.TIMEOUT, c: measure.TIMEOUT}),
        ({"status": measure.JOB_CUT, "records": [], "tests": {}}, set(), {}),
        ({"status": measure.JOB_NO_RECORDS, "records": [], "tests": {}}, set(), {}),
    ]
    for result, collected, expected in cases:
        assert measure.mutation_outcomes(ids, result, collected) == expected


def test_ac10_measure_queue_resume_selection(monkeypatch, tmp_path):
    """После регистрации abc снятые b,c завершаются, возвращённый a исполняется один раз.

    Группа: долгоживущий
    Ловит мутацию: восстановление retry по новому составу родителя вызывает
    отказ при bc → a; фильтрация только отчёта оставляет лишний запуск b;
    потеря готового результата повторяет a при неизменном запросе.
    """
    import inspect
    from orchestrator import measure, suite_hold
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"

    class Window:
        def __init__(self):
            self.deadline = suite_hold.limit_bound()

        def clock(self):
            return 0

        def close(self):
            pass

    def windows():
        while True:
            yield Window()

    # Три прежних ложных отказа: каждый оставшийся id возвращается отдельно.
    for selected, returned in [("bc", "a"), ("ab", "c"), ("ac", "b")]:
        state = tmp_path / selected
        phase = ["interrupt"]
        calls = []
        cut_ids = set()

        def run(copy, revision, job, window):
            calls.append((job.key, tuple(job.ids)))
            if phase[0] == "interrupt":
                raise measure.Interrupted(15)
            records = []
            cut = phase[0] == "cut" and job.ids[0] not in cut_ids
            if cut:
                cut_ids.add(job.ids[0])
                records.append({"kind": "start", "id": job.ids[0]})
            else:
                for tid in job.ids:
                    records.append({"kind": "start", "id": tid})
                    for stage in ("setup", "call", "teardown"):
                        records.append({"kind": "stage", "id": tid, "stage": stage,
                                        "outcome": "passed", "timeout": False})
            status = measure.job_status(job.ids, records, cut)
            return {"status": status["status"], "tests": status["tests"],
                    "records": records, "seconds": 0}

        monkeypatch.setattr(measure, "run_job", run)

        def request(ids):
            job = measure.Job(key="part", paths=("tests/test_sample.py",),
                              ids=tuple(ids), group="file:1:s1:2", seed="s1")
            resume = {"groups": {job.group: {"ids": list(ids), "continue_incomplete": False}},
                      "basis": [], "continued": set(), "check_inputs": lambda: None}
            return measure.run_queue([job], [tmp_path / "copy"], "revision",
                                     state, windows(), resume=resume)

        with pytest.raises(measure.Interrupted) as caught:
            request("abc")
        assert caught.value.signum == 15
        phase[0] = "cut"
        calls.clear()
        result = request(selected)
        assert [ids for key, ids in calls] == [tuple(selected), (selected[0],),
                                               (selected[1],), (selected[1],)]
        assert result["results"]["part"]["tests"] == dict.fromkeys(selected, measure.PASSED)
        phase[0] = "done"
        calls.clear()
        result = request(returned)
        assert [ids for key, ids in calls] == [(returned,)]
        assert result["results"]["part"]["tests"] == {returned: measure.PASSED}
        assert isinstance(result["basis"], dict)
        calls.clear()
        again = request(returned)
        assert calls == []
        assert again["results"]["part"]["tests"] == {returned: measure.PASSED}
