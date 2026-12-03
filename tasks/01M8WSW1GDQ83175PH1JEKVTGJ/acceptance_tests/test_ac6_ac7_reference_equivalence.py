"""Отказы записи и неизменность результата выкладки и записи против эталона прежней реализации (AC-6, AC-7).

Группа: разовый
Зелёный с рождения: AC-6 — на базе `update-index --cacheinfo` уже отказывает на пути с `..` и на конфликте «файл против каталога», и `write_commit` возвращает пустую строку; AC-7 — эталон и есть код базы, и на базе новая реализация совпадает с перенесённой прежней тривиально (раздел SPEC «Зелёный с рождения»).

Эталон — прежние `materialize_task_dir`, `materialize_from_branch` и
`write_commit`, перенесённые сюда (`reference_*`) как в
tests/test_01m5r45m0fqb2wvrhybrf81jm6_batched_reads.py. Отличия от
дословной копии — только в адресах имён: закрытое `_head(task_id, repo)`
— публичным `artifact_branch.ref_head(task_id)` (то же
`gitcmd.branch_head_sha` по `task_repo`), `acceptance._docs_revision` —
его телом через публичное `artifact_branch.git`; эталон выкладки планки
отдаёт набор файлов и ревизию вместо записи на диск (`_write_plank`
пишет текст UTF-8 как есть, помощник `_pult.py` сверяется отдельно —
строкой `DOCS_REVISION`).

Режимы песочниц AC-7:
(а) `real_git` — настоящий git, все деревья, запись с настоящим родителем;
(б) `SpyRun()` по умолчанию поверх `tmp_root` — `cat-file` и `ls-tree`
    получают пустой успех;
(в) `SpyRun(passthrough_unknown=True)` песочницы `tmp_root` — голова —
    настоящий коммит клона с документами, запись — с поддельным родителем;
(г) подмена `gitcmd.show`/`gitcmd.ls_tree_files` и (д) подмена `gitcmd.git`
    заглушкой `fake_git` — в клоне без объектов ссылки документов.
В (б)–(д) голова и ревизия ссылки задаются подменой
(`gitcmd.branch_head_sha`, ответ `rev-parse … ^{commit}`), в (б) и (д) —
ещё и `gitcmd.ls_tree_files` с непустым списком документов.
"""
import contextlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator import acceptance, artifact_branch, config, gitcmd  # noqa: E402
from tests.sandbox import SpyRun, fake_git  # noqa: E402

from _docs_plank import (PLANK_DIR, TASK, TASK_DIR, blob, build_commit,  # noqa: E402
                         disk_files, doc, gitlink, point_ref, ref_sha, run_git)


def plank(name: str) -> str:
    return f"{PLANK_DIR}/{name}"


# --- эталон -----------------------------------------------------------------

