"""Полный прогон раннера `compose`: команда записи без целей, проверка состава отчёта, ключ итога.

Группа: долгоживущий

Песочница — фикстура `stand` файла ядра
`tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py` (настоящий git
`real_git`, учебный проект в дереве, подменённый `docker` в PATH теста):
запись проекта строится только методами `Stand` (`profile`, `write_record`),
аргументы прогона читаются из журнала подменённого `docker`, отчёт JUnit
задаётся сценарием (`Stand.scenario(junit=…)`). Настоящий Docker не
вызывается; профиль `pytest-own` (AC-4 (е)) гонит вместо pytest учебную
программу на Python, которая пишет заданный отчёт и выходит с кодом 0.

Имена проекта, сервисов, каталогов, id задачи — случайные на каждом прогоне;
зерно печатает фикстура и оно входит в текст провала. Исключение — AC-5
(ключ базы против литерала кода базы): там значения полей записи
фиксированы.

Красен до реализации: полный прогон `compose` ставит после команды цель `long_lived_dir` (AC-1), отчёт без тестов из `long_lived_dir` признаётся зелёным (AC-4 (а), (б) и случай каталога вне `workdir`), `compose_full_suite_refusal` и `COMPOSE_FULL_SUITE_RULE` в `orchestrator.acceptance` нет, ключ итога `compose` равен ключу кода базы (AC-5), а (д) зовёт ещё не существующую функцию правила; тесты AC-2 и AC-4 (в), (г), (е) держат прежнее поведение и зелены до кода.
"""
import os
import sys
from pathlib import Path

import pytest

from orchestrator import acceptance, plank_layout, targets
from tests.test_01m6paj61d4pyap79adrpa6mwv_compose_run import (  # noqa: F401
    container_target, junit_arg, service_tail, stand, w_of, word)

pytestmark = pytest.mark.size("medium")

# Ключ итога `_report_suite_result_key` кода базы задачи (main d630269a3) на
# входе `fixed_profile` ниже с деревом `FIXED_TREE` и `base=True` — снят
# исполнением кода базы (SPEC, AC-5).
FIXED_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
BASE_KEY = "cd9ff839056102179bf98e4fa8dbe9c3d731700c1e5a2de35ef009ee13ea4dff"

FAKE_RUNNER = '''import sys

args = sys.argv[1:]
path = args[args.index("--junitxml") + 1]
with open(path, "w", encoding="utf-8") as fh:
    fh.write(@JUNIT@)
sys.exit(0)
'''


def junit_of(cases) -> str:
    """Отчёт JUnit: `cases` — (файл от `workdir`, упал ли) на каждый тест."""
    body = []
    for i, (file, failed) in enumerate(cases):
        fail = '<failure message="assert False">boom</failure>' if failed else ""
        body.append(f'<testcase classname="probe" name="test_{i}" '
                    f'file="{file}" time="0.001">{fail}</testcase>')
    failures = sum(1 for _file, failed in cases if failed)
    return ('<?xml version="1.0" encoding="utf-8"?><testsuites>'
            f'<testsuite name="pytest" errors="0" failures="{failures}" '
            f'skipped="0" tests="{len(cases)}" time="0.01">{"".join(body)}'
            '</testsuite></testsuites>')


def root_path(st, file: str, workdir: str | None = None) -> str:
    """Путь файла теста отчёта от корня дерева (файл назван от `workdir`)."""
    return os.path.normpath(f"{workdir or st.app}/{file}").replace(os.sep, "/")


def in_container(st, host_rel: str) -> str:
    """Путь дерева (под левой частью монтирования) в контейнере."""
    return os.path.normpath(f"{st.right}/{os.path.relpath(host_rel, st.left)}")


def run_argv(st) -> list:
    runs = st.compose("run")
    assert runs, st.where("run не вызван", st.subs())
    return runs[-1]["argv"]


def has_seq(args: list, seq) -> bool:
    seq = list(seq)
    return any(args[i:i + len(seq)] == seq
               for i in range(len(args) - len(seq) + 1))


def ignores(tail: list) -> list:
    """Значения `--ignore` в аргументах команды pytest."""
    out = []
    for i, arg in enumerate(tail):
        if arg.startswith("--ignore="):
            out.append(arg.split("=", 1)[1])
        elif arg == "--ignore" and i + 1 < len(tail):
            out.append(tail[i + 1])
    return out


