"""Меньше запусков git на выкладке, записи и фиксации документов задачи (AC-1–AC-5).

Группа: разовый
Красен до реализации: на коде базы `materialize_task_dir` читает по файлу (8 запусков git, шесть `show`), `write_commit` ставит индекс `update-index` на каждый файл и удаление (четыре запуска), `materialize_from_branch` читает планку `show` по файлу, `record_fixation` дважды читает голову ссылки, а сценарий S делает B запусков — первое утверждение каждого теста (о числе запусков) падает `AssertionError`.

Песочница — фикстура `real_git` (настоящий git, клон артели — сам
репозиторий песочницы). Ссылка документов строится плумбингом git
(`_docs_plank.build_commit`), не проверяемой функцией. Запуски git
считает шпион `subprocess.run` модуля `gitcmd` только на время вызова
проверяемой функции; посев БД (`store.db()`) — до подмены.
"""
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator import acceptance, artifact_branch, config, store  # noqa: E402

from _docs_plank import (PLANK_DIR, TASK, TASK_DIR, blob, build_commit,  # noqa: E402
                         count, disk_files, doc, git_argv_spy, point_ref,
                         ref_sha, run_git, tree_files)

# Число запусков git сценария S (AC-5) на коде базы 97c8d1f3 — измерено
# автором тестов этим же тестом до кода (SPEC, AC-5): разработчик сверяет с
# ним профиль «до» PLAN.
BASE_RUNS_S = 44
LIMIT_S = BASE_RUNS_S * 3 // 4


def insert_task() -> None:
    store.insert_task(store.db(), TASK, "Меньше git", "in_dev",
                      f"task/{TASK.lower()}-git", config.DEFAULT_TARGET, 25.0)


# --- AC-1 -------------------------------------------------------------------

AC1_ENTRIES = [
    blob(doc("SPEC.md"), "# SPEC\nтекст спецификации\n".encode("utf-8")),
    blob(doc("PLAN.md"), b"# PLAN\nstatus: ready\n"),
    blob(doc("REVIEW.md"), "# REVIEW\nзамечаний нет\n".encode("utf-8")),
    blob(doc("NOTE-developer.md"), b"note\n"),
    blob(doc("acceptance_tests/test_ac1_a.py"), b"def test_ac1_a():\n    assert 1\n"),
    blob(doc("acceptance_tests/_util.py"), b"VALUE = 1\n"),
]


def test_ac1_materialize_task_dir_reads_in_three_git_runs(real_git):
    """Ссылка с шестью документами (два во вложенном `acceptance_tests/`) и лишний файл на диске выкладки.

    `materialize_task_dir` делает не больше трёх запусков git и ни одного
    `git show`; диск выкладки совпадает с деревом ссылки байт в байт,
    лишний файл удалён, возврат — sha головы ссылки.

    Ловит мутацию: чтение по файлу оставлено (`show` на каждый документ —
    восемь запусков) или пакет `cat-file` зовётся по одному на файл —
    `assert len(calls) <= 3` краснеет; лишний файл не удаляется — он
    остаётся в снимке диска, равенство со ссылкой краснеет.
    """
    head = build_commit(real_git.root, AC1_ENTRIES)
    point_ref(real_git.root, head)
    dest = Path(tempfile.mkdtemp(dir=real_git.root / ".artel"))
    stale = dest / TASK_DIR / "acceptance_tests" / "stale.py"
    stale.parent.mkdir(parents=True)
    stale.write_text("old\n", encoding="utf-8")

    calls, patcher = git_argv_spy()
    with patcher:
        result = artifact_branch.materialize_task_dir(TASK, dest)

    assert len(calls) <= 3, f"запусков git {len(calls)}: {calls}"
    assert count(calls, "show") == 0, calls
    assert result == head
    assert disk_files(dest / TASK_DIR) == {
        path[len(TASK_DIR) + 1:]: data for _, path, data in AC1_ENTRIES}
    assert not stale.exists()


# --- AC-2 -------------------------------------------------------------------

