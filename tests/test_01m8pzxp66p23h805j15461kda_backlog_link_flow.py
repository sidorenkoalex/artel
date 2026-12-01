"""Связь строки бэклога с задачей на настоящем git: `new --backlog`, закрытие `kill`, доставка `note --flush`.

Группа: долгоживущий
Красен до реализации: `catalog.cmd_new` не принимает именованный `backlog` (TypeError), функций `notes.backlog_link_check`, `notes.apply_expected_state`, `notes.closing_backlog_state`, `notes.hold_backlog_state` и публичного узла закрытия `cleanup.commit_closing` нет (AttributeError), `kill` записей состояния не удерживает, отправка не знает записей с ожидаемым началом, `note --flush` при пустом удержании вершину клона не освежает; метод `test_ac8_plain_set_state_replaces_whole_cell` зелен и до реализации — он держит прежнюю замену ячейки целиком записью `set-state` без ожидаемого начала, которую реализация обязана сохранить.

Связка, которую держит файл: «командная функция пульта (`catalog.cmd_new`,
`cleanup.cmd_kill`, `notes.cmd_note`) — БД задач и журнал — удержанные
записи `note` — клон артели и его `origin`». Песочница — фикстура
`real_git` (`tests.sandbox.RealGitSandbox`): bare `origin` от главной
копии с документом бэклога из трёх таблиц, настоящий клон артели из него
(`clone_artel_from_origin`, как его заводит `init`) и отдельный
каталог-толкатель, которым в `origin` уходят правки «после» известной
клону вершины. `origin`, который не отвечает, — адрес `origin` клона на
несуществующий локальный путь; отказ отправки — хук `pre-receive`
bare-origin, отвергающий запись (только `exit 1`, без git). Сетевых адресов
нет. Метки строк, идентификаторы посторонних задач и выбор строк — от
зерна `random`; зерно печатается и входит в текст провала.

Узел закрытия `done` (ответ Оператора ANSWER-1, вариант (а)) — публичная
`cleanup.commit_closing` на задаче, переведённой в `done` так же, как это
делает слияние (`store.set_state` в `done`), без `approve` на гейте
слияния: `origin/main` и известная клону вершина не двигаются мержем.
"""
import contextlib
import errno
import io
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import catalog, cleanup, config, fixation, notes, snapshot, store
from tests.sandbox import clone_artel_from_origin, init_bare_origin, make_project_repo

pytestmark = pytest.mark.size("medium")

BACKLOG = "docs/backlog.md"
MAIN = config.MAIN_BRANCH
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
IDENTITY = ("-c", "user.email=artel@example.invalid", "-c", "user.name=artel tests")
LINKED = "строка бэклога привязана"
NOT_APPLIED = "строка бэклога: запись не применена"
NOT_HELD = "строка бэклога: запись не удержана"
NOT_CREATED = "задача не заведена"
REJECT_ALL_HOOK = "#!/bin/sh\nexit 1\n"
REJECT_DOCS_HOOK = ("#!/bin/sh\n"
                    "while read old new ref; do\n"
                    "  case \"$ref\" in refs/artifacts/*) exit 1;; esac\n"
                    "done\n"
                    "exit 0\n")
HEADERS = {
    "копилка": ["## Копилка", "", "| П | Дата | Наблюдение | Где | Состояние |",
                "|---|---|---|---|---|"],
    "бэклог": ["## Бэклог", "",
               "| П | Кандидат | Суть | Рамка | Зоны | Условие старта |",
               "|---|---|---|---|---|---|"],
    "очередь": ["## Очередь Оператора", "", "| П | Действие | Условие |",
                "|---|---|---|"],
}
VALID_ROWS = ("открыто", "отложено", "наблюдение")


def ulid(rng) -> str:
    return "01" + "".join(rng.choice(CROCKFORD) for _ in range(24))


def tag(rng) -> str:
    return f"{rng.randrange(16 ** 8):08x}"


def row(table: str, name: str, last: str) -> str:
    if table == "копилка":
        cells = ["2", "01.12", name, "orchestrator/x.py", last]
    elif table == "бэклог":
        cells = ["3", name, "суть", "$10", "orchestrator/a.py", last]
    else:
        cells = ["1", name, last]
    return "| " + " | ".join(cells) + " |"


def document(rows: list) -> str:
    body = {table: list(lines) for table, lines in HEADERS.items()}
    for table, line in rows:
        body[table].append(line)
    lines = ["# Бэклог пульта", ""]
    for table in HEADERS:
        lines += [*body[table], ""]
    return "\n".join(lines)


