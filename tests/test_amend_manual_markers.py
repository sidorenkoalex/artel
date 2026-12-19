"""Сохранение подтверждённых ручных оснований при правке планки.

Группа: долгоживущий
Красен до реализации: preserved_manual_markers отсутствует; команда теряет основание из markers.py.
"""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from orchestrator import acceptance, amend, config, store, workspace


@pytest.mark.parametrize("numbers", [[2], [2, 4], [4, 2]])
def test_ac1_preserves_each_locked_reason(numbers):
    """Независимая правка AC-1 сохраняет одно или два ручных основания.

    Ловит мутацию: возврат после первой пометки теряет второй номер;
    доверие только текущей ссылке разрешает ранее не закреплённый manual.
    """
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    reasons = {2: "отдельная ручная сверка", 4: "другая ручная сверка"}
    markers = "".join(f"# AC-{n}: manual — {reasons[n]}\n" for n in numbers)
    locked = {"files": {"markers.py": markers,
                         "test_ac1.py": "def test_ac1_old():\n    assert 1 == 1\n"},
              "extra_sources": []}
    candidate = deepcopy(locked)
    candidate["files"]["test_ac1.py"] = "def test_ac1_new():\n    assert 2 == 2\n"
    expected = {n: ("manual", reasons[n]) for n in numbers}
    assert amend.preserved_manual_markers(locked, candidate, locked, True) == (expected, [])
    candidate["files"]["markers.py"] = "".join(
        f"# AC-{n}: manual — {reasons[n]}\n" for n in reversed(numbers))
    assert amend.preserved_manual_markers(locked, candidate, candidate, True) == (expected, [])
    # Прочитанное отсутствие и ошибка чтения — разные неподтверждённые входы.
    for absent in [None, {"files": {}, "extra_sources": []}]:
        manual, _ = amend.preserved_manual_markers(absent, candidate, candidate, True)
        assert not manual


@pytest.mark.parametrize("path,text,default_python", [
    ("markers.py", "def test_ac2_fake():\n    assert True\n", True),
    ("_sandbox.py", "# AC-2: manual — отдельная ручная сверка\n", True),
    ("other.py", "# AC-2: manual — отдельная ручная сверка\n", True),
    ("nested/markers.py", "# AC-2: manual — отдельная ручная сверка\n", True),
    ("markers.py", "sample = '''\n# AC-2: manual — отдельная ручная сверка\n'''\n", True),
    ("markers.py", "sample = '# AC-2: manual — отдельная ручная сверка'\n", True),
    ("markers.py", " # AC-2: manual — отдельная ручная сверка\n", True),
    ("markers.py", "\t# AC-2: manual — отдельная ручная сверка\n", True),
    ("markers.py", "# AC-2: skip — отдельная ручная сверка\n", True),
    ("markers.py", "# AC-2: escalate — отдельная ручная сверка\n", True),
    ("markers.py", "# AC-2: ci — отдельная ручная сверка\n", True),
    ("markers.py", "# AC-2: manual — \n", True),
    ("markers.py", "# AC-2: manual\n", True),
    ("markers.py", "# AC-2: manual — отдельная ручная сверка\n", False),
])
def test_ac2_only_root_comment_is_additional_coverage(path, text, default_python):
    """Похожий текст, функция и другой профиль не становятся ручным основанием.

    Ловит мутацию: общий текстовый сканер вместо разбора настоящего корневого
    комментария выдаёт дополнительное покрытие для одного из запрещённых входов.
    """
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    snapshot = {"files": {path: text}, "extra_sources": []}
    manual, _ = amend.preserved_manual_markers(snapshot, snapshot, snapshot, default_python)
    assert manual == {}


@pytest.mark.parametrize("statement", ["raise RuntimeError('не исполнять')\n", "1 / 0\n"])
def test_ac2_marker_source_is_never_executed(statement):
    """Исполняемое выражение рядом с настоящим комментарием остаётся данными.

    Ловит мутацию: импорт markers.py вместо чтения текста исполняет исключение.
    """
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    snapshot = {"files": {"markers.py": statement +
                "# AC-2: manual — отдельная ручная сверка\n"}, "extra_sources": []}
    assert amend.preserved_manual_markers(snapshot, snapshot, snapshot, True) == (
        {2: ("manual", "отдельная ручная сверка")}, [])