def test_ac2_write_commit_stages_index_in_one_update_index(real_git):
    """Запись поверх родителя с `a.md` и `b.md`: новый `a.md`, текстовый `c.md`, байтовый `d.bin`, удаление `b.md`.

    Ровно один запуск `update-index`, ни одного `read-tree`, ровно один
    `ls-tree`; дерево результата (читается настоящим git: `ls-tree -r` и
    `cat-file -p`) — ровно `a.md` с новым текстом, `c.md`, `d.bin` с теми
    же байтами, `b.md` нет.

    Ловит мутацию: строка индекса на каждый файл (`update-index` на файл —
    счёт больше одного); удаление не попало в пакет (`b.md` остался в
    дереве или пошёл отдельным `--force-remove`); байты перекодированы
    (`d.bin` в дереве не равен исходным байтам); родитель загружается
    `read-tree`, а не записями `ls-tree` (счёт `read-tree` не ноль).
    """
    parent = build_commit(real_git.root, [blob(doc("a.md"), b"old a\n"),
                                          blob(doc("b.md"), b"b\n")])
    raw = b"\xff\xfe\x00bin\x80\n"
    calls, patcher = git_argv_spy()
    with patcher:
        sha = artifact_branch.write_commit(
            real_git.root,
            {doc("a.md"): "новый a\n", doc("c.md"): "текст c\n", doc("d.bin"): raw},
            "запись", "plank", "plank@example.invalid", parent=parent,
            remove=[doc("b.md")])

    assert count(calls, "update-index") == 1, calls
    assert count(calls, "read-tree") == 0, calls
    assert count(calls, "ls-tree") == 1, calls
    assert sha
    assert tree_files(real_git.root, sha) == {
        doc("a.md"): ("100644", "новый a\n".encode("utf-8")),
        doc("c.md"): ("100644", "текст c\n".encode("utf-8")),
        doc("d.bin"): ("100644", raw),
    }


# --- AC-3 -------------------------------------------------------------------

AC3_PLANK = {
    "test_ac1_x.py": b"def test_ac1_x():\n    assert True\n",
    "test_ac2_y.py": "def test_ac2_y():\n    assert 'я'\n".encode("utf-8"),
    "_helper.py": b"HELP = 2\n",
    "markers.py": b"MARK = 3\n",
}


def test_ac3_materialize_from_branch_reads_plank_in_one_cat_file(real_git):
    """Ссылка с четырьмя файлами планки: выкладка — ни одного `git show`, ровно один `git cat-file`.

    Файлы планки на диске совпадают со ссылкой, а помощник `_pult.py`
    называет ревизию головы ссылки (`DOCS_REVISION`).

    Ловит мутацию: планка читается по файлу (`show` на каждый из четырёх
    файлов) — счёт `show` не ноль, а `cat-file` не один.
    """
    entries = [blob(f"{PLANK_DIR}/{name}", data) for name, data in AC3_PLANK.items()]
    entries.append(blob(doc("SPEC.md"), b"spec\n"))
    head = build_commit(real_git.root, entries)
    point_ref(real_git.root, head)
    code = Path(tempfile.mkdtemp(dir=real_git.root / ".artel"))

    calls, patcher = git_argv_spy()
    with patcher:
        tdir = acceptance.materialize_from_branch(
            TASK, artifact_branch.branch_name(TASK), code)

    assert count(calls, "show") == 0, calls
    assert count(calls, "cat-file") == 1, calls
    laid = disk_files(tdir / "acceptance_tests")
    helper = laid.pop("_pult.py").decode("utf-8")
    assert laid == AC3_PLANK
    assert re.search(r"^DOCS_REVISION = '([0-9a-f]+)'$", helper,
                     re.MULTILINE).group(1) == head


# --- AC-4 -------------------------------------------------------------------