@pytest.fixture
def box(real_git):
    """Главная копия, bare `origin` с документом бэклога, клон артели из него и толкатель правок `origin`.

    Ключи строк — `box.keys`: `открыто`, `отложено`, `наблюдение` (по
    одной строке с этим состоянием), `в задаче` (строка чужой задачи),
    `дубль` (две строки), `пара1`/`пара2` (две метки одной строки
    «открыто»). Зерно печатается.
    """
    sb = real_git
    sb.seed = random.randrange(1 << 32)
    print(f"зерно: {sb.seed}")
    sb.rng = rng = random.Random(sb.seed)
    sb.origin = Path(tempfile.mkdtemp())
    sb.pusher = Path(tempfile.mkdtemp()) / "pusher"
    init_bare_origin(sb.origin, sb.git)
    sb.git("remote", "add", "origin", str(sb.origin))
    sb.foreign_task = ulid(rng)
    sb.keys = {
        "открыто": f"кандидат-{tag(rng)}",
        "отложено": f"кандидат-{tag(rng)}",
        "наблюдение": f"наблюдение-{tag(rng)}",
        "в задаче": f"действие-{tag(rng)}",
        "дубль": f"дубль-{tag(rng)}",
        "пара1": f"пара-{tag(rng)}",
        "пара2": f"суть-{tag(rng)}",
    }
    k = sb.keys
    rows = [("бэклог", row("бэклог", k["открыто"], "открыто")),
            ("бэклог", row("бэклог", k["отложено"], "отложено: слияние соседней задачи")),
            ("копилка", row("копилка", k["наблюдение"], "наблюдение")),
            ("очередь", row("очередь", k["в задаче"], f"в задаче {sb.foreign_task}")),
            ("копилка", row("копилка", f"{k['дубль']} первая", "открыто")),
            ("очередь", row("очередь", f"{k['дубль']} вторая", "открыто")),
            ("бэклог", row("бэклог", f"{k['пара1']} {k['пара2']}", "открыто")),
            ("копилка", row("копилка", f"соседняя {tag(rng)}", "закрыто давно"))]
    rng.shuffle(rows)
    (sb.root / "docs").mkdir(exist_ok=True)
    (sb.root / BACKLOG).write_text(document(rows), encoding="utf-8")
    sb.git("add", "-A")
    sb.git("commit", "-q", "-m", "backlog")
    sb.git("push", "-q", "origin", f"{MAIN}:{MAIN}")
    sb.clone = clone_artel_from_origin(sb.origin)
    sb.git("clone", "-q", str(sb.origin), str(sb.pusher))
    sb.conn = store.db()
    yield sb
    shutil.rmtree(sb.origin, ignore_errors=True)
    shutil.rmtree(sb.pusher.parent, ignore_errors=True)


# --- наблюдения ---------------------------------------------------------------

def why(box, text) -> str:
    return f"зерно: {box.seed}; {text}"


def origin_sha(box) -> str:
    return box.git("--git-dir", str(box.origin), "rev-parse", MAIN).strip()


def origin_text(box) -> str:
    return box.git("--git-dir", str(box.origin), "show", f"{MAIN}:{BACKLOG}")


def known_tip(box) -> str:
    return box.git("-C", str(box.clone), "rev-parse", f"refs/remotes/origin/{MAIN}").strip()


def known_text(box) -> str:
    return box.git("-C", str(box.clone), "show", f"{known_tip(box)}:{BACKLOG}")


def clone_state(box) -> dict:
    """`origin/main`, известная клону вершина и рабочее дерево клона."""
    return {"origin/main": origin_sha(box),
            "известная вершина": known_tip(box),
            "HEAD клона": box.git("-C", str(box.clone), "rev-parse", "HEAD").strip(),
            "статус клона": box.git("-C", str(box.clone), "status", "--porcelain"),
            "файл клона": (box.clone / BACKLOG).read_text(encoding="utf-8")}


def docs_refs(repo: Path, box) -> str:
    return box.git("-C", str(repo), "for-each-ref", "--format=%(refname) %(objectname)",
                   "refs/artifacts/")


def task_ids() -> set:
    return {t["id"] for t in store.all_tasks(store.db())}


def steps(task_id: str) -> list:
    return list(store.task_steps(store.db(), task_id))


def actions(task_id: str) -> list:
    return [s["action"] for s in steps(task_id)]


def details(task_id: str, action: str) -> list:
    return [s["detail"] or "" for s in steps(task_id) if s["action"] == action]


def pult_details(action: str) -> list:
    return [s["detail"] or "" for s in store.all_steps(store.db())
            if s["task_id"] is None and s["action"] == action]


def pending() -> list:
    return notes.pending_notes()


def added(before: list, after: list) -> list:
    rest = list(before)
    result = []
    for record in after:
        if record in rest:
            rest.remove(record)
        else:
            result.append(record)
    return result


# --- действия -----------------------------------------------------------------

def run(fn, *args, **kwargs) -> tuple:
    """(вывод с текстом выхода, исключение выхода либо None, возврат)."""
    out = io.StringIO()
    exit_exc, result = None, None
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            result = fn(*args, **kwargs)
        except SystemExit as exc:
            exit_exc = exc
    text = out.getvalue()
    if exit_exc is not None and exit_exc.code not in (None, 0):
        text += f"\n{exit_exc.code}"
    return text, exit_exc, result


def new(*keys, target=None, title="Задача со строкой бэклога") -> tuple:
    kwargs = {} if target is None else {"target": target}
    if keys:
        kwargs["backlog"] = list(keys)
    return run(catalog.cmd_new, title, **kwargs)


def kill(task_id: str) -> tuple:
    return run(cleanup.cmd_kill, task_id)


def note(*argv: str) -> tuple:
    return run(notes.cmd_note, list(argv))


def close_done(task_id: str) -> tuple:
    """Закрытие слиянием: задача переведена в `done`, как перед узлом закрытия, затем `cleanup.commit_closing`."""
    conn = store.db()
    state = store.get_task(conn, task_id)["state"]
    store.set_state(conn, task_id, "done", "orchestrator", expected_state=state,
                    detail="смержено")
    return run(cleanup.commit_closing, conn, task_id)


def close(task_id: str, outcome: str) -> tuple:
    return kill(task_id) if outcome == "killed" else close_done(task_id)


def push_origin(box, change) -> None:
    """Коммит в `origin/main` из толкателя: `change(текст) -> текст` документа бэклога."""
    box.git("-C", str(box.pusher), "pull", "-q", "--ff-only")
    path = box.pusher / BACKLOG
    path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")
    box.git("-C", str(box.pusher), "add", BACKLOG)
    box.git("-C", str(box.pusher), *IDENTITY, "commit", "-q", "-m", "правка бэклога")
    box.git("-C", str(box.pusher), "push", "-q", "origin", MAIN)


