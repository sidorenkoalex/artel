"""Строка итога `note` и флаша правки конфигурации: печатается ровно при
коммите в origin и совпадает с `notes.sent_line`; удержание, отказ push и
отказ внутри флаша строки итога не дают; немедленные `doc-commit` и
`note --apply` печатают свою прежнюю строку один раз.

Стенд — настоящий git (`tests.sandbox.RealGitSandbox`, фикстура
`real_git`): главная копия с `docs/backlog.md` этого файла, bare `origin`
(`add_synced_origin`) и клон артели (`clone_artel_from_origin`). Связка,
которую держит стенд: команда `note`/`doc-commit` — клон артели — push в
origin; коммит строки итога сверяется с вершиной origin. Окно тишины —
задача в состоянии из `config.NOTE_SILENCE_WINDOW_STATES`; отказ push —
хук `pre-push` клона, записанный файлом (каталог `core.hooksPath` клона);
полный набор правки конфигурации — подмена публичной
`acceptance.run_full_suite`.

Строки ключей лежат во всех трёх разделах документа; раздел записи и
тексты выбираются модулем `random`, зерно печатается и входит в текст
провала.

Группа: долгоживущий
Красен до реализации: вставка в раздел, `--now`, `--append`/`--state`, `--drop`, `--set-state`, `--set-priority` и флаш удержанной правки конфигурации при успехе молчат, а `notes.sent_line` нет — тесты AC-2 и успеха AC-4 падают; тесты удержания, отказов и немедленных `doc-commit`/`--apply` (AC-3, AC-4 отказы, AC-5, AC-6) держат прежний вывод и зелены.
"""
import io
import os
import random
import shutil
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from orchestrator import acceptance, config, notes, store
from tests.sandbox import clone_artel_from_origin

pytestmark = pytest.mark.size("medium")

MAIN = config.MAIN_BRANCH
SENT = "отправлена в origin/"
COMMITTED = f"закоммичен в origin/{MAIN}"
CONFIG_REL = "gates.yaml"
DOC_REL = "docs/roadmap.md"
ALPHABET = "абвгдежзиклмнопрстуфхцчшщэюяabcdefghijklmnopqrstuvwxyz0123456789"
SECTIONS = ("копилка", "бэклог", "очередь")
WINDOW_TASK = "T-WIN"

# Хук клона: каждая попытка push отказана; git не зовётся.
REFUSING_PRE_PUSH = """#!{python}
import sys
sys.stdin.read()
sys.exit(1)
"""


def _word(rng: random.Random, n: int = 10) -> str:
    return "".join(rng.choice(ALPHABET) for _ in range(n))


def _row(section: str, token: str) -> str:
    """Строка таблицы раздела с меткой `token` (без обрамляющих черт)."""
    return {"копилка": f"2 | 01.01 | {token} | o.py",
            "бэклог": f"2 | {token} | —",
            "очередь": f"3 | {token} | —"}[section]


def _backlog(keys: dict) -> str:
    """`docs/backlog.md` стенда: в каждом разделе — строка своего ключа."""
    return (
        "# Бэклог\n\n"
        "## Копилка\n\n"
        "| П | Дата | Наблюдение | Где |\n|---|---|---|---|\n"
        f"| {_row('копилка', keys['копилка'])} |\n\n"
        "## Бэклог\n\n"
        "| П | Задача | Состояние |\n|---|---|---|\n"
        f"| {_row('бэклог', keys['бэклог'])} |\n\n"
        "## Очередь Оператора\n\n"
        "| П | Вопрос | Состояние |\n|---|---|---|\n"
        f"| {_row('очередь', keys['очередь'])} |\n")


