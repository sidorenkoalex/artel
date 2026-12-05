"""Подключение сверки ссылок «Чем покрыто после» к команде `answer`: задача артели (AC-8) и задача внешнего проекта с профилем в границе гейта исходов (AC-9).

Группа: долгоживущий
Красен до реализации: функций `mandate.coverage_refusals`/`mandate.coverage_warning` ещё нет — первая проверка каждого сценария «функция есть» падает утверждением; без неё отказной случай на нынешнем коде принимается (ANSWER создаётся).

Песочница — настоящий git (фикстура `real_git`, `tests.sandbox.
RealGitSandbox`), связка «команда `answer` — БД — кодовая ветка задачи в
клоне проекта — ссылка документов — журнал»: корень — клон артели с bare
`origin`, внешний проект — свой клон (`tests.sandbox.make_project_repo`)
с записью компонента `pult-vitest` с `report` (область `src/**`). Задачи
заводятся прямой строкой БД в состоянии сценария, рабочая копия —
`workspace.ensure`, документы — автокоммитом шага. Ожидаемое — вывод
`mandate.coverage_refusals`/`coverage_warning` на дереве кодовой ветки,
прочитанном git'ом песочницы; наблюдаются вывод команды (stdout, stderr и
текст отказа вместе), число `ANSWER-n.md` в ссылке документов, голова
ссылки документов и записи журнала задачи.

Имена файлов и тестов — фиксированные литералы.
"""
import contextlib
import io

import pytest

from orchestrator import (answer, checkpoint, config, github_adapter, idgen,
                          project_profile, store, workspace)
from orchestrator.advance_gates import mandate
from tests.sandbox import artel_target_entry, make_project_repo

ARTEL = config.DEFAULT_TARGET
WEAK = "Ослабление тестов разрешено:"
ZONES = "Расширение зон разрешено:"
INDEPENDENT = "Независимая проверка: матрица подтверждена Оператором"
COVERAGE_HEADER = ("матрица неослабления: ссылки «Чем покрыто после» не "
                   "сходятся с кодовой веткой задачи либо с мандатом, ANSWER "
                   "не создан")
FORM_HEADER = "не прошла проверку формы"
UNCHECKED = "сверка существования тестов матрицы не выполнена"

HEADERS = ("Что меняется", "Какое свойство сейчас держит",
           "Остаётся ли свойство после изменения", "Чем покрыто после",
           "Решение")

CODE = "lib/kod.py"
ONLY_MAIN = "tests/test_only_main.py"
ONLY_BRANCH = "tests/test_only_branch.py"
THIRD = "tests/test_third.py"

TEST_ONE = "def test_one():\n    assert True\n"

ENTRY_HEAD = """  {name}:
    forge: github
    url: file:///nonexistent/{name}
    base: {base}
    token_slot: {name}-token
    no_paths: []
    project_skills: []
    merge_gate: operator
"""

VITEST_COMPONENT = """    components:
      {comp}:
        command: [{command}]
        report: pult-vitest
        report_args: [--reporter=default, --outputFile={{path}}]
        install: [npm, ci]
        tests: [src/**/*.test.ts]
        plank_layout: src/.pv/<id>
        long_lived: src/<dir>/<name>.<id>.test.ts
        weakening_scope: [src/**]
        mutation_claim_scope: [src/**]
        failure_errors: [AssertionError]
        tools:
          vitest: "{vitest}"
"""

PLAN_TEXT = """---
task: {task}
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: фикстура сверки покрытия

## Подход
Фикстура сценария.

## Шаги
1. Правка.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |

## Влияние на систему
Нет.
"""

SPEC_TEXT = """---
task: {task}
type: spec
author_role: analyst
status: ready
schema_version: 5
---

# SPEC: фикстура сверки покрытия

## Контекст

## Требования

## Критерии приёмки

AC-1. Критерий фикстуры.

## Не входит
"""


def matrix(rows) -> str:
    """Раздел матрицы с пятью каноническими столбцами и строками `rows`."""
    return ("## Матрица неослабления\n\n"
            "| " + " | ".join(HEADERS) + " |\n"
            + "|" + "---|" * len(HEADERS) + "\n"
            + "".join("| " + " | ".join(row) + " |\n" for row in rows))


def answer_text(mandates, rows) -> str:
    """Файл ответа: строки мандатов, строка независимой проверки при
    мандате ослабления, матрица `rows`."""
    text = "Ответ Оператора.\n\n" + "".join(f"{m}\n" for m in mandates)
    if any(m.startswith(WEAK) for m in mandates):
        text += f"\n{INDEPENDENT}\n"
    return text + "\n" + matrix(rows)


