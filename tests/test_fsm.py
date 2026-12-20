"""Тесты `orchestrator/fsm.py`: подключение проверки отметок manual-критериев
(`manual_check.approve_refuses`) первым действием `approve` на приёмке и на
гейте мержа.

Группа: долгоживущий

Красен до реализации: модуля `orchestrator.manual_check` ещё нет — первая
строка каждого теста `assert importlib.util.find_spec(…) is not None`
падает провалом проверки.

Предмет — связка «команда `approve` — обработчик состояния — проверка
отметок — журнал БД»: БД — фикстура `tmp_root` со схемой и задачей проекта
по умолчанию; решение проверки (`manual_check.approve_refusal`,
`manual_check.pending`), сверка фиксации (`fsm.confirm_fixation`) и
следующий шаг обработчика (`pull.evaluate` на приёмке,
`merge_after.merge_gate_refuses` на гейте мержа) подменены через атрибуты
модулей. Сама `manual_check.approve_refuses` — настоящая: подмену общей
песочницы (требование 7 SPEC) тест снимает перезагрузкой модуля и
утверждает это до вызова `approve`.
"""
import importlib
import importlib.util

import pytest

from orchestrator import config, fsm, merge_after, pull, store

TASK = "T001"
BRANCH = "task/t001-zadacha"
REASON = "причина-проверки"


class Reached(Exception):
    """Обработчик дошёл до следующего шага после проверки отметок."""


def load_manual_check():
    """Модуль `orchestrator.manual_check` с настоящими функциями: подмена
    атрибута модуля общей песочницей снимается перезагрузкой модуля."""
    import orchestrator.manual_check as manual_check
    return importlib.reload(manual_check)


def seed_task(state: str):
    conn = store.db()
    store.create_schema(conn)
    store.insert_task(conn, TASK, "Задача", state, BRANCH,
                      config.DEFAULT_TARGET, 25.0)
    return conn


def refusal_rows(conn, prefix: str) -> list:
    return [row for row in store.task_steps(conn, TASK)
            if row["action"] == "approve отклонён"
            and (row["detail"] or "").startswith(prefix)]


def patch_decision(monkeypatch, mc, reason) -> None:
    monkeypatch.setattr(mc, "approve_refusal", lambda conn, task_id, t: reason)
    monkeypatch.setattr(mc, "pending", lambda conn, task_id, t: ([], "", None))
    monkeypatch.setattr(fsm, "confirm_fixation", lambda *args, **kwargs: True)


def test_ac12_acceptance_approve_refused_before_pull_main(tmp_root, monkeypatch,
                                                          capsys):
    """`approve` в `acceptance` при причине проверки отметок отказывает до
    подтяжки main — и без флага, и с `--accept-red`.

    Ловит мутацию: проверка стоит после подтяжки main (`pull.evaluate`
    вызван) или не стоит вовсе; `--accept-red` снимает проверку; отказ без
    записи журнала с причиной; подмена общей песочницы накрыла тест
    задачи, и `approve_refuses` — не настоящая функция.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    assert mc.approve_refuses.__module__ == "orchestrator.manual_check"
    assert mc.approve_refuses.__qualname__ == "approve_refuses"
    conn = seed_task("acceptance")
    patch_decision(monkeypatch, mc, REASON)
    pulls = []

    def no_pull(*args, **kwargs):
        pulls.append(args)
        raise AssertionError("подтяжка main начата при отказе проверки")

    monkeypatch.setattr(pull, "evaluate", no_pull)

    for count, kwargs in enumerate(({}, {"accept_red": "основание"}), start=1):
        fsm.cmd_approve(TASK, **kwargs)
        out = capsys.readouterr().out

        assert store.get_task(conn, TASK)["state"] == "acceptance", kwargs
        assert f"approve отклонён: {REASON}" in out, (kwargs, out)
        assert len([row for row in refusal_rows(conn, REASON)
                    if row["detail"] == REASON]) == count, kwargs
    assert pulls == []


def test_ac12_acceptance_approve_passes_to_pull_main(tmp_root, monkeypatch):
    """`approve` в `acceptance` без причины проверки доходит до подтяжки
    main и не пишет отказа проверки отметок.

    Ловит мутацию: проверка отказывает всегда или пишет запись «approve
    отклонён» о manual-критериях без причины.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    assert mc.approve_refuses.__module__ == "orchestrator.manual_check"
    assert mc.approve_refuses.__qualname__ == "approve_refuses"
    conn = seed_task("acceptance")
    patch_decision(monkeypatch, mc, None)
    pulls = []

    def reach(*args, **kwargs):
        pulls.append(args)
        raise Reached()

    monkeypatch.setattr(pull, "evaluate", reach)

    with pytest.raises(Reached):
        fsm.cmd_approve(TASK)

    assert len(pulls) == 1
    assert refusal_rows(conn, "manual-критери") == []