class Stand:
    """Стенд одного теста: главная копия, origin, клон артели, случайные
    входы с напечатанным зерном."""

    def __init__(self, sandbox, seed: int):
        self.sb = sandbox
        self.seed = seed
        self.rng = random.Random(seed)
        self.scratch = Path(tempfile.mkdtemp()).resolve()
        self.keys = {s: f"к{_word(self.rng, 12)}" for s in SECTIONS}
        self.backlog = _backlog(self.keys)
        for rel, text in ((notes.BACKLOG_REL, self.backlog),
                          (DOC_REL, f"# Роадмап\n\n{_word(self.rng)}\n")):
            path = sandbox.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        sandbox.git("add", "-A")
        sandbox.git("commit", "-q", "-m", "документы")
        self.origin = sandbox.add_synced_origin()
        self.clone = clone_artel_from_origin(self.origin)

    def msg(self, text: str) -> str:
        return f"зерно: {self.seed}; {text}"

    def token(self) -> str:
        return f"м{_word(self.rng, 12)}"

    def origin_head(self) -> str:
        return self.sb.git("-C", str(self.origin), "rev-parse", MAIN).strip()

    def source(self, text: str) -> str:
        path = self.scratch / f"{_word(self.rng)}.src"
        path.write_bytes(text.encode("utf-8"))
        return str(path)

    def refuse_push(self) -> None:
        """Каталог хуков клона с `pre-push`, отказывающим каждую попытку."""
        hooks = self.scratch / "clone-hooks"
        hooks.mkdir(exist_ok=True)
        hook = hooks / "pre-push"
        hook.write_text(REFUSING_PRE_PUSH.format(python=sys.executable),
                        encoding="utf-8")
        os.chmod(hook, 0o755)
        self.sb.git("-C", str(self.clone), "config", "core.hooksPath",
                    str(hooks))

    def open_window(self) -> None:
        store.insert_task(store.db(), WINDOW_TASK, "окно тишины",
                          config.NOTE_SILENCE_WINDOW_STATES[0], "task/t-win",
                          config.DEFAULT_TARGET, 10.0)

    def close_window(self) -> None:
        conn = store.db()
        conn.execute("DELETE FROM tasks WHERE id=?", (WINDOW_TASK,))
        conn.commit()


@pytest.fixture
def stand(real_git, monkeypatch):
    """Стенд с закрытым окном тишины, вне окружения роли."""
    monkeypatch.setenv(config.ARTEL_ROLE_ENV, "")
    seed = random.SystemRandom().randrange(1 << 32)
    print(f"зерно: {seed}")
    st = Stand(real_git, seed)
    yield st
    shutil.rmtree(st.scratch, ignore_errors=True)


def run_command(fn, *args) -> tuple[str, object]:
    """(вывод stdout+stderr, код `SystemExit` — `None`, если выхода не было)."""
    buf = io.StringIO()
    code = None
    with redirect_stdout(buf), redirect_stderr(buf):
        try:
            fn(*args)
        except SystemExit as exc:
            code = exc.code
    return buf.getvalue(), code


def lines_with(out: str, phrase: str) -> list:
    return [line.strip() for line in out.splitlines() if phrase in line]


def note_call(st: Stand, kind: str) -> tuple[list, dict, str]:
    """(argv `note`, запрос, раздел, в который ляжет правка) вида `kind`;
    раздел и тексты — случайные."""
    section = st.rng.choice(SECTIONS)
    token = st.token()
    key = st.keys[section]
    if kind in ("insert", "now"):
        text = _row(section, token)
        argv = ([section, "--text", text] if kind == "insert"
                else ["--now", section, "--text", text])
        return argv, {"kind": "insert", "section": section, "text": text}, section
    if kind in ("append", "state"):
        return ([f"--{kind}", key, "--text", token],
                {"kind": "append", "key": key, "text": token}, section)
    if kind == "drop":
        return ["--drop", key], {"kind": "drop", "key": key}, section
    if kind == "set-state":
        return (["--set-state", key, "--text", token],
                {"kind": "set-state", "key": key, "text": token}, section)
    # Приоритет — отличный от текущего у строки ключа (`_row`): тот же
    # приоритет не меняет документа, коммита нет — это не путь отправки.
    current = _row(section, "").split(" | ", 1)[0]
    priority = st.rng.choice([p for p in ("1", "3", "4") if p != current])
    return (["--set-priority", key, "--text", priority],
            {"kind": "set-priority", "key": key, "text": priority}, section)


@pytest.mark.parametrize("kind", ["insert", "now", "append", "state", "drop",
                                  "set-state", "set-priority"])
def test_ac2_each_note_kind_prints_one_sent_line(stand, kind):
    """Успешная новая запись `note` печатает одну строку итога.

    Сценарий: окно тишины закрыто; `note` вида `kind` — вставка в случайный
    раздел или правка строки ключа случайного раздела (ключи лежат во всех
    трёх разделах). Выход без `SystemExit`; origin сдвинулся; в выводе ровно
    одна строка со словами «отправлена в origin/», она называет вершину
    origin и раздел записи (у вставки и `--now` — раздел вызова, у видов
    по ключу — раздел строки ключа) и равна `notes.sent_line` на том же
    запросе, разделе и коммите.

    Ловит мутацию: строка печатается не у всех видов (вид молчит — строк
    ноль); печатается чужой коммит (прежняя вершина, sha клона до push) —
    строка расходится с вершиной origin; раздел — константа или раздел
    вызова вместо раздела строки ключа — расходится раздел в скобках;
    строка печатается дважды (в пути одной записи и в вызывающем коде).
    """
    argv, request, section = note_call(stand, kind)
    before = stand.origin_head()

    out, code = run_command(notes.cmd_note, argv)

    head = stand.origin_head()
    assert code is None, stand.msg(f"{argv}: {code}; {out}")
    assert head != before, stand.msg(f"{argv}: origin не сдвинулся; {out}")
    sent = lines_with(out, SENT)
    assert len(sent) == 1, stand.msg(f"{argv}: {sent}; {out}")
    assert head in sent[0], stand.msg(f"{argv}: {sent} против {head}")
    assert f"({section})" in sent[0], stand.msg(f"{argv}: {sent}; {section}")
    assert sent[0] == notes.sent_line(request, section, head), \
        stand.msg(f"{argv}: {sent}")


