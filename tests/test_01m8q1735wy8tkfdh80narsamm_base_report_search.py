"""Гейт исходов `full_suite: ci`: отчёт базы записи пульта — у ближайшего предка точки ответвления по первой родительской линии с тем же деревом кода (поверхность `outcome_integrity.base_report_search`) и подключение поиска к гейту на `verifying` и на гейте мержа.

Группа: долгоживущий
Красен до реализации: функции `outcome_integrity.base_report_search` нет — тесты правила (AC-1..AC-5, AC-8) и тест остановки поиска (AC-6) падают на атрибуте, а гейт пульта не ищет отчёт базы у предков точки ответвления — исход «найдено у предка» (AC-6) отказывает «нет отчёта базы»; тесты AC-7 держат прежнее поведение гейта и зелёные с рождения.

Тесты правила зовут поверхность в настоящем временном репозитории git
песочницы (`real_git`: ветка-сирота с пустым индексом — начало истории
задаёт сценарий). Чтение заданий CI подменено реестром
`forge.IMPLEMENTATIONS` под ключом `github` (запись пульта песочницы —
`forge: github`): хостинг сценария `GitHubScenario` ведёт себя как
GitHub — список проверок коммита (`pipeline_status`) отдаёт все попытки
с их заключением, статус (`job_result`) и отчёт (`job_test_report`) —
исполненной попытки с наибольшим номером, `skipped` — только когда
исполненных нет. Сбои сценария: список проверок не прочитан, статус
попытки не прочитан, перезапуск во время чтения (после чтения статуса
появляется новая попытка с большим номером — наибольший номер меняется
между двумя чтениями списка, как видит `_ci_attempt`).

Тесты подключения — гейт в песочнице `tests.merge_outcome_sandbox.
MergeOutcomeSandbox`: запись пульта во временном `targets.yaml` переписана
в компонент `junit-xml` с `full_suite: ci` и `ci_job` (`forge: github`),
запись внешнего проекта — тот же компонент; задачи заводятся сразу в
`verifying` или на `merge_gate` (`direct_task`); гейты зовутся их
публичными точками — `outcome_integrity.verifying_gate` и
`outcome_integrity.merge_gate_escalates` со свежим sha `main` из `origin`
(образец — `tests/test_01m6tt4fkd1jwsjfvj7328k03y_ci_base_gate.py`,
`test_ac8_…`). Настоящая база пульта, настоящие записи проектов, `gh` и
сеть не читаются.

Имена файлов, тестов, заданий и номера попыток — из `random`; зерно
печатается и входит в текст каждого провала.

Провалидировано временным стабом реализации (удалён, не закоммичен):
поиск по первой родительской линии со сверкой дерева кода через
`ci_push_class.is_doc_path`, признак «не исполнялось», предел
`ci.MAIN_LINE_MAX_COMMITS`, подключение к `_judge_ci` для записи пульта без
`ci_base: branch` — все методы файла зелёные.
"""
import random
import re
from types import SimpleNamespace
from unittest import mock

import pytest

from orchestrator import ci, config, forge, project_profile, store, workspace
from orchestrator.advance_gates import outcome_integrity
from scripts import ci_push_class
from tests.fixtures import _sandbox
from tests.merge_outcome_sandbox import MergeOutcomeSandbox
from tests.outcome_gate_sandbox import ENTRY_HEAD, TASKS_DIR, flow, py_source
from tests.sandbox import ARTEL_TEST_PROFILE, make_project_repo

pytestmark = pytest.mark.size("medium")

NO_BASE = "нет отчёта базы"
NO_HEAD = "нет отчёта головы"
TREE_SAME = "дерево кода совпадает"
FOUND_LINE = "отчёт базы: задание {job} коммита {sha} (дерево кода совпадает с {point})"
ESCALATED = "state -> escalated"
FIXED = "sha зафиксирован"
OTHER_JOB = "lint"
LETTERS = "abcdefghijkmnpqrstuvwxyz"
HEX_RUN = re.compile(r"[0-9a-f]{7,40}")
WORD_EDGE = "0-9A-Za-zА-Яа-яЁё"
# Перевод заключения check run в статус задания — как у GitHub.
CONCLUSION_STATUS = {"success": "success", "failure": "failed",
                     "timed_out": "failed", "cancelled": "canceled",
                     "skipped": "skipped"}
CODE_X = "orchestrator/x.py"
SKILL_X = "skills/x.md"
CI_YML = ".github/workflows/ci.yml"