def full_run(st, profile, **kwargs):
    kwargs.setdefault("task_id", st.task)
    return acceptance.run_full_suite(st.tree, command=profile, **kwargs)


# --------------------------------------------------------------- AC-1

@pytest.mark.parametrize("form", ["test_profile", "components"])
@pytest.mark.parametrize("command", [None, ["python3", "-m", "pytest"]])
def test_ac1_full_run_is_record_command_without_targets(stand, form, command):
    """Полный прогон `compose` — команда записи в `-w` рабочего каталога, без целей `long_lived_dir`/`tests`/рабочего каталога.

    `run_full_suite` с профилем `compose` (запись `test_profile` и запись
    `components` — отдельными случаями; команда по умолчанию `pytest` и
    команда из нескольких слов). Вызов `run` подменённого `docker`: после
    имени сервиса — команда записи; `-w` — `workdir` в контейнере; среди
    аргументов после команды нет пути `long_lived_dir` (абсолютного в
    контейнере или относительного от `-w`), нет `tests`, нет пути рабочего
    каталога; на месте `--ignore` остатка выкладки планки, `-p
    no:cacheprovider`, аргумент отчёта `--junitxml` под монтированием, а у
    компонента — запрет плагинов повторов `NO_RERUN_PLUGINS_ARGS`.

    Ловит мутацию: цель `long_lived_dir` осталась после команды; вместо неё
    подставлен `tests` или рабочий каталог (`.`); вместе с целью снят
    `--ignore` выкладки; полный прогон собирается отдельной веткой без
    запрета плагинов повторов (или без `-p no:cacheprovider`).
    """
    st = stand
    profile = st.profile(form=form, command=command)
    green, output = full_run(st, profile)
    where = st.where(form, command, output[-600:])
    argv = run_argv(st)
    tail = service_tail(st, argv)
    head = command or ["pytest"]
    assert tail[:len(head)] == head, f"{where}: {tail}"
    workdir = w_of(argv)
    expected_w = in_container(st, st.app)
    assert os.path.normpath(workdir) == expected_w, f"{where}: -w {workdir}"
    rest = tail[len(head):]
    lld = in_container(st, f"{st.app}/tests")
    for arg in rest:
        if arg.startswith("-"):
            continue
        assert arg != "tests", f"{where}: {rest}"
        assert container_target(st, arg, workdir) not in (lld, expected_w), \
            f"{where}: цель {arg!r} в {rest}"
    layout = os.path.normpath(f"{lld}/{plank_layout.PLANK_LAYOUT_DIR}")
    assert layout in [container_target(st, a, workdir) for a in ignores(rest)], \
        f"{where}: --ignore выкладки нет: {rest}"
    assert has_seq(rest, ["-p", "no:cacheprovider"]), f"{where}: {rest}"
    if form == "components":
        assert has_seq(rest, acceptance.NO_RERUN_PLUGINS_ARGS), \
            f"{where}: запрета плагинов повторов нет: {rest}"
    report = junit_arg(rest)
    assert report.startswith(
        f"{st.right}/{acceptance.COMPOSE_REPORT_DIR}/"), f"{where}: {report}"


# --------------------------------------------------------------- AC-2

@pytest.mark.parametrize("form", ["test_profile", "components"])
@pytest.mark.parametrize("place", ["report_run", "run_full_suite"])
def test_ac2_subset_run_keeps_file_target(stand, form, place):
    """Прогон подмножества (`report_run` с одним файлом, `run_full_suite` с `targets` из одного файла) — цель в контейнере указывает на этот файл.

    `run_full_suite(targets=(файл,))` — так идёт `suite-run --failed`.
    Среди аргументов после команды записи в вызове `run` есть путь, который
    в контейнере (абсолютный — как есть, относительный — от `-w`) равен
    файлу теста под правой частью монтирования.

    Ловит мутацию: цель снята у всех прогонов `compose`, а не только у
    полного — повтор упавших гоняет весь набор.
    """
    st = stand
    profile = st.profile(form=form)
    if place == "report_run":
        run = st.report_run(profile, subset=[st.test_rel])
        output = run.text()
    else:
        _green, output = full_run(st, profile, targets=(st.test_rel,))
    where = st.where(form, place, output[-600:])
    argv = run_argv(st)
    tail = service_tail(st, argv)
    workdir = w_of(argv)
    found = [container_target(st, a, workdir) for a in tail[1:]
             if not a.startswith("-")]
    assert in_container(st, st.test_rel) in found, f"{where}: {tail}"


