"""Отпечаток состояния песочницы: `_shared_state_changes` называет именно изменённую часть, ссылка `repo -> root` не разыменовывается.

Группа: долгоживущий
Зелёный с рождения: помощники отпечатка `shared_state_snapshot` и `_shared_state_changes` уже есть в `tests/sandbox.py`, задача их сохраняет — файл заменяет единственную проверку названий частей из снимаемого файла общей фикстуры (задача 01M6XHM9QHEGDQ6FRA5Y8G12AQ, 17 случаев по тем же именам).

Каждый вариант идёт на свежей песочнице `OriginRealGitSandbox` (фикстура
`origin_real_git`; origin заводится только вариантом `origin_push`):
отпечаток до варианта, подготовка, отпечаток, изменение, отпечаток;
в `finally` вариант снимает изменение и подготовку (процесс завершается
и собирается, окружение, текущий каталог и атрибут `config` возвращаются),
затем отпечаток после варианта сверяется с отпечатком до него. Имена
веток, тегов, файлов, переменных и атрибут `config` выбираются случайно,
зерно печатается и входит в текст провала.
"""
import os
import random
import re
import sqlite3
import string
import subprocess

import pytest

from orchestrator import config, store
from tests.sandbox import _shared_state_changes, shared_state_snapshot

pytestmark = pytest.mark.size("medium")


class Ctx:
    """Значения варианта и сохранённое для уборки."""

    def __init__(self, sb, rng):
        self.sb = sb
        self.name = "".join(rng.choice(string.ascii_lowercase)
                            for _ in range(8))
        self.upper = self.name.upper()
        self.task = f"T{rng.randrange(100, 1000)}{self.name}"
        self.attr = rng.choice(sorted(type(sb).PATCHED_ATTRS))
        self.rng = rng
        self.root = os.path.realpath(sb.root)
        self.saved = {}


def quiet_git(sb, *args):
    """git уборки: отказ git (ветки уже нет) уборку не обрывает — остаток
    поймает сверка отпечатков после варианта."""
    try:
        sb.git(*args)
    except AssertionError:
        pass


def plain_db():
    """Соединение с БД пульта песочницы без `store.db()`: тот при открытии
    мигрирует схему и сеет счётчики — это изменение не варианта."""
    conn = sqlite3.connect(config.DB)
    conn.row_factory = sqlite3.Row
    return conn


def save_db(ctx):
    """Копия БД пульта песочницы в памяти; уборка возвращает БД целиком."""
    copy = sqlite3.connect(":memory:")
    conn = plain_db()
    try:
        conn.backup(copy)
    finally:
        conn.close()
    ctx.saved["db"] = copy


def restore_db(ctx):
    copy = ctx.saved.pop("db", None)
    if copy is None:
        return
    conn = plain_db()
    try:
        copy.backup(conn)
    finally:
        conn.close()
        copy.close()


def insert_row(ctx, title="x"):
    conn = plain_db()
    try:
        store.insert_task(conn, ctx.task, title, "in_dev", "task/t",
                          config.DEFAULT_TARGET, 1.0)
    finally:
        conn.close()


def nothing(ctx):
    pass


# --- таблицы БД

def change_new_row(ctx):
    insert_row(ctx)


def prepare_row(ctx):
    save_db(ctx)
    insert_row(ctx, "before")


def change_row(ctx):
    conn = plain_db()
    try:
        store.update_task(conn, ctx.task, title=f"after-{ctx.name}")
    finally:
        conn.close()


def undo_row(ctx):
    restore_db(ctx)


# --- ссылки и HEAD

def prepare_head(ctx):
    ctx.saved["branch"] = ctx.sb.git("symbolic-ref", "--short", "HEAD").strip()
    ctx.saved["sha"] = ctx.sb.git("rev-parse", "HEAD").strip()


def change_new_commit(ctx):
    ctx.sb.git("commit", "-q", "--allow-empty", "-m", ctx.name)


def undo_new_commit(ctx):
    if "sha" in ctx.saved:
        quiet_git(ctx.sb, "update-ref", f"refs/heads/{ctx.saved['branch']}",
                  ctx.saved["sha"])


def change_branch_and_tag(ctx):
    ctx.sb.git("branch", f"b-{ctx.name}")
    ctx.sb.git("tag", f"t-{ctx.name}")


def undo_branch_and_tag(ctx):
    quiet_git(ctx.sb, "branch", "-D", f"b-{ctx.name}")
    quiet_git(ctx.sb, "tag", "-d", f"t-{ctx.name}")


