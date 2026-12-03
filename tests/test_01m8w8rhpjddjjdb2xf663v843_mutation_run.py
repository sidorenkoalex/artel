"""Команда `mutation-run` у записи проекта из одного компонента с отчётом junit-xml.

Группа: долгоживущий
Красен до реализации: публичных `mutation_run.profile_refusal`/`mutation_run.run_command` ещё нет — первая проверка тестов AC-1..AC-3 «функция есть» падает, а команда на записи-компоненте отказывает «профиль проекта не поддержан командой mutation-run» — у AC-4 код выхода не 0 и таблицы исхода нет.

Записи проектов — во временном `targets.yaml` (подмена `config.TARGETS`
фикстурой `monkeypatch` либо песочницей `real_git`); настоящая запись пульта
не читается. Каждая запись перед проверкой отказа проходит проверку записи
(`targets.target`) — иначе отказ пришёл бы по иной причине («не прочитан»).

AC-4 держит связку «команда — фоновый прогон — git — pytest» (образец —
песочница `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py`): настоящий
git (`tests/sandbox.py::RealGitSandbox`), внешний проект с клоном и
bare-`origin` (`make_project_repo`), задача в БД пульта с рабочей копией
(`workspace.ensure`), патч мутации — файл `mutation-001.diff` каталога
документов задачи. Команда зовётся в процессе теста `artel.main()`;
фоновый процесс команды (`subprocess.Popen` интерпретатора с `-c`)
исполняется здесь же тем же кодом в переданном ему окружении; прочие
процессы (git, pytest проекта) настоящие.

Входы (имена, значения полей, вариант поломки) — от зерна; зерно печатается
и входит в текст провала.
Зерно закреплено литералом в фикстуре `rng` (правило А5 поправки ADR-0033).
"""
import contextlib
import difflib
import io
import os
import random
import re
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import (artel, config, mutation_run, store, suite_lock,
                          targets, workspace)
from tests.sandbox import _dead_pid, make_project_repo

LETTERS = "abcdefghijkmnpqrstuvwxyz"
ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
PROFILE_REFUSAL = "профиль проекта не поддержан командой mutation-run"
PULT_COMMAND = ["python3", "-m", "pytest"]
KILLED = "убита"
RED_CONTROL = "тесты красные без мутаций"

PROJECT_HEAD = """targets:
  {name}:
    forge: github
    url: {url}
    base: {base}
    token_slot: {name}-token
    no_paths: []
    project_skills: []
    merge_gate: operator
"""

# Компонент того же вида, что запись пульта в targets.yaml: команда pytest,
# отчёт junit-xml, итог набора из CI, пустые `select` и `report_args`.
COMPONENT = """      {comp}:
        command: {command}
        long_lived_dir: tests
        long_lived_name: test_<id>_<name>.py
        weakening_scope: [tests/**/*.py]
        mutation_claim_scope: [tests/test_*.py]
        report: {report}
        full_suite_timeout_sec: {limit}
        full_suite: ci
        ci_job: {job}
        failure_errors: [AssertionError, Failed: DID NOT RAISE]
        select: {select}
        report_args: {report_args}
{tail}"""

TEST_PROFILE = """    test_profile:
      command: [python3, -m, pytest]
      long_lived_dir: tests
      long_lived_name: test_<id>_<name>.py
      weakening_scope: [tests/**/*.py]
      mutation_claim_scope: [tests/test_*.py]
      report: junit-xml
      install: []
      full_suite_timeout_sec: {limit}
"""

PYTEST_INI = "[pytest]\npythonpath = .\n"

MODULE = """# модуль песочницы {w}
def add(a, b):
    return a + b


def mul(a, b):
    return a * b
"""

TEST_FILE = """import core_{w}


def test_add_{w}():
    assert core_{w}.add(2, 3) == 5


def test_mul_{w}():
    assert core_{w}.mul(2, 3) == 6
"""

BREAKS = ("return a - b", "return a * b", "return a + b + 1")


@pytest.fixture
def rng():
    generator = random.Random(20261203)
    generator.seed_value = 20261203
    print(f"зерно: {generator.seed_value}")
    return generator


def word(rng, size: int = 7) -> str:
    return "".join(rng.choice(LETTERS) for _ in range(size))


def component(rng, comp: str = "default", *, command: str = "[python3, -m, pytest]",
              report: str = "junit-xml", select: str = "[]",
              report_args: str = "[]", tail: str = "") -> str:
    return COMPONENT.format(
        comp=comp, command=command, report=report,
        limit=rng.randint(600, 3000), job=f"Задание {word(rng)}",
        select=select, report_args=report_args, tail=tail)