def reference_materialize_task_dir(task_id: str, dest_root: Path,
                                   role: str | None = None) -> str:
    repo = artifact_branch.task_repo(task_id)
    head = artifact_branch.ref_head(task_id)
    if not head:
        artifact_branch.restrict_materialized_notes(task_id, dest_root, role)
        return ""
    prefix = f"tasks/{task_id}/"
    paths = gitcmd.ls_tree_files(head, prefix.rstrip("/"), repo=repo)
    if paths is None:
        artifact_branch.restrict_materialized_notes(task_id, dest_root, role)
        return ""
    wanted = {}
    for rel in paths:
        if not rel.startswith(prefix):
            continue
        text, _ = gitcmd.show(head, rel, repo=repo)
        if text is not None:
            wanted[rel] = text
        elif role in artifact_branch.CHECKING_ROLES:
            raise OSError(f"документ ссылки не прочитан: {rel}")
    task_dir = dest_root / "tasks" / task_id
    if task_dir.is_dir():
        for path in sorted(task_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(dest_root).as_posix()
            if rel not in wanted:
                path.unlink()
    for rel, text in wanted.items():
        dest = dest_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
    artifact_branch.restrict_materialized_notes(task_id, dest_root, role)
    return head


def reference_plank(task_id: str, branch: str) -> tuple:
    """(набор файлов планки {путь от каталога планки: текст} или None —
    git не ответил на список, ревизия помощника)."""
    prefix = f"tasks/{task_id}/acceptance_tests/"
    res = artifact_branch.git(task_id, "rev-parse", "--verify", "--quiet",
                              f"{branch}^{{commit}}")
    revision = res.stdout.strip() if res is not None and res.returncode == 0 else ""
    source = revision or branch
    paths = artifact_branch.ls_tree(task_id, source,
                                    f"tasks/{task_id}/acceptance_tests")
    if paths is None:
        return None, revision
    wanted = {}
    for rel in paths:
        if not rel.startswith(prefix):
            continue
        text, _ = artifact_branch.show(task_id, source, rel)
        if text is not None:
            wanted[rel[len(prefix):]] = text
    return wanted, revision


def reference_write_commit(repo: Path, files: dict, message: str, author_name: str,
                           author_email: str, parent: str | None = None,
                           remove: list | None = None) -> str:
    index_file = repo / f".artel-carpentry-index-{os.getpid()}-{abs(id(files))}"
    env = {**os.environ, "GIT_INDEX_FILE": str(index_file)}
    try:
        if parent:
            read_tree = gitcmd.carpentry(repo, ["read-tree", parent], env)
            if read_tree.returncode != 0:
                return ""
        for rel, content in files.items():
            data = content if isinstance(content, bytes) else content.encode("utf-8")
            blob_res = gitcmd.carpentry(repo, ["hash-object", "-w", "--stdin"], env,
                                        input=data, text=False)
            if blob_res.returncode != 0:
                return ""
            out = blob_res.stdout
            blob_sha = (out.decode() if isinstance(out, bytes) else out or "").strip()
            if not blob_sha:
                return ""
            upd = gitcmd.carpentry(
                repo, ["update-index", "--add", "--cacheinfo",
                       f"100644,{blob_sha},{rel}"], env)
            if upd.returncode != 0:
                return ""
        for rel in (remove or []):
            rm = gitcmd.carpentry(
                repo, ["update-index", "--force-remove", "--", rel], env)
            if rm.returncode != 0:
                return ""
        tree = gitcmd.carpentry(repo, ["write-tree"], env)
        if tree.returncode != 0:
            return ""
        tree_sha = tree.stdout.strip()
        commit_args = ["commit-tree", tree_sha, "-m", message]
        if parent:
            commit_args += ["-p", parent]
        commit_env = {**env, "GIT_AUTHOR_NAME": author_name,
                      "GIT_AUTHOR_EMAIL": author_email,
                      "GIT_COMMITTER_NAME": author_name,
                      "GIT_COMMITTER_EMAIL": author_email}
        commit = gitcmd.carpentry(repo, commit_args, commit_env)
        if commit.returncode != 0:
            return ""
        return commit.stdout.strip()
    finally:
        try:
            index_file.unlink(missing_ok=True)
        except OSError:
            pass


# --- деревья ----------------------------------------------------------------

LATIN = "café\n".encode("latin-1")
ABSENT_COMMIT = "1" * 40


def read_entries(tree: str, present_commit: str | None) -> list:
    """Записи ссылки документов для дерева выкладки `tree`."""
    present = present_commit or ABSENT_COMMIT
    trees = {
        "plain": [blob(doc("SPEC.md"), "спецификация\n".encode("utf-8")),
                  blob(plank("test_a.py"), b"def test_a():\n    pass\n")],
        "not_utf8": [blob(doc("latin.md"), LATIN), blob(doc("ok.md"), b"ok\n"),
                     blob(plank("test_latin.py"), LATIN),
                     blob(plank("test_ok.py"), b"x = 1\n")],
        "crlf": [blob(doc("crlf.md"), b"a\r\nb\rc\n\r\n"),
                 blob(plank("test_crlf.py"), b"x = 1\r\ny = 2\r\n")],
        "empty_file": [blob(doc("empty.md"), b""), blob(doc("SPEC.md"), b"spec\n"),
                       blob(plank("__init__.py"), b"")],
        "tab_path": [blob(doc("tab\there.md"), b"tab\n"),
                     blob(doc("plain.md"), b"plain\n"),
                     blob(plank("test_tab\tx.py"), b"t = 1\n"),
                     blob(plank("test_p.py"), b"p = 1\n")],
        "submodule": [gitlink(doc("sub-present"), present),
                      gitlink(doc("sub-absent"), ABSENT_COMMIT),
                      gitlink(plank("sub"), ABSENT_COMMIT),
                      blob(doc("SPEC.md"), b"spec\n"),
                      blob(plank("test_s.py"), b"s = 1\n")],
        "symlink": [blob(doc("link"), b"SPEC.md", mode="120000"),
                    blob(doc("SPEC.md"), b"spec\n"),
                    blob(plank("link.py"), b"test_l.py", mode="120000"),
                    blob(plank("test_l.py"), b"l = 1\n")],
        "bytes": [blob(doc("nul.bin"), b"a\0b\0\n"),
                  blob(plank("data.bin"), b"\x00\x01\n"),
                  blob(plank("test_b.py"), b"b = 1\n")],
    }
    return trees[tree]


READ_TREES = ["plain", "not_utf8", "crlf", "empty_file", "tab_path", "submodule",
              "symlink", "bytes"]
ROLES = [None, "reviewer"]

# (родитель, файлы, удаления); родитель None — запись без родителя.
WRITE_TREES = {
    "not_utf8": ([blob(doc("a.md"), b"a\n")], {doc("latin.md"): LATIN}, []),
    "crlf": ([blob(doc("a.md"), b"a\n")], {doc("crlf.md"): "a\r\nb\rc\n"}, []),
    "empty_file": ([blob(doc("a.md"), b"a\n")], {doc("empty.md"): ""}, []),
    "tab_path": ([blob(doc("a.md"), b"a\n")], {doc("tab\there.md"): "tab\n"}, []),
    "submodule": ([gitlink(doc("sub"), ABSENT_COMMIT), blob(doc("SPEC.md"), b"s\n")],
                  {doc("new.md"): "n\n"}, []),
    "symlink": ([blob(doc("link"), b"SPEC.md", mode="120000"),
                 blob(doc("SPEC.md"), b"s\n")], {doc("new.md"): "n\n"}, []),
    "bytes": ([blob(doc("a.md"), b"a\n")], {doc("nul.bin"): b"a\0b\xff\n"}, []),
    "remove": ([blob(doc("a.md"), b"a\n"), blob(doc("b.md"), b"b\n")],
               {doc("a.md"): "a2\n", doc("c.md"): "c\n"}, [doc("b.md")]),
    "file_over_parent_dir": ([blob(doc("d/f"), b"f\n")], {doc("d"): "d\n"}, []),
    "dir_over_parent_file": ([blob(doc("e"), b"e\n")], {doc("e/g"): "g\n"}, []),
    "no_parent": (None, {doc("SPEC.md"): "s\n", doc("x/y.md"): "y\n"}, []),
}
DF_TREES = ("file_over_parent_dir", "dir_over_parent_file")


# --- сравнение --------------------------------------------------------------

def seed_stale(dest_root: Path) -> None:
    stale = dest_root / TASK_DIR / "acceptance_tests" / "stale_extra.py"
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_text("old\n", encoding="utf-8")


def task_dir_outcome(fn, dest_root: Path, role) -> tuple:
    seed_stale(dest_root)
    try:
        returned = fn(TASK, dest_root, role)
    except OSError as exc:
        return ("OSError", type(exc).__name__, disk_files(dest_root))
    return ("ok", returned, disk_files(dest_root))


def compare_task_dir(role) -> tuple:
    """Выкладка документов эталоном и новой реализацией в два каталога;
    исход (вид, возврат, снимок диска) обязан совпасть."""
    base = Path(tempfile.mkdtemp(dir=config.ROOT / ".artel"))
    expected = task_dir_outcome(reference_materialize_task_dir, base / "ref", role)
    result = task_dir_outcome(artifact_branch.materialize_task_dir, base / "new", role)
    assert result == expected
    return expected


def compare_plank() -> dict:
    """Выкладка планки новой реализацией против набора и ревизии эталона."""
    branch = artifact_branch.branch_name(TASK)
    wanted, revision = reference_plank(TASK, branch)
    assert wanted is not None, "эталон не прочитал список планки — сравнение пусто"
    code = Path(tempfile.mkdtemp(dir=config.ROOT / ".artel"))
    seed_stale(code)
    tdir = acceptance.materialize_from_branch(TASK, branch, code)
    laid = disk_files(tdir / "acceptance_tests")
    helper = laid.pop("_pult.py").decode("utf-8")
    assert laid == {rel: text.encode("utf-8") for rel, text in wanted.items()}
    assert f"\nDOCS_REVISION = {revision!r}\n" in helper
    return wanted


def check_reads(role) -> None:
    expected = compare_task_dir(role)
    if role is None:
        assert expected[0] == "ok" and expected[2], (
            f"эталон ничего не выложил — сравнение пусто: {expected}")
    compare_plank()


@contextlib.contextmanager
def pinned_head(sha: str):
    """Голова и ревизия ссылки документов — `sha`: `gitcmd.branch_head_sha`
    ссылки задачи и `rev-parse … ^{commit}` отвечают им."""
    real_head = gitcmd.branch_head_sha
    real_git_fn = gitcmd.git
    ref = artifact_branch.branch_name(TASK)

    def head(branch, repo=None):
        return sha if branch == ref else real_head(branch, repo=repo)

    def git(*args, **kwargs):
        if "rev-parse" in args and str(args[-1]).endswith("^{commit}"):
            return subprocess.CompletedProcess(list(args), 0, f"{sha}\n", "")
        return real_git_fn(*args, **kwargs)
    with mock.patch("orchestrator.gitcmd.branch_head_sha", head), \
            mock.patch("orchestrator.gitcmd.git", git):
        yield


def listed(entries):
    """Подмена `gitcmd.ls_tree_files`: пути `entries` под `rel_dir`."""
    def ls_tree_files(branch, rel_dir, *, repo=None):
        return [path for _, path, _ in entries
                if path.startswith(rel_dir.rstrip("/") + "/")]
    return mock.patch("orchestrator.gitcmd.ls_tree_files", ls_tree_files)


def shown(entries):
    """Подмена `gitcmd.show`: текст blob `entries` так, как его отдал бы git."""
    def show(branch, rel, *, repo=None):
        for mode, path, data in entries:
            if path == rel and mode != "160000":
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError as exc:
                    return None, f"не прочитан: {exc}"
                return text.replace("\r\n", "\n").replace("\r", "\n"), ""
        return None, f"fatal: path '{rel}' does not exist"
    return mock.patch("orchestrator.gitcmd.show", show)


def clone_repo() -> Path:
    return config.PROJECTS / config.DEFAULT_TARGET / "repo"


def tree_of(repo: Path, commit: str) -> str:
    if not commit:
        return ""
    return run_git(repo, "rev-parse", f"{commit}^{{tree}}").decode().strip()


# --- AC-6 -------------------------------------------------------------------

AC6_CASES = {
    "dotdot": ([blob(doc("SPEC.md"), b"s\n")], {f"{TASK_DIR}/../x.md": "x\n"}, []),
    "file_over_dir": ([blob(doc("d/f"), b"f\n")], {doc("d"): "d\n"}, []),
    "dir_over_file": ([blob(doc("e"), b"e\n")], {doc("e/g"): "g\n"}, []),
    "file_and_dir_in_one_write": ([blob(doc("SPEC.md"), b"s\n")],
                                  {doc("x"): "x\n", doc("x/y"): "y\n"}, []),
    "dir_and_file_in_one_write": ([blob(doc("SPEC.md"), b"s\n")],
                                  {doc("x/y"): "y\n", doc("x"): "x\n"}, []),
    "file_over_dir_removing_its_file": ([blob(doc("k/l"), b"l\n")],
                                        {doc("k"): "k\n"}, [doc("k/l")]),
    "dir_over_file_removing_it": ([blob(doc("e"), b"e\n")],
                                  {doc("e/g"): "g\n"}, [doc("e")]),
}


@pytest.mark.parametrize("case", list(AC6_CASES))
def test_ac6_invalid_path_and_file_dir_conflict_refuse_the_write(real_git, case):
    """Путь с `..` и конфликт «файл против каталога» — отказ записи, ссылка не сдвинута.

    Случаи критерия: (1) `tasks/<id>/../x.md`; (2) родитель с `d/f`,
    пишется `d`; (3) родитель с файлом `e`, пишется `e/g`; (4) одной
    записью `x` и `x/y` в обоих порядках ключей; (5) родитель с `k/l`,
    пишется `k`, в `remove` — `k/l`; (6) родитель с `e`, пишется `e/g`, в
    `remove` — `e`. `write_commit` поверх головы возвращает пустую строку,
    `commit_files` с теми же входами — тоже, и голова ссылки прежняя.

    Ловит мутацию: stderr `update-index --index-info` не проверяется —
    путь с `..` молча выпадает, коммит записан; конфликт «файл против
    каталога» не проверяется — файл родителя молча заменён;
    `file_dir_conflicts` зовётся по одному пути или конфликт внутри записи
    не ищется — случай (4) записан; пути из `remove` вычтены из путей
    родителя — случаи (5)–(6) записаны.
    """
    parent_entries, files, remove = AC6_CASES[case]
    head = build_commit(real_git.root, parent_entries)
    point_ref(real_git.root, head)

    assert artifact_branch.write_commit(
        real_git.root, files, "запись", "plank", "plank@example.invalid",
        parent=head, remove=remove) == ""
    assert artifact_branch.commit_files(TASK, files, "запись", remove=remove) == ""
    assert ref_sha(real_git.root) == head


# --- AC-7: выкладка ---------------------------------------------------------

@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("tree", READ_TREES)
def test_ac7_real_git_reads_equal_the_reference(real_git, tree, role):
    """Режим (а), настоящий git: выкладка документов и планки совпадает с эталоном.

    Деревья: обычное, не UTF-8, CRLF, пустой файл, путь с табуляцией,
    подмодуль с коммитом в базе и без, символическая ссылка, байтовое
    содержимое; роль — без роли и проверяющая (`reviewer`). Сверяются
    снимок диска выкладки (лишний файл убран), возврат, исключение
    проверяющей роли на нерасшифрованном blob и подмодуле; у планки —
    файлы и ревизия помощника.

    Ловит мутацию: расшифровка текста разошлась с `gitcmd.show` (CRLF не
    переведён, не UTF-8 отдан с заменой, BOM снят) — снимок диска
    расходится; не blob (подмодуль) прочитан из пакета вместо `show` —
    диск или исключение расходятся; нерасшифрованный blob у проверяющей
    роли не даёт `OSError`.
    """
    present = run_git(real_git.root, "rev-parse", "HEAD").decode().strip()
    point_ref(real_git.root, build_commit(real_git.root, read_entries(tree, present)))
    check_reads(role)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("tree", READ_TREES)
def test_ac7_spyrun_default_reads_equal_the_reference(tmp_root, tree, role):
    """Режим (б), `SpyRun()` по умолчанию: пустой успех `cat-file` и `ls-tree` — исход эталона.

    Голова и ревизия подменены, `gitcmd.ls_tree_files` отдаёт непустой
    список документов: пакет исполняется с непустым входом и получает
    пустой ответ.

    Ловит мутацию: пустой ответ пакета принят за содержимое или за отказ
    всей выкладки — без дочитывания `gitcmd.show` диск расходится с
    эталоном (файлы пропали или выкладка не случилась).
    """
    entries = read_entries(tree, None)
    with mock.patch("orchestrator.gitcmd.subprocess.run", SpyRun()), \
            pinned_head("5" * 40), listed(entries):
        check_reads(role)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("tree", READ_TREES)
def test_ac7_spyrun_passthrough_reads_equal_the_reference(tmp_root, tree, role):
    """Режим (в), `SpyRun(passthrough_unknown=True)`: голова — настоящий коммит клона, исход эталона.

    `ls-tree` и `cat-file` идут в настоящий git клона и находят документы;
    голова и ревизия подменены (`SpyRun` отказывает `rev-parse` ссылки
    документов).

    Ловит мутацию: пакет обходит `gitcmd.carpentry`/подмену или разбирает
    ответ не по порядку запросов — содержимое файлов на диске расходится с
    эталоном.
    """
    head = build_commit(clone_repo(), read_entries(tree, None))
    with pinned_head(head):
        check_reads(role)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("tree", READ_TREES)
def test_ac7_show_and_ls_tree_stubs_reads_equal_the_reference(tmp_root, tree, role):
    """Режим (г), подмена `gitcmd.show`/`gitcmd.ls_tree_files`: в клоне объектов нет, исход даёт заглушка.

    Пакет отвечает `missing`; каждый путь дочитывается подменённым
    `gitcmd.show` — как у эталона.

    Ловит мутацию: путь без ответа пакета не дочитывается прежним
    `gitcmd.show` (запасной путь по файлу не работает в лёгкой песочнице)
    — файлы пропадают с диска, у проверяющей роли появляется `OSError`.
    """
    entries = read_entries(tree, None)
    with pinned_head("6" * 40), listed(entries), shown(entries):
        check_reads(role)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("tree", READ_TREES)
def test_ac7_fake_git_reads_equal_the_reference(tmp_root, tree, role):
    """Режим (д), `gitcmd.git` — заглушка `fake_git`: пакет идёт мимо неё, исход даёт заглушка.

    `fake_git` отвечает на `show` диском `config.ROOT/<путь>`; документы
    лежат там; `gitcmd.carpentry` заглушку обходит, пакет в клоне без
    объектов отвечает `missing`.

    Ловит мутацию: пакет отдаёт не то, что отдала бы заглушка (содержимое
    из чужого источника или пустое без дочитывания) — снимок диска
    расходится с эталоном.
    """
    entries = read_entries(tree, None)
    for mode, path, data in entries:
        if mode != "160000":
            target = config.ROOT / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    with mock.patch("orchestrator.gitcmd.git", fake_git), \
            pinned_head("7" * 40), listed(entries):
        check_reads(role)


# --- AC-7: запись -----------------------------------------------------------

def write_both(repo: Path, parent: str | None, files: dict, remove: list) -> tuple:
    expected = reference_write_commit(repo, files, "запись", "plank",
                                      "plank@example.invalid", parent=parent,
                                      remove=remove)
    result = artifact_branch.write_commit(repo, files, "запись", "plank",
                                          "plank@example.invalid", parent=parent,
                                          remove=remove)
    return expected, result


@pytest.mark.parametrize("tree", list(WRITE_TREES))
def test_ac7_real_git_write_equals_the_reference(real_git, tree):
    """Режим (а), настоящий git: дерево коммита записи совпадает с деревом эталона.

    Деревья: не UTF-8 байты, CRLF, пустой файл, путь с табуляцией,
    родитель с подмодулем и с символической ссылкой, байтовое содержимое,
    удаление, файл на месте каталога родителя и каталог на месте файла
    родителя (оба — отказ, пустая строка), запись без родителя.

    Ловит мутацию: записи родителя из `ls-tree` переносятся не с режимом
    (подмодуль или символическая ссылка стали обычным файлом), удаление не
    попало в пакет, байты перекодированы — sha дерева расходится; конфликт
    «файл против каталога» не проверяется — запись вместо отказа.
    """
    parent_entries, files, remove = WRITE_TREES[tree]
    parent = (build_commit(real_git.root, parent_entries)
              if parent_entries is not None else None)
    expected, result = write_both(real_git.root, parent, files, remove)
    assert tree_of(real_git.root, result) == tree_of(real_git.root, expected)
    assert bool(expected) == (tree not in DF_TREES)


@pytest.mark.parametrize("tree", list(WRITE_TREES))
def test_ac7_spyrun_default_write_equals_the_reference(tmp_root, tree):
    """Режим (б), `SpyRun()` по умолчанию: пустой успех `ls-tree` родителя — исход записи эталона.

    Ловит мутацию: пустой вывод `ls-tree` родителя трактуется как отказ
    записи или ведёт к пропуску `update-index` — возврат пустой строки
    вместо sha подделки, которую отдаёт эталон.
    """
    parent_entries, files, remove = WRITE_TREES[tree]
    parent = "3" * 40 if parent_entries is not None else None
    with mock.patch("orchestrator.gitcmd.subprocess.run", SpyRun()):
        expected, result = write_both(clone_repo(), parent, files, remove)
    assert expected
    assert result == expected


@pytest.mark.parametrize("tree", [name for name in WRITE_TREES if name not in DF_TREES])
def test_ac7_spyrun_passthrough_write_with_fake_parent_equals_the_reference(tmp_root, tree):
    """Режим (в), `SpyRun(passthrough_unknown=True)`: поддельный родитель — запасной путь записи целиком.

    `ls-tree` поддельного родителя уходит в настоящий git клона и
    отказывает; запись идёт прежним кодом, плотницкие примитивы
    подделывает `SpyRun` — возврат равен эталону.

    Ловит мутацию: сбой `ls-tree` родителя ведёт к отказу записи
    (пустая строка вместо sha подделки) — в режиме passthrough исход
    расходится с эталоном.
    """
    parent_entries, files, remove = WRITE_TREES[tree]
    parent = "4" * 40 if parent_entries is not None else None
    expected, result = write_both(clone_repo(), parent, files, remove)
    assert expected
    assert result == expected


def test_ac7_ls_tree_failure_falls_back_to_the_old_write(real_git):
    """Шпион отвечает на `ls-tree` кодом 128, прочее идёт в настоящий git: дерево записи равно эталону.

    Родитель несёт два файла и подмодуль; запись добавляет файл и удаляет
    один из файлов родителя. Файлы родителя, не тронутые записью, на месте.

    Ловит мутацию: сбой `ls-tree` родителя трактуется как пустой список —
    файлы родителя пропадают из коммита (дерево расходится с эталоном,
    `a.md` нет); либо сбой ведёт к отказу записи — пустая строка.
    """
    parent = build_commit(real_git.root, [blob(doc("a.md"), b"a\n"),
                                          blob(doc("b.md"), b"b\n"),
                                          gitlink(doc("sub"), ABSENT_COMMIT)])
    files, remove = {doc("c.md"): "c\n"}, [doc("b.md")]
    expected = reference_write_commit(real_git.root, files, "запись", "plank",
                                      "plank@example.invalid", parent=parent,
                                      remove=remove)
    real = subprocess.run

    def refusing(args, *rest, **kwargs):
        if "ls-tree" in [str(a) for a in args]:
            text = bool(kwargs.get("text"))
            return subprocess.CompletedProcess(args, 128, "" if text else b"",
                                               "fatal: ls-tree" if text else b"fatal: ls-tree")
        return real(args, *rest, **kwargs)
    with mock.patch("orchestrator.gitcmd.subprocess.run", refusing):
        result = artifact_branch.write_commit(
            real_git.root, files, "запись", "plank", "plank@example.invalid",
            parent=parent, remove=remove)
    assert result
    assert tree_of(real_git.root, result) == tree_of(real_git.root, expected)
    listing = run_git(real_git.root, "ls-tree", "-r", "--name-only", result).decode()
    assert doc("a.md") in listing.splitlines()