def test_ac13_merge_gate_approve_refused_with_every_flag(tmp_root, monkeypatch,
                                                         capsys):
    """`approve` на `merge_gate` при причине проверки отметок отказывает до
    зависимостей мержа — без флага и с `--fixes-main`, `--during-canary`,
    `--fresh-suite`.

    Ловит мутацию: проверка только на приёмке (`merge_gate_refuses`
    вызван); флаг гейта мержа снимает проверку; отказ без записи журнала с
    причиной.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    assert mc.approve_refuses.__module__ == "orchestrator.manual_check"
    assert mc.approve_refuses.__qualname__ == "approve_refuses"
    conn = seed_task("merge_gate")
    patch_decision(monkeypatch, mc, REASON)
    gates = []

    def no_gate(*args, **kwargs):
        gates.append(args)
        raise AssertionError("зависимости мержа сверены при отказе проверки")

    monkeypatch.setattr(merge_after, "merge_gate_refuses", no_gate)

    variants = ({}, {"fixes_main": "основание"},
                {"during_canary": "основание"}, {"fresh_suite": True})
    for count, kwargs in enumerate(variants, start=1):
        fsm.cmd_approve(TASK, **kwargs)
        out = capsys.readouterr().out

        assert store.get_task(conn, TASK)["state"] == "merge_gate", kwargs
        assert f"approve отклонён: {REASON}" in out, (kwargs, out)
        assert len([row for row in refusal_rows(conn, REASON)
                    if row["detail"] == REASON]) == count, kwargs
    assert gates == []


def test_ac13_merge_gate_approve_passes_to_merge_dependencies(tmp_root,
                                                              monkeypatch):
    """`approve` на `merge_gate` без причины проверки доходит до сверки
    зависимостей мержа и не пишет отказа проверки отметок.

    Ловит мутацию: проверка гейта мержа отказывает всегда или пишет запись
    «approve отклонён» о manual-критериях без причины.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    assert mc.approve_refuses.__module__ == "orchestrator.manual_check"
    assert mc.approve_refuses.__qualname__ == "approve_refuses"
    conn = seed_task("merge_gate")
    patch_decision(monkeypatch, mc, None)
    gates = []

    def reach(*args, **kwargs):
        gates.append(args)
        raise Reached()

    monkeypatch.setattr(merge_after, "merge_gate_refuses", reach)

    with pytest.raises(Reached):
        fsm.cmd_approve(TASK)

    assert len(gates) == 1
    assert refusal_rows(conn, "manual-критери") == []


@pytest.mark.parametrize("first, second, reason, action, expected_reason", [
    ("untrusted", None, "ошибка регистрации", "refuse", "ошибка регистрации"),
    ("own", None, "", "pull", ""),
    ("absent", None, "", "pull", ""),
    ("other", None, "", "pull", ""),
    ("own", "own", "", "suite", ""),
    ("own", "absent", "", "refuse", "утрачена подтверждённая своя рабочая копия"),
    ("own", "other", "", "refuse", "утрачена подтверждённая ветка задачи"),
    ("own", "untrusted", "ошибка общего каталога", "refuse", "ошибка общего каталога"),
    ("absent", "own", "", "suite", ""),
    ("absent", "absent", "", "skip", ""),
    ("absent", "other", "", "skip", ""),
    ("absent", "untrusted", "ошибка регистрации", "refuse", "ошибка регистрации"),
    ("other", "own", "", "suite", ""),
    ("other", "absent", "", "skip", ""),
    ("other", "other", "", "skip", ""),
    ("other", "untrusted", "ошибка корня", "refuse", "ошибка корня"),
])
def test_ac14_copy_decision(first, second, reason, action, expected_reason):
    """Два готовых снимка дают независимые литеральные решения таблицы SPEC.

    Группа: долгоживущий
    Ловит мутацию: утрата своей копии превращается в пропуск, свежая
    недостоверность игнорируется либо теряет свою диагностическую причину.
    """
    from orchestrator import workspace
    assert hasattr(workspace, "acceptance_copy_decision"), "правила ещё нет"
    assert workspace.acceptance_copy_decision(first, second, reason) == {
        "action": action, "reason": expected_reason,
    }


