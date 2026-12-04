"""Команда `operator-commit` целиком на настоящем git: сверка свежести,
временная рабочая копия, гейт полного набора, повторные сверки окна мержа и
канарейки, повтор push, журнал (AC-9–AC-20).

Группа: разовый

Красен до реализации: команды operator-commit ещё нет — первая проверка каждого теста `hasattr(notes, "cmd_operator_commit")` падает провалом утверждения.

Стенд общий (раздел «Критерии приёмки» SPEC): песочница `real_git` — пути
`config` (корень, каталог проектов, `config.DB`) под её временным каталогом;
bare origin стенда с зелёным набором `tests/`, защищёнными файлами и хуком
`pre-push`; клон артели — `clone_artel_from_origin` от этого origin, с
`core.hooksPath` на `scripts/git-hooks`; каталог `--from` — отдельный клон
origin с незакоммиченной правкой. Перед первым вызовом команды стенд
утверждает, что `notes._work_dir()` и `config.DB` лежат под временным
каталогом песочницы: ни один тест не трогает настоящий origin, клон пульта
или БД главной копии.

Ловит мутацию стенда: стенд без подмены путей — fetch и push с маркером
пульта в настоящий origin main (утверждение о путях падает до команды).
"""
import contextlib
import io
import os
import subprocess
from pathlib import Path

import pytest

from orchestrator import acceptance, canary, config, notes, store
from tests.sandbox import clone_artel_from_origin, declare_target, init_bare_origin

GIT_TIMEOUT = 120

REASON = "правка по решению Оператора"
CI = ".github/workflows/ci.yml"
INVARIANTS = "tests/test_invariants.py"
LIMITS = "orchestrator/config.py"

# Хук `pre-push` стенда — та же логика, что `scripts/git-hooks/pre-push`
# пульта: push в main проходит только с маркером пульта `ARTEL_PULT_GIT=1`.
PRE_PUSH = """#!/bin/sh
if [ "${ARTEL_PULT_GIT:-}" = "1" ]; then
    exit 0
fi
while read -r local_ref local_sha remote_ref remote_sha; do
    if [ "$remote_ref" = "refs/heads/main" ]; then
        echo "pre-push: push в main только командой пульта" >&2
        exit 1
    fi
done
exit 0
"""

BASE_FILES = {
    "tests/test_green.py": "def test_green():\n    assert True\n",
    INVARIANTS: "def test_invariant():\n    assert 1 + 1 == 2\n",
    CI: "name: ci\n",
    LIMITS: "A = 1\nLIMIT = 10\n",
    "CLAUDE.md": "# правила\n",
    "templates/PLAN.md": "# план\n",
    "scripts/git-hooks/pre-push": PRE_PUSH,
}

GREEN_OUTPUT = "1 passed in 0.01s"


# ------------------------------------------------------------- git-помощники

def run_git(cwd, *args, env=None, check=True) -> subprocess.CompletedProcess:
    res = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True,
                         text=True, timeout=GIT_TIMEOUT, env=env,
                         start_new_session=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {res.stderr}")
    return res