def newer_origin_commit(box, extra_row: str | None = None) -> str:
    """В `origin` — коммит новее известной клону вершины (клон его не получает); строка — в очередь."""
    line = extra_row or row("очередь", f"новее-{tag(box.rng)}", "открыто")
    separator = "\n" + HEADERS["очередь"][3] + "\n"
    push_origin(box, lambda text: text.replace(separator, separator + line + "\n", 1))
    assert line in origin_text(box)
    assert known_tip(box) != origin_sha(box)
    return line


def set_row_cell(text: str, key: str, last: str | None) -> str:
    """Строка с ключом: последняя ячейка заменена на `last`; `None` — строка удалена."""
    lines = text.split("\n")
    idx = [i for i, line in enumerate(lines) if key in line]
    assert len(idx) == 1, idx
    if last is None:
        del lines[idx[0]]
    else:
        head = lines[idx[0]].rstrip().rstrip("|").rsplit("|", 1)[0]
        lines[idx[0]] = f"{head}| {last} |"
    return "\n".join(lines)


def hold_raw(record: dict, first: bool) -> None:
    """Посторонняя удержанная запись файлом каталога удержанных записей: старше либо новее прочих."""
    held = config.ROOT / ".artel" / "notes-pending"
    held.mkdir(parents=True, exist_ok=True)
    stamp = "0000000000001" if first else "9999999999999"
    name = f"{stamp}-{random.randrange(16 ** 8):08x}.json"
    (held / name).write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")


def foreign_insert(box) -> tuple:
    line = row("копилка", f"посторонняя-{tag(box.rng)}", "открыто")
    return {"kind": "insert", "section": "копилка", "text": line}, line


def dead_origin(box) -> None:
    missing = box.root / ".artel" / f"нет-origin-{box.seed}.git"
    box.git("-C", str(box.clone), "remote", "set-url", "origin", str(missing))


def install_hook(box, text: str) -> None:
    hook = box.origin / "hooks" / "pre-receive"
    hook.write_text(text, encoding="utf-8")
    hook.chmod(0o755)


def open_window(box) -> None:
    """Окно тишины открыто: посторонняя задача артели в состоянии окна."""
    other = ulid(box.rng)
    store.insert_task(store.db(), other, "Окно", box.rng.choice(config.NOTE_SILENCE_WINDOW_STATES),
                      f"task/{other.lower()}", config.DEFAULT_TARGET, 10.0)


@contextlib.contextmanager
def git_spy():
    """Аргументы всех git-процессов внутри блока (настоящий git)."""
    calls = []
    real_run = subprocess.run

    def spy(cmd, *args, **kwargs):
        if isinstance(cmd, (list, tuple)) and cmd and os.path.basename(str(cmd[0])) == "git":
            calls.append([str(a) for a in cmd[1:]])
        return real_run(cmd, *args, **kwargs)

    with mock.patch.object(subprocess, "run", side_effect=spy):
        yield calls


def linked_task(box, key: str) -> str:
    out, exc, task_id = new(key)
    assert exc is None and task_id, why(box, out)
    return task_id


# --------------------------------------------------------------------- AC-4

def test_ac4_new_holds_one_record_and_leaves_origin_and_clone(box):
    """`new --backlog` при закрытом окне: задача заведена, удержана одна запись, `origin` и клон прежние.

    Сценарий: в `origin` коммит новее известной клону вершины; в удержании
    посторонняя запись. `new` с ключом строки в состоянии из словаря
    (выбор от зерна). Задача заведена; `origin/main`, известная клону
    вершина и рабочее дерево клона прежние; удержана ровно одна новая
    запись — `set-state`, ключ, состояние `в задаче <полный id>`, слово
    `backlog_link_check` на тексте известной вершины и id задачи;
    посторонняя запись на месте; в журнале задачи «строка бэклога
    привязана» с ключом; вывод называет ключ и удержание.

    Ловит мутацию: отправка записи из `new` (сдвигается `origin/main`);
    попутная отправка удержанных записей (посторонняя исчезает);
    обращение к `origin` за свежей вершиной (известная вершина
    сдвигается на новый коммит); сокращённый идентификатор в состоянии.
    """
    foreign, _line = foreign_insert(box)
    hold_raw(foreign, first=True)
    newer_origin_commit(box)
    state = box.rng.choice(VALID_ROWS)
    key = box.keys[state]
    text = known_text(box)
    before, held = clone_state(box), pending()

    out, exc, task_id = new(key)

    assert exc is None and task_id in task_ids(), why(box, out)
    assert clone_state(box) == before, why(box, out)
    fresh = added(held, pending())
    assert len(fresh) == 1, why(box, f"{fresh}")
    record = fresh[0]
    word, reason = notes.backlog_link_check(text, key)
    assert (word, reason) == (state, ""), why(box, f"{word!r} {reason!r}")
    assert record.get("kind") == "set-state", why(box, record)
    assert record.get("key") == key, why(box, record)
    assert record.get("text") == f"в задаче {task_id}", why(box, record)
    assert word in record.values() and task_id in record.values(), why(box, record)
    assert foreign in pending(), why(box, "посторонняя запись снята")
    assert details(task_id, LINKED) == [key], why(box, actions(task_id))
    assert key in out and "удержан" in out, why(box, out)