@pytest.mark.parametrize('case, accept_red', [('directory', None), ('directory', 'основание'), ('once', None), ('once', 'основание')])
def test_ac3_untrusted_before_pull(tmp_root, monkeypatch, capsys, case, accept_red):
    """Посторонний каталог или разовая ошибка удерживают приёмку до pull.

    Группа: долгоживущий
    Ловит мутацию: Нет входного отказа или обработчик повторяет чтение после разовой ошибки: начинается pull вместо отказа.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create("own" if case == "once" else "directory")
    if case == "once":
        assert hasattr(workspace, "classify_copy"), "классификатора ещё нет"
        armed.append(True)
        first = workspace.classify_copy(TASK, BRANCH, config.DEFAULT_TARGET)
        assert first["kind"] == "untrusted" and diagnostic in first["reason"]
        assert workspace.classify_copy(TASK, BRANCH, config.DEFAULT_TARGET) == {"kind": "own", "reason": ""}
        armed.append(True)
    before = snapshot()
    task_before = dict(store.get_task(conn, TASK))
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        return pull.Fresh()
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert calls["pull"] == []
    assert calls["tree"] == []
    assert store.get_task(conn, TASK)["state"] == "acceptance", out
    assert dict(store.get_task(conn, TASK)) == task_before
    assert calls["suite"] == calls["publish"] == []
    assert not [r for r in rows if r["action"].startswith("state ->")]
    assert not [r for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]
    refused = [r["detail"] for r in rows if r["action"] == "approve отклонён"]
    assert len(refused) == 1 and refused[0].strip(), out
    assert refused[0] in out
    assert snapshot() == before
    if case == "once":
        assert diagnostic in refused[0]
    else:
        assert any(word in refused[0].lower() for word in
                   ("принадлеж", "регистрац", "копи", "worktree", "git")), refused[0]


@pytest.mark.parametrize('case, accept_red', [('own', None), ('own', 'основание'), ('absent', None), ('absent', 'основание'), ('other', None), ('other', 'основание'), ('once', None), ('once', 'основание')])
def test_ac4_untrusted_after_pull(tmp_root, monkeypatch, capsys, case, accept_red):
    """Подтяжка меняет достоверность копии, и свежая ошибка удерживает приёмку.

    Группа: долгоживущий
    Ловит мутацию: Свежий untrusted игнорируется после absent/other либо перечитывается после разового отказа: выбирается дерево/пропуск.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create("own" if case == "once" else case)
    if case == "once":
        assert hasattr(workspace, "classify_copy"), "классификатора ещё нет"
        armed.append(True)
        first = workspace.classify_copy(TASK, BRANCH, config.DEFAULT_TARGET)
        assert first["kind"] == "untrusted" and diagnostic in first["reason"]
        assert workspace.classify_copy(TASK, BRANCH, config.DEFAULT_TARGET) == {"kind": "own", "reason": ""}
    before = []
    task_before = dict(store.get_task(conn, TASK))
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        if case == "absent":
            create("directory")
        elif case == "once":
            armed.append(True)
        else:
            # Имя ветки и путь сохраняются, обратная регистрация повреждена.
            admin = Path((wt / ".git").read_text().strip().split(": ", 1)[1])
            (admin / "gitdir").write_text(str(neighbor / ".git") + "\n")
        before.append(snapshot())
        return pull.Fresh()
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert len(calls["pull"]) == 1
    assert calls["tree"] == []
    assert len(before) == 1
    before = before[0]
    assert store.get_task(conn, TASK)["state"] == "acceptance", out
    assert dict(store.get_task(conn, TASK)) == task_before
    assert calls["suite"] == calls["publish"] == []
    assert not [r for r in rows if r["action"].startswith("state ->")]
    assert not [r for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]
    refused = [r["detail"] for r in rows if r["action"] == "approve отклонён"]
    assert len(refused) == 1 and refused[0].strip(), out
    assert refused[0] in out
    assert snapshot() == before
    if case == "once":
        assert diagnostic in refused[0]
    else:
        assert any(word in refused[0].lower() for word in
                   ("принадлеж", "регистрац", "копи", "worktree", "git")), refused[0]