def prepare_origin(ctx):
    ctx.saved["origin"] = os.path.realpath(ctx.sb.add_origin())


def change_origin_push(ctx):
    ctx.sb.git("push", "-q", "origin", f"HEAD:refs/heads/o-{ctx.name}")


def undo_origin_push(ctx):
    quiet_git(ctx.sb, "push", "-q", "origin", "--delete", f"o-{ctx.name}")
    quiet_git(ctx.sb, "remote", "remove", "origin")


def prepare_head_switch(ctx):
    prepare_head(ctx)
    ctx.sb.git("branch", f"o-{ctx.name}")


def change_head_switch(ctx):
    ctx.sb.git("checkout", "-q", f"o-{ctx.name}")


def undo_head_switch(ctx):
    if "branch" in ctx.saved:
        quiet_git(ctx.sb, "checkout", "-q", ctx.saved["branch"])
    quiet_git(ctx.sb, "branch", "-D", f"o-{ctx.name}")


# --- индекс и рабочее дерево

def prepare_tracked(ctx):
    tracked = [p for p in ctx.sb.git("ls-files").splitlines()
               if p and p != ".gitignore"]
    assert tracked, "в песочнице нет отслеживаемого файла"
    ctx.saved["tracked"] = tracked[0]
    ctx.saved["bytes"] = (ctx.sb.root / tracked[0]).read_bytes()


def change_index(ctx):
    tracked = ctx.saved["tracked"]
    (ctx.sb.root / tracked).write_text(f"index {ctx.name}\n", encoding="utf-8")
    ctx.sb.git("add", tracked)


def undo_tracked(ctx):
    if "bytes" in ctx.saved:
        (ctx.sb.root / ctx.saved["tracked"]).write_bytes(ctx.saved["bytes"])
        quiet_git(ctx.sb, "add", ctx.saved["tracked"])


def change_worktree(ctx):
    (ctx.sb.root / ctx.saved["tracked"]).write_text(
        f"changed {ctx.name} {ctx.saved['bytes']!r}\n", encoding="utf-8")


def same_length_other(rng, old: bytes) -> bytes:
    while True:
        new = "".join(rng.choice(string.ascii_lowercase)
                      for _ in range(len(old))).encode()
        if new != old:
            return new


def change_worktree_same_length(ctx):
    path = ctx.sb.root / ctx.saved["tracked"]
    path.write_bytes(same_length_other(ctx.rng, ctx.saved["bytes"]))


def prepare_untracked(ctx):
    (ctx.sb.root / f"s-{ctx.name}.txt").write_text("aaaa", encoding="utf-8")


def change_untracked_same_length(ctx):
    (ctx.sb.root / f"s-{ctx.name}.txt").write_bytes(
        same_length_other(ctx.rng, b"aaaa"))


def undo_untracked(ctx):
    (ctx.sb.root / f"s-{ctx.name}.txt").unlink(missing_ok=True)


def change_new_file(ctx):
    (ctx.sb.root / f"n-{ctx.name}.txt").write_text("x", encoding="utf-8")


def undo_new_file(ctx):
    (ctx.sb.root / f"n-{ctx.name}.txt").unlink(missing_ok=True)


# --- окружение, текущий каталог, config, процессы

def change_env_new(ctx):
    os.environ[f"NEW_{ctx.upper}"] = "1"


def undo_env_new(ctx):
    os.environ.pop(f"NEW_{ctx.upper}", None)


def prepare_env_old(ctx):
    os.environ[f"OLD_{ctx.upper}"] = "old"


def change_env_changed(ctx):
    os.environ[f"OLD_{ctx.upper}"] = "changed"


def change_env_removed(ctx):
    del os.environ[f"OLD_{ctx.upper}"]


def undo_env_old(ctx):
    os.environ.pop(f"OLD_{ctx.upper}", None)


def prepare_cwd(ctx):
    ctx.saved["cwd"] = os.getcwd()
    assert os.path.realpath(ctx.saved["cwd"]) != ctx.root


def change_cwd(ctx):
    os.chdir(ctx.sb.root)


def undo_cwd(ctx):
    if "cwd" in ctx.saved:
        os.chdir(ctx.saved["cwd"])


def prepare_config(ctx):
    ctx.saved["config"] = getattr(config, ctx.attr)


def change_config(ctx):
    setattr(config, ctx.attr, ctx.sb.root / f"elsewhere-{ctx.name}")


