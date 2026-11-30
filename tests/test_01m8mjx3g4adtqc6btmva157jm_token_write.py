"""Отказ записи документов задачи при образце токена: подключение правила к `commit_files` и `commit_change`.

Группа: долгоживущий
Красен до реализации: в `orchestrator.artifact_branch` нет `token_sample_hits`, `TOKEN_SAMPLE_ACTION` и `TOKEN_SAMPLE` — тесты отказа падают на `AttributeError` (а без правила узел записи пишет коммит и сдвигает ссылку), тесты записи как раньше — на `AttributeError` константы действия журнала.

Связка, которую держит файл: «узел записи `artifact_branch.commit_files`/
`commit_change` — объектная база и ссылка `refs/artifacts/<ключ>`
настоящего git — bare-`origin` и набор недосланных (`deferred_sends`/
`send_pending`) — журнал `steps` БД пульта». Песочница —
`origin_real_git` (пульт и клон артели — настоящий git-репозиторий
`root`, bare-`origin` заводит `add_origin()`); второй проект — клон
`tests.sandbox.make_project_repo` со своим bare-`origin`. Ожидаемые
находки считает `token_sample_hits` в самом тесте на том же входе.

Образцы строятся склейкой: префикс — литерал, тело — от `random`; ни один
литерал файла образца целиком не содержит. Содержимое файлов набора,
место образца и вид порождаются при каждом запуске; зерно печатается и
входит в текст провала. Блоб значения проверяется так: `git hash-object`
без `-w` даёт его sha, `git cat-file -e` по нему обязан отказать.

Модули git берутся атрибутом соседнего модуля (`retro.artifact_branch`,
`acceptance.gitcmd`, приём долгоживущего файла задачи
01M5R45M0FQB2WVRHYBRF81JM6): правило файлов `tests/` не пускает их импорт
по имени, а SPEC кладёт тесты подключения в долгоживущий файл — git здесь
только репозиторий песочницы, не история задачи; git запускается
`gitcmd.carpentry`/`gitcmd.in_repo`, не своим `subprocess`.

Провалидирован временным стабом реализации (удалён, не закоммичен): все
методы зелёные; мутация «`write_commit` до отказа» краснит все тесты
отказа.
"""
import os
import random
from pathlib import Path

import pytest

from orchestrator import acceptance, config, retro, store
from tests.sandbox import make_project_repo

artifact_branch = retro.artifact_branch
gitcmd = acceptance.gitcmd

pytestmark = pytest.mark.size("medium")

PREFIXES = ("ghp_", "gho_", "ghu_", "ghs_", "ghr_", "github_pat_", "glpat-",
            "sk-ant-", "sk-proj-")
BODY_CHARS = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
              "0123456789_-")
WORDS = ("документ", "план", "ревью", "строка", "решение", "шаг", "проверка",
         "итог", "задача", "ссылка")
TASK = "01TOKENSAMPLEWRITE0000001"
PROJECT = "tokproj"
EPIC = "01TOKENSAMPLEEPIC00000001"


@pytest.fixture
def rng():
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    generator = random.Random(seed)
    generator.seed_value = seed
    return generator


def clean_text(rng, lines: int) -> str:
    return "".join(
        " ".join(rng.choice(WORDS) for _ in range(rng.randint(2, 6)))
        + f" {rng.randrange(10 ** 6)}\n" for _ in range(lines))