@pytest.mark.parametrize('accept_red', [None, 'основание'])
def test_ac5_lost_own_copy(tmp_root, monkeypatch, capsys, accept_red):
    """Своя копия исчезает вместе с регистрацией, но память о ней запрещает пропуск.

    Группа: долгоживущий
    Ловит мутацию: Исчезновение своей копии считается штатным отсутствием: появляется пропуск и переход.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create("own")
    before = []
    task_before = dict(store.get_task(conn, TASK))
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        git(clone, "worktree", "remove", "--force", str(wt))
        before.append(snapshot())
        return pull.Fresh()
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert len(calls["pull"]) == 1
    assert calls["tree"] == []
    assert len(before) == 1
    before = before[0]
    assert store.get_task(conn, TASK)["state"] == "acceptance", out
    assert dict(store.get_task(conn, TASK)) == task_before
    assert calls["suite"] == calls["publish"] == []
    assert not [r for r in rows if r["action"].startswith("state ->")]
    assert not [r for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]
    refused = [r["detail"] for r in rows if r["action"] == "approve отклонён"]
    assert len(refused) == 1 and refused[0].strip(), out
    assert refused[0] in out
    assert snapshot() == before
    assert refused[0] == "утрачена подтверждённая своя рабочая копия"


@pytest.mark.parametrize('accept_red', [None, 'основание'])
def test_ac6_lost_own_branch(tmp_root, monkeypatch, capsys, accept_red):
    """Своя копия переходит на другую ветку и остаётся на ней после отказа.

    Группа: долгоживущий
    Ловит мутацию: Потеря своей ветки превращается в штатный пропуск или проверка переключает ветку обратно.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create("own")
    before = []
    task_before = dict(store.get_task(conn, TASK))
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        git(wt, "checkout", "-q", "-b", "task/other")
        before.append(snapshot())
        return pull.Fresh()
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert len(calls["pull"]) == 1
    assert calls["tree"] == []
    assert len(before) == 1
    before = before[0]
    assert store.get_task(conn, TASK)["state"] == "acceptance", out
    assert dict(store.get_task(conn, TASK)) == task_before
    assert calls["suite"] == calls["publish"] == []
    assert not [r for r in rows if r["action"].startswith("state ->")]
    assert not [r for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]
    refused = [r["detail"] for r in rows if r["action"] == "approve отклонён"]
    assert len(refused) == 1 and refused[0].strip(), out
    assert refused[0] in out
    assert snapshot() == before
    assert refused[0] == "утрачена подтверждённая ветка задачи"


@pytest.mark.parametrize('case', ['absent', 'other'])
def test_ac7_own_after_pull(tmp_root, monkeypatch, capsys, case):
    """После absent/other появляется своя ветка, и набор получает дерево с PLAN.

    Группа: долгоживущий
    Ловит мутацию: Сохраняется решение первого absent/other: вместо полного набора на дереве PLAN записан пропуск.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create(case)
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        if case == "absent":
            create("own")
        else:
            git(wt, "checkout", "-q", BRANCH)
        return pull.Fresh()
    accept_red = None
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert len(calls["pull"]) == 1
    assert len(calls["tree"]) == len(calls["suite"]) == 1
    assert calls["tree"][0][0][2] == wt
    assert calls["suite"][0][0][1] == suite_root
    assert store.get_task(conn, TASK)["state"] == "merge_gate"
    assert not [r for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]


def test_ac8_plan_refusal_with_accept_red(tmp_root, monkeypatch, capsys):
    """На своей копии отказ построения PLAN сохраняет свою причину даже с флагом.

    Группа: долгоживущий
    Ловит мутацию: Флаг принимает отказ PLAN или заменяет его причину общим отказом копии.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create("own")
    reason = "приложение PLAN не применилось: контрольный отказ"
    @contextlib.contextmanager
    def refused_tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=None, refusal=reason)
    monkeypatch.setattr(appendix_tree, "suite_tree", refused_tree)
    before = snapshot()
    task_before = dict(store.get_task(conn, TASK))
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        return pull.Fresh()
    accept_red = "основание"
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert len(calls["pull"]) == len(calls["tree"]) == 1
    assert store.get_task(conn, TASK)["state"] == "acceptance", out
    assert dict(store.get_task(conn, TASK)) == task_before
    assert calls["suite"] == calls["publish"] == []
    assert not [r for r in rows if r["action"].startswith("state ->")]
    assert not [r for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]
    refused = [r["detail"] for r in rows if r["action"] == "approve отклонён"]
    assert len(refused) == 1 and refused[0].strip(), out
    assert refused[0] in out
    assert snapshot() == before
    assert refused[0] == reason