def test_ac4_silent_origin_adds_no_refusal(box):
    """`origin` клона не отвечает — `new` с параметром заводит задачу так же, как без него, и удерживает запись.

    Сценарий: адрес `origin` клона — несуществующий локальный путь. `new`
    без параметра и `new` с ключом: исход один (обе задачи заведены), у
    второй удержана запись `в задаче <id>`; известная вершина и рабочее
    дерево клона прежние.

    Ловит мутацию: проверка ключа делает fetch `origin` и при неответе
    отказывает либо заводит задачу без удержания.
    """
    dead_origin(box)
    key = box.keys[box.rng.choice(VALID_ROWS)]
    before = clone_state(box)

    out_plain, exc_plain, plain = new(title="Задача без связи")
    held = pending()
    out_linked, exc_linked, linked = new(key)

    assert (exc_plain is None) == (exc_linked is None), why(box, f"{out_plain}\n{out_linked}")
    assert plain in task_ids() and linked in task_ids(), why(box, out_linked)
    fresh = added(held, pending())
    assert [r.get("text") for r in fresh] == [f"в задаче {linked}"], why(box, f"{fresh}")
    assert clone_state(box) == before, why(box, out_linked)


# --------------------------------------------------------------------- AC-5

@pytest.mark.parametrize("case", [
    "ключ не найден",
    "ключ в двух строках",
    "строка уже в задаче",
    "строка взята недоставленной записью",
    "два параметра на одну строку",
    "задача другого проекта",
    "клона артели нет",
])
def test_ac5_refusal_leaves_no_trace(box, case):
    """Отказ `new --backlog` — «задача не заведена» с причиной; ни задачи, ни ссылки документов, ни записи, клон прежний.

    Сценарий по случаю: ключа нет; ключ в двух строках; строка «в задаче»
    чужой задачи; строка «открыто» в известной вершине, но удержана
    недоставленная запись заведения другой задачи с ключом из этой строки
    (вторая задача — по другой метке той же строки); два параметра на одну
    строку; задача внешнего проекта; клона артели нет. Для правил AC-1
    причина совпадает с выводом `backlog_link_check` на тексте известной
    вершины; у «не найден» она несёт начало sha вершины и `note --flush`;
    у «взята» — id первой задачи и `note --flush`. Число задач, ссылки
    документов, удержанные записи и наличие клона прежние; у внешнего
    проекта `new` без параметра затем заводит задачу.

    Ловит мутацию: задача заведена раньше проверки (строка БД или ссылка
    документов остаются); вторая задача на ту же строку до доставки
    записи первой; связь задачи другого проекта; проверка заводит клон.
    """
    k = box.keys
    target = None
    rule_reason = None
    if case == "ключ не найден":
        keys = [f"нет-такой-{tag(box.rng)}"]
    elif case == "ключ в двух строках":
        keys = [k["дубль"]]
    elif case == "строка уже в задаче":
        keys = [k["в задаче"]]
    elif case == "строка взята недоставленной записью":
        first = linked_task(box, k["пара1"])
        keys = [k["пара2"]]
    elif case == "два параметра на одну строку":
        keys = [k["пара1"], k["пара2"]]
    elif case == "задача другого проекта":
        target = f"ext{tag(box.rng)}"
        make_project_repo(target)
        keys = [k["открыто"]]
    else:
        shutil.rmtree(box.clone)
        keys = [k["открыто"]]
    if case in ("ключ не найден", "ключ в двух строках", "строка уже в задаче"):
        rule_reason = notes.backlog_link_check(known_text(box), keys[0])[1]
        assert rule_reason, why(box, case)
    clone_existed = box.clone.exists()
    refs = docs_refs(box.clone, box) if clone_existed else ""
    tip = known_tip(box) if clone_existed else ""
    ids, held = task_ids(), pending()

    out, exc, _ = new(*keys, target=target)

    assert exc is not None, why(box, f"{case}: {out}")
    assert NOT_CREATED in out, why(box, f"{case}: {out}")
    assert task_ids() == ids, why(box, case)
    assert pending() == held, why(box, case)
    assert box.clone.exists() == clone_existed, why(box, case)
    if clone_existed:
        assert docs_refs(box.clone, box) == refs, why(box, case)
    if rule_reason is not None:
        assert rule_reason in out, why(box, f"{case}: {out}")
    if case == "ключ не найден":
        assert tip[:7] in out and "note --flush" in out, why(box, out)
    if case == "строка взята недоставленной записью":
        assert first in out and "note --flush" in out, why(box, out)
    if case == "задача другого проекта":
        out, exc, created = new(target=target, title="Без связи")
        assert exc is None and created in task_ids(), why(box, out)


def test_ac5_flush_refreshes_known_tip_so_advice_holds(box):
    """Совет отказа верен: строка только в коммите новее известной вершины — «не найден», после `note --flush` тот же `new` заводит задачу.

    Сценарий: удержание пусто; в `origin` уходит коммит со строкой
    «открыто» и новой меткой, клон его не получает. `new` с этой меткой —
    отказ «не найден»; `note --flush` — известная клону вершина равна
    вершине `origin/main`; тот же `new` — задача заведена.

    Ловит мутацию: `note --flush` при пустом удержании не делает fetch —
    вершина клона прежняя, совет отказа ложен.
    """
    assert pending() == []
    mark = f"свежая-{tag(box.rng)}"
    newer_origin_commit(box, row("очередь", mark, "открыто"))

    out, exc, _ = new(mark)
    assert exc is not None and NOT_CREATED in out, why(box, out)

    flush_out, flush_exc, _ = note("--flush")
    assert flush_exc is None or flush_exc.code in (None, 0), why(box, flush_out)
    assert known_tip(box) == origin_sha(box), why(box, flush_out)

    out, exc, task_id = new(mark)
    assert exc is None and task_id in task_ids(), why(box, out)


def test_ac5_flush_with_silent_origin_reports_not_refreshed(box):
    """Удержание пусто, `origin` клона не отвечает — `note --flush` без отказа, вывод называет, что вершина не освежена.

    Ловит мутацию: сбой fetch при пустом удержании выходит отказом
    (`SystemExit` с кодом) либо проходит молча.
    """
    assert pending() == []
    dead_origin(box)
    tip = known_tip(box)

    out, exc, _ = note("--flush")

    assert exc is None or exc.code in (None, 0), why(box, out)
    assert re.search(r"не\s+освеж", out), why(box, out)
    assert known_tip(box) == tip, why(box, out)