class Scene:
    """Состояние узла записи: ключ ссылки, репозиторий, его `origin`,
    аргумент `target` вызова и ожидаемые id и проект записи журнала."""

    def __init__(self, sb, state: str, rng):
        self.state = state
        conn = store.db()
        if state in ("no_ref", "ref"):
            store.insert_task(conn, TASK, "Задача", "in_dev",
                              f"task/{TASK.lower()}-x", config.DEFAULT_TARGET,
                              25.0)
            sb.add_origin()
            self.key, self.kwargs = TASK, {}
            self.repo = artifact_branch.task_repo(TASK)
            self.origin = Path(sb.bare)
            self.journal_id = TASK
            self.journal_target = config.DEFAULT_TARGET
        else:
            self.repo = make_project_repo(PROJECT)
            self.origin = config.PROJECTS / PROJECT / "origin.git"
            self.kwargs = {"target": PROJECT}
            self.journal_target = PROJECT
            if state == "target":
                self.key = self.journal_id = TASK
            else:
                store.insert_epic(conn, EPIC, PROJECT, "Эпик", "цель", None)
                conn.commit()
                self.key = artifact_branch.epic_ref_key(EPIC)
                self.journal_id = EPIC
        self.ref = artifact_branch.branch_name(self.key)
        if state == "ref":
            artifact_branch.commit_files(
                self.key, {"notes/prior.md": clean_text(rng, 3)},
                "прежняя запись", **self.kwargs)

    def head(self) -> str:
        return gitcmd.branch_head_sha(self.ref, repo=self.repo)

    def origin_head(self) -> str:
        return gitcmd.branch_head_sha(self.ref, repo=self.origin)

    def blob_absent(self, value) -> bool:
        data = value if isinstance(value, bytes) else value.encode("utf-8")
        res = gitcmd.carpentry(self.repo, ["hash-object", "--stdin"],
                               dict(os.environ), input=data, text=False)
        sha = res.stdout.decode().strip()
        return bool(sha) and gitcmd.in_repo(
            self.repo, "cat-file", "-e", sha).returncode != 0

    def committed(self, sha: str, path: str) -> bytes:
        return gitcmd.carpentry(self.repo, ["cat-file", "blob", f"{sha}:{path}"],
                                dict(os.environ), text=False).stdout


def sample_set(rng, form: str):
    """Набор из нескольких файлов, образец — в одном; (набор, образец,
    префикс с первым знаком тела)."""
    prefix = rng.choice(PREFIXES)
    body = "".join(rng.choice(BODY_CHARS) for _ in range(rng.randint(20, 23)))
    sample = prefix + body
    lines = clean_text(rng, rng.randint(2, 6)).splitlines(keepends=True)
    at = rng.randrange(len(lines) + 1)
    lines.insert(at, f"{rng.choice(WORDS)}: {sample} {rng.choice(WORDS)}\n")
    secret = "".join(lines)
    files = {
        "notes/clean.md": clean_text(rng, rng.randint(1, 4)),
        "notes/secret.md": secret.encode("utf-8") if form == "bytes" else secret,
        "notes/data.txt": clean_text(rng, 2).encode("utf-8"),
    }
    order = list(files)
    rng.shuffle(order)
    return {path: files[path] for path in order}, sample, prefix + body[0]


def token_rows() -> list:
    return [tuple(row) for row in store.db().execute(
        "SELECT task_id, target, detail FROM steps WHERE action = ? "
        "ORDER BY id", (artifact_branch.TOKEN_SAMPLE_ACTION,)).fetchall()]


def all_journal_text() -> str:
    return "\n".join(f"{row[0]} {row[1]} {row[2]}" for row in store.db().execute(
        "SELECT task_id, action, detail FROM steps").fetchall())


def call_node(call, area: bool):
    """Вызов узла записи вне области отложенной отправки или внутри неё;
    (результат, число досылок `send_pending` сразу после вызова)."""
    if not area:
        return call(), artifact_branch.send_pending()
    with artifact_branch.deferred_sends():
        result = call()
        return result, artifact_branch.send_pending()