# --------------------------------------------------------------- AC-4

@pytest.mark.parametrize("form", ["test_profile", "components"])
@pytest.mark.parametrize("case", ["outside", "empty"])
def test_ac4_full_run_without_long_lived_tests_unknown(stand, form, case):
    """(а), (б): отчёт с единственным тестом вне `long_lived_dir` или без тестов при коде 0 — «неизвестно» с причиной функции правила.

    `run_full_suite` с профилем `compose`, полный прогон; подменённый `run`
    выходит с кодом 0. Итог — не зелёный, текст начинается с
    `UNKNOWN_PREFIX` и содержит причину, равную
    `compose_full_suite_refusal` на путях тестов отчёта от корня дерева и
    `long_lived_dir` записи.

    Ловит мутацию: проверка состава не подключена к полному прогону (снята
    цель — и отчёт без тестов каталога идёт зелёным); пустой отчёт при коде 0
    пропущен как зелёный; в причину подставлен иной текст, чем вывод
    функции правила.
    """
    st = stand
    profile = st.profile(form=form)
    out_file = f"test_out_{word(st.rng)}.py"
    cases = [(out_file, False)] if case == "outside" else []
    st.scenario(junit=junit_of(cases))
    green, output = full_run(st, profile)
    where = st.where(form, case, output[-600:])
    paths = [root_path(st, f) for f, _failed in cases]
    reason = acceptance.compose_full_suite_refusal(paths, profile.long_lived_dir)
    assert st.compose("run"), f"{where}: run не вызван {st.subs()}"
    assert green is False, where
    assert output.startswith(acceptance.UNKNOWN_PREFIX), where
    assert reason and reason in output, f"{where}: причина {reason!r}"


def test_ac4_long_lived_dir_outside_workdir_unknown_even_if_report_hits_it(
        stand):
    """Запись с `long_lived_dir` вне `workdir`: отчёт с тестом, путь которого через `..` нормализуется под каталог, — всё равно «неизвестно».

    Компонент записи `components:` с `plank_layout` внутри `workdir` и
    `long_lived_dir` — сосед `workdir` под левой частью монтирования
    (каталог есть в дереве). Отчёт: единственный зелёный тест с файлом
    `../<каталог>/test_….py` от `workdir` — от корня дерева он под
    `long_lived_dir`. Подменённый `run` — код 0. Итог полного прогона — не
    зелёный, текст начинается с `UNKNOWN_PREFIX` и называет `long_lived_dir`
    (указание Оператора на гейте SPEC, п. 1: правило по записи безусловно).

    Ловит мутацию: случай «каталог вне `workdir`» решается только по путям
    отчёта — путь с `..` после нормализации попадает под каталог, и прогон,
    не исполнивший тесты каталога командой записи, признан зелёным.
    """
    st = stand
    lld = f"{st.left}/ll_{word(st.rng)}"
    (st.tree / lld).mkdir()
    probe = f"test_ll_{word(st.rng)}.py"
    (st.tree / lld / probe).write_text("def test_ok():\n    pass\n",
                                       encoding="utf-8")
    layout = f"{st.app}/.plk_{word(st.rng)}/<id>"
    profile = st.profile(form="components", long_lived_dir=lld,
                         plank_layout=layout)
    rel = os.path.relpath(f"{lld}/{probe}", st.app)
    assert root_path(st, rel).startswith(lld + "/"), st.where(rel)
    st.scenario(junit=junit_of([(rel, False)]))
    green, output = full_run(st, profile)
    where = st.where(lld, rel, output[-600:])
    assert st.compose("run"), f"{where}: run не вызван {st.subs()}"
    assert green is False, where
    assert output.startswith(acceptance.UNKNOWN_PREFIX), where
    first = output.splitlines()[0]
    assert lld in first, f"{where}: в причине нет каталога: {first!r}"