@pytest.mark.parametrize('case', ['absent', 'other'])
def test_ac9_absent_after_pull(tmp_root, monkeypatch, capsys, case):
    """После absent/other штатное отсутствие даёт именованный пропуск и переход.

    Группа: долгоживущий
    Ловит мутацию: Штатное отсутствие после other запрещено как утрата своей копии: нет разрешённого перехода и пропуска.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create(case)
    before = []
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        if case == "other":
            git(clone, "worktree", "remove", "--force", str(wt))
        before.append(snapshot())
        return pull.Fresh()
    accept_red = None
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert len(calls["pull"]) == 1
    after = snapshot()
    assert after[1:] == before[0][1:]  # паспорт успешного перехода вправе менять ссылку документов.
    assert {k: v for k, v in after[0].items() if k.startswith(".git/refs/heads/") or k.endswith("/HEAD")} == {
        k: v for k, v in before[0][0].items() if k.startswith(".git/refs/heads/") or k.endswith("/HEAD")}
    assert store.get_task(conn, TASK)["state"] == "merge_gate", out
    assert calls["tree"] == calls["suite"] == []
    skipped = [r["detail"] for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]
    assert skipped == [f"worktree задачи не заведён или стоит не на ветке {BRANCH} — прогон полного набора tests/ пропущен"]
    assert skipped[0] in out
    assert not [r for r in rows if r["action"] == "approve отклонён"]


@pytest.mark.parametrize('case', ['other', 'absent'])
def test_ac10_other_after_pull(tmp_root, monkeypatch, capsys, case):
    """Достоверная иная ветка после absent/other разрешает пропуск без переключения.

    Группа: долгоживущий
    Ловит мутацию: Любая иная ветка ошибочно запрещается либо проверка переключает её: теряется штатный пропуск или сохранность.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create(case)
    before = []
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        if case == "absent":
            create("other")
        before.append(snapshot())
        return pull.Fresh()
    accept_red = None
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert len(calls["pull"]) == 1
    after = snapshot()
    assert after[1:] == before[0][1:]  # паспорт успешного перехода вправе менять ссылку документов.
    assert {k: v for k, v in after[0].items() if k.startswith(".git/refs/heads/") or k.endswith("/HEAD")} == {
        k: v for k, v in before[0][0].items() if k.startswith(".git/refs/heads/") or k.endswith("/HEAD")}
    assert store.get_task(conn, TASK)["state"] == "merge_gate", out
    assert calls["tree"] == calls["suite"] == []
    skipped = [r["detail"] for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]
    assert skipped == [f"worktree задачи не заведён или стоит не на ветке {BRANCH} — прогон полного набора tests/ пропущен"]
    assert skipped[0] in out
    assert not [r for r in rows if r["action"] == "approve отклонён"]