def row(changed: str, covered: str, decision: str = "ок") -> tuple:
    return (changed, "фикстура сценария", "да", covered, decision)


@pytest.fixture
def pult(real_git, monkeypatch):
    """Песочница с bare `origin`, записью артели и подменами внешних
    обращений (черновик MR, предпроверки `doctor`); вызов — вне окружения
    роли."""
    monkeypatch.setenv(config.ARTEL_ROLE_ENV, "")
    monkeypatch.setattr(github_adapter, "ensure_draft_mr",
                        lambda conn, task_id, t: None)
    monkeypatch.setattr("orchestrator.doctor.preflight_checks",
                        lambda *args, **kwargs: [])
    real_git.add_synced_origin()
    config.TARGETS.write_text("targets:\n" + artel_target_entry(),
                              encoding="utf-8")
    real_git.conn = store.db()
    return real_git


def seed_docs(sandbox, task_id: str, target: str) -> None:
    docs = config.PROJECTS / target / "tasks" / task_id
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "PLAN.md").write_text(PLAN_TEXT.format(task=task_id),
                                  encoding="utf-8")
    (docs / "SPEC.md").write_text(SPEC_TEXT.format(task=task_id),
                                  encoding="utf-8")
    checkpoint.commit_step_artifacts(sandbox.conn, task_id, "developer")


def new_task(sandbox, target: str, state: str, branch: str,
             files: dict, removed=()) -> str:
    """Задача `target` в `state`; при непустом `branch` — рабочая копия и
    коммит в кодовой ветке: файлы `files` записаны, `removed` удалены."""
    task_id = idgen.new_task_id()
    store.insert_task(sandbox.conn, task_id, "Фикстура сверки покрытия",
                      state, branch, target, config.DEFAULT_BUDGET_USD)
    if branch:
        wt, error = workspace.ensure(task_id, branch)
        assert error is None, error
        for rel, text in files.items():
            path = wt / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        for rel in removed:
            sandbox.git("-C", str(wt), "rm", "-q", rel)
        sandbox.git("-C", str(wt), "add", "-A")
        sandbox.git("-C", str(wt), "commit", "-q", "-m",
                    f"{task_id}: код задачи")
    seed_docs(sandbox, task_id, target)
    return task_id


def branch_tree(sandbox, task_id: str, branch: str):
    """(`files`, `read`) головы кодовой ветки задачи в клоне её проекта —
    прочитанные git'ом песочницы, мимо пульта."""
    repo = str(workspace.task_repo(task_id))
    files = sandbox.git("-C", repo, "ls-tree", "-r", "--name-only",
                        branch).splitlines()

    def read(path):
        if path not in files:
            return None
        return sandbox.git("-C", repo, "show", f"{branch}:{path}")
    return files, read


def docs_state(sandbox, task_id: str) -> tuple:
    """(голова ссылки документов, число ANSWER-n.md в ней, id последней
    записи журнала не от `lease`).

    Запись «lease взят» пишет захват lease каждой мутирующей команды до
    её проверок — прежний механизм, не запись `answer`; журнал команды —
    прочие записи."""
    repo = str(workspace.task_repo(task_id))
    ref = f"refs/artifacts/{task_id}"
    head = sandbox.git("-C", repo, "for-each-ref", "--format=%(objectname)",
                       ref).strip()
    answers = 0
    if head:
        answers = sum(1 for line in sandbox.git(
            "-C", repo, "ls-tree", "-r", "--name-only", ref).splitlines()
            if line.rsplit("/", 1)[-1].startswith("ANSWER-"))
    rows = [r for r in store.task_steps(sandbox.conn, task_id)
            if r["actor"] != "lease"]
    return head, answers, (rows[-1]["id"] if rows else 0)


def submit(sandbox, task_id: str, text: str) -> tuple:
    """`answer` с файлом `text`: (отказано ли, вывод stdout+stderr с текстом
    отказа)."""
    path = sandbox.root / ".artel" / f"otvet-{idgen.new_task_id()}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    buf = io.StringIO()
    failed = False
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        try:
            answer.cmd_answer(task_id, str(path))
        except SystemExit as exc:
            if exc.code not in (None, 0):
                failed = True
                buf.write(f"\n{exc.code}")
    return failed, buf.getvalue()