class Stand:
    """Стенд одного теста: главная копия, bare origin, клон артели."""

    def __init__(self, box, origin: Path, clone: Path, tmp: Path):
        self.box = box
        self.origin = origin
        self.clone = clone
        self.tmp = tmp
        self.counter = 0

    def scratch(self, name: str) -> Path:
        self.counter += 1
        return self.tmp / f"{name}-{self.counter}"

    def origin_head(self) -> str:
        return run_git(self.origin, "rev-parse",
                       config.MAIN_BRANCH).stdout.strip()

    def origin_count(self) -> int:
        return int(run_git(self.origin, "rev-list", "--count",
                           config.MAIN_BRANCH).stdout.strip())

    def origin_subject(self, rev: str) -> str:
        return run_git(self.origin, "log", "-1", "--format=%s",
                       rev).stdout.strip()

    def origin_bytes(self, rev: str, rel: str) -> bytes | None:
        res = subprocess.run(["git", "-C", str(self.origin), "show",
                              f"{rev}:{rel}"], capture_output=True,
                             timeout=GIT_TIMEOUT, start_new_session=True)
        return res.stdout if res.returncode == 0 else None

    def commit_paths(self, rev: str) -> set[str]:
        out = run_git(self.origin, "diff-tree", "--no-commit-id",
                      "--name-only", "-r", rev).stdout
        return {line for line in out.splitlines() if line}

    def clone_worktrees(self) -> str:
        return run_git(self.clone, "worktree", "list", "--porcelain").stdout

    def main_copy(self) -> tuple:
        root = self.box.root
        return (run_git(root, "rev-parse", "HEAD").stdout,
                run_git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout,
                run_git(root, "branch", "--list").stdout,
                run_git(root, "status", "--porcelain").stdout,
                run_git(root, "worktree", "list", "--porcelain").stdout)

    def make_from(self, edits: dict, name: str = "from") -> Path:
        """Клон origin с незакоммиченной правкой `edits` (путь → текст или
        байты)."""
        path = self.scratch(name)
        run_git(self.tmp, "clone", "-q", str(self.origin), str(path))
        run_git(path, "config", "user.email", "operator@example.invalid")
        run_git(path, "config", "user.name", "operator")
        for rel, content in edits.items():
            target = path / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                target.write_bytes(content)
            else:
                target.write_bytes(content.encode("utf-8"))
        return path

    def push_foreign(self, rel: str, text: str, message: str) -> str:
        """Посторонний коммит в origin из отдельного клона, без хука."""
        path = self.scratch("foreign")
        run_git(self.tmp, "clone", "-q", str(self.origin), str(path))
        run_git(path, "config", "user.email", "foreign@example.invalid")
        run_git(path, "config", "user.name", "foreign")
        target = path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        run_git(path, "add", "-A")
        run_git(path, "commit", "-q", "-m", message)
        run_git(path, "push", "-q", "origin",
                f"HEAD:{config.MAIN_BRANCH}")
        return run_git(path, "rev-parse", "HEAD").stdout.strip()

    def assert_isolated(self) -> None:
        """Клон и БД команды — под временным каталогом песочницы."""
        root = str(self.box.root)
        assert str(Path(notes._work_dir()).resolve()).startswith(root), \
            notes._work_dir()
        assert str(Path(config.DB).resolve()).startswith(root), config.DB