@pytest.mark.parametrize("location,reverse", [
    ("markers.py", False), ("markers.py", True),
    ("test_ac1.py", False), ("test_ac1.py", True),
    ("extra_sources", False), ("extra_sources", True),
])
def test_ac3_conflicts_do_not_depend_on_order(location, reverse):
    """Разные причины внутри файла и категории между источниками дают конфликт.

    Ловит мутацию: свёртывание комментариев в словарь скрывает первую причину
    либо категорию; перестановка превращает конфликт в успешное сохранение.
    """
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    marker = "# AC-2: manual — отдельная ручная сверка\n"
    locked = {"files": {"markers.py": marker}, "extra_sources": []}
    candidate = deepcopy(locked)
    if location == "markers.py":
        lines = [marker, "# AC-2: manual — иная сверка\n"]
        candidate["files"][location] = "".join(reversed(lines) if reverse else lines)
    elif location == "extra_sources":
        sources = [marker, "# AC-2: skip — конфликт\n"]
        candidate["extra_sources"] = list(reversed(sources)) if reverse else sources
    else:
        pairs = [("markers.py", marker), (location, "# AC-2: skip — конфликт\n")]
        candidate["files"] = dict(reversed(pairs) if reverse else pairs)
    manual, errors = amend.preserved_manual_markers(locked, candidate, candidate, True)
    message = "\n".join(errors)
    assert 2 not in manual
    assert "AC-2" in message and "конфликт" in message.lower(), message
    if location != "extra_sources":
        assert location in message, message
    # Повторение одной и той же причины не является конфликтом причин.
    control = {"files": {"markers.py": marker + marker}, "extra_sources": []}
    assert amend.preserved_manual_markers(locked, control, control, True) == (
        {2: ("manual", "отдельная ручная сверка")}, [])


@pytest.mark.parametrize("side,replacement", [
    ("candidate", None), ("reference", None),
    ("candidate", ""), ("reference", ""),
    ("candidate", "# AC-2: manual — иная сверка\n"),
    ("reference", "# AC-2: manual — иная сверка\n"),
    ("candidate", "# AC-2: skip — отдельная ручная сверка\n"),
    ("reference", "# AC-2: skip — отдельная ручная сверка\n"),
    ("candidate", "# AC-4: manual — отдельная ручная сверка\n"),
    ("reference", "# AC-4: manual — отдельная ручная сверка\n"),
])
def test_ac3_requires_matching_candidate_and_reference(side, replacement):
    """Старая копия не компенсирует непрочитанный снимок или замену источника.

    Ловит мутацию: восстановление основания из locked разрешает удаление,
    смену номера, категории либо причины на диске или в ссылке документов.
    """
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    locked = {"files": {"markers.py": "# AC-2: manual — отдельная ручная сверка\n"},
              "extra_sources": []}
    snapshots = {"candidate": deepcopy(locked), "reference": deepcopy(locked)}
    snapshots[side] = (None if replacement is None else
                       {"files": ({"markers.py": replacement} if replacement else {}),
                        "extra_sources": []})
    manual, errors = amend.preserved_manual_markers(
        locked, snapshots["candidate"], snapshots["reference"], True)
    assert 2 not in manual
    assert errors, "утрата подтверждения должна быть диагностирована"


@pytest.mark.parametrize("old_manual", [False, True])
def test_ac3_manual_does_not_replace_lost_test(old_manual):
    """Единственный тест AC-2 удалён при прежнем либо вновь добавленном manual.

    Ловит мутацию: наличие ручной пометки позволяет потерять прежнее тестовое
    покрытие AC-2; контроль с сохранённым тестом различает постоянный отказ.
    """
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    marker = "# AC-2: manual — отдельная ручная сверка\n"
    locked = {"files": {"test_ac2.py": "def test_ac2_old():\n    assert 2 == 2\n"},
              "extra_sources": []}
    if old_manual:
        locked["files"]["markers.py"] = marker
    candidate = {"files": {"markers.py": marker}, "extra_sources": []}
    manual, errors = amend.preserved_manual_markers(locked, candidate, candidate, True)
    assert 2 not in manual
    if old_manual:
        message = "\n".join(errors)
        assert "AC-2" in message and "тест" in message.lower(), message
        control = deepcopy(locked)
        control["files"]["test_ac1.py"] = "def test_ac1_new():\n    assert 3 == 3\n"
        assert amend.preserved_manual_markers(locked, control, control, True) == (
            {2: ("manual", "отдельная ручная сверка")}, [])