def assert_unchanged_refusal(sandbox, task_id: str, text: str,
                             before: tuple) -> str:
    failed, out = submit(sandbox, task_id, text)
    assert failed, f"принято:\n{out}"
    assert docs_state(sandbox, task_id) == before, \
        f"ссылка документов или журнал изменились:\n{out}"
    return out


# AC-8 -----------------------------------------------------------------------

def test_ac8_answer_checks_coverage_against_artel_code_branch(pult):
    """Задача артели в `escalated`: `answer` сверяет ссылки «Чем покрыто после» с деревом кодовой ветки задачи, после формы, при любом мандате с матрицей.

    В `main` есть `tests/test_only_main.py`; в кодовой ветке он удалён,
    зато добавлен `tests/test_only_branch.py` с `test_one` и файл кода.
    Подряд: (1) матрица не проходит форму («ревьюер» с «ок»), вторая
    строка покрыта `tests/test_only_main.py` — отказ формы без заголовка
    сверки; (2) мандат ослабления третьего файла, покрытие
    `tests/test_only_main.py` — отказ с заголовком сверки, «строка данных
    1», путём и причинами `coverage_refusals` на дереве ветки; (3) только
    мандат зон на файл кода, то же покрытие — тот же отказ; при отказах
    ссылка документов и журнал не меняются; (4) мандат на третий файл,
    покрытие `tests/test_only_branch.py::test_one` — принят, ANSWER в
    ссылке документов, предупреждения нет. Вторая задача артели с пустым
    `branch`: мандат зон, покрытие `tests/test_only_main.py` — принят,
    вывод несёт предупреждение «кодовой ветки нет».

    Ловит мутацию: `answer` не вызывает сверку (случай 2 принят); дерево
    берётся из `main` (случай 2 принят, случай 4 отказан); отказ после
    коммита ANSWER (голова ссылки документов сдвинулась); сверка не
    действует при мандате зон (случай 3 принят); сверка идёт раньше формы
    или обе выполняются при провале формы (заголовок сверки в выводе
    случая 1); предупреждение не печатается (нет в выводе второй задачи)
    либо печатается всегда (есть в выводе случая 4).
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    assert hasattr(mandate, "coverage_warning"), "функции ещё нет"
    sandbox = pult
    main_file = sandbox.root / ONLY_MAIN
    main_file.parent.mkdir(parents=True, exist_ok=True)
    main_file.write_text(TEST_ONE, encoding="utf-8")
    sandbox.git("add", ONLY_MAIN)
    sandbox.git("commit", "-q", "-m", "тест только в main")
    sandbox.git("push", "-q", "origin", config.MAIN_BRANCH)

    branch = "task/sverka-pokrytiya"
    task_id = new_task(sandbox, ARTEL, "escalated", branch,
                       {ONLY_BRANCH: TEST_ONE, CODE: "X = 1\n"},
                       removed=(ONLY_MAIN,))
    files, read = branch_tree(sandbox, task_id, branch)
    assert ONLY_BRANCH in files and ONLY_MAIN not in files, files

    # (1) Форма не прошла — сверка ссылок не выполняется.
    before = docs_state(sandbox, task_id)
    out = assert_unchanged_refusal(sandbox, task_id, answer_text(
        [f"{ZONES} {CODE}"],
        [row(CODE, "ревьюер"), row(CODE, ONLY_MAIN)]), before)
    assert FORM_HEADER in out, out
    assert COVERAGE_HEADER not in out, out

    # (2) Мандат ослабления, покрытие файлом, которого в ветке нет.
    for case, text in (
            ("мандат ослабления", answer_text(
                [f"{WEAK} {THIRD}"], [row(THIRD, ONLY_MAIN)])),
            # (3) Только мандат зон — сверка та же.
            ("мандат зон", answer_text(
                [f"{ZONES} {CODE}"], [row(CODE, ONLY_MAIN)]))):
        expected = mandate.coverage_refusals(text, files, read)
        assert expected, f"{case}: функция не отказала входу сценария"
        out = assert_unchanged_refusal(sandbox, task_id, text, before)
        assert COVERAGE_HEADER in out, f"{case}:\n{out}"
        assert FORM_HEADER not in out, f"{case}:\n{out}"
        assert "строка данных 1" in out and ONLY_MAIN in out, \
            f"{case}:\n{out}"
        for reason in expected:
            assert reason in out, f"{case}: нет причины «{reason}»:\n{out}"

    # (4) Покрытие тестом, который есть только в кодовой ветке.
    text = answer_text([f"{WEAK} {THIRD}"],
                       [row(THIRD, f"{ONLY_BRANCH}::test_one")])
    assert mandate.coverage_refusals(text, files, read) == []
    assert mandate.coverage_warning(text, branch, files, read) is None
    failed, out = submit(sandbox, task_id, text)
    assert not failed, out
    assert docs_state(sandbox, task_id)[1] == before[1] + 1, out
    assert UNCHECKED not in out, out

    # Вторая задача — без кодовой ветки.
    bare_id = new_task(sandbox, ARTEL, "escalated", "", {})
    text = answer_text([f"{ZONES} {CODE}"], [row(CODE, ONLY_MAIN)])
    warning = mandate.coverage_warning(text, "", None, lambda path: None)
    assert warning is not None and "кодовой ветки нет" in warning, warning
    before = docs_state(sandbox, bare_id)
    failed, out = submit(sandbox, bare_id, text)
    assert not failed, out
    assert docs_state(sandbox, bare_id)[1] == before[1] + 1, out
    assert warning in out, out


# AC-9 -----------------------------------------------------------------------

def test_ac9_answer_checks_component_id_with_task_profile(pult):
    """Задача внешнего проекта с компонентом `pult-vitest` (область `src/**`) в `in_dev`: идентификатор теста компонента в покрытии сверяется с кодовой веткой по профилю задачи и границе гейта исходов.

    Кодовая ветка несёт `src/kept.test.ts` и файл кода. Мандат зон на
    файл кода; покрытие `` `<компонент>:src/gone.test.ts::<имя>` `` —
    отказ с заголовком сверки, «строка данных 1», «файла нет в кодовой
    ветке задачи» и причинами `coverage_refusals` с профилем задачи и
    `outcome_bounds=True`; ссылка документов и журнал не меняются. Затем
    покрытие `` `<компонент>:src/kept.test.ts::<имя>` `` — принят, ANSWER
    в ссылке документов.

    Ловит мутацию: `answer` передаёт сверке профиль `None` (правило артели
    не признаёт ячейку — отказной случай принят); передаёт
    `outcome_bounds=False` (идентификатор компонента не ссылка — отказной
    случай принят).
    """
    assert hasattr(mandate, "coverage_refusals"), "функции ещё нет"
    sandbox = pult
    name, comp = "pweb", "cweb"
    vitest = next(f"{major}.0.0"
                  for major in project_profile.VITEST_VERSION_FLAGS)
    old = config.TARGETS.read_text(encoding="utf-8")
    config.TARGETS.write_text(
        old.rstrip("\n") + "\n"
        + ENTRY_HEAD.format(name=name, base=config.MAIN_BRANCH)
        + VITEST_COMPONENT.format(
            comp=comp, vitest=vitest,
            command=", ".join(project_profile.VITEST_BASE_ARGV)),
        encoding="utf-8")
    make_project_repo(name)
    decision = project_profile.decide(name)
    assert not decision.refusal and decision.profile is not None, decision

    branch = "task/sverka-komponenta"
    task_id = new_task(sandbox, name, "in_dev", branch,
                       {"src/kept.test.ts": "it('тест', () => {})\n",
                        CODE: "X = 1\n"})
    files, read = branch_tree(sandbox, task_id, branch)
    test_name = "блок > тест"

    gone = answer_text([f"{ZONES} {CODE}"], [row(
        CODE, f"`{comp}:src/gone.test.ts::{test_name}`")])
    expected = mandate.coverage_refusals(
        gone, files, read, profile=decision.profile, outcome_bounds=True)
    assert expected, "функция не отказала входу сценария"
    before = docs_state(sandbox, task_id)
    out = assert_unchanged_refusal(sandbox, task_id, gone, before)
    assert COVERAGE_HEADER in out, out
    assert "строка данных 1" in out, out
    assert "файла нет в кодовой ветке задачи" in out, out
    for reason in expected:
        assert reason in out, f"нет причины «{reason}»:\n{out}"

    kept = answer_text([f"{ZONES} {CODE}"], [row(
        CODE, f"`{comp}:src/kept.test.ts::{test_name}`")])
    assert mandate.coverage_refusals(
        kept, files, read, profile=decision.profile,
        outcome_bounds=True) == []
    failed, out = submit(sandbox, task_id, kept)
    assert not failed, out
    assert docs_state(sandbox, task_id)[1] == before[1] + 1, out