@pytest.fixture
def stand(real_git, monkeypatch, tmp_path):
    """Стенд AC-9–AC-20: bare origin с зелёным `tests/`, защищёнными
    файлами, ссылкой `AGENTS.md` → `CLAUDE.md` и хуком; клон артели от него
    с `core.hooksPath`; окружение без признака роли."""
    monkeypatch.setenv(config.ARTEL_ROLE_ENV, "")
    origin = tmp_path / "origin.git"
    init_bare_origin(origin, real_git.git)
    real_git.git("remote", "add", "origin", str(origin))
    for rel, text in BASE_FILES.items():
        target = real_git.root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    (real_git.root / "scripts/git-hooks/pre-push").chmod(0o755)
    os.symlink("CLAUDE.md", real_git.root / "AGENTS.md")
    real_git.git("add", "-A")
    real_git.git("commit", "-q", "-m", "стенд operator-commit")
    real_git.git("push", "-q", "origin",
                 f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
    clone = clone_artel_from_origin(origin)
    run_git(clone, "config", "core.hooksPath", "scripts/git-hooks")
    return Stand(real_git, origin, clone, tmp_path)


def suite_spy(monkeypatch, action=None, green: bool = True,
              real: bool = False) -> list:
    """Подмена `acceptance.run_full_suite`: записывает корень прогона,
    зовёт `action(номер вызова)`; `real` — после записи гонит настоящий
    прогон."""
    calls = []
    original = acceptance.run_full_suite

    def spy(root, *args, **kwargs):
        calls.append(Path(root))
        if action is not None:
            action(len(calls))
        if real:
            return original(root, *args, **kwargs)
        return green, GREEN_OUTPUT

    monkeypatch.setattr(acceptance, "run_full_suite", spy)
    return calls


def run_command(stand: Stand, argv: list) -> tuple[str, str | None]:
    """(вывод, текст отказа либо `None` — команда завершилась без выхода)."""
    stand.assert_isolated()
    buf = io.StringIO()
    exit_text = None
    with contextlib.redirect_stdout(buf):
        try:
            notes.cmd_operator_commit(argv)
        except SystemExit as exc:
            exit_text = "" if exc.code is None else str(exc.code)
    return buf.getvalue(), exit_text


def argv_for(source: Path, *paths: str, message: str = REASON,
             during_canary: str | None = None) -> list:
    argv = ["--from", str(source), "--message", message]
    if during_canary is not None:
        argv += ["--during-canary", during_canary]
    return argv + list(paths)


def journal_details(action: str) -> list:
    rows = store.db().execute(
        "SELECT detail FROM steps WHERE action = ? ORDER BY id",
        (action,)).fetchall()
    return [row[0] for row in rows]


def require_command() -> None:
    assert hasattr(notes, "cmd_operator_commit"), \
        "команды operator-commit ещё нет"


# ------------------------------------------------------------------ AC-9

def test_ac9_two_paths_one_commit_journal_output_and_untouched_copies(
        stand, monkeypatch):
    """Два защищённых пути уходят в origin одним коммитом с журналом и выводом.

    Стенд: хук клона отказывает push в main без маркера (проверено до
    команды). `--from` правит «.github/workflows/ci.yml» и
    «tests/test_invariants.py»; набор `tests/` гоняется настоящим прогоном
    (шпион только записывает корень и зовёт настоящую функцию). После
    команды: в origin ровно один новый коммит с ровно этими путями и
    содержимым `--from`, тема «оператор: <основание>»; запись журнала
    `OPERATOR_COMMIT_JOURNAL_ACTION` с sha, путями и основанием; строка
    вывода с путями в порядке командной строки и sha вершины origin;
    главная копия, список рабочих копий клона и его дерево — прежние;
    каталог прогона снят.

    Ловит мутацию: коммит на каждый путь — в origin два коммита; push без
    маркера — хук отказывает, origin без изменений; в коммит попал
    посторонний файл временной копии — набор путей коммита шире; отправка
    без журнала — записи нет; временная копия не снята — список рабочих
    копий клона длиннее; строка вывода несёт sha до push или не печатается.
    """
    require_command()
    assert hasattr(notes, "OPERATOR_COMMIT_JOURNAL_ACTION"), \
        "константы журнала ещё нет"
    # Хук стенда в силе: push в main без маркера пульта отказан.
    env = {k: v for k, v in os.environ.items() if k != "ARTEL_PULT_GIT"}
    probe = run_git(stand.clone, "commit-tree", "HEAD^{tree}", "-p", "HEAD",
                    "-m", "проба хука").stdout.strip()
    pushed = run_git(stand.clone, "push", "-q", "origin",
                     f"{probe}:refs/heads/{config.MAIN_BRANCH}", env=env,
                     check=False)
    assert pushed.returncode != 0, "хук стенда не отказал push без маркера"
    ci_text = "name: ci\non: [push]\n"
    inv_text = "def test_invariant():\n    assert 2 + 2 == 4\n"
    source = stand.make_from({CI: ci_text, INVARIANTS: inv_text})
    before_count = stand.origin_count()
    main_before = stand.main_copy()
    worktrees_before = stand.clone_worktrees()
    runs = suite_spy(monkeypatch, real=True)
    out, exit_text = run_command(stand, argv_for(source, CI, INVARIANTS))
    assert exit_text is None, (exit_text, out)
    sha = stand.origin_head()
    assert stand.origin_count() == before_count + 1
    assert stand.commit_paths(sha) == {CI, INVARIANTS}
    assert stand.origin_bytes(sha, CI) == ci_text.encode("utf-8")
    assert stand.origin_bytes(sha, INVARIANTS) == inv_text.encode("utf-8")
    assert stand.origin_subject(sha) == f"оператор: {REASON}"
    details = journal_details(notes.OPERATOR_COMMIT_JOURNAL_ACTION)
    assert len(details) == 1, details
    for part in (sha, CI, INVARIANTS, REASON):
        assert part in details[0], (part, details)
    assert f"{CI}, {INVARIANTS} закоммичены в origin/main: {sha}" in out, out
    assert stand.main_copy() == main_before
    assert stand.clone_worktrees() == worktrees_before
    assert run_git(stand.clone, "status", "--porcelain").stdout == ""
    assert runs, "набор не гонялся"
    assert all(not root.exists() for root in runs), runs


# ------------------------------------------------------------------ AC-10

def test_ac10_second_path_changed_in_origin_after_from_refuses(stand, monkeypatch):
    """Второй путь изменён в origin после сборки `--from` — отказ до прогона.

    После клона `--from` в origin другим коммитом меняется
    «tests/test_invariants.py» — второй путь командной строки. Ожидается
    отказ, называющий путь и «файл изменился в origin после сборки записи»;
    origin и журнал без изменений; прогон не начат.

    Ловит мутацию: сверка идёт с origin клона до fetch вместо базы `--from`
    (клон знает старую вершину, и правка затирает чужую); сверяется только
    первый путь — коммит уходит, origin меняется.
    """
    require_command()
    source = stand.make_from({CI: "name: ci\non: [push]\n",
                              INVARIANTS: "def test_invariant():\n    pass\n"})
    stand.push_foreign(INVARIANTS,
                       "def test_invariant():\n    assert 3 == 3\n",
                       "чужая правка инвариантов")
    head_before = stand.origin_head()
    journal_before = store.db().execute(
        "SELECT COUNT(*) FROM steps").fetchone()[0]
    runs = suite_spy(monkeypatch)
    _out, exit_text = run_command(stand, argv_for(source, CI, INVARIANTS))
    assert exit_text, "отказа нет"
    assert INVARIANTS in exit_text, exit_text
    assert "файл изменился в origin после сборки записи" in exit_text, exit_text
    assert stand.origin_head() == head_before
    assert store.db().execute(
        "SELECT COUNT(*) FROM steps").fetchone()[0] == journal_before
    assert runs == []


# ------------------------------------------------------------------ AC-11

def test_ac11_red_suite_refuses_with_digest_and_removes_temp_copy(
        stand, monkeypatch):
    """Правка делает набор `tests/` красным — отказ с выжимкой, origin прежний.

    `--from` правит защищённый тест так, что он падает; прогон настоящий.
    Ожидается отказ, в тексте которого выжимка прогона называет упавший
    тест; origin без изменений; каталог прогона снят, список рабочих копий
    клона прежний.

    Ловит мутацию: гейт стоит только на путях конфигурации (как у
    doc-commit) — прогона нет, красная правка уходит в origin; отправка при
    красном наборе — origin меняется.
    """
    require_command()
    source = stand.make_from(
        {INVARIANTS: "def test_invariant():\n    assert 1 + 1 == 3\n"})
    head_before = stand.origin_head()
    worktrees_before = stand.clone_worktrees()
    runs = suite_spy(monkeypatch, real=True)
    _out, exit_text = run_command(stand, argv_for(source, INVARIANTS))
    assert exit_text, "отказа нет"
    assert "test_invariant" in exit_text, exit_text
    assert stand.origin_head() == head_before
    assert runs, "набор не гонялся"
    assert all(not root.exists() for root in runs), runs
    assert stand.clone_worktrees() == worktrees_before


# ------------------------------------------------------------------ AC-12

def test_ac12_limit_file_with_new_function_refused_before_suite(stand,
                                                               monkeypatch):
    """Файл пределов с добавленной функцией — отказ до прогона набора.

    Ловит мутацию: файл пределов принимается без сверки правки
    (требование 3 не вызвано) — прогон начат и коммит уходит в origin.
    """
    require_command()
    source = stand.make_from(
        {LIMITS: "A = 1\nLIMIT = 10\ndef f():\n    return 0\n"})
    head_before = stand.origin_head()
    runs = suite_spy(monkeypatch)
    _out, exit_text = run_command(stand, argv_for(source, LIMITS))
    assert exit_text, "отказа нет"
    assert runs == []
    assert stand.origin_head() == head_before


def test_ac12_limit_raise_with_comment_is_committed(stand, monkeypatch):
    """Подъём одной числовой константы с комментарием уходит в origin.

    Ловит мутацию: файл пределов отказан целиком (любая правка — отказ) —
    коммита нет; правка сверяется с деревом не того коммита — отказ.
    """
    require_command()
    text = "A = 1\n# подъём для проверки\nLIMIT = 20  # вернуть\n"
    source = stand.make_from({LIMITS: text})
    before_count = stand.origin_count()
    suite_spy(monkeypatch)
    out, exit_text = run_command(stand, argv_for(source, LIMITS))
    assert exit_text is None, (exit_text, out)
    assert stand.origin_count() == before_count + 1
    assert stand.origin_bytes(stand.origin_head(), LIMITS) == text.encode("utf-8")


# ------------------------------------------------------------------ AC-13

def test_ac13_shared_clone_checkout_during_suite_does_not_lose_edit(
        stand, monkeypatch):
    """Checkout общего дерева клона во время прогона не теряет правку.

    Шпион прогона приводит общее дерево клона к origin принудительным
    checkout (как `note`) и возвращает зелёный итог. В origin уходит
    содержимое `--from`.

    Ловит мутацию: запись и прогон идут в общем дереве клона — checkout
    снимает записанную правку, и в origin уходит не содержимое `--from`
    (либо коммитить нечего).
    """
    require_command()
    ci_text = "name: ci\non: [pull_request]\n"
    source = stand.make_from({CI: ci_text})

    def checkout_shared(_n):
        run_git(stand.clone, "fetch", "-q", "origin", config.MAIN_BRANCH)
        run_git(stand.clone, "checkout", "-q", "-f", "-B",
                config.MAIN_BRANCH, "FETCH_HEAD")

    suite_spy(monkeypatch, action=checkout_shared)
    out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text is None, (exit_text, out)
    assert stand.origin_bytes(stand.origin_head(), CI) == ci_text.encode("utf-8")


# ------------------------------------------------------------------ AC-14

def test_ac14_merge_gate_opened_during_suite_refuses(stand, monkeypatch):
    """Задача артели вошла в `merge_gate` во время прогона — отказ.

    Шпион прогона заводит задачу артели в `merge_gate` и возвращает
    зелёный итог. Ожидается отказ, называющий задачу; origin без
    изменений.

    Ловит мутацию: окно мержа сверяется только до прогона — коммит уходит.
    """
    require_command()
    source = stand.make_from({CI: "name: ci\non: [push]\n"})
    head_before = stand.origin_head()

    def open_merge_gate(_n):
        store.insert_task(store.db(), "T-MERGE14", "окно мержа", "merge_gate",
                          "task/t-merge14", config.DEFAULT_TARGET, 10.0)

    suite_spy(monkeypatch, action=open_merge_gate)
    _out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text, "отказа нет"
    assert "T-MERGE14" in exit_text, exit_text
    assert stand.origin_head() == head_before


# ------------------------------------------------------------------ AC-15

CANARY_NOTE = "идёт канарейка R15 на 1234567"


def canary_state(monkeypatch, note: str | None) -> dict:
    state = {"note": note}
    monkeypatch.setattr(canary, "live_run_note",
                        lambda *args, **kwargs: state["note"])
    return state


def test_ac15_canary_alive_during_suite_without_flag_refuses(stand, monkeypatch):
    """Канарейка ожила во время прогона, флага нет — отказ после прогона.

    Ловит мутацию: канарейка сверяется только до прогона — коммит уходит в
    origin.
    """
    require_command()
    source = stand.make_from({CI: "name: ci\non: [push]\n"})
    head_before = stand.origin_head()
    state = canary_state(monkeypatch, None)
    runs = suite_spy(monkeypatch,
                     action=lambda _n: state.update(note=CANARY_NOTE))
    _out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text, "отказа нет"
    assert runs, "отказ до прогона, а канарейка до прогона не шла"
    assert stand.origin_head() == head_before


def test_ac15_canary_alive_during_suite_with_reason_journals_once(stand,
                                                                 monkeypatch):
    """Канарейка ожила во время прогона, основание есть — одна запись журнала.

    Ловит мутацию: журнал пишется на каждой проверке — записей больше
    одной; повторная проверка после прогона не пишет журнал — записей ноль.
    """
    require_command()
    source = stand.make_from({CI: "name: ci\non: [push]\n"})
    before_count = stand.origin_count()
    state = canary_state(monkeypatch, None)
    suite_spy(monkeypatch, action=lambda _n: state.update(note=CANARY_NOTE))
    out, exit_text = run_command(stand, argv_for(source, CI,
                                                 during_canary="основание"))
    assert exit_text is None, (exit_text, out)
    assert stand.origin_count() == before_count + 1
    assert len(journal_details(canary.DURING_CANARY_ACTION)) == 1


def test_ac15_canary_alive_from_start_with_reason_journals_once(stand,
                                                               monkeypatch):
    """Канарейка живая с самого начала, основание есть — одна запись журнала.

    Ловит мутацию: журнал пишется на каждой проверке (до и после прогона) —
    записей две.
    """
    require_command()
    source = stand.make_from({CI: "name: ci\non: [push]\n"})
    before_count = stand.origin_count()
    canary_state(monkeypatch, CANARY_NOTE)
    suite_spy(monkeypatch)
    out, exit_text = run_command(stand, argv_for(source, CI,
                                                 during_canary="основание"))
    assert exit_text is None, (exit_text, out)
    assert stand.origin_count() == before_count + 1
    assert len(journal_details(canary.DURING_CANARY_ACTION)) == 1


# ------------------------------------------------------------------ AC-16

def test_ac16_symlink_path_refused_and_target_untouched(stand, monkeypatch):
    """Путь-ссылка «AGENTS.md» → «CLAUDE.md» отказан, «CLAUDE.md» в origin прежний.

    Ловит мутацию: запись идёт сквозь ссылку в другой защищённый файл —
    в origin меняется «CLAUDE.md».
    """
    require_command()
    claude_before = stand.origin_bytes(config.MAIN_BRANCH, "CLAUDE.md")
    source = stand.make_from({"AGENTS.md": "# подменённые правила\n"})
    head_before = stand.origin_head()
    suite_spy(monkeypatch)
    _out, exit_text = run_command(stand, argv_for(source, "AGENTS.md"))
    assert exit_text, "отказа нет"
    assert "AGENTS.md" in exit_text, exit_text
    assert stand.origin_head() == head_before
    assert stand.origin_bytes(config.MAIN_BRANCH, "CLAUDE.md") == claude_before


def test_ac16_path_under_symlinked_directory_refused(stand, monkeypatch):
    """Путь под каталогом-ссылкой «templates» отказан, origin прежний.

    В origin каталог «templates» заменён ссылкой на «tpl_real»; `--from`
    правит «templates/PLAN.md» (то есть «tpl_real/PLAN.md»).

    Ловит мутацию: проверяется ссылкой только сам путь, не его каталоги —
    запись идёт сквозь ссылку, в origin меняется «tpl_real/PLAN.md».
    """
    require_command()
    path = stand.scratch("relink")
    run_git(stand.tmp, "clone", "-q", str(stand.origin), str(path))
    run_git(path, "config", "user.email", "foreign@example.invalid")
    run_git(path, "config", "user.name", "foreign")
    run_git(path, "rm", "-r", "-q", "templates")
    (path / "tpl_real").mkdir()
    (path / "tpl_real" / "PLAN.md").write_text("# план\n", encoding="utf-8")
    os.symlink("tpl_real", path / "templates")
    run_git(path, "add", "-A")
    run_git(path, "commit", "-q", "-m", "templates — ссылка")
    run_git(path, "push", "-q", "origin", f"HEAD:{config.MAIN_BRANCH}")
    real_before = stand.origin_bytes(config.MAIN_BRANCH, "tpl_real/PLAN.md")
    source = stand.make_from({})
    (source / "templates" / "PLAN.md").write_text("# подменённый план\n",
                                                  encoding="utf-8")
    head_before = stand.origin_head()
    suite_spy(monkeypatch)
    _out, exit_text = run_command(stand, argv_for(source, "templates/PLAN.md"))
    assert exit_text, "отказа нет"
    assert "templates/PLAN.md" in exit_text, exit_text
    assert stand.origin_head() == head_before
    assert stand.origin_bytes(config.MAIN_BRANCH,
                              "tpl_real/PLAN.md") == real_before


# ------------------------------------------------------------------ AC-17

def test_ac17_locally_committed_edit_refused(stand, monkeypatch):
    """Правка закоммичена в `--from` локально — отказ, origin прежний.

    Ловит мутацию: база берётся из локального коммита, который origin не
    знает — сверка базы проходит, и коммит уходит в origin.
    """
    require_command()
    source = stand.make_from({CI: "name: ci\non: [push]\n"})
    run_git(source, "commit", "-q", "-a", "-m", "локальный коммит")
    head_before = stand.origin_head()
    suite_spy(monkeypatch)
    _out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text, "отказа нет"
    assert "правка должна быть незакоммиченной" in exit_text, exit_text
    assert stand.origin_head() == head_before


def test_ac17_subdirectory_of_worktree_refused(stand, monkeypatch):
    """`--from` — подкаталог «.github» клона origin — отказ «не рабочее дерево git».

    В подкаталоге лежит файл по пути команды («.github/.github/…»), так что
    разбор проходит и отказ выносит именно сверка рабочего дерева.

    Ловит мутацию: подкаталог рабочего дерева принят как `--from` — база
    берётся от другого файла, коммит уходит в origin.
    """
    require_command()
    clone = stand.make_from({})
    source = clone / ".github"
    nested = source / CI
    nested.parent.mkdir(parents=True, exist_ok=True)
    nested.write_text("name: ci\non: [push]\n", encoding="utf-8")
    head_before = stand.origin_head()
    suite_spy(monkeypatch)
    _out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text, "отказа нет"
    assert "не рабочее дерево git" in exit_text, exit_text
    assert stand.origin_head() == head_before


# ------------------------------------------------------------------ AC-18

def test_ac18_external_project_task_and_holder_do_not_close_command(
        stand, monkeypatch):
    """Задача внешнего проекта в `merge_gate` и её живой держатель мьютекса команду не закрывают.

    Ловит мутацию: задача внешнего проекта закрывает команду (в
    `merge_gate` или как задача держателя мьютекса) — отказ, коммита нет.
    """
    require_command()
    import socket
    external = "extproj"
    declare_target(external)
    conn = store.db()
    store.insert_task(conn, "T-EXTGATE", "внешняя", "merge_gate",
                      "task/t-extgate", external, 10.0)
    store.insert_task(conn, "T-EXTLOCK", "внешняя", "in_dev",
                      "task/t-extlock", external, 10.0)
    store.set_merge_lock(conn, "T-EXTLOCK", "s-ext", os.getpid(),
                         socket.gethostname(), store.now())
    source = stand.make_from({CI: "name: ci\non: [push]\n"})
    before_count = stand.origin_count()
    suite_spy(monkeypatch)
    out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text is None, (exit_text, out)
    assert stand.origin_count() == before_count + 1
    assert stand.origin_subject(config.MAIN_BRANCH) == f"оператор: {REASON}"


# ------------------------------------------------------------------ AC-19

def test_ac19_new_protected_file_is_committed(stand, monkeypatch):
    """Новый защищённый файл, которого нет ни в origin, ни в `HEAD` `--from`, уходит в origin.

    Ловит мутацию: база нового файла — текст `ABSENT_BLOB_TEXT`, а не
    `None` — ложный отказ «файл изменился в origin», коммита нет.
    """
    require_command()
    text = "# новый шаблон\n"
    source = stand.make_from({"templates/NEW.md": text})
    assert stand.origin_bytes(config.MAIN_BRANCH, "templates/NEW.md") is None
    before_count = stand.origin_count()
    suite_spy(monkeypatch)
    out, exit_text = run_command(stand, argv_for(source, "templates/NEW.md"))
    assert exit_text is None, (exit_text, out)
    assert stand.origin_count() == before_count + 1
    assert stand.origin_bytes(config.MAIN_BRANCH,
                              "templates/NEW.md") == text.encode("utf-8")


# ------------------------------------------------------------------ AC-20

def test_ac20_first_push_rejected_second_attempt_from_fresh_copy(stand,
                                                                 monkeypatch):
    """Первый push отказан посторонним коммитом — вторая попытка проходит.

    Шпион прогона на первом вызове отправляет в origin посторонний коммит
    другого файла и возвращает зелёный итог. Ожидается: в origin ровно один
    коммит команды поверх постороннего, прогон вызван дважды, список рабочих
    копий клона прежний.

    Ловит мутацию: повтор на прежней копии от старого sha — push снова
    отказан, коммита команды нет; нет повтора (одна попытка) — отказ после
    первого push; прежняя копия не снята — список рабочих копий длиннее.
    """
    require_command()
    ci_text = "name: ci\non: [push]\n"
    source = stand.make_from({CI: ci_text})
    before_count = stand.origin_count()
    worktrees_before = stand.clone_worktrees()

    def foreign_once(n):
        if n == 1:
            stand.push_foreign("marker.txt", "посторонний\n", "посторонний коммит")

    runs = suite_spy(monkeypatch, action=foreign_once)
    out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text is None, (exit_text, out)
    assert stand.origin_count() == before_count + 2
    assert stand.origin_subject(config.MAIN_BRANCH) == f"оператор: {REASON}"
    assert stand.origin_subject(f"{config.MAIN_BRANCH}~1") == "посторонний коммит"
    assert stand.origin_bytes(config.MAIN_BRANCH, CI) == ci_text.encode("utf-8")
    assert len(runs) == 2, runs
    assert stand.clone_worktrees() == worktrees_before


def test_ac20_push_rejected_every_attempt_refuses_nothing_sent(stand,
                                                               monkeypatch):
    """Push отказан на каждой попытке — отказ «в origin ничего не ушло».

    Ловит мутацию: нет повтора — прогон вызван один раз; попыток больше
    `MAX_PUSH_ATTEMPTS` — прогон вызван чаще; запись удерживается молча —
    нет текста отказа.
    """
    require_command()
    source = stand.make_from({CI: "name: ci\non: [push]\n"})
    before_count = stand.origin_count()
    runs = suite_spy(monkeypatch, action=lambda n: stand.push_foreign(
        "marker.txt", f"посторонний {n}\n", f"посторонний коммит {n}"))
    _out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text, "отказа нет"
    assert "в origin ничего не ушло" in exit_text, exit_text
    assert len(runs) == notes.MAX_PUSH_ATTEMPTS, runs
    assert stand.origin_count() == before_count + notes.MAX_PUSH_ATTEMPTS
    assert not stand.origin_subject(config.MAIN_BRANCH).startswith("оператор:")


def test_ac20_fetch_failure_refuses_nothing_sent(stand, monkeypatch):
    """Fetch клона отказан — отказ «в origin ничего не ушло», прогона нет.

    Origin клона стенда указывает на несуществующий каталог.

    Ловит мутацию: сбой fetch проходит молча — команда идёт дальше
    (прогон вызван) либо завершается без отказа.
    """
    require_command()
    source = stand.make_from({CI: "name: ci\non: [push]\n"})
    head_before = stand.origin_head()
    run_git(stand.clone, "remote", "set-url", "origin",
            str(stand.tmp / "nonexistent.git"))
    runs = suite_spy(monkeypatch)
    _out, exit_text = run_command(stand, argv_for(source, CI))
    assert exit_text, "отказа нет"
    assert "в origin ничего не ушло" in exit_text, exit_text
    assert runs == []
    assert stand.origin_head() == head_before