@pytest.mark.parametrize("case, expect_green", [
    ("inside_and_outside_passed", True),
    ("outside_failed", False),
])
def test_ac4_green_with_long_lived_test_red_stays_red(stand, case,
                                                      expect_green):
    """(в), (г): тест в каталоге и вне его прошли — зелёный; упавший тест вне каталога без тестов каталога — красный, не «неизвестно».

    Ловит мутацию: проверка состава требует, чтобы все тесты отчёта лежали
    в `long_lived_dir` (случай (в) — «неизвестно»), или замещает красный
    итог исходом «неизвестно» (случай (г) начинается с `UNKNOWN_PREFIX`).
    """
    st = stand
    profile = st.profile()
    w = word(st.rng)
    if case == "inside_and_outside_passed":
        cases = [(f"tests/test_in_{w}.py", False), (f"test_out_{w}.py", False)]
    else:
        cases = [(f"test_out_{w}.py", True)]
    st.scenario(junit=junit_of(cases))
    green, output = full_run(st, profile)
    where = st.where(case, output[-600:])
    assert st.compose("run"), f"{where}: run не вызван {st.subs()}"
    assert green is expect_green, where
    assert not output.startswith(acceptance.UNKNOWN_PREFIX), where


@pytest.mark.parametrize("place", ["report_run", "run_full_suite"])
def test_ac4_subset_run_not_checked_for_composition(stand, place):
    """(д): прогон подмножества с отчётом случая (а) «неизвестно» по причине состава не становится.

    `report_run` с путём файла и `run_full_suite` с `targets` из одного
    файла; отчёт — единственный зелёный тест вне `long_lived_dir`, код 0.
    Итог — зелёный, причины `compose_full_suite_refusal` в тексте нет.

    Ловит мутацию: проверка состава подключена и к прогону подмножества —
    повтор упавших и планка `compose` получают «неизвестно».
    """
    st = stand
    profile = st.profile()
    out_file = f"test_out_{word(st.rng)}.py"
    st.scenario(junit=junit_of([(out_file, False)]))
    if place == "report_run":
        run = st.report_run(profile, subset=[st.test_rel])
        green, output = run.green, run.text()
    else:
        green, output = full_run(st, profile, targets=(st.test_rel,))
    where = st.where(place, output[-600:])
    reason = acceptance.compose_full_suite_refusal([root_path(st, out_file)],
                                                   profile.long_lived_dir)
    assert st.compose("run"), f"{where}: run не вызван {st.subs()}"
    assert green is True, where
    assert not output.startswith(acceptance.UNKNOWN_PREFIX), where
    assert reason not in output, where


@pytest.mark.parametrize("case", ["empty", "outside"])
def test_ac4_pytest_own_report_not_checked_for_composition(stand, case):
    """(е): профиль `pytest-own` с отчётом, полный прогон: отчёт без тестов и отчёт с тестом вне каталога при коде 0 — зелёный, как до исправления.

    Запись `test_profile` `runner: pytest-own`, `report: junit-xml`; команда
    записи — учебная программа на Python в `workdir`, которая пишет заданный
    отчёт по `--junitxml` и выходит с кодом 0 (pytest не запускается). Ожидаемый
    итог — зелёный литералом (указание Оператора на гейте SPEC, п. 3);
    подменённый `docker` не вызывается.

    Ловит мутацию: проверка состава подключена и к раннеру `pytest-own` (и
    прочим компонентам с отчётом) — их полный прогон с таким отчётом
    становится «неизвестно».
    """
    st = stand
    out_file = f"test_out_{word(st.rng)}.py"
    cases = [(out_file, False)] if case == "outside" else []
    runner = f"fake_report_{word(st.rng)}.py"
    (st.tree / st.app / runner).write_text(
        FAKE_RUNNER.replace("@JUNIT@", repr(junit_of(cases))),
        encoding="utf-8")
    st.mp.setenv("PATH", os.pathsep.join([os.path.dirname(sys.executable),
                                          st.caller_path]))
    own = {"runner": targets.PROFILE_RUNNER_OWN,
           "command": ["python3", runner],
           "workdir": st.app, "long_lived_dir": f"{st.app}/tests",
           "long_lived_name": "test_<id>_<name>.py", "report": "junit-xml"}
    st.write_record(own)
    profile = _own_profile(st)
    green, output = acceptance.run_full_suite(st.tree, command=profile)
    where = st.where(case, output[-600:])
    assert green is True, where
    assert not output.startswith(acceptance.UNKNOWN_PREFIX), where
    assert st.calls() == [], f"{where}: docker вызван {st.subs()}"


def _own_profile(st):
    """Профиль записи, уже записанной `Stand.write_record`, тем же путём,
    что `Stand.profile` (`Profile.from_values` + `with_tools`)."""
    from orchestrator import project_profile
    values = targets.target(st.name)[targets.PROFILE_FIELD]
    return project_profile.with_tools(
        st.name, project_profile.Profile.from_values(values))