class GitHubScenario:
    """Хостинг сценария под ключом `github`: попытки задания по sha,
    отчёты по номеру попытки, сбои чтения и перезапуск; выбор попытки —
    как у GitHub (исполненная с наибольшим номером, иначе `skipped`)."""

    CI_BY_PIPELINE = False
    ASSIGNEE_BY_NAME = True

    def __init__(self, rng: random.Random):
        self.rng = rng
        self.runs: dict = {}
        self.reports: dict = {}
        self.report_reasons: dict = {}
        self.unread: dict = {}
        self.status_unread: dict = {}
        self.restart: dict = {}
        self.last_id = rng.randrange(10 ** 5, 10 ** 6)
        self.calls: list = []

    def next_id(self) -> int:
        self.last_id += self.rng.randrange(1, 1000)
        return self.last_id

    def add(self, sha: str, name: str, status: str, conclusion,
            report=None, allow_failure: bool = False) -> int:
        number = self.next_id()
        self.runs.setdefault(sha, []).append(
            {"id": number, "name": name, "status": status,
             "conclusion": conclusion, "allow_failure": allow_failure})
        if report is not None:
            self.reports[(sha, number)] = dict(report)
        return number

    def skipped(self, sha: str, job: str) -> int:
        return self.add(sha, job, "completed", "skipped")

    def foreign(self, sha: str) -> int:
        return self.add(sha, OTHER_JOB, "completed", "success")

    def attempt(self, sha: str, job: str):
        mine = [r for r in self.runs.get(sha, []) if r["name"] == job]
        executed = [r for r in mine if r["conclusion"] != "skipped"]
        return max(executed or mine, key=lambda r: r["id"]) if mine else None

    def pipeline_status(self, target, sha):
        self.calls.append(("pipeline_status", sha))
        if sha in self.unread:
            return forge.PipelineStatus(forge.UNKNOWN, self.unread[sha])
        runs = list(self.runs.get(sha, []))
        if not runs:
            return forge.PipelineStatus(forge.NONE,
                                        f"у коммита {sha[:8]} нет check runs")
        jobs = [forge.Job(r["name"], str(r["conclusion"] or r["status"]),
                          id=r["id"], allow_failure=r["allow_failure"])
                for r in runs]
        if any(r["conclusion"] in ("failure", "cancelled", "timed_out")
               for r in runs):
            verdict = forge.RED
        elif any(r["status"] != "completed" for r in runs):
            verdict = forge.RUNNING
        else:
            verdict = forge.GREEN
        return forge.PipelineStatus(verdict, "", jobs)

    def job_result(self, target, sha, job_name):
        self.calls.append(("job_result", sha))
        if sha in self.unread:
            return forge.JobResult(None, self.unread[sha])
        run = self.attempt(sha, job_name)
        if sha in self.restart and self.restart[sha] == job_name:
            # Новая попытка задания появилась после чтения статуса:
            # наибольший номер в списке проверок сменился.
            del self.restart[sha]
            self.skipped(sha, job_name)
        if sha in self.status_unread:
            return forge.JobResult(None, self.status_unread[sha])
        if run is None:
            return forge.JobResult(None, f"задания «{job_name}» нет")
        if run["status"] == "completed":
            return forge.JobResult(CONCLUSION_STATUS[run["conclusion"]], "")
        return forge.JobResult("running", "")

    def job_test_report(self, target, sha, job_name):
        self.calls.append(("job_test_report", sha))
        if sha in self.unread:
            return forge.TestReport(None, self.unread[sha])
        run = self.attempt(sha, job_name)
        if run is None:
            return forge.TestReport(None, f"задания «{job_name}» нет")
        if run["conclusion"] == "skipped":
            return forge.TestReport(None, forge.SUITE_NOT_EXECUTED)
        report = self.reports.get((sha, run["id"]))
        if report is None:
            return forge.TestReport(None, self.report_reasons.get(
                sha, "отчёт не разобран (сценарий)"))
        return forge.TestReport(dict(report), "")

    def __getattr__(self, name):
        if name not in forge.RESULT_TYPES:
            raise AttributeError(name)

        def call(*args):
            return forge.RESULT_TYPES[name](reason=f"{name}: не дано сценарием")
        return call


def names_commit(text: str, sha: str) -> bool:
    """В тексте есть sha коммита полностью или префиксом от 7 знаков."""
    return any(sha.startswith(run) for run in HEX_RUN.findall(text or ""))


def has_number(text: str, value: int) -> bool:
    return re.search(rf"(?<![{WORD_EDGE}]){value}(?![{WORD_EDGE}])",
                     text or "") is not None


# ------------------------------------------------------ правило: стенд


class Line:
    """Первая родительская линия во временном репозитории песочницы:
    ветка-сирота, коммиты сценария, хостинг сценария."""

    def __init__(self, box, hosting: GitHubScenario, seed: int):
        self.box = box
        self.hosting = hosting
        self.seed = seed
        self.rng = hosting.rng
        self.used: set = set()
        self.target = config.DEFAULT_TARGET
        self.job = f"t{self.word()}"
        box.git("checkout", "-q", "--orphan", f"line-{self.word()}")
        box.git("read-tree", "--empty")

    def word(self, size: int = 6) -> str:
        while True:
            text = "".join(self.rng.choice(LETTERS) for _ in range(size))
            if text not in self.used:
                self.used.add(text)
                return text

    def note(self, text: str) -> str:
        return (f"зерно: {self.seed}; {text}\nхостинг: {self.hosting.calls}\n"
                f"линия: {self.box.git('log', '--oneline', '--name-status')}")

    def commit(self, changes: dict | None = None, deletes=(), renames=()) -> str:
        for rel, text in (changes or {}).items():
            path = self.box.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            self.box.git("add", "--", rel)
        for rel in deletes:
            self.box.git("rm", "-q", "--", rel)
        for old, new in renames:
            (self.box.root / new).parent.mkdir(parents=True, exist_ok=True)
            self.box.git("mv", "--", old, new)
        self.box.git("commit", "-q", "-m", f"сценарий {self.word()}")
        return self.box.git("rev-parse", "HEAD").strip()

    def doc(self, kind: str = "docs") -> str:
        """Документный коммит: файл в `docs/`, в каталоге задач, корневой
        `README.md` или файл с кириллическим именем в `docs/`."""
        rel = {"docs": f"docs/{self.word()}.md",
               "tasks": f"{TASKS_DIR}/{self.word().upper()}/{self.word()}.md",
               "readme": "README.md",
               "cyrillic": f"docs/заметка_{self.word()}.md"}[kind]
        return self.commit({rel: f"текст {self.word()}\n"})

    def code(self) -> str:
        return self.commit({f"lib/m{self.word()}.py": f"M = '{self.word()}'\n"})

    def base(self) -> str:
        """Коммит кода, вносящий файлы правок сценария AC-2."""
        return self.commit({CODE_X: "X = 1\n", SKILL_X: "навык\n",
                            CI_YML: "name: ci\n",
                            f"lib/m{self.word()}.py": "M = 0\n"})

    def report(self) -> dict:
        return {f"tests.test_{self.word()}::test_{self.word()}":
                self.rng.choice(["success", "failed", "skipped"])
                for _ in range(self.rng.randrange(2, 6))}

    def good(self, sha: str) -> tuple:
        """Исполненная попытка `success` с годным отчётом: (номер, отчёт)."""
        report = self.report()
        return self.hosting.add(sha, self.job, "completed", "success",
                                report), report

    def search(self, point: str, ancestors: bool = True) -> dict:
        return outcome_integrity.base_report_search(
            str(self.box.root), self.target, point, self.job, ancestors)


@pytest.fixture
def line(real_git):
    """Временный репозиторий песочницы и хостинг сценария под `github`."""
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    hosting = GitHubScenario(random.Random(seed))
    with mock.patch.dict(forge.IMPLEMENTATIONS, {"github": hosting}):
        yield Line(real_git, hosting, seed)