@pytest.mark.parametrize("kind", ["insert", "append", "drop", "set-state",
                                  "set-priority"])
def test_ac3_held_note_prints_hold_line_not_sent_line(stand, kind):
    """При открытом окне тишины запись удерживается без строки итога.

    Сценарий: задача в состоянии окна тишины; `note` вида `kind` на
    случайный раздел. Вывод несёт прежнюю строку «заметка удержана: …» и
    не несёт «отправлена в origin/».

    Ловит мутацию: строка успеха печатается и при удержании — `_run`
    вернул `None`, а вызывающий код печатает строку итога без проверки
    исхода («…: None» или с пустым коммитом).
    """
    argv, _request, _section = note_call(stand, kind)
    stand.open_window()

    out, _code = run_command(notes.cmd_note, argv)

    assert "заметка удержана: " in out, stand.msg(f"{argv}: {out}")
    assert SENT not in out, stand.msg(f"{argv}: {out}")


def hold_config(st: Stand) -> dict:
    """Правка `gates.yaml`, удержанная окном тишины командой `doc-commit`;
    окно после удержания закрыто. Запись удержания."""
    assert CONFIG_REL in notes.DOC_COMMIT_CONFIG_PATHS
    st.open_window()
    token = st.token()
    run_command(notes.cmd_doc_commit,
                [CONFIG_REL, "--from", st.source(f"gates: {token}\n"),
                 "--message", f"{token} основание"])
    st.close_window()
    held = notes.pending_notes()
    assert len(held) == 1 and held[0].get("path") == CONFIG_REL, \
        st.msg(f"правка конфигурации не удержана: {held}")
    return held[0]


FLUSH = {"note": notes.cmd_note, "doc-commit": notes.cmd_doc_commit}


@pytest.mark.parametrize("entry", ["note", "doc-commit"])
def test_ac4_flushed_config_record_prints_committed_line(stand, entry,
                                                         monkeypatch):
    """Удержанная правка конфигурации, отправленная явным флашем, печатает
    строку итога.

    Сценарий: `doc-commit gates.yaml` удержан окном тишины; окно закрыто;
    полный набор подменён зелёным; `<entry> --flush`. Origin сдвинулся; в
    выводе ровно одна строка «gates.yaml закоммичен в origin/<главная
    ветка>: <вершина origin>», равная `notes.sent_line` на удержанной
    записи и том же коммите; строки «отправлена в origin/» нет.

    Ловит мутацию: путь правки конфигурации при флаше остался немым
    (`_attempt` вернул sha, строки нет) либо печатает чужой коммит —
    строка отсутствует или расходится с вершиной origin.
    """
    record = hold_config(stand)
    monkeypatch.setattr(acceptance, "run_full_suite",
                        lambda *_a, **_k: (True, ""))
    before = stand.origin_head()

    out, _code = run_command(FLUSH[entry], ["--flush"])

    head = stand.origin_head()
    assert head != before, stand.msg(f"{entry}: origin не сдвинулся; {out}")
    expected = f"{CONFIG_REL} закоммичен в origin/{MAIN}: {head}"
    assert lines_with(out, COMMITTED) == [expected], stand.msg(out)
    assert expected == notes.sent_line(record, CONFIG_REL, head), \
        stand.msg(out)
    assert SENT not in out, stand.msg(out)