def undo_config(ctx):
    if "config" in ctx.saved:
        setattr(config, ctx.attr, ctx.saved["config"])


def change_live_child(ctx):
    ctx.saved["proc"] = subprocess.Popen(["/bin/sleep", "30"],
                                         start_new_session=True)


def undo_live_child(ctx):
    proc = ctx.saved.get("proc")
    if proc is not None:
        proc.kill()
        proc.wait(timeout=10)


# Случай -> (подготовка, изменение, уборка, ожидаемые названия частей —
# регулярные выражения на элемент перечня целиком).
CASES = {
    "new_row": (save_db, change_new_row, undo_row,
                lambda c: [re.escape("таблица tasks")]),
    "changed_row": (prepare_row, change_row, undo_row,
                    lambda c: [re.escape("таблица tasks")]),
    "new_commit": (prepare_head, change_new_commit, undo_new_commit,
                   lambda c: [re.escape(
                       f"ссылка refs/heads/{c.saved['branch']} "
                       f"репозитория {c.root}")]),
    "branch_and_tag": (nothing, change_branch_and_tag, undo_branch_and_tag,
                       lambda c: [
                           re.escape(f"ссылка refs/heads/b-{c.name} "
                                     f"репозитория {c.root}"),
                           re.escape(f"ссылка refs/tags/t-{c.name} "
                                     f"репозитория {c.root}")]),
    "origin_push": (prepare_origin, change_origin_push, undo_origin_push,
                    lambda c: [re.escape(
                        f"ссылка refs/heads/o-{c.name} "
                        f"репозитория {c.saved['origin']}")]),
    "head_switch": (prepare_head_switch, change_head_switch, undo_head_switch,
                    lambda c: [re.escape(f"HEAD репозитория {c.root}")]),
    "index": (prepare_tracked, change_index, undo_tracked,
              lambda c: [re.escape(f"индекс репозитория {c.root}")]),
    "worktree": (prepare_tracked, change_worktree, undo_tracked,
                 lambda c: [re.escape(f"рабочее дерево репозитория {c.root}: "
                                      f"{c.saved['tracked']}")]),
    "worktree_same_length": (prepare_tracked, change_worktree_same_length,
                             undo_tracked,
                             lambda c: [re.escape(
                                 f"рабочее дерево репозитория {c.root}: "
                                 f"{c.saved['tracked']}")]),
    "untracked_same_length": (prepare_untracked, change_untracked_same_length,
                              undo_untracked,
                              lambda c: [re.escape(f"файл s-{c.name}.txt")]),
    "new_file": (nothing, change_new_file, undo_new_file,
                 lambda c: [re.escape(f"файл n-{c.name}.txt")]),
    "env_new": (nothing, change_env_new, undo_env_new,
                lambda c: [re.escape(f"переменная окружения NEW_{c.upper}")]),
    "env_changed": (prepare_env_old, change_env_changed, undo_env_old,
                    lambda c: [re.escape(
                        f"переменная окружения OLD_{c.upper}")]),
    "env_removed": (prepare_env_old, change_env_removed, undo_env_old,
                    lambda c: [re.escape(
                        f"переменная окружения OLD_{c.upper}")]),
    "cwd": (prepare_cwd, change_cwd, undo_cwd,
            lambda c: [re.escape("текущий каталог")]),
    "config_attr": (prepare_config, change_config, undo_config,
                    lambda c: [re.escape(f"атрибут config.{c.attr}")]),
    "live_child": (nothing, change_live_child, undo_live_child,
                   lambda c: [rf"процесс {c.saved['proc'].pid} \S*sleep 30"]),
}