def ac1_line(line) -> SimpleNamespace:
    """Сценарий AC-1: коммит кода R с годным отчётом, над ним документные
    коммиты (`docs/`, каталог задач, корневой `README.md`, кириллическое
    имя) с попытками `skipped`, документный коммит без проверок и с одним
    чужим заданием (порядок случаен); точка — верхний документный с
    попыткой `skipped`."""
    line.base()
    r = line.code()
    rid, report = line.good(r)
    kinds = ["docs", "tasks", "readme", "cyrillic", "none", "foreign"]
    line.rng.shuffle(kinds)
    for kind in kinds:
        sha = line.doc("docs" if kind in ("none", "foreign") else kind)
        if kind == "foreign":
            line.hosting.foreign(sha)
        elif kind != "none":
            line.hosting.skipped(sha, line.job)
    point = line.doc()
    line.hosting.skipped(point, line.job)
    return SimpleNamespace(r=r, rid=rid, report=report, point=point)


def ac2_line(line, change: str, c_report: bool = False) -> SimpleNamespace:
    """Сценарий AC-2: R (годный отчёт, вносит файлы правок), C — правка
    `change` (без проверок либо с годным отчётом), D и точка — документные
    коммиты с попытками `skipped`."""
    r = line.base()
    rid, report = line.good(r)
    if change == "правка orchestrator/x.py":
        c = line.commit({CODE_X: f"X = '{line.word()}'\n"})
    elif change == "правка skills/x.md":
        c = line.commit({SKILL_X: f"навык {line.word()}\n"})
    elif change == "правка .github/workflows/ci.yml":
        c = line.commit({CI_YML: f"name: ci-{line.word()}\n"})
    elif change == "перенос orchestrator/x.py в docs/x.py":
        c = line.commit(renames=[(CODE_X, "docs/x.py")])
    else:
        c = line.commit(deletes=[CODE_X])
    cid, c_outcomes = line.good(c) if c_report else (None, None)
    d = line.doc()
    line.hosting.skipped(d, line.job)
    point = line.doc()
    line.hosting.skipped(point, line.job)
    return SimpleNamespace(r=r, rid=rid, report=report, c=c, cid=cid,
                           c_report=c_outcomes, d=d, point=point)


# ---------------------------------------------------------------- AC-1


def test_ac1_report_of_code_commit_found_over_doc_commits(line):
    """Над коммитом кода R только документные коммиты без исполненного задания — найден отчёт R со строкой требования 7.

    Сценарий: `ac1_line` — над R документные коммиты разных видов (в том
    числе файл с кириллическим именем в `docs/`) с попытками `skipped`,
    коммит без проверок вовсе и коммит только с чужим заданием; точка —
    верхний документный с `skipped`. Вызов при `ancestors=True`: `sha` —
    полный sha R, `outcomes` — исходы отчёта R, `line` — «отчёт базы:
    задание <номер попытки R> коммита <полный sha R> (дерево кода
    совпадает с <полный sha точки>)».

    Ловит мутацию: поиска по предкам нет — `sha` равен `None`; коммит с
    чужим заданием считается исполненным — поиск останавливается на нём,
    `sha` равен `None`; путь с не-ASCII символами сверяется в кавычках
    git — путь не документный, R отвергнут, `sha` равен `None`; в строке
    перепутаны sha точки и R — `line` не равна ожидаемой.
    """
    s = ac1_line(line)
    got = line.search(s.point)
    assert got["sha"] == s.r, line.note(f"исход: {got}")
    assert got["outcomes"] == s.report, line.note(f"исход: {got}")
    assert got["line"] == FOUND_LINE.format(job=s.rid, sha=s.r,
                                            point=s.point), \
        line.note(f"исход: {got}")


# ---------------------------------------------------------------- AC-2


@pytest.mark.parametrize("change, code_path", [
    ("правка orchestrator/x.py", CODE_X),
    ("правка skills/x.md", SKILL_X),
    ("правка .github/workflows/ci.yml", CI_YML),
    ("перенос orchestrator/x.py в docs/x.py", CODE_X),
    ("удаление orchestrator/x.py", CODE_X),
])
def test_ac2_code_change_between_point_and_report_stops_search(line, change,
                                                               code_path):
    """Коммит C без проверок меняет код между точкой и R — отчёт R не берётся, причина называет R и путь кода.

    Сценарий (по случаю): линия сверху вниз — точка и D (документы,
    `skipped`), C (правка кода по случаю, проверок нет), R (годный
    отчёт). Вызов при `ancestors=True`: `sha` равен `None`, `reason`
    начинается с «нет отчёта базы», называет sha R (первый предок с другим
    деревом кода) и путь кода — для переноса и удаления это
    `orchestrator/x.py`.

    Ловит мутацию: берётся первый родитель без сверки дерева кода или
    поиск продолжается за предком с другим деревом — взят отчёт R; любой
    `.md` считается документом — правка `skills/x.md` пропущена, взят R;
    перенос виден только новым путём `docs/x.py` или удалённые пути не
    учитываются — взят R; причина называет не тот коммит — sha R в
    `reason` нет.
    """
    s = ac2_line(line, change)
    got = line.search(s.point)
    assert got["sha"] is None, line.note(f"исход: {got}")
    assert got["reason"].startswith(NO_BASE), line.note(f"исход: {got}")
    assert names_commit(got["reason"], s.r), line.note(f"исход: {got}")
    assert code_path in got["reason"], line.note(f"исход: {got}")


def test_ac2_code_commit_with_report_is_candidate(line):
    """У коммита C, внёсшего код последним, годный отчёт — взят отчёт C.

    Сценарий: линия AC-2 с правкой `orchestrator/x.py` в C, у C —
    исполненная попытка `success` с годным отчётом. Вызов при
    `ancestors=True`: `sha` — полный sha C, `outcomes` — отчёт C, `line` —
    строка требования 7 с номером попытки и полным sha C.

    Ловит мутацию: сверяется дифф отдельного коммита и C (сам меняющий
    код) не считается кандидатом — `sha` равен `None`.
    """
    s = ac2_line(line, "правка orchestrator/x.py", c_report=True)
    got = line.search(s.point)
    assert got["sha"] == s.c, line.note(f"исход: {got}")
    assert got["outcomes"] == s.c_report, line.note(f"исход: {got}")
    assert got["line"] == FOUND_LINE.format(job=s.cid, sha=s.c,
                                            point=s.point), \
        line.note(f"исход: {got}")