def head(name: str, url: str = "") -> str:
    return PROJECT_HEAD.format(name=name, base=config.MAIN_BRANCH,
                               url=url or f"file:///nonexistent/{name}")


def declare(monkeypatch, tmp_path: Path, text: str) -> None:
    """Временный targets.yaml с текстом `text` вместо файла пульта."""
    path = tmp_path / "targets.yaml"
    path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(config, "TARGETS", path)


def entry_error(name: str) -> str:
    """Пусто — запись `name` проходит проверку записи; иначе — её отказ."""
    try:
        targets.target(name)
    except targets.TargetsError as exc:
        return str(exc)
    return ""


# ----------------------------------------------------------------- AC-1..AC-3

@pytest.mark.parametrize("runner_line", ["", "        runner: pult-pytest\n"])
def test_ac1_component_entry_like_pult_runs(monkeypatch, tmp_path, rng,
                                            runner_line):
    """Запись-компонент вида записи пульта — отказа нет, команда — список pytest.

    Группа: долгоживущий

    Сценарий: запись проекта (имя и значения `ci_job`, предела — от зерна)
    из одного компонента `default` с командой `[python3, -m, pytest]`,
    `report: junit-xml`, `long_lived_dir`, `failure_errors`, `full_suite: ci`,
    `ci_job`, `select: []`, `report_args: []`, без `install`; второй случай —
    та же запись с явным `runner: pult-pytest`. `profile_refusal` отдаёт
    пустую строку, `run_command` — ровно список `["python3", "-m", "pytest"]`.

    Ловит мутацию: отказ по «команда — не список» сохранён (профиль
    компонента пропускается как есть) — отказ вместо пустой строки;
    проверка полей «ключ есть — отказ» без учёта пустого значения — отказ
    на `select: []`/`report_args: []`; явное `runner: pult-pytest` считается
    чужим раннером — отказ во втором случае; `run_command` отдаёт кортеж
    или объект профиля — не равен списку.
    """
    assert hasattr(mutation_run, "profile_refusal"), "функции profile_refusal ещё нет"
    assert hasattr(mutation_run, "run_command"), "функции run_command ещё нет"
    name = "p" + word(rng)
    declare(monkeypatch, tmp_path,
            head(name) + "    components:\n" + component(rng, tail=runner_line))
    seed = f"зерно: {rng.seed_value}"
    assert entry_error(name) == "", f"запись песочницы не годна; {seed}"
    assert mutation_run.profile_refusal(name) == "", seed
    assert mutation_run.run_command(name) == PULT_COMMAND, seed


def test_ac2_legacy_test_profile_entry_still_runs(monkeypatch, tmp_path, rng):
    """Запись прежнего вида `test_profile` с `install: []` — как прежде.

    Группа: долгоживущий

    Сценарий: запись проекта (имя и предел — от зерна) с `test_profile`:
    команда `[python3, -m, pytest]`, `report: junit-xml`, `install: []`.
    `profile_refusal` отдаёт пустую строку, `run_command` — список
    `["python3", "-m", "pytest"]`.

    Ловит мутацию: новая проверка полей читает `install` и у профиля
    `test_profile` и считает `install: []` заданным полем — отказ вместо
    пустой строки; `run_command` берёт команду только из компонента — у
    записи `test_profile` отдаёт пустой список или падает.
    """
    assert hasattr(mutation_run, "profile_refusal"), "функции profile_refusal ещё нет"
    assert hasattr(mutation_run, "run_command"), "функции run_command ещё нет"
    name = "p" + word(rng)
    declare(monkeypatch, tmp_path,
            head(name) + TEST_PROFILE.format(limit=rng.randint(600, 3000)))
    seed = f"зерно: {rng.seed_value}"
    assert entry_error(name) == "", f"запись песочницы не годна; {seed}"
    assert mutation_run.profile_refusal(name) == "", seed
    assert mutation_run.run_command(name) == PULT_COMMAND, seed


def refused_components(case: str, rng) -> str:
    """Раздел `components:` записи случая AC-3: запись вида AC-1 с одним
    отличием, которое называет `case`."""
    if case == "two_components":
        return (component(rng, "default", tail=f"        paths: ^{word(rng)}/\n")
                + component(rng, word(rng), tail=f"        paths: ^{word(rng)}/\n"))
    if case == "runner_pytest_own":
        return component(rng, tail="        runner: pytest-own\n")
    if case == "report_not_junit":
        return component(rng, report="pult-vitest")
    if case == "command_not_pytest":
        return component(rng, command=rng.choice(
            ["[cargo, test]", "[npx, vitest, run]", "[python3, -m, unittest]"]))
    if case == "select":
        return component(rng, select=f"[tests/test_{word(rng)}.py]")
    if case == "tools":
        return component(rng, tail=(f"        tools:\n          pytest: "
                                    f"\"8.{rng.randint(0, 9)}\"\n"))
    if case == "install":
        return component(rng, tail=(f"        install: [python3, -m, pip, "
                                    f"install, {word(rng)}]\n"))
    if case == "report_args":
        return component(rng, report_args=f"[{rng.choice(['-q', '-x', '-rA'])}]")
    raise ValueError(case)