# --------------------------------------------------------------------- AC-6

@pytest.mark.parametrize("window", ["закрыто", "открыто"])
@pytest.mark.parametrize("case", [
    "коммит закрытия записан",
    "документы не совпали с origin",
    "голова ссылки документов сдвинута",
])
def test_ac6_kill_only_holds_closing_record(box, case, window):
    """`kill` задачи со связью на каждой ветви удерживает одну запись `открыто` с ожидаемым `в задаче <id>`; `origin` и клон прежние.

    Сценарий: задача заведена `new --backlog`; в удержании ещё
    посторонняя запись; в `origin` коммит новее известной клону вершины;
    окно тишины закрыто либо открыто (посторонняя задача артели в
    состоянии окна). Ветвь `kill`: коммит закрытия пишется; ссылка
    документов удалена из `origin`, а хук отвергает её отправку;
    голова ссылки документов сдвинута мимо пульта. После `kill`: задача
    `killed`, новая удержанная запись ровно одна — `set-state`, ключ,
    `closing_backlog_state(id, "killed")`, ожидаемое `в задаче <id>`, id
    задачи; прежние записи на месте; `origin/main`, известная клону
    вершина и рабочее дерево клона прежние. Повторный `kill` новых
    записей не создаёт.

    Ловит мутацию: отправка из закрытия при закрытом окне; обращение к
    `origin` за свежей вершиной; попутная отправка удержанных; запись
    только при записанном коммите закрытия; повторная запись на втором
    `kill`.
    """
    key = box.keys[box.rng.choice(VALID_ROWS)]
    task_id = linked_task(box, key)
    foreign, _line = foreign_insert(box)
    hold_raw(foreign, first=False)
    clone = str(box.clone)
    ref = f"refs/artifacts/{task_id}"
    if case == "документы не совпали с origin":
        box.git("-C", clone, "push", "-q", "origin", f":{ref}")
        install_hook(box, REJECT_DOCS_HOOK)
    elif case == "голова ссылки документов сдвинута":
        store.record_fixation(store.db(), task_id)
        head = box.git("-C", clone, "rev-parse", ref).strip()
        tree = box.git("-C", clone, "rev-parse", f"{head}^{{tree}}").strip()
        moved = box.git("-C", clone, *IDENTITY, "commit-tree", tree, "-p", head,
                        "-m", "мимо пульта").strip()
        box.git("-C", clone, "update-ref", ref, moved)
    if window == "открыто":
        open_window(box)
    newer_origin_commit(box)
    before, held = clone_state(box), pending()

    out, exc, _ = kill(task_id)

    assert exc is None, why(box, out)
    assert store.get_task(store.db(), task_id)["state"] == "killed", why(box, out)
    branch_mark = {"коммит закрытия записан": snapshot.CLOSING_ACTION,
                   "документы не совпали с origin": cleanup.KILL_UNSYNCED_JOURNAL_ACTION,
                   "голова ссылки документов сдвинута": fixation.DOCS_REF_INCIDENT_ACTION}[case]
    assert branch_mark in actions(task_id), why(box, f"{case}: {actions(task_id)}")
    assert clone_state(box) == before, why(box, f"{case}, окно {window}: {out}")
    after = pending()
    assert all(r in after for r in held), why(box, "прежняя запись снята")
    fresh = added(held, after)
    assert len(fresh) == 1, why(box, f"{case}: {fresh}")
    record = fresh[0]
    assert record.get("kind") == "set-state" and record.get("key") == key, why(box, record)
    assert record.get("text") == notes.closing_backlog_state(task_id, "killed"), why(box, record)
    assert f"в задаче {task_id}" in record.values() and task_id in record.values(), (
        why(box, record))

    again_out, again_exc, _ = kill(task_id)
    assert pending() == after, why(box, again_out)


@pytest.mark.parametrize("window", ["закрыто", "открыто"])
def test_ac6_done_closing_only_holds_closing_record(box, window):
    """Узел закрытия `done` задачи со связью удерживает одну запись `закрыто <id>` с ожидаемым `в задаче <id>`; `origin` и клон прежние.

    Сценарий: задача заведена `new --backlog`; в удержании посторонняя
    запись; в `origin` коммит новее известной клону вершины; окно тишины
    закрыто либо открыто. Задача переведена в `done`, затем
    `cleanup.commit_closing`. Коммит закрытия записан; новая удержанная
    запись ровно одна — `set-state`, ключ,
    `closing_backlog_state(id, "done")`, ожидаемое `в задаче <id>`, id
    задачи; прежние записи на месте; `origin/main`, известная клону
    вершина и рабочее дерево клона прежние.

    Ловит мутацию: запись закрытия удерживается только на пути `kill`
    (у `done` новой записи нет); состояние `открыто` вместо `закрыто <id>`
    у `done`; отправка из узла закрытия при закрытом окне (сдвигается
    `origin/main`); обращение к `origin` за свежей вершиной; попутная
    отправка удержанных.
    """
    key = box.keys[box.rng.choice(VALID_ROWS)]
    task_id = linked_task(box, key)
    foreign, _line = foreign_insert(box)
    hold_raw(foreign, first=False)
    if window == "открыто":
        open_window(box)
    newer_origin_commit(box)
    before, held = clone_state(box), pending()

    out, exc, _ = close_done(task_id)

    assert exc is None, why(box, out)
    assert store.get_task(store.db(), task_id)["state"] == "done", why(box, out)
    assert snapshot.CLOSING_ACTION in actions(task_id), why(box, actions(task_id))
    assert clone_state(box) == before, why(box, f"окно {window}: {out}")
    after = pending()
    assert all(r in after for r in held), why(box, "прежняя запись снята")
    fresh = added(held, after)
    assert len(fresh) == 1, why(box, f"{fresh}")
    record = fresh[0]
    assert record.get("kind") == "set-state" and record.get("key") == key, why(box, record)
    assert record.get("text") == notes.closing_backlog_state(task_id, "done"), why(box, record)
    assert f"в задаче {task_id}" in record.values() and task_id in record.values(), (
        why(box, record))