def check_refusal(sc: Scene, files: dict, sample: str, leak: str,
                  before: tuple, pending: int, capfd, note: str) -> None:
    head, origin_head, rows_before = before
    assert sc.head() == head, f"{note}: голова ссылки сдвинута"
    assert sc.origin_head() == origin_head, f"{note}: origin сдвинут"
    assert pending == 0, f"{note}: недосланных {pending}"
    for path, value in files.items():
        assert sc.blob_absent(value), f"{note}: блоб {path} записан"
    hits = artifact_branch.token_sample_hits(files)
    assert hits, f"{note}: правило не нашло образец"
    expected = rows_before + [(sc.journal_id, sc.journal_target,
                               f"{path}:{line}: {kind}")
                              for path, line, kind in hits]
    assert token_rows() == expected, note
    journal = all_journal_text()
    out, err = capfd.readouterr()
    for secret in (sample, leak):
        assert secret not in journal, f"{note}: значение в журнале"
        assert secret not in out and secret not in err, \
            f"{note}: значение в выводе"


@pytest.mark.parametrize("area", [False, True])
@pytest.mark.parametrize("form", ["str", "bytes"])
@pytest.mark.parametrize("state", ["no_ref", "ref", "target", "epic"])
def test_ac4_commit_files_refuses_token_sample(origin_real_git, rng, capfd,
                                               state, form, area):
    """`commit_files` с образцом в наборе не пишет ничего и журналирует находки.

    Сценарий: состояние (а) ссылки задачи нет, (б) ссылка есть и уже в
    `origin`, (в) строки задачи нет, вызов с явным `target` второго
    проекта, (г) ключ ссылки эпика второго проекта с `target` проекта
    эпика; набор из трёх файлов, образец (строкой или байтами UTF-8) — в
    одном; вызов вне области отложенной отправки и внутри неё. Итог:
    пустой sha; голова ссылки и голова в `origin` прежние (в (а) ссылки
    нет); блоба ни одного значения набора нет в объектной базе; досылать
    нечего; записи `TOKEN_SAMPLE_ACTION` — по одной на находку
    `token_sample_hits` в её порядке, под id и проектом состояния; ни
    образца, ни префикса с первым знаком тела — в журнале и выводе.

    Ловит мутацию: проверка стоит после `write_commit` (блобы и коммит
    уже в объектной базе) или после `update-ref` (ссылка сдвинута,
    коммит отправлен в `origin` или попал в недосланные); проверяются
    только строковые значения (байты UTF-8 проходят); журнал пишется под
    ключом `epic-<id>` или под проектом по умолчанию вместо проекта
    `target`/эпика; одна запись на весь набор вместо записи на находку;
    в `detail` попадает значение образца; находка печатается с телом.
    """
    sc = Scene(origin_real_git, state, rng)
    files, sample, leak = sample_set(rng, form)
    note = f"зерно {rng.seed_value}, состояние {state}, {form}, область {area}"
    before = (sc.head(), sc.origin_head(), token_rows())
    if state == "ref":
        assert before[0] and before[1] == before[0], f"{note}: предпосылка"
    else:
        assert before[0] == "", f"{note}: предпосылка — ссылки нет"
    capfd.readouterr()

    sha, pending = call_node(lambda: artifact_branch.commit_files(
        sc.key, files, "запись с образцом", **sc.kwargs), area)

    assert sha == "", f"{note}: {sha!r}"
    check_refusal(sc, files, sample, leak, before, pending, capfd, note)