# ---------------------------------------------------------------- AC-3


def test_ac3_all_code_rule_from_classifier_stops_ac1_search(line):
    """`scripts.ci_push_class.is_doc_path`, подменённая на «всё — код», на линии AC-1 — отчёт R не найден.

    Сценарий: линия `ac1_line`; на время вызова поверхности функция
    классификатора подменена ответом `False` для любого пути. Итог: `sha`
    равен `None`, `reason` начинается с «нет отчёта базы».

    Ловит мутацию: правило документного пути скопировано в гейт — подмена
    не действует, найден отчёт R.
    """
    s = ac1_line(line)
    with mock.patch.object(ci_push_class, "is_doc_path", lambda path: False):
        got = line.search(s.point)
    assert got["sha"] is None, line.note(f"исход: {got}")
    assert got["reason"].startswith(NO_BASE), line.note(f"исход: {got}")


def test_ac3_all_doc_rule_from_classifier_passes_code_commit(line):
    """`scripts.ci_push_class.is_doc_path`, подменённая на «всё — документ», на линии AC-2 (C правит код, проверок нет) — взят отчёт R.

    Сценарий: линия `ac2_line` с правкой `orchestrator/x.py` в C без
    проверок; на время вызова функция классификатора отвечает `True` для
    любого пути. Итог: `sha` — полный sha R.

    Ловит мутацию: правило документного пути скопировано в гейт — правка
    `orchestrator/x.py` видна кодом, `sha` равен `None`.
    """
    s = ac2_line(line, "правка orchestrator/x.py")
    with mock.patch.object(ci_push_class, "is_doc_path", lambda path: True):
        got = line.search(s.point)
    assert got["sha"] == s.r, line.note(f"исход: {got}")


# ---------------------------------------------------------------- AC-4


def ac4_line(line) -> SimpleNamespace:
    """Линия AC-4 без попыток у A и X: G — коммит кода с годным отчётом,
    над ним документные A, X и точка (`skipped`)."""
    line.base()
    g = line.code()
    line.good(g)
    a = line.doc()
    x = line.doc()
    point = line.doc()
    line.hosting.skipped(point, line.job)
    return SimpleNamespace(g=g, a=a, x=x, point=point)


@pytest.mark.parametrize("case", [
    "у A попытка running", "у A failed с правом падать",
    "у A неразобранный отчёт", "у A попытка canceled",
    "у X список проверок не прочитан", "у X статус попытки не прочитан",
    "у X перезапуск во время чтения",
])
def test_ac4_first_executed_or_unknown_ancestor_ends_search(line, case):
    """Ближайший предок с тем же деревом кода и исполненным заданием — единственный кандидат; неизвестное у документного предка над ним останавливает поиск.

    Сценарий (по случаю): линия `ac4_line` — у глубокого G (тот же код)
    годный отчёт. Случаи у A: исполненная попытка `running`, `failure` с
    правом падать (и отчётом), `success` без разобранного отчёта,
    `cancelled` (статус `canceled`); у X попытка `skipped`. Случаи у X (у A — `skipped`): список проверок не
    прочитан; попытка `skipped`, статус не прочитан; попытка `skipped` и
    перезапуск во время чтения. Итог: `sha` равен `None`, `reason`
    начинается с «нет отчёта базы» и называет sha A (случаи A) или X
    (случаи X); у `canceled` `reason` называет негодный статус.

    Ловит мутацию: поиск идёт мимо негодной попытки или неизвестного —
    взят отчёт G; `canceled` считается «не исполнялось» — взят отчёт G;
    перезапуск считается «не исполнялось» — взят отчёт G.
    """
    s = ac4_line(line)
    hosting, job = line.hosting, line.job
    stop = s.a if case.startswith("у A") else s.x
    if case.startswith("у A"):
        hosting.skipped(s.x, job)
    else:
        hosting.skipped(s.a, job)
    if case == "у A попытка running":
        hosting.add(s.a, job, "in_progress", None)
    elif case == "у A failed с правом падать":
        hosting.add(s.a, job, "completed", "failure", line.report(),
                    allow_failure=True)
    elif case == "у A неразобранный отчёт":
        hosting.add(s.a, job, "completed", "success")
    elif case == "у A попытка canceled":
        hosting.add(s.a, job, "completed", "cancelled")
    elif case == "у X список проверок не прочитан":
        hosting.unread[s.x] = f"check runs не прочитаны ({line.word()})"
    elif case == "у X статус попытки не прочитан":
        hosting.skipped(s.x, job)
        hosting.status_unread[s.x] = f"статус не прочитан ({line.word()})"
    else:
        hosting.skipped(s.x, job)
        hosting.restart[s.x] = job
    got = line.search(s.point)
    assert got["sha"] is None, line.note(f"{case}; исход: {got}")
    assert got["reason"].startswith(NO_BASE), line.note(f"{case}; исход: {got}")
    assert names_commit(got["reason"], stop), line.note(f"{case}; исход: {got}")
    if case == "у A попытка canceled":
        assert "canceled" in got["reason"], line.note(f"{case}; исход: {got}")