@pytest.mark.parametrize("case", [
    "new_row", "changed_row", "new_commit", "branch_and_tag", "origin_push",
    "head_switch", "index", "worktree", "worktree_same_length",
    "untracked_same_length", "new_file", "env_new", "env_changed",
    "env_removed", "cwd", "config_attr", "live_child",
])
def test_ac1_change_names_its_own_part(origin_real_git, case):
    """Изменение одной части состояния даёт перечень, называющий именно эту часть; вариант убирает за собой.

    Сценарий: отпечаток `shared_state_snapshot` до варианта, подготовка
    случая, отпечаток «до», изменение, отпечаток «после»;
    `_shared_state_changes(до, после)` непуст и среди его элементов есть
    название своей части целиком: таблица `tasks`; ссылка `refs/heads/…`/
    `refs/tags/…` с настоящим путём корня; у `origin_push` — ссылка с
    настоящим путём голого origin, а не корня; HEAD, индекс, рабочее
    дерево с путём файла; файл; переменная окружения; текущий каталог;
    атрибут `config`; процесс с pid. В `finally` изменение и подготовка
    сняты: процесс `live_child` убит и собран (`wait`), окружение, текущий
    каталог, атрибут `config` возвращены; отпечаток после варианта равен
    отпечатку до него, перечень между ними пуст.

    Ловит мутацию: `_shared_state_changes` всегда отдаёт `[]` — перечень
    пуст во всех 17 вариантах.
    Ловит мутацию: локальный origin не входит в отпечаток (адреса удалённых
    не обходятся) — у `origin_push` нет ссылки с путём origin.
    Ловит мутацию: рабочее дерево и файлы — путь и размер без содержимого —
    `worktree_same_length` и `untracked_same_length` дают пустой перечень.
    Ловит мутацию: варианты перепутаны местами
    (перечень называет часть другого варианта, например «HEAD» вместо
    «индекс») — своего названия в перечне нет.
    Ловит мутацию: вариант оставляет живой процесс или изменённое окружение
    — отпечаток после варианта не равен отпечатку до него, процесс не
    собран.
    """
    seed = random.randrange(2 ** 32)
    print(f"зерно: {seed}")
    sb = origin_real_git
    ctx = Ctx(sb, random.Random(seed))
    prepare, change, undo, expected = CASES[case]
    reference = shared_state_snapshot(sb)
    try:
        prepare(ctx)
        before = shared_state_snapshot(sb)
        change(ctx)
        after = shared_state_snapshot(sb)
        patterns = expected(ctx)
    finally:
        undo(ctx)
    restored = shared_state_snapshot(sb)
    changes = _shared_state_changes(before, after)
    context = f"зерно: {seed}; {case}: {changes}"
    assert changes, context
    for pattern in patterns:
        assert any(re.fullmatch(pattern, item) for item in changes), \
            f"{context}; нет «{pattern}»"
    if case == "origin_push":
        assert ctx.saved["origin"] != ctx.root, context
    proc = ctx.saved.get("proc")
    if proc is not None:
        assert proc.returncode is not None, f"{context}; процесс не собран"
    left = _shared_state_changes(reference, restored)
    assert left == [], f"зерно: {seed}; {case}: вариант оставил {left}"
    assert restored == reference, f"зерно: {seed}; {case}"


def test_ac1_no_change_gives_empty_list(origin_real_git, real_git):
    """Два отпечатка подряд без изменений дают пустой перечень.

    Сценарий: две песочницы — `OriginRealGitSandbox` и `RealGitSandbox`;
    для каждой два отпечатка подряд без действий между ними;
    `_shared_state_changes` отдаёт `[]`.

    Ловит мутацию: перечень называет части без сравнения значений (любой
    ключ отпечатка или процесс `ps` самого снимка) — перечень непуст.
    """
    for sb in (origin_real_git, real_git):
        first = shared_state_snapshot(sb)
        second = shared_state_snapshot(sb)
        assert _shared_state_changes(first, second) == []


def test_ac1_link_repo_to_root_recorded_not_followed(real_git):
    """Ссылка `repo -> root` записана в отпечатке самой ссылкой, обход по ней не идёт.

    Сценарий: песочница с `ARTEL_CLONE_IS_ROOT` — `config.PROJECTS/artel/repo`
    указывает на корень. В `files` отпечатка запись ссылки равна
    `("link", os.lstat(ссылка).st_size, os.readlink(ссылка))` — порядок
    полей `_snapshot_entry`; ключей под ссылкой (`<ссылка>/…`) нет.

    Ловит мутацию: запись ссылки снимается с разыменованием (`os.stat`) или обход идёт по ссылке (`followlinks=True`) — размер записи равен размеру каталога корня, а не ссылки, либо под ссылкой появляются ключи.
    """
    sb = real_git
    link = config.PROJECTS / config.DEFAULT_TARGET / "repo"
    assert type(sb).ARTEL_CLONE_IS_ROOT and link.is_symlink()
    rel = link.relative_to(sb.root).as_posix()
    files = shared_state_snapshot(sb)["files"]
    assert files.get(rel) == ("link", os.lstat(link).st_size,
                              os.readlink(link)), files.get(rel)
    under = [key for key in files if key.startswith(rel + "/")]
    assert under == [], under[:5]