@pytest.mark.parametrize("case", [
    "two_components", "runner_pytest_own", "report_not_junit",
    "command_not_pytest", "select", "tools", "install", "report_args"])
def test_ac3_unsupported_entry_keeps_refusal(monkeypatch, tmp_path, rng, case):
    """Запись, не поддержанная командой, — прежний отказ по профилю.

    Группа: долгоживущий

    Сценарий: запись вида AC-1 с одним отличием на случай: два компонента
    (каждый с `paths`); `runner: pytest-own`; отчёт `pult-vitest`; команда не
    pytest; непустой `select`; непустой `tools`; непустой `install`;
    непустой `report_args` (значения — от зерна). Запись проходит проверку
    записи, а `profile_refusal` отдаёт отказ с текстом «профиль проекта не
    поддержан командой mutation-run».

    Ловит мутацию: поля сверяются только по ответу `repo_context.profile_of`
    — `select`, `tools`, `report_args` компонента не видны, отказа нет;
    проверка команды «не pytest» пропущена — `[cargo, test]` проходит;
    сверка отчёта снята — `pult-vitest` проходит; признак `multi` не
    проверяется — запись из двух компонентов проходит; пустое и непустое
    значение не различаются в обратную сторону («пусто — всегда годно»
    по длине без учёта ключа) — непустой `install` проходит.
    """
    assert hasattr(mutation_run, "profile_refusal"), "функции profile_refusal ещё нет"
    name = "p" + word(rng)
    declare(monkeypatch, tmp_path,
            head(name) + "    components:\n" + refused_components(case, rng))
    seed = f"зерно: {rng.seed_value}"
    error = entry_error(name)
    assert error == "", f"запись песочницы не годна: {error}; {seed}"
    assert PROFILE_REFUSAL in mutation_run.profile_refusal(name), \
        f"случай {case}: отказа нет; {seed}"


# ----------------------------------------------------------------------- AC-4

def run_child(tokens: list, kwargs: dict, errors: list) -> None:
    """Фоновый процесс команды — в процессе теста, тем же кодом."""
    env = kwargs.get("env")
    environ = (mock.patch.dict(os.environ, env, clear=True)
               if env is not None else contextlib.nullcontext())
    saved_argv, saved_cwd = sys.argv, os.getcwd()
    try:
        with environ:
            if kwargs.get("cwd"):
                os.chdir(kwargs["cwd"])
            sys.argv = ["-c", *tokens[3:]]
            exec(compile(tokens[2], "<mutation-run child>", "exec"),
                 {"__name__": "__main__"})
    except SystemExit as exc:
        if exc.code not in (None, 0):
            errors.append(f"фоновый процесс: выход {exc.code}")
    except Exception as exc:  # noqa: BLE001 — исход фонового процесса виден тесту
        errors.append(f"фоновый процесс: {type(exc).__name__}: {exc}")
    finally:
        sys.argv = saved_argv
        os.chdir(saved_cwd)


def command(monkeypatch, args: list, errors: list) -> tuple:
    """(код выхода, вывод) `artel.py mutation-run <args>` в процессе теста."""
    real_popen = subprocess.Popen
    dead = _dead_pid()

    def popen(argv, *a, **kwargs):
        tokens = ([str(t) for t in argv]
                  if isinstance(argv, (list, tuple)) else [])
        if not (len(tokens) > 2 and tokens[0] == sys.executable
                and tokens[1] == "-c" and "orchestrator" in tokens[2]):
            return real_popen(argv, *a, **kwargs)
        run_child(tokens, kwargs, errors)
        proc = mock.Mock(pid=dead, returncode=0)
        proc.poll.return_value = 0
        proc.wait.return_value = 0
        return proc

    buf, code = io.StringIO(), 0
    with monkeypatch.context() as patch:
        patch.setattr(sys, "argv", ["artel.py", "mutation-run", *args])
        patch.setattr(subprocess, "Popen", popen)
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                artel.main()
            except SystemExit as exc:
                code = exc.code
                if isinstance(code, str):
                    buf.write(code + "\n")
    return (0 if code is None else code), buf.getvalue()