# --------------------------------------------------------------------- AC-7

@pytest.mark.parametrize("outcome", ["killed", "done"])
def test_ac7_pending_lists_and_flush_delivers_in_order(box, outcome):
    """Запись заведения и запись закрытия видны в `note --pending` и уходят одной отправкой: строка с состоянием исхода и прежним текстом условия.

    Сценарий: строка «отложено: слияние соседней задачи»; `new --backlog`,
    затем закрытие — `kill` либо `done` через узел закрытия
    `cleanup.commit_closing`. `note --pending` перечисляет все удержанные
    записи, запись заведения — со своим состоянием. `note --flush` делает
    один `git push`; текст документа в `origin/main` равен цепочке
    `apply_expected_state` от вершины до отправки: запись заведения, затем
    запись закрытия (обе применены); строка несёт «открыто: слияние
    соседней задачи» после `kill` либо «закрыто <id>: слияние соседней
    задачи» после `done`; удержание пусто.

    Ловит мутацию: запись закрытия применена раньше записи заведения
    (строка остаётся «в задаче <id>»); текст условия потерян при доставке;
    каждая запись отправляется своим push; у `done` доставлено `открыто`.
    """
    key = box.keys["отложено"]
    task_id = linked_task(box, key)
    kill_out, kill_exc, _ = close(task_id, outcome)
    assert kill_exc is None, why(box, kill_out)
    assert len(pending()) == 2, why(box, f"{pending()}")

    listed, _exc, _ = note("--pending")
    lines = [line for line in listed.splitlines() if line.strip()]
    assert len(lines) == 2, why(box, listed)
    assert any(f"в задаче {task_id}" in line for line in lines), why(box, listed)

    base = origin_text(box)
    word = notes.backlog_link_check(base, key)[0]
    first = notes.apply_expected_state(base, key, word, f"в задаче {task_id}")
    closing = notes.closing_backlog_state(task_id, outcome)
    second = notes.apply_expected_state(first["text"], key, f"в задаче {task_id}", closing)
    assert first["applied"] and second["applied"], why(box, f"{first} {second}")

    with git_spy() as calls:
        out, exc, _ = note("--flush")

    assert exc is None or exc.code in (None, 0), why(box, out)
    pushes = [c for c in calls if "push" in c]
    assert len(pushes) == 1, why(box, f"{pushes}")
    delivered = origin_text(box)
    assert delivered == second["text"], why(box, out)
    shown = {"killed": "открыто", "done": f"закрыто {task_id}"}[outcome]
    assert closing == shown, why(box, closing)
    assert f"| {shown}: слияние соседней задачи |" in delivered, why(box, delivered)
    assert pending() == [], why(box, f"{pending()}")


def test_ac7_drop_pending_removes_linked_record(box):
    """`note --drop-pending <id>` снимает запись заведения строки бэклога наравне с прочими.

    Сценарий: удержаны посторонняя запись и запись `new --backlog`; id
    записи заведения — первое слово её строки в `note --pending`. После
    `--drop-pending` записи заведения нет, посторонняя на месте.

    Ловит мутацию: запись строки бэклога не видна в `--pending` либо её id
    не принимается `--drop-pending`.
    """
    foreign, _line = foreign_insert(box)
    hold_raw(foreign, first=True)
    task_id = linked_task(box, box.keys[box.rng.choice(VALID_ROWS)])

    listed, _exc, _ = note("--pending")
    ours = [line for line in listed.splitlines() if f"в задаче {task_id}" in line]
    assert len(ours) == 1, why(box, listed)
    record_id = ours[0].split()[0]

    out, exc, _ = note("--drop-pending", record_id)

    assert exc is None or exc.code in (None, 0), why(box, out)
    assert [r.get("text") for r in pending()] == [foreign["text"]], why(box, f"{pending()}")


# --------------------------------------------------------------------- AC-8