@pytest.mark.parametrize("entry", ["note", "doc-commit"])
@pytest.mark.parametrize("outcome", ["push_refused", "flush_exit"])
def test_ac4_flushed_config_record_without_commit_prints_no_line(
        stand, entry, outcome, monkeypatch):
    """Флаш правки конфигурации без коммита в origin строки итога не даёт.

    Сценарий: `doc-commit gates.yaml` удержан окном тишины; окно закрыто;
    `<entry> --flush` при одном из исходов: (а) `push_refused` — набор
    зелёный, хук `pre-push` клона отказывает каждую попытку (`_attempt`
    вернул `None`), запись осталась удержанной и `note --pending` её
    показывает; (б) `flush_exit` — набор красный, отказ гейта —
    `SystemExit` внутри флаша. В выводе нет ни «закоммичен в origin/», ни
    «отправлена в origin/».

    Ловит мутацию: строка итога печатается без проверки, что sha получен —
    на отказе push выходит «gates.yaml закоммичен в origin/main: None»;
    либо печатается до исхода `_attempt`/гейта.
    """
    hold_config(stand)
    if outcome == "push_refused":
        stand.refuse_push()
        monkeypatch.setattr(acceptance, "run_full_suite",
                            lambda *_a, **_k: (True, ""))
    else:
        monkeypatch.setattr(acceptance, "run_full_suite",
                            lambda *_a, **_k: (False, "красный набор"))

    out, _code = run_command(FLUSH[entry], ["--flush"])

    assert "закоммичен в origin/" not in out, stand.msg(f"{outcome}: {out}")
    assert SENT not in out, stand.msg(f"{outcome}: {out}")
    if outcome == "push_refused":
        pending, _ = run_command(notes.cmd_note, ["--pending"])
        assert CONFIG_REL in pending, stand.msg(f"{pending}; {out}")
        assert len(notes.pending_notes()) == 1, stand.msg(out)


@pytest.mark.parametrize("kind", ["insert", "now", "append", "state", "drop",
                                  "set-state", "set-priority"])
def test_ac5_push_refused_note_prints_no_sent_line(stand, kind):
    """Новая запись `note`, push которой отказан каждую попытку.

    Сценарий: хук `pre-push` клона отказывает каждую попытку; `note` вида
    `kind`. Команда выходит ненулевым кодом с прежним текстом отказа «не
    удалось отправить заметку в origin — коммит удержан
    (.artel/notes-pending/), повтори note позже либо note --flush»; строки
    «отправлена в origin/» нет.

    Ловит мутацию: строка успеха печатается до проверки исхода push (после
    коммита клона, до `push`) — она есть в выводе рядом с отказом.
    """
    argv, _request, _section = note_call(stand, kind)
    stand.refuse_push()

    out, code = run_command(notes.cmd_note, argv)

    assert code not in (None, 0), stand.msg(f"{argv}: код {code}; {out}")
    assert code == ("не удалось отправить заметку в origin — коммит удержан "
                    "(.artel/notes-pending/), повтори note позже либо note "
                    "--flush"), stand.msg(f"{argv}: {code}")
    assert SENT not in out, stand.msg(f"{argv}: {out}")


@pytest.mark.parametrize("entry", ["doc-commit", "doc_commit_content", "apply"])
def test_ac6_immediate_doc_commit_and_apply_print_own_line_once(stand, entry):
    """Немедленные `doc-commit` и `note --apply` печатают свою прежнюю
    строку ровно один раз.

    Сценарий: окно тишины закрыто; `doc-commit docs/roadmap.md` командой
    (`doc-commit`) либо программным входом `notes.doc_commit_content`, или
    `note --apply` с заготовкой — документом origin с новой строкой
    копилки. В выводе ровно одна строка «docs/roadmap.md закоммичен в
    origin/<главная ветка>: <вершина>» либо «docs/backlog.md заменён
    заготовкой в origin/<главная ветка>: <вершина>» и нет «отправлена в
    origin/».

    Ловит мутацию: строка итога печатается в пути одной записи для всех
    видов — у doc-commit и `--apply` она задваивается (две одинаковые
    строки) либо выходит строкой заметки «отправлена в origin/».
    """
    token = stand.token()
    message = f"{token} основание"
    if entry == "apply":
        row = f"| {_row('копилка', stand.keys['копилка'])} |"
        draft = stand.backlog.replace(
            row, f"{row}\n| 3 | 02.02 | {token} | p.py |")
        out, code = run_command(notes.cmd_note, ["--apply",
                                                 stand.source(draft),
                                                 "--message", message])
        phrase = f"{notes.BACKLOG_REL} заменён заготовкой в origin/{MAIN}"
    else:
        content = f"# Роадмап\n\n{token}\n"
        if entry == "doc-commit":
            out, code = run_command(notes.cmd_doc_commit,
                                    [DOC_REL, "--from", stand.source(content),
                                     "--message", message])
        else:
            out, code = run_command(notes.doc_commit_content, DOC_REL,
                                    content, message)
        phrase = f"{DOC_REL} закоммичен в origin/{MAIN}"

    head = stand.origin_head()
    assert code is None, stand.msg(f"{entry}: {code}; {out}")
    assert lines_with(out, phrase.split(" в origin/")[0] + " в origin/") == \
        [f"{phrase}: {head}"], stand.msg(f"{entry}: {out}")
    assert SENT not in out, stand.msg(f"{entry}: {out}")