@pytest.mark.parametrize("area", [False, True])
@pytest.mark.parametrize("form", ["str", "bytes"])
@pytest.mark.parametrize("state", ["no_ref", "ref"])
def test_ac5_commit_change_refuses_with_token_sample_outcome(
        origin_real_git, rng, capfd, state, form, area):
    """`commit_change` с образцом в наборе возвращает `("", TOKEN_SAMPLE)` и не пишет ничего.

    Сценарий: ссылки задачи нет или она есть и уже в `origin`; набор из
    трёх файлов с образцом в одном (строкой или байтами UTF-8); вызов вне
    области отложенной отправки и внутри неё. `TOKEN_SAMPLE` — непустая
    строка, отличная от `UNCHANGED` и `TREE_UNKNOWN`; ссылка, объектная
    база, `origin`, недосланные и журнал — как у `commit_files`.

    Ловит мутацию: отказ правила отдаётся прежним `("", "")` или
    `("", TREE_UNKNOWN)` — вызывающий не отличит его от «git не ответил»;
    `TOKEN_SAMPLE` совпадает с `UNCHANGED`; проверка подключена только к
    `commit_files` (параметром `require_change=False`), а `commit_change`
    пишет коммит и сдвигает ссылку.
    """
    outcome = artifact_branch.TOKEN_SAMPLE
    assert isinstance(outcome, str) and outcome, repr(outcome)
    assert outcome not in (artifact_branch.UNCHANGED,
                           artifact_branch.TREE_UNKNOWN), outcome
    sc = Scene(origin_real_git, state, rng)
    files, sample, leak = sample_set(rng, form)
    note = f"зерно {rng.seed_value}, состояние {state}, {form}, область {area}"
    before = (sc.head(), sc.origin_head(), token_rows())
    capfd.readouterr()

    result, pending = call_node(lambda: artifact_branch.commit_change(
        sc.key, files, "запись с образцом"), area)

    assert result == ("", outcome), f"{note}: {result!r}"
    check_refusal(sc, files, sample, leak, before, pending, capfd, note)


def harmless_set(rng) -> dict:
    """Набор без образцов: каждый префикс с телом короче 20 знаков, чистый
    текст, байты, не декодируемые как UTF-8 (с образцом за `\\xff`)."""
    stops = (" ", ".", "\n", "Ж", ",")
    short = "".join(
        f"{rng.choice(WORDS)} {prefix}"
        + "".join(rng.choice(BODY_CHARS) for _ in range(rng.randint(0, 19)))
        + rng.choice(stops) + "\n" for prefix in PREFIXES)
    sample = rng.choice(PREFIXES) + "".join(
        rng.choice(BODY_CHARS) for _ in range(20))
    files = {
        "notes/kinds.md": short,
        "notes/clean.md": clean_text(rng, rng.randint(1, 4)),
        "notes/raw.bin": b"\xff\xfe" + sample.encode("utf-8") + b"\x80",
    }
    order = list(files)
    rng.shuffle(order)
    return {path: files[path] for path in order}


@pytest.mark.parametrize("via", ["commit_files", "commit_change"])
@pytest.mark.parametrize("state", ["no_ref", "ref"])
def test_ac6_harmless_set_is_written_as_before(origin_real_git, rng, state,
                                               via):
    """Набор без образцов (короткие тела, чистый текст, байты не UTF-8) записывается как раньше.

    Сценарий: ссылки задачи нет или она есть; набор — строки с каждым
    префиксом и телом от 0 до 19 знаков перед знаком вне класса, чистый
    текст и байты с `\\xff`; запись через `commit_files` или
    `commit_change`. Итог: непустой sha (`commit_change` — `(sha, "")`),
    голова ссылки — этот sha, каждый файл в дереве коммита с тем же
    содержимым байт в байт, записи `TOKEN_SAMPLE_ACTION` в журнале нет.

    Ловит мутацию: порог тела ниже 20 знаков — короткие тела дают ложный
    отказ; байты, не декодируемые как UTF-8, декодируются с
    `errors="replace"`/`"ignore"` и образец за `\\xff` останавливает
    запись; на чистом наборе пишется запись журнала о находке.
    """
    sc = Scene(origin_real_git, state, rng)
    files = harmless_set(rng)
    note = f"зерно {rng.seed_value}, состояние {state}, {via}"
    before_rows = token_rows()

    if via == "commit_files":
        sha = artifact_branch.commit_files(sc.key, files, "чистая запись")
    else:
        sha, outcome = artifact_branch.commit_change(sc.key, files,
                                                     "чистая запись")
        assert outcome == "", f"{note}: {outcome!r}"

    assert sha, note
    assert sc.head() == sha, note
    for path, value in files.items():
        data = value if isinstance(value, bytes) else value.encode("utf-8")
        assert sc.committed(sha, path) == data, f"{note}: {path}"
    assert token_rows() == before_rows == [], note