def test_ac4_record_fixation_reads_docs_head_once(real_git):
    """Фиксация задачи с ссылкой документов читает голову ссылки одним `rev-parse`.

    В записи журнала «sha зафиксирован» `sha=` и `артефакты=` — один и тот
    же sha головы ссылки, `fixed_sha` задачи — он же.

    Ловит мутацию: голова ссылки читается дважды (`fix` и отдельно для
    `артефакты=`) — запусков `rev-parse` с `refs/artifacts/<id>` в argv
    два, тест краснеет первым утверждением.
    """
    insert_task()
    head = build_commit(real_git.root, [blob(doc("SPEC.md"), b"spec\n")])
    point_ref(real_git.root, head)
    ref = artifact_branch.branch_name(TASK)

    calls, patcher = git_argv_spy()
    with patcher:
        store.record_fixation(store.db(), TASK)

    reads = [argv for argv in calls if "rev-parse" in argv
             and any(ref in arg for arg in argv)]
    assert len(reads) == 1, reads
    rows = [row for row in store.task_steps(store.db(), TASK)
            if row["action"] == "sha зафиксирован"]
    assert rows, "записи «sha зафиксирован» нет"
    detail = rows[-1]["detail"]
    assert f"sha={head}," in detail, detail
    assert f"артефакты={head}" in detail, detail
    assert store.get_task(store.db(), TASK)["fixed_sha"] == head


# --- AC-5 -------------------------------------------------------------------

def scenario_entries() -> list:
    names = ["SPEC.md", "PLAN.md", "REVIEW.md", "TZ.md", "NOTE-analyst.md",
             "PASSPORT.md"]
    entries = [blob(doc(name), f"# {name}\nстрока документа\n".encode("utf-8"))
               for name in names]
    for name in ["test_ac1_a.py", "test_ac2_b.py", "test_ac3_c.py", "_util.py"]:
        entries.append(blob(f"{PLANK_DIR}/{name}", f"# {name}\nX = 1\n".encode("utf-8")))
    return entries


def test_ac5_scenario_s_runs_at_most_three_quarters_of_base(real_git):
    """Сценарий S: запись двух документов, выкладка документов и планки, строка паспорта, фиксация.

    Ссылка документов задачи с десятью файлами (четыре в
    `acceptance_tests/`); подряд: `commit_files` двух документов,
    `materialize_task_dir`, `materialize_from_branch`,
    `append_passport_line`, `record_fixation`. Запусков git на сценарии не
    больше L = ⌊0,75 × B⌋, B — литерал `BASE_RUNS_S`, измеренный на коде
    базы. После сценария выкладка документов совпадает с головой ссылки,
    записанные документы и строка паспорта в ней есть.

    Ловит мутацию: одно из требований 2–6 не исполнено (выкладка
    документов или планки по файлу, индекс записи по строке на файл,
    двойное чтение головы при фиксации) — экономии не хватает до 25 %,
    счёт больше L.
    """
    insert_task()
    point_ref(real_git.root, build_commit(real_git.root, scenario_entries()))
    dest = Path(tempfile.mkdtemp(dir=real_git.root / ".artel"))
    code = Path(tempfile.mkdtemp(dir=real_git.root / ".artel"))

    calls, patcher = git_argv_spy()
    with patcher:
        written = artifact_branch.commit_files(
            TASK, {doc("PLAN.md"): "# PLAN\nновый план\n",
                   doc("NOTE-developer.md"): "записка\n"}, "два документа")
        artifact_branch.materialize_task_dir(TASK, dest)
        acceptance.materialize_from_branch(
            TASK, artifact_branch.branch_name(TASK), code)
        artifact_branch.append_passport_line(TASK, "in_dev", "plank")
        store.record_fixation(store.db(), TASK)

    assert len(calls) <= LIMIT_S, (
        f"запусков git {len(calls)} > L={LIMIT_S} (B={BASE_RUNS_S})")
    assert written
    head = ref_sha(real_git.root)
    files = tree_files(real_git.root, head)
    assert files[doc("PLAN.md")] == ("100644", "# PLAN\nновый план\n".encode("utf-8"))
    assert doc("NOTE-developer.md") in files
    assert b"in_dev  actor=plank" in files[doc("PASSPORT.md")][1]
    # Выкладка шла после записи документов и до строки паспорта.
    assert disk_files(dest / TASK_DIR) == {
        path[len(TASK_DIR) + 1:]: data
        for path, (_, data) in tree_files(real_git.root, written).items()}