@pytest.mark.parametrize("batch", ["с посторонней записью", "запись единственная"])
@pytest.mark.parametrize("edit", [
    "закрыто с другим основанием",
    "в задаче другой задачи",
    "строка удалена",
    "открытое руками при ожидаемом открыто",
])
def test_ac8_changed_row_record_dropped_and_journaled(box, edit, batch):
    """Строку поправили до отправки — запись не применена, снята, записана в оба журнала; посторонняя запись доставлена.

    Сценарий: для первых трёх правок задача заведена, запись заведения
    доставлена `note --flush`, затем `kill` удержал запись закрытия;
    толкатель правит строку в `origin` на «закрыто <другой>», «в задаче
    <другой>» или удаляет её. Для четвёртой — `new` на строке «открыто», и
    до отправки ячейка исправлена на «открытое обсуждение». Пакет — с
    посторонней записью (новее нашей) либо из одной нашей. `note --flush`:
    строка в `origin/main` прежняя (без посторонней — `origin/main` не
    сдвинут), запись снята из удержанных, в журнале задачи и в журнале
    пульта «строка бэклога: запись не применена» с ключом, ожидаемым
    началом и `found` вывода `apply_expected_state` на том же тексте; вывод
    это называет; посторонняя запись доставлена.

    Ловит мутацию: ручная правка затёрта; непримененная запись остаётся
    удержанной навсегда, в том числе при пустом пакете; отказ одной
    записи срывает отправку остальных; узел доставки сверяет начало своим
    правилом префиксом («открытое» принято за «открыто»).
    """
    other = ulid(box.rng)
    if edit == "открытое руками при ожидаемом открыто":
        key = box.keys["открыто"]
        task_id = linked_task(box, key)
        expected, new_state, last = "открыто", f"в задаче {task_id}", "открытое обсуждение"
    else:
        key = box.keys[box.rng.choice(VALID_ROWS)]
        task_id = linked_task(box, key)
        out, exc, _ = note("--flush")
        assert f"| в задаче {task_id}" in origin_text(box), why(box, out)
        out, exc, _ = kill(task_id)
        assert exc is None, why(box, out)
        expected, new_state = f"в задаче {task_id}", notes.closing_backlog_state(task_id, "killed")
        last = {"закрыто с другим основанием": f"закрыто {other}",
                "в задаче другой задачи": f"в задаче {other}",
                "строка удалена": None}[edit]
    push_origin(box, lambda text: set_row_cell(text, key, last))
    edited, edited_sha = origin_text(box), origin_sha(box)
    verdict = notes.apply_expected_state(edited, key, expected, new_state)
    assert verdict["applied"] is False, why(box, verdict)
    foreign_line = None
    if batch == "с посторонней записью":
        foreign, foreign_line = foreign_insert(box)
        hold_raw(foreign, first=False)

    out, exc, _ = note("--flush")

    assert exc is None or exc.code in (None, 0), why(box, out)
    delivered = origin_text(box)
    if foreign_line is None:
        assert origin_sha(box) == edited_sha, why(box, out)
        assert delivered == edited, why(box, out)
    else:
        assert foreign_line in delivered, why(box, out)
        assert delivered.replace(foreign_line + "\n", "", 1) == edited, why(box, out)
    assert pending() == [], why(box, f"{pending()}")
    for where, records in (("журнал задачи", details(task_id, NOT_APPLIED)),
                           ("журнал пульта", pult_details(NOT_APPLIED))):
        assert any(key in d and expected in d and verdict["found"] in d for d in records), (
            why(box, f"{where}: {records}; found={verdict['found']!r}"))
    assert NOT_APPLIED in out, why(box, out)


def test_ac8_push_refusal_keeps_mismatched_record_held(box):
    """Отказ отправки пакета — несовпавшая запись остаётся удержанной вместе с посторонней.

    Сценарий: запись `kill` удержана, строку в `origin` поправили на
    «закрыто <другой>»; рядом посторонняя запись; хук `origin` отвергает
    любую запись. `note --flush` — обе записи по-прежнему удержаны.

    Ловит мутацию: несовпавшая запись снимается до успешной отправки
    пакета — при отказе push она потеряна.
    """
    key = box.keys[box.rng.choice(VALID_ROWS)]
    task_id = linked_task(box, key)
    note("--flush")
    kill(task_id)
    push_origin(box, lambda text: set_row_cell(text, key, f"закрыто {ulid(box.rng)}"))
    foreign, _line = foreign_insert(box)
    hold_raw(foreign, first=False)
    held = pending()
    assert len(held) == 2, why(box, f"{held}")
    install_hook(box, REJECT_ALL_HOOK)

    out, exc, _ = note("--flush")

    assert pending() == held, why(box, out)


def test_ac8_plain_set_state_replaces_whole_cell(box):
    """Запись `set-state` без ожидаемого начала заменяет последнюю ячейку целиком, как раньше.

    Сценарий: удержана запись `{kind: set-state, key, text}` без иных
    полей по строке «отложено: слияние соседней задачи». `note --flush` —
    последняя ячейка строки в `origin/main` равна тексту записи, хвоста
    прежней ячейки нет.

    Ловит мутацию: узел доставки применяет правило ожидаемого начала и к
    записям без него (пустое ожидаемое — замена только начала, хвост
    «слияние соседней задачи» остаётся).
    """
    key = box.keys["отложено"]
    text = f"новое состояние {tag(box.rng)}"
    hold_raw({"kind": "set-state", "key": key, "text": text}, first=True)

    out, exc, _ = note("--flush")

    delivered = origin_text(box)
    lines = [line for line in delivered.split("\n") if key in line]
    assert len(lines) == 1 and lines[0].endswith(f"| {text} |"), why(box, f"{lines}\n{out}")
    assert pending() == [], why(box, out)


# --------------------------------------------------------------------- AC-9

def hold_failure(box, kind: str):
    """Сбой удержания: подмена `notes.hold_backlog_state`, поднимающая `SystemExit`, либо каталог удержанных записей недоступен на запись (на его месте файл)."""
    if kind == "SystemExit":
        reason = f"сбой удержания {tag(box.rng)}"
        return mock.patch.object(notes, "hold_backlog_state",
                                 side_effect=SystemExit(reason)), [reason]
    held = config.ROOT / ".artel" / "notes-pending"
    if held.exists():
        shutil.move(str(held), str(box.root / ".artel" / f"убрано-{box.seed}"))
    held.parent.mkdir(parents=True, exist_ok=True)
    held.write_text("не каталог", encoding="utf-8")
    reasons = [os.strerror(code) for code in (errno.EEXIST, errno.ENOTDIR,
                                              errno.EACCES, errno.EPERM)]
    return contextlib.nullcontext(), reasons