def test_ac4_executed_success_with_later_skipped_is_taken(line):
    """У A исполненная попытка `success` с годным отчётом и более поздняя `skipped` — взят отчёт A.

    Сценарий: линия `ac4_line`; у X попытка `skipped`; у A — попытка
    `success` с отчётом, затем попытка `skipped` с большим номером. Итог:
    `sha` — полный sha A, `outcomes` — отчёт исполненной попытки, `line` —
    строка требования 7 с полными sha A и точки (номер попытки не
    проверяется).

    Ловит мутацию: «не исполнялось» решается по последней попытке, а не
    по признаку хостинга, — A пропущен, взят отчёт G.
    """
    s = ac4_line(line)
    line.hosting.skipped(s.x, line.job)
    _number, report = line.good(s.a)
    line.hosting.skipped(s.a, line.job)
    got = line.search(s.point)
    assert got["sha"] == s.a, line.note(f"исход: {got}")
    assert got["outcomes"] == report, line.note(f"исход: {got}")
    pattern = re.escape(FOUND_LINE).replace(re.escape("{job}"), r"\d+")
    pattern = pattern.replace(re.escape("{sha}"), s.a)
    pattern = pattern.replace(re.escape("{point}"), s.point)
    assert re.fullmatch(pattern, got["line"] or ""), line.note(f"исход: {got}")


# ---------------------------------------------------------------- AC-5


@pytest.mark.parametrize("position", ["N", "N+1"])
def test_ac5_limit_counts_point_first(line, position):
    """Предел `ci.MAIN_LINE_MAX_COMMITS` = N, точка — первая: R на позиции N найден, на позиции N+1 — «нет отчёта базы» с пределом N.

    Сценарий (по случаю): N — случайное малое; над R (коммит кода с
    годным отчётом) документные коммиты с попытками `skipped` так, что R
    на позиции N либо N+1 (точка — позиция 1). На время вызова
    `ci.MAIN_LINE_MAX_COMMITS` подменён на N. Итог: позиция N — `sha` R;
    позиция N+1 — `sha` равен `None`, `reason` начинается с «нет отчёта
    базы» и содержит число N.

    Ловит мутацию: предел не применяется или задан своим числом в гейте —
    R на позиции N+1 найден; точка не входит в счёт (ошибка на единицу) —
    R на позиции N+1 найден.
    """
    n = line.rng.randrange(2, 7)
    line.base()
    r = line.code()
    line.good(r)
    above = n - 1 if position == "N" else n
    point = r
    for _ in range(above):
        point = line.doc()
        line.hosting.skipped(point, line.job)
    with mock.patch.object(ci, "MAIN_LINE_MAX_COMMITS", n):
        got = line.search(point)
    if position == "N":
        assert got["sha"] == r, line.note(f"N={n}; исход: {got}")
        return
    assert got["sha"] is None, line.note(f"N={n}; исход: {got}")
    assert got["reason"].startswith(NO_BASE), line.note(f"N={n}; исход: {got}")
    assert has_number(got["reason"], n), line.note(f"N={n}; исход: {got}")


def test_ac5_start_of_history_named(line):
    """Линия короче предела, все коммиты до первого в истории документные без исполненного задания — «нет отчёта базы» с началом истории.

    Сценарий: история ветки-сироты — L документных коммитов с попытками
    `skipped` (точка — верхний); предел `ci.MAIN_LINE_MAX_COMMITS`
    подменён на N > L. Итог: `sha` равен `None`, `reason` начинается с
    «нет отчёта базы» и называет начало истории.

    Ловит мутацию: конец истории не отличён от предела — `reason` называет
    предел, а не начало истории.
    """
    length = line.rng.randrange(2, 5)
    n = length + line.rng.randrange(1, 4)
    point = ""
    for _ in range(length):
        point = line.doc()
        line.hosting.skipped(point, line.job)
    with mock.patch.object(ci, "MAIN_LINE_MAX_COMMITS", n):
        got = line.search(point)
    assert got["sha"] is None, line.note(f"N={n}; исход: {got}")
    assert got["reason"].startswith(NO_BASE), line.note(f"N={n}; исход: {got}")
    assert "начал" in got["reason"] and "истори" in got["reason"], \
        line.note(f"N={n}; исход: {got}")


# ---------------------------------------------------------------- AC-8


@pytest.mark.parametrize("case", [
    "попытка running", "failed с правом падать", "неразобранный отчёт",
    "список проверок не прочитан", "статус попытки не прочитан",
    "перезапуск во время чтения",
])
def test_ac8_point_executed_or_unknown_no_ancestor_search(line, case):
    """У точки ответвления задание исполнялось или его исход неизвестен — поиска по предкам нет, причина — исход точки.

    Сценарий (по случаю): линия — точка (документы), D (документы,
    `skipped`), R (годный отчёт). У точки: исполненная попытка `running`;
    `failure` с правом падать; `success` без разобранного отчёта; список
    проверок не прочитан; попытка `skipped` и статус не прочитан; попытка
    `skipped` и перезапуск во время чтения. Итог при `ancestors=True`:
    `sha` равен `None`, `reason` начинается с «нет отчёта базы», называет
    точку и её исход (метка случая), отчёт R не взят.

    Ловит мутацию: поиск по предкам идёт, хотя у точки задание
    исполнялось или её исход неизвестен, — взят отчёт R.
    """
    line.base()
    r = line.code()
    line.good(r)
    d = line.doc()
    line.hosting.skipped(d, line.job)
    point = line.doc()
    hosting, job = line.hosting, line.job
    if case == "попытка running":
        hosting.add(point, job, "in_progress", None)
        mark = "running"
    elif case == "failed с правом падать":
        hosting.add(point, job, "completed", "failure", line.report(),
                    allow_failure=True)
        mark = "allow_failure"
    elif case == "неразобранный отчёт":
        hosting.add(point, job, "completed", "success")
        mark = f"отчёт сценария {line.word()}"
        hosting.report_reasons[point] = mark
    elif case == "список проверок не прочитан":
        mark = f"check runs не прочитаны ({line.word()})"
        hosting.unread[point] = mark
    elif case == "статус попытки не прочитан":
        hosting.skipped(point, job)
        mark = f"статус не прочитан ({line.word()})"
        hosting.status_unread[point] = mark
    else:
        hosting.skipped(point, job)
        hosting.restart[point] = job
        mark = "перезапущено во время чтения"
    got = line.search(point)
    assert got["sha"] is None, line.note(f"{case}; исход: {got}")
    assert got["reason"].startswith(NO_BASE), line.note(f"{case}; исход: {got}")
    assert names_commit(got["reason"], point), line.note(f"{case}; исход: {got}")
    assert mark in got["reason"], line.note(f"{case}; исход: {got}")