@pytest.mark.parametrize("location,kind", [
    ("test_ac1.py", "skip"), ("test_ac1.py", "escalate"), ("test_ac1.py", "ci"),
    ("z_helper.py", "skip"), ("z_helper.py", "escalate"), ("z_helper.py", "ci"),
    ("nested/z_helper.py", "skip"), ("nested/z_helper.py", "escalate"),
    ("nested/z_helper.py", "ci"),
    ("extra_sources", "skip"), ("extra_sources", "escalate"), ("extra_sources", "ci"),
])
def test_ac3_keeps_every_manual_obligation_in_acceptance_order(location, kind):
    """Литерал затеняет только второй из двух manual при штатном разборе приёмки.

    Ловит мутацию: проверка лишь настоящих комментариев или лишь test-файлов
    допускает снимок, в котором AC-4 уже не требует ручной проверки; обход
    extra_sources перед markers.py ошибочно восстанавливает этот номер.
    """
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    marker = ("# AC-2: manual — отдельная ручная сверка\n"
              "# AC-4: manual — другая ручная сверка\n")
    locked = {"files": {"markers.py": marker}, "extra_sources": []}
    candidate = deepcopy(locked)
    shadow = f"example = '''\n# AC-4: {kind} — пример\n'''\n"
    if location == "extra_sources":
        candidate["extra_sources"] = [shadow]
    else:
        candidate["files"][location] = shadow
    manual, errors = amend.preserved_manual_markers(locked, candidate, candidate, True)
    message = "\n".join(errors)
    assert 4 not in manual
    assert "AC-4" in message and ("ручн" in message.lower() or "manual" in message), message
    if location != "extra_sources":
        assert location in message, message
    control = deepcopy(candidate)
    harmless = "example = '''\nтекст без пометки\n'''\n"
    if location == "extra_sources":
        control["extra_sources"] = [harmless]
    else:
        control["files"][location] = harmless
    assert amend.preserved_manual_markers(locked, control, control, True) == (
        {2: ("manual", "отдельная ручная сверка"), 4: ("manual", "другая ручная сверка")}, [])


@pytest.mark.parametrize("missing", ["test_ac3.py", "test_ac7.py"])
def test_ac3_does_not_cover_another_missing_criterion(missing):
    """Допуск ручного AC-2 не создаёт покрытие исчезнувшего независимого теста.

    Ловит мутацию: успешное ручное исключение подменяет совокупную трассируемость
    и возвращает дополнительные основания для других номеров.
    """
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    number = int(missing.removeprefix("test_ac").removesuffix(".py"))
    locked = {"files": {"markers.py": "# AC-2: manual — отдельная ручная сверка\n",
                         missing: f"def test_ac{number}_old():\n    assert 1 == 1\n"},
              "extra_sources": []}
    candidate = deepcopy(locked)
    del candidate["files"][missing]
    manual, _ = amend.preserved_manual_markers(locked, candidate, candidate, True)
    assert manual == {2: ("manual", "отдельная ручная сверка")}


@pytest.fixture
def amendment_case(real_git, monkeypatch):
    """Изолированные БД, рабочая копия и ссылка; внешние прогоны контролируются."""
    box = real_git
    task_id = "T901"  # Синтетическая запись только в БД временной песочницы.
    branch = "task/manual-markers-fixture"
    docs_ref = f"refs/artifacts/{task_id}"
    work = box.root / ".artel" / "work"
    docs = box.root / ".artel" / "docs"
    box.git("worktree", "add", "-q", "-b", branch, str(work))
    box.git("worktree", "add", "-q", "--detach", str(docs))
    conn = store.db()
    store.insert_task(conn, task_id, "Ручные основания", "in_dev", branch,
                      config.DEFAULT_TARGET, 10, is_canary=True)
    monkeypatch.setattr(workspace, "ensure", lambda *args: (work, None))
    prefix = Path("tasks") / task_id
    spec = (f"---\ntask: {task_id}\ntype: spec\nschema_version: 2\nstatus: ready\n---\n"
            "## Критерии приёмки\nAC-1. Арифметика.\nAC-2. Ручная сверка.\n")
    old_test = ('"""Образец.\n\nГруппа: разовый\n'
                'Зелёный с рождения: проверка арифметики.\n"""\n'
                'def test_ac1_sum():\n    assert 1 + 1 == 2\n')
    marker = "# AC-2: manual — отдельная ручная сверка\n"
    original = {"markers.py": marker, "test_ac1.py": old_test}

    def commit_sources(sources):
        target = docs / prefix / "acceptance_tests"
        target.mkdir(parents=True, exist_ok=True)
        (docs / prefix / "SPEC.md").write_text(spec, encoding="utf-8")
        for name, text in sources.items():
            (target / name).write_text(text, encoding="utf-8")
        box.git("-C", str(docs), "add", "--", prefix.as_posix())
        box.git("-C", str(docs), "commit", "-qm", "снимок планки")
        sha = box.git("-C", str(docs), "rev-parse", "HEAD").strip()
        box.git("update-ref", docs_ref, sha)
        store.record_fixation(conn, task_id)
        return sha

    locked = commit_sources(original)
    store.update_task(conn, task_id, tests_locked_sha=locked)
    collected = Mock(return_value=(True, "1 collected"))
    ran = Mock(return_value=(True, "1 passed"))
    monkeypatch.setattr(acceptance, "collect", collected)
    monkeypatch.setattr(acceptance, "run", ran)

    def prepare(from_branch, conflict):
        candidate = dict(original)
        candidate["test_ac1.py"] = old_test.replace("1 + 1 == 2", "2 + 2 == 4")
        if conflict:
            candidate["test_ac1.py"] += "# AC-2: skip — конфликт\n"
        if from_branch:
            commit_sources(candidate)
        else:
            target = work / prefix / "acceptance_tests"
            target.mkdir(parents=True, exist_ok=True)
            for name, text in candidate.items():
                (target / name).write_text(text, encoding="utf-8")
        return candidate

    def state():
        row = store.get_task(conn, task_id)
        return (row["tests_locked_sha"], row["fixed_sha"],
                box.git("rev-parse", docs_ref).strip(),
                box.git("rev-parse", branch).strip(),
                box.git("ls-tree", "-r", row["tests_locked_sha"]))

    return SimpleNamespace(box=box, task_id=task_id, conn=conn, prefix=prefix,
                           original=original, locked=locked, prepare=prepare,
                           state=state, collected=collected, ran=ran)