@pytest.mark.parametrize("accept_red", [None, "основание"])
def test_ac15_manual_refusal_precedes_untrusted_copy(tmp_root, monkeypatch, capsys, accept_red):
    """Непоставленная manual-отметка выигрывает у постороннего каталога.

    Группа: долгоживущий
    Ловит мутацию: решение о копии предваряет настоящее ручное решение,
    поэтому вывод и журнал теряют ожидаемую причину отсутствия отметки.
    Связка: approve, чтение ручных входов, настоящий журнал и БД.
    """
    import contextlib
    import os
    import signal
    import subprocess
    from pathlib import Path
    from types import SimpleNamespace
    from orchestrator import acceptance, appendix_tree, fixation, github_adapter, workspace
    from orchestrator import fsm_autogate, manual_check
    from tests.sandbox import _REAL_POPEN, strip_dash_c

    conn = seed_task("acceptance")
    store.insert_task(conn, "T002", "Сосед", "in_dev", "task/neighbor",
                      config.DEFAULT_TARGET, 25.0)
    clone = workspace.repo(config.DEFAULT_TARGET)
    wt = workspace.path(TASK)
    armed = []
    diagnostic = "контрольная ошибка чтения принадлежности"

    def read(argv, *args, **kwargs):
        command = strip_dash_c(argv[1:])
        if armed and command[:2] == ("worktree", "list"):
            armed.pop()
            return subprocess.CompletedProcess(argv, 128, "", diagnostic)
        timeout = kwargs.pop("timeout", 10)
        check = kwargs.pop("check", False)
        capture = kwargs.pop("capture_output", False)
        data = kwargs.pop("input", None)
        if capture:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        proc = _REAL_POPEN(argv, *args, **kwargs)
        try:
            out, err = proc.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            raise
        result = subprocess.CompletedProcess(argv, proc.returncode, out, err)
        if check:
            result.check_returncode()
        return result

    monkeypatch.setattr(subprocess, "run", read)

    def git(root, *args):
        result = read(["git", "-C", str(root), *args], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        return result.stdout.strip()

    git(clone, "-c", "user.name=Stand", "-c", "user.email=stand@example.invalid",
        "commit", "--allow-empty", "-qm", "stand")
    git(clone, "branch", BRANCH)
    git(clone, "update-ref", "refs/artifacts/" + TASK, "HEAD")
    neighbor = tmp_root.root / "neighbor"
    git(clone, "worktree", "add", "-q", "-b", "task/neighbor", str(neighbor))
    (neighbor / "control").write_text("сосед")
    wt.parent.mkdir(parents=True, exist_ok=True)

    def create(kind):
        if kind == "directory":
            wt.mkdir()
        elif kind in ("own", "other"):
            branch = BRANCH if kind == "own" else "task/other"
            if kind == "other":
                git(clone, "branch", branch)
            git(clone, "worktree", "add", "-q", str(wt), branch)
        if kind != "absent":
            (wt / "control").write_text("копия")

    def snapshot():
        return ({str(f.relative_to(clone)): f.read_bytes()
                 for f in clone.rglob("*") if f.is_file()},
                {str(f.relative_to(wt)): f.read_bytes()
                 for f in wt.rglob("*") if f.is_file()},
                {str(f.relative_to(neighbor)): f.read_bytes()
                 for f in neighbor.rglob("*") if f.is_file()},
                dict(store.get_task(conn, "T002")))

    monkeypatch.setattr(fsm, "confirm_fixation", lambda *a, **k: True)
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([], None))
    # Настоящее ручное решение получает читаемый пустой список.
    monkeypatch.setattr(store, "record_fixation", lambda *a: None)
    monkeypatch.setattr(fixation, "approve_sha_hint", lambda *a: "")
    calls = {"pull": [], "tree": [], "suite": [], "publish": []}
    monkeypatch.setattr(github_adapter, "undraft_mr", lambda *a: calls["publish"].append(a))
    suite_root = tmp_root.root / "with-plan"
    suite_root.mkdir()
    (suite_root / "PLAN-applied").write_text("дерево с приложением")

    @contextlib.contextmanager
    def tree(*args, **kwargs):
        calls["tree"].append((args, kwargs))
        yield SimpleNamespace(root=suite_root, refusal="", mark=lambda text: text)

    def suite(*args, **kwargs):
        calls["suite"].append((args, kwargs))
        return SimpleNamespace(green=True, detail="2 passed", digest="2 passed")

    monkeypatch.setattr(appendix_tree, "suite_tree", tree)
    monkeypatch.setattr(acceptance, "acceptance_suite", suite)
    create("directory")
    head = git(clone, "rev-parse", "HEAD")
    monkeypatch.setattr(fsm_autogate, "acceptance_manual_numbers", lambda *a: ([41], None))
    monkeypatch.setattr(manual_check, "head_chain", lambda *a: [head])
    expected = manual_check.refusal([41], store.task_steps(conn, TASK), [head])
    assert expected and "AC-41" in expected
    before = snapshot()
    task_before = dict(store.get_task(conn, TASK))
    def pull_boundary(*args, **kwargs):
        calls["pull"].append(args)
        return pull.Fresh()
    monkeypatch.setattr(pull, "evaluate", pull_boundary)
    fsm.cmd_approve(TASK, accept_red=accept_red)
    out = capsys.readouterr().out
    rows = store.task_steps(conn, TASK)
    assert [r["detail"] for r in rows if r["action"] == "approve отклонён"] == [expected]
    assert expected in out
    assert dict(store.get_task(conn, TASK)) == task_before
    assert snapshot() == before
    assert all(not values for values in calls.values())
    assert not [r for r in rows if r["action"].startswith("state ->")]
    assert not [r for r in rows if r["action"] == fsm.ACCEPTANCE_SUITE_SKIPPED_ACTION]