# --------------------------------------------------------------- AC-5

def altered(value):
    """Другое значение того же вида."""
    if isinstance(value, str):
        return value + " изменено"
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value + 1
    if isinstance(value, tuple):
        return value + ("изменено",)
    return f"{value!r} изменено"


def fixed_profile(st):
    """Профиль `compose` записи `test_profile` с фиксированными значениями
    полей (не случайными именами песочницы)."""
    st.left, st.app, st.deploy = "src", "src/app", "deploy"
    st.right, st.service = "/work/src", "tests"
    st.compose_rel = "deploy/compose.yaml"
    st.env_rel = "deploy/.env.test"
    st.template_rel = "deploy/env.test.template"
    st.up_down = None
    return st.profile()


def test_ac5_key_changes_with_full_suite_rule_only_for_compose(stand):
    """Подмена `COMPOSE_FULL_SUITE_RULE` меняет ключ итога профиля `compose` и не меняет ключ профиля `pytest-own` с отчётом.

    Ключ базы (`base=True`) одного дерева до и после подмены константы
    другим значением того же вида.

    Ловит мутацию: признак правила состава не вошёл в ключ `compose` — итог,
    сохранённый по прежнему правилу, подставляется после исправления; либо
    признак попал в ключи всех раннеров (ключ `pytest-own` сменился).
    """
    st = stand
    tree = FIXED_TREE
    compose = st.profile()
    st.write_record({"runner": targets.PROFILE_RUNNER_OWN,
                     "command": ["python3", "-m", "pytest"],
                     "workdir": st.app, "long_lived_dir": f"{st.app}/tests",
                     "long_lived_name": "test_<id>_<name>.py",
                     "report": "junit-xml"})
    own = _own_profile(st)
    before = (acceptance.report_suite_result_key(tree, compose, True),
              acceptance.report_suite_result_key(tree, own, True))
    rule = acceptance.COMPOSE_FULL_SUITE_RULE
    with pytest.MonkeyPatch.context() as local:
        local.setattr(acceptance, "COMPOSE_FULL_SUITE_RULE", altered(rule))
        after = (acceptance.report_suite_result_key(tree, compose, True),
                 acceptance.report_suite_result_key(tree, own, True))
    where = st.where(before, after)
    assert all(before) and all(after), where
    assert before[0] != after[0], f"{where}: ключ compose не сменился"
    assert before[1] == after[1], f"{where}: ключ pytest-own сменился"


def test_ac5_key_differs_from_base_code_key(stand):
    """Ключ базы профиля `compose` с фиксированными полями и деревом не равен ключу кода базы задачи (литерал).

    Литерал `BASE_KEY` снят исполнением `_report_suite_result_key` кода базы
    (main d630269a3) на том же входе: `fixed_profile`, `FIXED_TREE`,
    `base=True`.

    Ловит мутацию: правило состава не представлено в ключе (или представлено
    так, что данные ключа не изменились) — итог полного набора, сохранённый
    до исправления, переиспользуется гейтом и `suite-run`.
    """
    st = stand
    key = acceptance.report_suite_result_key(FIXED_TREE, fixed_profile(st),
                                             True)
    where = st.where(key)
    assert key, where
    assert key != BASE_KEY, f"{where}: ключ равен ключу кода базы"


def test_ac5_override_rule_still_changes_compose_key(stand):
    """Подмена одной `COMPOSE_OVERRIDE_RULE` при неизменной `COMPOSE_FULL_SUITE_RULE` меняет ключ профиля `compose`.

    Ловит мутацию: новый признак правила состава вытеснил из ключа правило
    перекрытия стенда (`rule` заменён, а не дополнен) — итог, посчитанный
    при прежнем правиле перекрытия, переиспользуется.
    """
    st = stand
    tree = FIXED_TREE
    profile = st.profile()
    rule = acceptance.COMPOSE_FULL_SUITE_RULE
    before = acceptance.report_suite_result_key(tree, profile, True)
    with pytest.MonkeyPatch.context() as local:
        local.setattr(acceptance, "COMPOSE_OVERRIDE_RULE",
                      altered(acceptance.COMPOSE_OVERRIDE_RULE))
        after = acceptance.report_suite_result_key(tree, profile, True)
        unchanged = acceptance.COMPOSE_FULL_SUITE_RULE
    where = st.where(before, after)
    assert unchanged == rule, where
    assert before and after, where
    assert before != after, where