@pytest.mark.parametrize("from_branch", [False, True])
def test_ac4_command_preserves_manual_when_other_test_changes(amendment_case, from_branch):
    """Команда в in_dev связывает решение о manual с новым локом и прежним состоянием.

    Связка amend-tests — БД — ссылки проверяется в общей песочнице;
    внешние collect/run контролируются на публичной границе.
    Ловит мутацию: подключение допуска только к одной форме команды оставляет
    отказ по AC-2; перенос пометки или смена категории меняет байты нового лока.
    """
    case = amendment_case
    candidate = case.prepare(from_branch, False)
    failure = None
    try:
        amend.cmd_amend_tests(case.task_id, "независимая правка AC-1", from_branch=from_branch)
    except SystemExit as exc:
        failure = str(exc)
    assert failure is None, failure
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    locked = {"files": case.original, "extra_sources": []}
    proposed = {"files": candidate, "extra_sources": []}
    reference = proposed if from_branch else locked
    assert amend.preserved_manual_markers(locked, proposed, reference, True) == (
        {2: ("manual", "отдельная ручная сверка")}, [])
    row = store.get_task(case.conn, case.task_id)
    assert row["state"] == "in_dev"
    assert row["tests_locked_sha"] != case.locked
    for name, text in candidate.items():
        rel = (case.prefix / "acceptance_tests" / name).as_posix()
        assert case.box.git("show", f"{row['tests_locked_sha']}:{rel}") == text
    if not from_branch:
        case.collected.assert_called_once()
        case.ran.assert_called_once()
    assert store.lease_row(case.conn, case.task_id) is None


@pytest.mark.parametrize("from_branch", [False, True])
def test_ac5_conflict_refuses_before_lock_or_run(amendment_case, from_branch):
    """Конфликтующий skip отклоняется до прогона и записи нового лока.

    Связка amend-tests — БД — ссылки проверяется в общей песочнице,
    включая журнал отказа и освобождение lease.
    Ловит мутацию: игнорирование errors допуска или преждевременная фиксация
    меняет лок/ссылки; прежний отказ «нет теста» не совпадёт с конфликтом решения.
    """
    case = amendment_case
    candidate = case.prepare(from_branch, True)
    before = case.state()
    with pytest.raises(SystemExit) as caught:
        amend.cmd_amend_tests(case.task_id, "конфликтующий кандидат", from_branch=from_branch)
    message = str(caught.value)
    assert "AC-2" in message and "конфликт" in message.lower(), message
    assert hasattr(amend, "preserved_manual_markers"), "функции ещё нет"
    locked = {"files": case.original, "extra_sources": []}
    proposed = {"files": candidate, "extra_sources": []}
    manual, errors = amend.preserved_manual_markers(
        locked, proposed, proposed if from_branch else locked, True)
    assert 2 not in manual and errors
    assert all(error in message for error in errors), (message, errors)
    assert case.state() == before
    assert store.get_task(case.conn, case.task_id)["state"] == "in_dev"
    case.collected.assert_not_called()
    case.ran.assert_not_called()
    refusals = [row for row in store.task_steps(case.conn, case.task_id)
                if row["action"] == "amend-tests отклонён"]
    assert refusals and "AC-2" in refusals[-1]["detail"]
    assert store.lease_row(case.conn, case.task_id) is None
