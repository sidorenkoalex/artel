"""AC-16: живой путь «планка артефактной ветки — `git rev-list` кодовой
ветки — журнал БД»: `approve` отказывает без отметки manual-критерия,
`manual-check` по голове снимает отказ, слияние поверх головы отметку не
снимает, новый коммит-не-слияние снимает.

Группа: разовый

Красен до реализации: модуля `orchestrator.manual_check` ещё нет — первая
строка теста `assert importlib.util.find_spec(…) is not None` падает
провалом проверки.

Песочница — фикстура `real_git` (`tests.sandbox.RealGitSandbox`): главная
копия пульта, она же клон артели, с настоящим git и БД пульта. Задача
заводится прямо в `acceptance`; кодовая ветка — настоящие коммиты; ссылка
документов `refs/artifacts/<id>` — коммит с SPEC.md (версия 5) и планкой с
пометкой `# AC-1: manual — …`. Следующий шаг обработчика приёмки
(`pull.evaluate`) подменён записью вызова с исключением-маркером, сверка
фиксации (`fsm.confirm_fixation`) — пропуском: предмет — проверка отметок,
не подтяжка и фиксация. Команды — диспетчером `artel.main()` тем же argv,
что набирает Оператор.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile

import pytest

from orchestrator import artel, config, fsm, pull, store

TASK = "T001"
BRANCH = "task/t001-zadacha"
SPEC = ("---\ntask: T001\ntype: spec\nauthor_role: analyst\nstatus: ready\n"
        "schema_version: 5\n---\n\n# SPEC: задача песочницы\n")
PLANK = ('"""Планка песочницы."""\n'
         "# AC-1: manual — проверка руками в песочнице.\n")


class Reached(Exception):
    """Обработчик приёмки дошёл до подтяжки main."""


def git(root, *args, env=None, stdin=None) -> str:
    res = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                         text=True, env=env, input=stdin, timeout=60)
    assert res.returncode == 0, f"git {' '.join(args)}: {res.stderr}"
    return res.stdout.strip()


def commit_file(root, rel: str, text: str, message: str) -> str:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    git(root, "add", rel)
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
        "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def write_docs_ref(root) -> None:
    """Коммит документов задачи во временном индексе, ссылка
    `refs/artifacts/<id>` — на него."""
    index = tempfile.mkstemp(prefix="artel-docs-index-")[1]
    os.unlink(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        for rel, text in ((f"tasks/{TASK}/SPEC.md", SPEC),
                          (f"tasks/{TASK}/acceptance_tests/test_ac1_hand.py",
                           PLANK)):
            blob = git(root, "hash-object", "-w", "--stdin", stdin=text)
            git(root, "update-index", "--add", "--cacheinfo",
                f"100644,{blob},{rel}", env=env)
        tree = git(root, "write-tree", env=env)
    finally:
        if os.path.exists(index):
            os.unlink(index)
    commit = git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                 "commit-tree", tree, "-m", f"{TASK}: документы")
    git(root, "update-ref", f"refs/artifacts/{TASK}", commit)


def dispatch(monkeypatch, capsys, *argv: str) -> str:
    monkeypatch.setattr(sys, "argv", ["artel.py", *argv])
    artel.main()
    return capsys.readouterr().out


def test_ac16_approve_follows_marks_on_live_git_and_journal(real_git, monkeypatch,
                                                            capsys):
    """Сквозная последовательность на настоящем git и БД.

    `approve` без отметки отказывает с AC-1 и головой ветки, подтяжка не
    начата; `manual-check … AC-1 <голова> pass` пишет отметку; `approve`
    доходит до подтяжки; после коммита-слияния поверх головы — тоже; после
    нового коммита-не-слияния `approve` снова отказывает с AC-1 и новой
    головой.

    Ловит мутацию: связка чтения планки, настоящего вывода `git rev-list`
    и журнала не собрана в живом пути — отметка не находится (вечный
    отказ), слияние снимает отметку, либо новый коммит её не снимает.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    from orchestrator import manual_check
    root = real_git.root
    conn = store.db()
    git(root, "checkout", "-q", "-b", BRANCH)
    head = commit_file(root, "src/feature.txt", "код задачи\n", "код задачи")
    git(root, "checkout", "-q", config.MAIN_BRANCH)
    write_docs_ref(root)
    store.insert_task(conn, TASK, "Задача", "acceptance", BRANCH,
                      config.DEFAULT_TARGET, 25.0)
    monkeypatch.setattr(fsm, "confirm_fixation", lambda *args, **kwargs: True)
    pulls = []

    def reach(*args, **kwargs):
        pulls.append(args)
        raise Reached()

    monkeypatch.setattr(pull, "evaluate", reach)

    out = dispatch(monkeypatch, capsys, "approve", TASK)
    assert f"manual-критерии без отметки pass на голове {head}: AC-1" in out, out
    assert pulls == []
    assert store.get_task(conn, TASK)["state"] == "acceptance"

    dispatch(monkeypatch, capsys, "manual-check", TASK, "AC-1", head, "pass",
             "итог")
    marks = [row for row in store.task_steps(conn, TASK)
             if row["action"] == manual_check.MARK_ACTION]
    assert len(marks) == 1 and marks[0]["actor"] == "operator", \
        [dict(r) for r in marks]

    with pytest.raises(Reached):
        dispatch(monkeypatch, capsys, "approve", TASK)
    assert len(pulls) == 1

    commit_file(root, "docs/main-note.txt", "правка main\n", "правка main")
    git(root, "checkout", "-q", BRANCH)
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.invalid",
        "merge", "-q", "--no-ff", "-m", "подтяжка main", config.MAIN_BRANCH)
    merge = git(root, "rev-parse", "HEAD")
    assert git(root, "rev-list", "--parents", "-n", "1", merge).count(" ") == 2
    with pytest.raises(Reached):
        dispatch(monkeypatch, capsys, "approve", TASK)
    assert len(pulls) == 2

    new_head = commit_file(root, "src/feature.txt", "код задачи, правка\n",
                           "правка кода задачи")
    git(root, "checkout", "-q", config.MAIN_BRANCH)
    out = dispatch(monkeypatch, capsys, "approve", TASK)
    assert f"manual-критерии без отметки pass на голове {new_head}: AC-1" in out, out
    assert len(pulls) == 2