def table_rows(task_id: str) -> list:
    """Строки [(номер, исход, узлы)] последней таблицы исхода задачи."""
    folder = suite_lock.directory() / task_id
    pattern = re.compile(rf"^{task_id}-mutation-run-(\d+)\.mutations\.tsv$")
    found = sorted((int(m.group(1)), p) for p in folder.glob("*.tsv")
                   if (m := pattern.match(p.name))) if folder.is_dir() else []
    if not found:
        return []
    rows = []
    for line in found[-1][1].read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if cols[0].strip().isdigit():
            rows.append((int(cols[0]), cols[1].strip() if len(cols) > 1 else "",
                         cols[2].strip() if len(cols) > 2 else ""))
    return rows


def test_ac4_command_kills_mutation_on_component_entry(real_git, monkeypatch,
                                                       rng):
    """Команда на записи-компоненте прогоняет патч: контроль зелёный, патч «убита».

    Группа: долгоживущий

    Связка «команда — фоновый прогон — git — pytest». Сценарий: внешний
    проект с записью вида AC-1 (один компонент, `select: []`,
    `report_args: []`, без `install`), модуль `core_<w>.py` с `add`/`mul` и
    тест `tests/test_<w>.py`; задача проекта с рабочей копией; один патч
    каталога документов задачи ломает `add` (вариант поломки — от зерна).
    `mutation-run <id> --ref head --tests tests/test_<w>.py --wait 1` —
    код выхода 0, отказа по профилю и «тесты красные без мутаций» в выводе
    нет, в таблице исхода у патча 1 ровно «убита», среди узлов —
    `test_add_<w>`.

    Ловит мутацию: команда зовёт прежнюю закрытую проверку профиля, а не
    `profile_refusal` — отказ «профиль проекта не поддержан», код выхода не
    0, таблицы нет; прогон берёт команду компонента объектом профиля, а не
    списком `run_command` — фон падает исключением, строки «убита» нет;
    ключи pytest и путь отчёта junit (`extra`) перестали передаваться —
    исход патча не «убита» (отчёта нет — «итог неизвестен»).
    """
    seed = f"зерно: {rng.seed_value}"
    monkeypatch.setattr(config, "FULL_SUITE_WORKERS", 2)
    w, name = word(rng), "p" + word(rng)
    origin = config.PROJECTS / name / "origin.git"
    text = (head(name, url=f"file://{origin}") + "    components:\n"
            + component(rng))
    for path in {Path(config.TARGETS), real_git.root / "targets.yaml"}:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    assert entry_error(name) == "", f"запись песочницы не годна; {seed}"
    clone = make_project_repo(name)
    module_rel, test_rel = f"core_{w}.py", f"tests/test_{w}.py"
    module = MODULE.format(w=w)
    for rel, body in {"pytest.ini": PYTEST_INI, module_rel: module,
                      test_rel: TEST_FILE.format(w=w)}.items():
        (clone / rel).parent.mkdir(parents=True, exist_ok=True)
        (clone / rel).write_text(body, encoding="utf-8")
    real_git.git("-C", str(clone), "add", "-A")
    real_git.git("-C", str(clone), "commit", "-q", "-m", "проект песочницы")
    real_git.git("-C", str(clone), "push", "-q", "origin", config.MAIN_BRANCH)

    task_id = "01M" + "".join(rng.choice(ALPHABET) for _ in range(23))
    branch = f"task/{task_id.lower()}-mutation-run"
    store.insert_task(store.db(), task_id, "Фикстура mutation-run", "in_dev",
                      branch, name, 25.0)
    wt, error = workspace.ensure(task_id, branch)
    assert error is None, f"рабочая копия не заведена: {error}; {seed}"

    broken = module.replace("return a + b", rng.choice(BREAKS))
    patch_text = f"diff --git a/{module_rel} b/{module_rel}\n" + "".join(
        difflib.unified_diff(module.splitlines(True), broken.splitlines(True),
                             f"a/{module_rel}", f"b/{module_rel}"))
    docs = config.PROJECTS / name / "tasks" / task_id
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "mutation-001.diff").write_text(patch_text, encoding="utf-8")

    errors = []
    code, out = command(monkeypatch, [task_id, "--ref", "head", "--tests",
                                      test_rel, "--wait", "1"], errors)
    explain = f"{seed}\nвывод:\n{out[-4000:]}\nфон:\n{errors}"
    assert PROFILE_REFUSAL not in out, explain
    assert RED_CONTROL not in out, explain
    assert code == 0, explain
    rows = {n: (outcome, nodes) for n, outcome, nodes in table_rows(task_id)}
    assert 1 in rows, explain
    assert rows[1][0] == KILLED, explain
    assert f"test_add_{w}" in rows[1][1], explain