@pytest.mark.parametrize("kind", ["SystemExit", "ошибка файловой системы"])
def test_ac9_hold_failure_keeps_new(box, kind):
    """Сбой удержания при `new` — задача заведена, команда без отказа, журнал и вывод называют причину.

    Сценарий: удержание записи заведения завершается `SystemExit` (подмена
    `notes.hold_backlog_state`) либо ошибкой файловой системы (на месте
    каталога удержанных записей — файл). `new --backlog` — без
    `SystemExit`, задача есть; в журнале задачи «строка бэклога: запись не
    удержана» с ключом, состоянием `в задаче <id>` и причиной; вывод
    называет причину.

    Ловит мутацию: перехват только `Exception` — `SystemExit` удержания
    обрывает `new`; сбой удержания прерывает заведение.
    """
    key = box.keys[box.rng.choice(VALID_ROWS)]
    ids = task_ids()
    patch, reasons = hold_failure(box, kind)

    with patch:
        out, exc, task_id = new(key)

    assert exc is None, why(box, out)
    created = task_ids() - ids
    assert len(created) == 1, why(box, out)
    task_id = created.pop()
    records = details(task_id, NOT_HELD)
    assert any(key in d and f"в задаче {task_id}" in d and any(r in d for r in reasons)
               for d in records), why(box, f"{records}")
    assert any(r in out for r in reasons), why(box, out)


@pytest.mark.parametrize("kind", ["SystemExit", "ошибка файловой системы"])
def test_ac9_hold_failure_keeps_kill_cleanup(box, kind):
    """Сбой удержания при `kill` — задача `killed`, lease снят, коммит закрытия записан, рабочая копия и ветка убраны.

    Сценарий: задача заведена `new --backlog`; удержание записи закрытия
    завершается `SystemExit` либо ошибкой файловой системы. `kill` — без
    `SystemExit`; `killed`; lease нет; в журнале «коммит закрытия»; ветки
    задачи и её рабочей копии в клоне нет; в журнале «строка бэклога:
    запись не удержана» с ключом, состоянием `открыто` и причиной; вывод
    называет причину.

    Ловит мутацию: перехват только `Exception`; сбой удержания стоит до
    коммита закрытия или уборки и прерывает их.
    """
    key = box.keys[box.rng.choice(VALID_ROWS)]
    task_id = linked_task(box, key)
    patch, reasons = hold_failure(box, kind)

    with patch:
        out, exc, _ = kill(task_id)

    assert exc is None, why(box, out)
    assert store.get_task(store.db(), task_id)["state"] == "killed", why(box, out)
    assert store.lease_row(store.db(), task_id) is None, why(box, out)
    assert snapshot.CLOSING_ACTION in actions(task_id), why(box, actions(task_id))
    clone = str(box.clone)
    assert task_id.lower() not in box.git("-C", clone, "for-each-ref", "refs/heads/"), why(box, out)
    assert task_id not in box.git("-C", clone, "worktree", "list", "--porcelain"), why(box, out)
    records = details(task_id, NOT_HELD)
    state = notes.closing_backlog_state(task_id, "killed")
    assert any(key in d and state in d and any(r in d for r in reasons) for d in records), (
        why(box, f"{records}"))
    assert any(r in out for r in reasons), why(box, out)


@pytest.mark.parametrize("kind", ["SystemExit", "ошибка файловой системы"])
def test_ac9_hold_failure_keeps_done_closing(box, kind):
    """Сбой удержания в узле закрытия `done` — узел доходит до конца: коммит закрытия записан, журнал и вывод называют причину.

    Сценарий: задача заведена `new --backlog` и переведена в `done`;
    удержание записи закрытия завершается `SystemExit` (подмена
    `notes.hold_backlog_state`) либо ошибкой файловой системы.
    `cleanup.commit_closing` — без `SystemExit`; задача `done`; в журнале
    «коммит закрытия»; в журнале «строка бэклога: запись не удержана» с
    ключом, состоянием `закрыто <id>` и причиной; вывод называет причину.

    Ловит мутацию: перехват только `Exception` — `SystemExit` удержания
    обрывает узел закрытия; удержание стоит до коммита закрытия и сбой
    его прерывает.
    """
    key = box.keys[box.rng.choice(VALID_ROWS)]
    task_id = linked_task(box, key)
    patch, reasons = hold_failure(box, kind)

    with patch:
        out, exc, _ = close_done(task_id)

    assert exc is None, why(box, out)
    assert store.get_task(store.db(), task_id)["state"] == "done", why(box, out)
    assert snapshot.CLOSING_ACTION in actions(task_id), why(box, actions(task_id))
    records = details(task_id, NOT_HELD)
    state = notes.closing_backlog_state(task_id, "done")
    assert any(key in d and state in d and any(r in d for r in reasons) for d in records), (
        why(box, f"{records}"))
    assert any(r in out for r in reasons), why(box, out)


@pytest.mark.parametrize("outcome", ["killed", "done"])
def test_ac9_task_without_link_touches_no_backlog(box, outcome):
    """Задача без связи: `new` и закрытие (`kill` либо узел закрытия `done`) не читают файл бэклога, не зовут удержание и записей не создают.

    Сценарий: `new` без параметра и закрытие этой задачи под шпионом git и
    записывающей подменой `notes.hold_backlog_state`. Ни один git-вызов не
    называет `docs/backlog.md`, подмена не вызвана, удержание пусто.

    Ловит мутацию: обращение к файлу бэклога и удержание у каждой задачи
    (связь ищется и там, где её нет).
    """
    with mock.patch.object(notes, "hold_backlog_state") as hold, git_spy() as calls:
        out, exc, task_id = new(title="Задача без связи")
        assert exc is None, why(box, out)
        out, exc, _ = close(task_id, outcome)
        assert exc is None, why(box, out)

    touched = [c for c in calls if any(BACKLOG in a for a in c)]
    assert touched == [], why(box, f"{touched}")
    hold.assert_not_called()
    assert pending() == [], why(box, f"{pending()}")