# ------------------------------------------------- подключение: стенд


class PultBox(MergeOutcomeSandbox):
    """Песочница гейта исходов с хостингом сценария под `github` и
    записями пульта и внешнего проекта с компонентом `full_suite: ci`."""

    def setUp(self):
        super().setUp()
        self.hosting = GitHubScenario(self.rng)
        patcher = mock.patch.dict(forge.IMPLEMENTATIONS,
                                  {"github": self.hosting})
        patcher.start()
        self.addCleanup(patcher.stop)

    def component(self, ci_base: bool) -> tuple:
        comp, job = f"c{self.word()}", f"t{self.word()}"
        fields = {"command": flow([str(self.pytest_cmd)]),
                  "report": "junit-xml",
                  "long_lived_dir": "tests",
                  "long_lived_name": "test_<id>_<name>.py",
                  "weakening_scope": flow(["tests/**"]),
                  "mutation_claim_scope": flow(["tests/**"]),
                  "failure_errors": flow(["AssertionError"]),
                  "plank_layout": f".pg{self.word(5)}/<id>",
                  "full_suite": "ci", "ci_job": job}
        if ci_base:
            fields.update(ci_base="branch",
                          ci_base_branch=f"artel-base-{self.word()}")
        block = "    components:\n" + f"      {comp}:\n" + "".join(
            f"        {k}: {v}\n" for k, v in fields.items())
        return comp, job, block

    def project(self, pult: bool, ci_base: bool = False) -> SimpleNamespace:
        """Запись пульта (переписанная запись артели песочницы) или
        внешнего проекта `forge: github` с единственным компонентом."""
        comp, job, block = self.component(ci_base)
        if pult:
            name, clone = config.DEFAULT_TARGET, self.root
            text = config.TARGETS.read_text(encoding="utf-8")
            if ARTEL_TEST_PROFILE not in text:
                raise RuntimeError(self.note("запись артели песочницы иная"))
            config.TARGETS.write_text(text.replace(ARTEL_TEST_PROFILE, block),
                                      encoding="utf-8")
        else:
            name = f"g{self.word()}"
            self.append_entry(ENTRY_HEAD.format(name=name) + block)
            clone = make_project_repo(name)
            self.clones[name] = clone
        rel = f"tests/test_{self.word()}.py"
        names = [self.py_name() for _ in range(3)]
        return SimpleNamespace(name=name, clone=clone, comp=comp, job=job,
                               rel=rel, names=names, kind="junit", layout="")

    def main_commit(self, project, files: dict) -> str:
        """Коммит `files` на `main` проекта, отправленный в его `origin`."""
        clone = str(project.clone)
        for rel, text in files.items():
            path = project.clone / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            self.git("-C", clone, "add", "--", rel)
        self.git("-C", clone, "commit", "-q", "-m", f"сценарий {self.word()}")
        self.git("-C", clone, "push", "-q", "origin",
                 f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
        return self.git("-C", clone, "rev-parse", "HEAD").strip()

    def doc_files(self) -> dict:
        return {f"docs/{self.word()}.md": f"текст {self.word()}\n"}

    def key(self, project, name: str) -> str:
        return f"{project.rel[:-len('.py')].replace('/', '.')}::{name}"

    def green(self, project) -> dict:
        return {self.key(project, n): "success" for n in project.names}

    def cid(self, project, name: str) -> str:
        return project_profile.test_id(project.comp, project.rel, name)

    def good(self, project, sha: str, report: dict | None = None) -> int:
        return self.hosting.add(sha, project.job, "completed", "success",
                                report or self.green(project))

    def found_chain(self, project) -> SimpleNamespace:
        """R (код и тесты компонента, годный отчёт), D и P — документные
        коммиты `main` с попытками `skipped`."""
        r = self.main_commit(project, {
            project.rel: py_source(project.names),
            f"lib/m{self.word()}.py": f"M = '{self.word()}'\n"})
        rid = self.good(project, r)
        d = self.main_commit(project, self.doc_files())
        self.hosting.skipped(d, project.job)
        p = self.main_commit(project, self.doc_files())
        self.hosting.skipped(p, project.job)
        return SimpleNamespace(r=r, rid=rid, d=d, p=p)

    def stopped_chain(self, project) -> SimpleNamespace:
        """Цепочка AC-2: R (годный отчёт), C правит код без проверок, D и
        P — документные коммиты с попытками `skipped`."""
        code = f"lib/m{self.word()}.py"
        r = self.main_commit(project, {project.rel: py_source(project.names),
                                       code: "M = 0\n"})
        rid = self.good(project, r)
        c = self.main_commit(project, {code: f"M = '{self.word()}'\n"})
        d = self.main_commit(project, self.doc_files())
        self.hosting.skipped(d, project.job)
        p = self.main_commit(project, self.doc_files())
        self.hosting.skipped(p, project.job)
        return SimpleNamespace(r=r, rid=rid, c=c, d=d, p=p)

    def gate(self, t, stage: str) -> tuple:
        """Вызов гейта рубежа `stage`: (новые записи журнала, исход) —
        исход `verifying` — `VerifyingVerdict`, мержа — `True`/`False` или
        `SystemExit`."""
        before = len(store.task_steps(self.conn, t.id))
        if stage == "verifying":
            row = store.get_task(self.conn, t.id)
            result = outcome_integrity.verifying_gate(self.conn, t.id, row,
                                                      "verifying")
        else:
            main = self.origin_main(t)
            try:
                result = outcome_integrity.merge_gate_escalates(
                    self.conn, t.id, "merge_gate", lambda: main)
            except SystemExit as exc:
                result = exc
        rows = [dict(r) for r in store.task_steps(self.conn, t.id)[before:]]
        return rows, result

    def artifacts_ref(self, t) -> str:
        return f"refs/artifacts/{t.id}"

    def snapshot(self, t) -> dict:
        clone = str(t.project.clone)
        ref = self.artifacts_ref(t)
        refs = [line for line in self.git(
            "-C", clone, "for-each-ref",
            "--format=%(refname) %(objectname)").splitlines()
            if not line.startswith(ref + " ")]
        return {"refs": refs,
                "HEAD клона": self.git("-C", clone, "rev-parse", "HEAD").strip(),
                "HEAD рабочей копии": self.git("-C", str(t.wt), "rev-parse",
                                               "HEAD").strip(),
                "ссылка документов": self.git("-C", clone, "rev-parse",
                                              ref).strip()}

    def tell(self, rows, result) -> str:
        return self.note(f"исход: {result!r}\nзаписи: "
                         f"{[(r['action'], r['detail']) for r in rows]}\n"
                         f"хостинг: {self.hosting.calls}")


@pytest.fixture
def pult():
    """Стенд PultBox после setUp."""
    yield from _sandbox(PultBox)


def task_at(box, project, stage: str):
    return box.direct_task(project,
                           "verifying" if stage == "verifying" else "merge_gate")


def details(rows: list, action: str) -> list:
    return [r["detail"] or "" for r in rows if r["action"] == action]


# ---------------------------------------------------------------- AC-6


@pytest.mark.parametrize("stage", ["verifying", "merge"])
def test_ac6_red_head_against_ancestor_report_is_broken(pult, stage):
    """Задача пульта, точка — документный коммит над R: тест, зелёный в отчёте R и красный в отчёте головы, — «сломан правкой».

    Сценарий (по рубежу): запись пульта `full_suite: ci`; на `main` R
    (годный зелёный отчёт), над ним D и точка с попытками `skipped`;
    задача сразу на рубеже, у головы исполненная попытка с отчётом, где
    один тест `failed`. `verifying`: задача в `in_dev`, запись отказа
    «сломан правкой» называет этот тест. Гейт мержа: гейт эскалирует,
    запись отказа мержа содержит «сломан правкой» и этот тест.

    Ловит мутацию: поиск подключён только к одной из баз (`_diff_base` или
    `_merge_base_of`) — на другом рубеже «нет отчёта базы», находки
    «сломан правкой» нет.
    """
    project = pult.project(pult=True)
    pult.found_chain(project)
    t = task_at(pult, project, stage)
    name = pult.rng.choice(project.names)
    head = dict(pult.green(project))
    head[pult.key(project, name)] = "failed"
    pult.good(project, pult.head(t), head)
    rows, result = pult.gate(t, stage)
    test_id = pult.cid(project, name)
    if stage == "verifying":
        assert pult.state(t) == "in_dev", pult.tell(rows, result)
        found = details(rows, outcome_integrity.BROKEN_REFUSAL_ACTION)
    else:
        assert result is True, pult.tell(rows, result)
        found = details(rows, outcome_integrity.MERGE_REFUSAL_ACTION)
        assert found and outcome_integrity.BROKEN in found[-1], \
            pult.tell(rows, result)
    assert found and test_id in found[-1], pult.tell(rows, result)


@pytest.mark.parametrize("stage", ["verifying", "merge"])
def test_ac6_green_head_passes_with_ancestor_line(pult, stage):
    """Задача пульта, точка — документный коммит над R, отчёт головы зелёный — гейт пройден, строка требования 7 — в журнале и в записи прохода.

    Сценарий (по рубежу): цепочка как в тесте выше, отчёт головы зелёный.
    Гейт не отказывает (`verifying` — исход без перехода и ожидания,
    задача в `verifying`; мерж — `False`, задача на `merge_gate`); среди
    новых записей журнала — запись «гейт исходов: отчёт базы» с деталью
    «отчёт базы: задание <номер попытки R> коммита <полный sha R> (дерево
    кода совпадает с <полный sha точки>)», и деталь записи прохода гейта
    содержит эту строку.

    Ловит мутацию: строка не входит в запись прохода — деталь прохода без
    неё; поиск подключён только к одной из баз — на другом рубеже гейт не
    пройден.
    """
    project = pult.project(pult=True)
    s = pult.found_chain(project)
    t = task_at(pult, project, stage)
    pult.good(project, pult.head(t))
    rows, result = pult.gate(t, stage)
    expected = FOUND_LINE.format(job=s.rid, sha=s.r, point=s.p)
    if stage == "verifying":
        assert result == outcome_integrity.VerifyingVerdict(False, ""), \
            pult.tell(rows, result)
        assert pult.state(t) == "verifying", pult.tell(rows, result)
    else:
        assert result is False, pult.tell(rows, result)
        assert pult.state(t) == "merge_gate", pult.tell(rows, result)
    assert expected in details(rows, outcome_integrity.BASE_REPORT_ACTION), \
        pult.tell(rows, result)
    passed = details(rows, outcome_integrity.PASSED_ACTION)
    assert passed and expected in passed[-1].splitlines(), \
        pult.tell(rows, result)


@pytest.mark.parametrize("stage", ["verifying", "merge"])
def test_ac6_stopped_search_reason_equals_surface(pult, stage):
    """Задача пульта на цепочке AC-2 (C меняет код над R) — отказ рубежа, деталь которого равна `reason` поверхности с префиксом компонента.

    Сценарий (по рубежу): на `main` R (годный отчёт), C правит код без
    проверок, D и точка — документные с `skipped`; отчёт головы зелёный.
    `verifying`: среди новых записей — `PREPARE_REFUSAL_ACTION`, задача в
    `escalated`. Гейт мержа: `SystemExit`, запись `MERGE_PREPARE_ACTION`,
    задача на `merge_gate`. Деталь записи равна «компонент <имя>: » +
    `reason` вызова `base_report_search(клон, запись, точка, задание,
    True)` на той же цепочке, и та начинается с «нет отчёта базы».

    Ловит мутацию: гейт ищет отчёт базы своим правилом (упрощённым, без
    сверки дерева кода, — взят отчёт R и гейт пройден; или иным — деталь
    отказа не равна `reason` поверхности).
    """
    project = pult.project(pult=True)
    s = pult.stopped_chain(project)
    t = task_at(pult, project, stage)
    pult.good(project, pult.head(t))
    rows, result = pult.gate(t, stage)
    surface = outcome_integrity.base_report_search(
        str(workspace.task_repo(t.id)), project.name, s.p, project.job, True)
    assert surface["reason"].startswith(NO_BASE), pult.tell(rows, result)
    # Префикс компонента ставит гейт записи из нескольких компонентов
    # (`outcome_integrity.py:1642-1643`); запись с одним компонентом
    # судится без него.
    prefix = (f"компонент {project.comp}: "
              if project_profile.is_multi(project.name) else "")
    expected = prefix + surface["reason"]
    if stage == "verifying":
        assert pult.state(t) == "escalated", pult.tell(rows, result)
        found = details(rows, outcome_integrity.PREPARE_REFUSAL_ACTION)
    else:
        assert isinstance(result, SystemExit), pult.tell(rows, result)
        assert pult.state(t) == "merge_gate", pult.tell(rows, result)
        found = details(rows, outcome_integrity.MERGE_PREPARE_ACTION)
    assert found == [expected], pult.tell(rows, result)


# ---------------------------------------------------------------- AC-7


@pytest.mark.parametrize("stage", ["verifying", "merge"])
@pytest.mark.parametrize("case", [
    "внешний проект, ci_base по умолчанию",
    "внешний проект, ci_base: branch",
    "пульт, ci_base: branch",
    "пульт, голова — документный коммит",
])
def test_ac7_no_search_keeps_previous_outcome(pult, case, stage):
    """Поиска по предкам нет — у внешних записей, у пульта с `ci_base: branch` и для головы: прежний исход гейта и ни одного следа сверх него.

    Сценарий (по случаю и рубежу): цепочка `main` — R (годный отчёт), D и
    точка (документы, `skipped`). Голова ветки задачи несёт попытку
    `skipped`: в случаях с отчётом головы — исполненная `success` с
    зелёным отчётом и более поздняя `skipped` (GitHub берёт исполненную);
    в случае «голова — документный коммит» — над коммитом кода с годным
    отчётом документный коммит только с `skipped`. Рубеж — `verifying`
    (`verifying_gate`) или гейт мержа (`merge_gate_escalates`). Исход:
    причина «нет отчёта головы» в последнем случае, иначе «нет отчёта
    базы»; `verifying` — `escalated`, мерж — `SystemExit` и задача на
    `merge_gate`. Сравнение до и после вызова гейта: новые записи журнала —
    ровно прежние (`verifying`: отказ подготовки, «state -> escalated»,
    «sha зафиксирован»; мерж: `MERGE_PREPARE_ACTION`; у `ci_base: branch`
    ещё `BASE_REPORT_ACTION` со строкой `BASE_JOB_LINE` точки); ссылки и
    `HEAD` клона и рабочей копии не изменились; голова ссылки документов —
    неизменна на мерже, на `verifying` — потомок прежней, разница — только
    файл паспорта задачи; в журнале задачи нет записи «дерево кода
    совпадает».

    Ловит мутацию: поиск включён для всех записей или у пульта при
    `ci_base: branch` — взят отчёт R, гейт пройден, запись «дерево кода
    совпадает» есть; поиск применён к голове — взят отчёт коммита под
    головой; поиск пишет в журнал, git или ссылку документов сверх
    прежнего исхода — лишняя запись или изменённая ссылка.
    """
    pult_record = case.startswith("пульт")
    branch_base = "ci_base: branch" in case
    project = pult.project(pult=pult_record, ci_base=branch_base)
    s = pult.found_chain(project)
    t = task_at(pult, project, stage)
    if case == "пульт, голова — документный коммит":
        pult.good(project, pult.head(t))
        rel = f"docs/{pult.word()}.md"
        (t.wt / rel).parent.mkdir(parents=True, exist_ok=True)
        (t.wt / rel).write_text(f"текст {pult.word()}\n", encoding="utf-8")
        pult.git("-C", str(t.wt), "add", "--", rel)
        pult.git("-C", str(t.wt), "commit", "-q", "-m", "документы головы")
        pult.hosting.skipped(pult.head(t), project.job)
        phrase = NO_HEAD
    else:
        pult.good(project, pult.head(t))
        pult.hosting.skipped(pult.head(t), project.job)
        phrase = NO_BASE
    point_attempt = [r["id"] for r in pult.hosting.runs[s.p]][-1]
    before = pult.snapshot(t)
    rows, result = pult.gate(t, stage)
    after = pult.snapshot(t)
    actions = sorted(r["action"] for r in rows)
    extra = [outcome_integrity.BASE_REPORT_ACTION] if branch_base else []
    if stage == "verifying":
        expected = [outcome_integrity.PREPARE_REFUSAL_ACTION, ESCALATED, FIXED]
        refusal = details(rows, outcome_integrity.PREPARE_REFUSAL_ACTION)
        assert pult.state(t) == "escalated", pult.tell(rows, result)
    else:
        expected = [outcome_integrity.MERGE_PREPARE_ACTION]
        refusal = details(rows, outcome_integrity.MERGE_PREPARE_ACTION)
        assert isinstance(result, SystemExit), pult.tell(rows, result)
        assert pult.state(t) == "merge_gate", pult.tell(rows, result)
    assert actions == sorted(expected + extra), pult.tell(rows, result)
    assert refusal and phrase in refusal[-1], pult.tell(rows, result)
    if branch_base:
        assert details(rows, outcome_integrity.BASE_REPORT_ACTION) == [
            outcome_integrity.BASE_JOB_LINE.format(
                job=point_attempt, sha=s.p, status="skipped")], \
            pult.tell(rows, result)
    for key in ("refs", "HEAD клона", "HEAD рабочей копии"):
        assert after[key] == before[key], pult.tell(rows, result) + f"\n{key}"
    old, new = before["ссылка документов"], after["ссылка документов"]
    if stage == "verifying":
        clone = str(t.project.clone)
        pult.git("-C", clone, "merge-base", "--is-ancestor", old, new)
        changed = pult.git("-C", clone, "diff", "--name-only", old,
                           new).split()
        assert changed == [f"{TASKS_DIR}/{t.id}/PASSPORT.md"], \
            pult.tell(rows, result) + f"\nссылка документов: {changed}"
    else:
        assert new == old, pult.tell(rows, result)
    journal = [r["detail"] or "" for r in store.task_steps(pult.conn, t.id)]
    assert not [d for d in journal if TREE_SAME in d], pult.tell(rows, result)
