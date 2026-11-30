"""Строка `doctor` `backlog-task-rows` на клоне артели: подключение, пропуск, без сети и без записи.

Группа: долгоживущий
Красен до реализации: функции `misc_checks.check_backlog_task_rows` ещё нет — обращение к атрибуту модуля в теле теста падает `AttributeError`, а в `all_checks` нет строки `backlog-task-rows`.

Связка, которую держит файл: «вершина `origin/main`, известная клону
артели, — БД задач пульта — удержанные записи `note` — строка `doctor`».
Песочница — фикстура `real_git` (`tests.sandbox.RealGitSandbox`): bare
`origin` от главной копии, клон артели заводится из него
(`clone_artel_from_origin`, как его заводит `init`). Правки в `origin` после
заведения клона идут из отдельного каталога-толкателя, а не из главной копии:
главная копия несёт свой, отличный от `origin`, `docs/backlog.md`, и чтение
файла из неё видно по исходу. Неизменность состояния вокруг вызова строки —
отпечатком `tests.sandbox.shared_state_snapshot` (БД, репозитории под корнем
и их локальные `origin`, файлы корня с каталогом удержанных записей,
дочерние процессы). Идентификаторы задач — от зерна `random`, зерно
печатается и входит в текст провала.
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import config, doctor, store
from orchestrator.doctor import misc_checks
from tests.sandbox import (_shared_state_changes, clone_artel_from_origin,
                           init_bare_origin, shared_state_snapshot)

pytestmark = pytest.mark.size("medium")

CHECK = "backlog-task-rows"
BACKLOG = "docs/backlog.md"
CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
NETWORK_GIT = {"clone", "fetch", "push", "pull", "ls-remote"}
IDENTITY = ("-c", "user.email=artel@example.invalid", "-c", "user.name=artel tests")


def ulid(rng) -> str:
    return "01" + "".join(rng.choice(CROCKFORD) for _ in range(24))


def backlog_text(rows: list) -> str:
    """Документ из трёх таблиц; `rows` — (таблица, последняя ячейка) строк в порядке файла."""
    tables = {
        "копилка": ["## Копилка", "", "| П | Дата | Наблюдение | Где | Состояние |",
                    "|---|---|---|---|---|"],
        "бэклог": ["## Бэклог", "",
                   "| П | Кандидат | Суть | Рамка | Зоны | Условие старта |",
                   "|---|---|---|---|---|---|"],
        "очередь": ["## Очередь Оператора", "", "| П | Действие | Условие |",
                    "|---|---|---|"],
    }
    for n, (table, last) in enumerate(rows):
        if table == "копилка":
            cells = ["2", "01.01", f"наблюдение {n}", "orchestrator/x.py", last]
        elif table == "бэклог":
            cells = ["2", f"кандидат {n}", "суть", "$10", "orchestrator/a.py", last]
        else:
            cells = ["2", f"действие {n}", last]
        tables[table].append("| " + " | ".join(cells) + " |")
    lines = ["# Бэклог пульта", ""]
    for body in tables.values():
        lines += [*body, ""]
    return "\n".join(lines)


@pytest.fixture
def box(real_git):
    """Главная копия, bare `origin`, клон артели из него и толкатель правок `origin`.

    `origin/main` — коммит с `box.initial` в `docs/backlog.md`; главная копия
    после этого коммитит у себя (без push) документ-обманку без строк
    «в задаче». Задачи БД заводит тест. Зерно печатается.
    """
    real_git.seed = random.randrange(1 << 32)
    print(f"зерно: {real_git.seed}")
    real_git.rng = random.Random(real_git.seed)
    real_git.origin = Path(tempfile.mkdtemp())
    real_git.pusher = Path(tempfile.mkdtemp()) / "pusher"
    init_bare_origin(real_git.origin, real_git.git)
    real_git.git("remote", "add", "origin", str(real_git.origin))
    real_git.initial = backlog_text([("бэклог", "сразу")])
    (real_git.root / "docs").mkdir(exist_ok=True)
    (real_git.root / BACKLOG).write_text(real_git.initial, encoding="utf-8")
    real_git.git("add", "-A")
    real_git.git("commit", "-q", "-m", "backlog")
    real_git.git("push", "-q", "origin", f"{config.MAIN_BRANCH}:{config.MAIN_BRANCH}")
    real_git.clone = clone_artel_from_origin(real_git.origin)
    real_git.git("clone", "-q", str(real_git.origin), str(real_git.pusher))
    (real_git.root / BACKLOG).write_text(
        backlog_text([("копилка", "открыто")]), encoding="utf-8")
    real_git.git("commit", "-q", "-am", "обманка главной копии")
    real_git.conn = store.db()
    yield real_git
    shutil.rmtree(real_git.origin, ignore_errors=True)
    shutil.rmtree(real_git.pusher.parent, ignore_errors=True)


def push_backlog(box, text: str | None) -> None:
    """Коммит в `origin/main` из толкателя: новый текст документа либо его удаление."""
    path = box.pusher / BACKLOG
    box.git("-C", str(box.pusher), "pull", "-q", "--ff-only")
    if text is None:
        box.git("-C", str(box.pusher), "rm", "-q", BACKLOG)
    else:
        path.write_text(text, encoding="utf-8")
        box.git("-C", str(box.pusher), "add", BACKLOG)
    box.git("-C", str(box.pusher), *IDENTITY, "commit", "-q", "-m", "правка бэклога")
    box.git("-C", str(box.pusher), "push", "-q", "origin", config.MAIN_BRANCH)


def fetch_clone(box) -> None:
    """Клон узнаёт новую вершину только `git fetch` — без checkout и merge."""
    box.git("-C", str(box.clone), "fetch", "-q", "origin")


def known_tip(box) -> str:
    return box.git("-C", str(box.clone), "rev-parse",
                   f"refs/remotes/origin/{config.MAIN_BRANCH}").strip()


def add_task(box, state: str, task_id: str | None = None) -> str:
    task_id = task_id or ulid(box.rng)
    store.insert_task(box.conn, task_id, "Задача", state,
                      f"task/{task_id.lower()}", config.DEFAULT_TARGET, 10.0)
    return task_id


def hold_set_state(box, key: str, text: str) -> None:
    """Удержанная запись `note --set-state` — файлом каталога удержанных записей."""
    held = config.ROOT / ".artel" / "notes-pending"
    held.mkdir(parents=True, exist_ok=True)
    name = f"{1700000000000 + box.rng.randrange(10 ** 9):013d}-{box.rng.randrange(16 ** 8):08x}.json"
    (held / name).write_text(json.dumps(
        {"kind": "set-state", "key": key, "text": text}, ensure_ascii=False),
        encoding="utf-8")


def checked(sandbox):
    """(строка проверки, изменения состояния) вызова `check_backlog_task_rows(conn)`."""
    before = shared_state_snapshot(sandbox)
    check = misc_checks.check_backlog_task_rows(store.db())
    return check, _shared_state_changes(before, shared_state_snapshot(sandbox))


def local_command(argv) -> bool:
    """Локальный процесс песочницы: `ps`, интерпретатор Python, git без сети."""
    if not isinstance(argv, (list, tuple)) or not argv:
        return False
    words = [os.fsdecode(a) for a in argv]
    name = Path(words[0]).name
    if name == "git":
        return not NETWORK_GIT & set(words[1:])
    return name == "ps" or name.startswith("python") or words[0] == sys.executable


def doctor_lines(conn) -> list:
    """`all_checks(conn)`: внешние процессы и сетевой git песочницы не запускаются."""
    real_run, real_popen = subprocess.run, subprocess.Popen

    def run(argv, *args, **kwargs):
        if local_command(argv):
            return real_run(argv, *args, **kwargs)
        empty = b"" if not (kwargs.get("text") or kwargs.get("encoding")
                            or kwargs.get("universal_newlines")) else ""
        return subprocess.CompletedProcess(argv, 127, empty, empty)

    def popen(argv, *args, **kwargs):
        if local_command(argv):
            return real_popen(argv, *args, **kwargs)
        raise FileNotFoundError(f"песочница: внешний процесс {argv!r} не запускается")

    with mock.patch.object(subprocess, "run", run), \
            mock.patch.object(subprocess, "Popen", popen):
        return doctor.all_checks(conn)


def parts(text: str) -> set:
    """Части текста строки без учёта порядка: слова без знаков препинания по краям."""
    return {word.strip(";,.:()«»") for word in text.split()} - {""}


def has_number(detail: str, number: int) -> bool:
    return re.search(rf"(?<!\d){number}(?!\d)", detail) is not None


# --------------------------------------------------------------------- AC-3

def test_ac3_warn_then_ok_after_fetch_and_listed_once(box):
    """Шесть строк «в задаче» в известной клону вершине: `warn` с пятью расхождениями, после fetch — `ok`.

    Сценарий: в `origin/main` строки с задачами в `in_dev`, `done`,
    `killed`, поделённой на две части, с неизвестным идентификатором и с
    началом идентификатора существующей задачи; главная копия несёт
    документ-обманку без строк «в задаче». Строка `backlog-task-rows` —
    `warn`: пять расхождений, строки `in_dev` нет, у `done` и `killed` —
    команды с полным идентификатором, у поделённой — обе части без команды,
    у двух последних — «задачи нет в базе»; статус и части текста равны
    выводу `backlog_task_rows_verdict` на том же тексте, задачах и удержанных
    записях. Затем `origin` получает документ с одной строкой «в задаче», а
    клон — только `git fetch`: строка `ok` с числом 1. В `all_checks` строка
    ровно одна. Состояние песочницы вокруг вызовов строки не меняется.

    Ловит мутацию: проверка не подключена к `all_checks`; файл читается из
    главной копии, а не из клона; читается рабочее дерево клона вместо
    вершины `origin/main`; задача ищется по началу идентификатора; на
    отсутствующей задаче `store.get_task` завершает процесс.
    """
    live, done, killed = add_task(box, "in_dev"), add_task(box, "done"), add_task(box, "killed")
    divided = add_task(box, "killed")
    part1, part2 = add_task(box, "in_dev"), add_task(box, "spec_writing")
    store.update_task(box.conn, divided, closed_as=store.CLOSED_AS_DIVIDED)
    store.update_task(box.conn, part1, parent_task_id=divided)
    store.update_task(box.conn, part2, parent_task_id=divided)
    other = add_task(box, "done")
    unknown, prefix = ulid(box.rng), other[:12]
    text = backlog_text([("копилка", f"в задаче {live}"),
                         ("копилка", f"в задаче {done}"),
                         ("бэклог", f"в задаче {killed}, ждёт"),
                         ("бэклог", f"в задаче {divided}"),
                         ("очередь", f"в задаче {unknown}"),
                         ("очередь", f"в задаче {prefix}.")])
    push_backlog(box, text)
    fetch_clone(box)
    box.git("-C", str(box.clone), "merge", "-q", "--ff-only",
            f"origin/{config.MAIN_BRANCH}")
    msg = f"зерно: {box.seed}"

    check, changes = checked(box)
    assert changes == [], f"{msg}; {changes}"
    assert check.name == CHECK, f"{msg}; {check}"
    assert check.status == "warn", f"{msg}; {check}"
    detail = check.detail
    assert has_number(detail, 5), f"{msg}; {detail}"
    assert live not in detail, f"{msg}; {detail}"
    assert f'note --set-state "в задаче {done}" --text "закрыто {done}"' in detail, f"{msg}; {detail}"
    assert f'note --set-state "в задаче {killed}" --text "открыто"' in detail, f"{msg}; {detail}"
    assert part1 in detail and part2 in detail, f"{msg}; {detail}"
    assert f'--set-state "в задаче {divided}' not in detail, f"{msg}; {detail}"
    assert "задачи нет в базе" in detail, f"{msg}; {detail}"
    assert unknown in detail and prefix in detail, f"{msg}; {detail}"
    for absent in (unknown, prefix):
        assert f'--set-state "в задаче {absent}' not in detail, f"{msg}; {detail}"

    tasks = {
        live: {"state": "in_dev", "divided": False, "parts": []},
        done: {"state": "done", "divided": False, "parts": []},
        killed: {"state": "killed", "divided": False, "parts": []},
        divided: {"state": "killed", "divided": True,
                  "parts": [[part2, "spec_writing"], [part1, "in_dev"]]},
        part1: {"state": "in_dev", "divided": False, "parts": []},
        part2: {"state": "spec_writing", "divided": False, "parts": []},
        other: {"state": "done", "divided": False, "parts": []},
    }
    expected = misc_checks.backlog_task_rows_verdict(text, tasks, [])
    assert check.status == expected["status"], f"{msg}; {check}; {expected}"
    assert parts(check.detail) == parts(expected["detail"]), f"{msg}; {check}; {expected}"

    push_backlog(box, backlog_text([("бэклог", f"в задаче {live}")]))
    fetch_clone(box)
    check, changes = checked(box)
    assert changes == [], f"{msg}; {changes}"
    assert (check.name, check.status) == (CHECK, "ok"), f"{msg}; {check}"
    assert has_number(check.detail, 1), f"{msg}; {check}"

    listed = [c for c in doctor_lines(box.conn) if c.name == CHECK]
    assert len(listed) == 1, f"{msg}; {listed}"


def test_ac4_held_record_reaches_check_line(box):
    """Удержанная запись `set-state` на строке задачи в `done` — строка `doctor` называет `note --flush`.

    Сценарий: в вершине `origin/main` клона строка «в задаче X», задача X в
    `done`; в каталоге удержанных записей песочницы лежит запись вида
    `set-state` с ключом `в задаче X`. Строка `backlog-task-rows` — `warn`,
    называет `note --flush` и не называет `note --set-state "в задаче X"`;
    каталог удержанных записей после вызова тот же.

    Ловит мутацию: подключение передаёт в правило пустой список удержанных
    записей.
    """
    done = add_task(box, "done")
    push_backlog(box, backlog_text([("копилка", f"в задаче {done}")]))
    fetch_clone(box)
    hold_set_state(box, f"в задаче {done}", f"закрыто {done}")
    check, changes = checked(box)
    msg = f"зерно: {box.seed}; {check}"
    assert changes == [], f"{msg}; {changes}"
    assert check.status == "warn", msg
    assert "note --flush" in check.detail, msg
    assert f'note --set-state "в задаче {done}"' not in check.detail, msg


# --------------------------------------------------------------------- AC-5

@pytest.mark.parametrize("case", [
    "клона нет", "вершина origin/main клону неизвестна", "в вершине нет файла"])
def test_ac5_unreadable_file_is_skip(box, case):
    """Файл не прочитан — строка `skip` с непустой причиной, без исключения и без записи.

    Сценарий: в рабочем дереве клона и в его ветке `main` лежит документ со
    строкой задачи в `done`, но файл из вершины `origin/main` не читается:
    каталога клона нет; ссылки `refs/remotes/origin/main` в клоне нет; в
    известной клону вершине файла нет (удалён коммитом в `origin`, клон
    получил его `git fetch`). Строка `backlog-task-rows` — `skip` с непустой
    причиной, состояние песочницы вокруг вызова то же; при «клона нет» в
    `all_checks` эта строка тоже `skip`.

    Ловит мутацию: статус `warn` на непрочитанном файле (чтение рабочего
    дерева или ветки `main` клона вместо вершины); исключение проверки
    роняет перечень `all_checks`.
    """
    done = add_task(box, "done")
    push_backlog(box, backlog_text([("копилка", f"в задаче {done}")]))
    fetch_clone(box)
    box.git("-C", str(box.clone), "merge", "-q", "--ff-only",
            f"origin/{config.MAIN_BRANCH}")
    if case == "клона нет":
        shutil.rmtree(box.clone)
    elif case == "вершина origin/main клону неизвестна":
        box.git("-C", str(box.clone), "update-ref", "-d",
                f"refs/remotes/origin/{config.MAIN_BRANCH}")
    else:
        push_backlog(box, None)
        fetch_clone(box)
    check, changes = checked(box)
    msg = f"зерно: {box.seed}; {case}; {check}"
    assert changes == [], f"{msg}; {changes}"
    assert (check.name, check.status) == (CHECK, "skip"), msg
    assert check.detail.strip(), msg
    if case == "клона нет":
        listed = [c for c in doctor_lines(box.conn) if c.name == CHECK]
        assert [c.status for c in listed] == ["skip"], f"{msg}; {listed}"


def test_ac5_clone_dir_not_a_repository_is_skip_like_no_clone(tmp_root):
    """Каталог клона есть, но это не репозиторий git — тот же исход `skip`, что без клона.

    Сценарий: песочница `tmp_root`, корень которой и все родительские
    каталоги — не репозитории git. Сначала каталога клона нет — строка
    `skip`; затем на его месте обычный каталог с `docs/backlog.md`, где
    строка задачи в `done`. Строка снова `skip` с непустой причиной, чужой
    репозиторий выше не читается, состояние вокруг вызова то же.

    Ловит мутацию: каталог клона читается как обычный каталог файлов либо
    git ищет репозиторий в родительских каталогах; проверка падает
    исключением на каталоге без `.git`.
    """
    seed = random.randrange(1 << 32)
    print(f"зерно: {seed}")
    store.create_schema(store.db())
    conn = store.db()
    done = ulid(random.Random(seed))
    store.insert_task(conn, done, "Задача", "done", f"task/{done.lower()}",
                      config.DEFAULT_TARGET, 10.0)
    clone = config.PROJECTS / config.DEFAULT_TARGET / "repo"
    shutil.rmtree(clone, ignore_errors=True)
    assert not any((p / ".git").exists() for p in clone.parents), clone
    absent, changes = checked(tmp_root)
    assert changes == [], f"зерно: {seed}; {changes}"
    assert absent.status == "skip", f"зерно: {seed}; {absent}"
    (clone / "docs").mkdir(parents=True)
    (clone / BACKLOG).write_text(backlog_text([("копилка", f"в задаче {done}")]),
                                 encoding="utf-8")
    check, changes = checked(tmp_root)
    msg = f"зерно: {seed}; {check}"
    assert changes == [], f"{msg}; {changes}"
    assert (check.name, check.status) == (CHECK, absent.status), msg
    assert check.detail.strip(), msg


# --------------------------------------------------------------------- AC-6

def test_ac6_newer_origin_commit_not_fetched(box):
    """Коммит в `origin` новее известной клону вершины: строка показывает прежнее содержимое, ссылка клона та же.

    Сценарий: известная клону вершина несёт строку «в задаче X» (X в
    `done`); затем в `origin` уходит коммит, где строки нет, а клон его не
    получал. Строка `backlog-task-rows` — по-прежнему `warn` с X;
    `refs/remotes/origin/main` клона после вызова та же; прочее состояние
    песочницы тоже.

    Ловит мутацию: проверка делает `git fetch` за свежим файлом перед
    чтением.
    """
    done = add_task(box, "done")
    push_backlog(box, backlog_text([("копилка", f"в задаче {done}")]))
    fetch_clone(box)
    push_backlog(box, backlog_text([("копилка", "открыто")]))
    tip = known_tip(box)
    check, changes = checked(box)
    msg = f"зерно: {box.seed}; {check}"
    assert changes == [], f"{msg}; {changes}"
    assert check.status == "warn", msg
    assert done in check.detail, msg
    assert known_tip(box) == tip, msg


def test_ac6_no_clone_is_not_created(box):
    """Клона артели нет, `origin` доступен и запись проекта читается — клон не заводится, строка `skip`.

    Сценарий: каталог клона удалён; запись артели в декларации проектов
    указывает на живой bare `origin`. После вызова строки каталога клона
    нет, статус `skip`, прочее состояние песочницы то же.

    Ловит мутацию: проверка заводит клон (`workspace.ensure_clone`), если
    его нет.
    """
    shutil.rmtree(box.clone)
    check, changes = checked(box)
    msg = f"зерно: {box.seed}; {check}"
    assert not box.clone.exists(), msg
    assert check.status == "skip", msg
    assert changes == [], f"{msg}; {changes}"


def test_ac6_local_worktree_edit_not_shown(box):
    """Локальная правка рабочего дерева клона без коммита строкой не показывается.

    Сценарий: в известной клону вершине строка «в задаче» с задачей в
    `in_dev`; в рабочем дереве клона `docs/backlog.md` дописан строкой
    «в задаче Y» с задачей Y в `done` без коммита. Строка
    `backlog-task-rows` — `ok`, идентификатора Y в ней нет; рабочее дерево
    клона после вызова то же (правка не снята и не закоммичена).

    Ловит мутацию: читается рабочее дерево клона вместо вершины
    `origin/main`; проверка «чинит» клон checkout'ом файла.
    """
    live, done = add_task(box, "in_dev"), add_task(box, "done")
    push_backlog(box, backlog_text([("бэклог", f"в задаче {live}")]))
    fetch_clone(box)
    box.git("-C", str(box.clone), "merge", "-q", "--ff-only",
            f"origin/{config.MAIN_BRANCH}")
    (box.clone / BACKLOG).write_text(
        backlog_text([("бэклог", f"в задаче {live}"), ("копилка", f"в задаче {done}")]),
        encoding="utf-8")
    check, changes = checked(box)
    msg = f"зерно: {box.seed}; {check}"
    assert changes == [], f"{msg}; {changes}"
    assert check.status == "ok", msg
    assert done not in check.detail, msg
