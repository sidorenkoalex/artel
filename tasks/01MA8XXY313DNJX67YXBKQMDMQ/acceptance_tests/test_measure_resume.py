"""Восстановление очереди на управляемых результатах, без внешних процессов.

Группа: разовый
Красен до реализации: run_queue не принимает resume; первое утверждение проверяет договор.
"""
import inspect
from pathlib import Path
from unittest.mock import Mock

import pytest
from orchestrator import measure, suite_hold


def snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


class Window:
    def __init__(self):
        self.deadline = suite_hold.limit_bound()

    def clock(self):
        return 0

    def close(self):
        pass


def windows():
    while True:
        yield Window()


def completed(ids, outcome="passed"):
    records = []
    for tid in ids:
        records.append({"kind": "start", "id": tid})
        for stage in ("setup", "call", "teardown"):
            records.append({"kind": "stage", "id": tid, "stage": stage,
                            "outcome": ("failed" if outcome == "timeout" else outcome) if stage == "call" else "passed",
                            "timeout": outcome == "timeout" and stage == "call"})
    return records


class QueueStand:
    def __init__(self, root, monkeypatch, group):
        self.root = root
        import subprocess
        monkeypatch.setattr(subprocess, "Popen", Mock(side_effect=AssertionError("внешний процесс")))
        monkeypatch.setattr(measure, "reset_copy", Mock(side_effect=AssertionError("сброс копии")))
        self.group = group
        self.calls = []
        self.reply = lambda job: (completed(job.ids), False)
        monkeypatch.setattr(measure, "run_job", self.run)

    def run(self, copy, revision, job, window):
        self.calls.append((job.key, job.group, tuple(job.ids)))
        records, cut = self.reply(job)
        status = measure.job_status(job.ids, records, cut)
        return dict(status=status["status"], tests=status["tests"], records=records, seconds=0)

    def request(self, ids, basis=(), continued=None, check=None, incomplete=False):
        jobs = [measure.Job(key="part", paths=("tests/test_sample.py",), ids=tuple(ids),
                            group=self.group, seed="s1")] if ids else []
        resume = dict(groups={self.group: dict(ids=list(ids), continue_incomplete=incomplete)},
                      basis=list(basis), continued=set() if continued is None else continued,
                      check_inputs=check or (lambda: None))
        return measure.run_queue(jobs, [self.root / "copy"], "revision",
                                 self.root / "state", windows(), resume=resume)


@pytest.mark.parametrize("group", ["file:1:s1:2", "others:1:s1:2", "others:1:s1:1", "others:control:s1:1"])
@pytest.mark.parametrize("selected", ["a", "b", "c", "ab", "ac", "bc", "abc"])
@pytest.mark.parametrize("wanted", ["a", "b", "c", "ab", "ac", "bc", "abc"])
def test_ac10_queue_selection_matrix(monkeypatch, tmp_path, group, selected, wanted):
    """Подтверждённые S переживают сужение и расширение до T без повторной работы.

    Ловит мутацию: восстановление потомка по текущему составу родителя
    отклоняет bc → a, а фильтрация лишь результата скрывает лишний запуск b.
    Это матрица очереди; сквозной M01 командой требует отдельного наблюдения.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, group)

    def interrupt(job):
        raise measure.Interrupted(15)

    stand.reply = interrupt
    with pytest.raises(measure.Interrupted):
        stand.request("abc")
    cut_ids = set()

    def cut_then_finish(job):
        if job.ids[0] not in cut_ids:
            cut_ids.add(job.ids[0])
            return [{"kind": "start", "id": job.ids[0]}], True
        return completed(job.ids), False

    stand.reply = cut_then_finish
    result = stand.request(selected)
    assert result["results"]["part"]["tests"] == dict.fromkeys(selected, measure.PASSED)
    stand.reply = lambda job: (completed(job.ids), False)
    stand.calls.clear()
    result = stand.request(wanted)
    expected = [tid for tid in wanted if tid not in selected]
    assert [tid for key, group, ids in stand.calls for tid in ids] == expected
    assert result["results"]["part"]["tests"] == dict.fromkeys(wanted, measure.PASSED)
    stand.calls.clear()
    before = snapshot(tmp_path / "state")
    again = stand.request(wanted)
    assert stand.calls == []
    assert again["results"]["part"]["tests"] == result["results"]["part"]["tests"]
    assert snapshot(tmp_path / "state") == before


def test_ac10_empty_old_and_resume_calls(monkeypatch, tmp_path):
    """Q01 различает старый отказ без копий и новое чтение оснований без записи.

    Ловит мутацию: общий отказ без копий ломает проверочный resume-вызов;
    создание каталога либо окно превращают чтение в изменяющую операцию.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    run = Mock(side_effect=AssertionError("проверочный вызов запустил задание"))
    monkeypatch.setattr(measure, "run_job", run)
    state = tmp_path / "absent"
    with pytest.raises(ValueError, match="нет копий"):
        measure.run_queue([], [], "revision", state, ())
    assert not state.exists()
    result = measure.run_queue([], [], "revision", state, (), resume={
        "groups": {}, "basis": [], "continued": set(), "check_inputs": lambda: None})
    assert result["results"] == {}
    assert result["windows"] == 0
    assert result["lock_seconds"] == 0
    assert isinstance(result["basis"], dict)
    assert not state.exists()
    run.assert_not_called()


@pytest.mark.parametrize("change", ["delete", "replace", "inputs"])
def test_ac10_basis_recheck_is_read_only(monkeypatch, tmp_path, change):
    """C04 обнаруживает потерю использованного результата либо изменённый plan.json.

    Ловит мутацию: игнорирование basis или callback возвращает успех
    вместо отказа перед зависимым пакетом и публикацией.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "file:1:s1:1")
    result = stand.request("ab")
    stand.calls.clear()
    state = tmp_path / "state"
    basis = [result["basis"]]
    resume = dict(groups={}, basis=basis, continued=set(), check_inputs=lambda: None)
    before = snapshot(state)
    checked = measure.run_queue([], [], "revision", state, (), resume=resume)
    assert checked["results"] == {}
    assert checked["windows"] == checked["lock_seconds"] == 0
    assert snapshot(state) == before
    if change == "inputs":
        resume["check_inputs"] = lambda: "изменён plan.json"
    else:
        records = state / (result_key := "part.records.jsonl")
        assert records.exists(), result_key
        if change == "delete":
            records.unlink()
        else:
            records.write_text(records.read_text().replace('"passed"', '"failed"'))
    changed = snapshot(state)
    with pytest.raises(ValueError) as caught:
        measure.run_queue([], [], "revision", state, (), resume=resume)
    assert str(caught.value)
    if change == "inputs":
        assert "изменён plan.json" in str(caught.value)
    assert stand.calls == []
    assert snapshot(state) == changed


@pytest.mark.parametrize("selected", ["a", "b", "c", "ab", "ac", "bc", "abc"])
@pytest.mark.parametrize("wanted", ["a", "b", "c", "ab", "ac", "bc", "abc"])
def test_ac10_command_selection_matrix(monkeypatch, tmp_path, selected, wanted):
    """M01: команда восстанавливает второй прогон и публикует только актуальные id.

    Ловит мутацию: восстановление retry по суженному родителю даёт отказ
    вместо T минус S; фильтрация лишь TSV оставляет лишние фактические запуски.
    """
    assert hasattr(measure, "cmd_measure"), "нет команды measure"
    from _resume_command import CommandStand
    stand = CommandStand(tmp_path, monkeypatch)
    first = stand.invoke()
    assert first["code"] == 143, first
    assert stand.target_group is not None
    stand.select(selected)
    stand.phase = "cut"
    second = stand.invoke()
    assert second["code"] == 0, second
    stand.select(wanted)
    stand.phase = "done"
    third = stand.invoke()
    assert third["code"] == 0, third
    calls = [tid for call in third["calls"] if call["group"] == stand.target_group
             for tid in call["ids"]]
    assert calls == [stand.ids["abc".index(x)] for x in wanted if x not in selected]
    names, rows = {}, []
    for line in (stand.out / "outcomes.tsv").read_text().splitlines():
        if line.startswith("# "):
            short, full = line[2:].split("\t")
            names[short] = full
        else:
            fields = line.split("\t")
            if fields[:4] == ["1", "file", "s1", "2"]:
                rows.append((names[fields[4]], fields[5]))
    assert sorted(rows) == sorted((stand.ids["abc".index(x)], "passed") for x in wanted)
    before = (stand.out / "outcomes.tsv").read_bytes()
    fourth = stand.invoke()
    assert fourth["code"] == 0, fourth
    assert fourth["calls"] == []
    assert (stand.out / "outcomes.tsv").read_bytes() == before


@pytest.mark.parametrize("route", ["M01", "M02", "M03", "M04"])
def test_ac10_other_command_selection(monkeypatch, tmp_path, route):
    """Прочие проходят abc → bc → a через команду, затем пустой отбор и возврат.

    Ловит мутацию: команда восстанавливает retry по текущему составу,
    повторяет готовые id или публикует исходы исключённого отбора.
    """
    assert hasattr(measure, "cmd_measure"), "нет команды measure"
    from _resume_command import CommandStand, OtherCommandStand
    stand = CommandStand(tmp_path, monkeypatch) if route == "M01" else OtherCommandStand(tmp_path, monkeypatch, route)
    first = stand.invoke()
    assert first["code"] == 143, first
    assert stand.target_group is not None
    stand.select("bc")
    stand.phase = "cut"
    second = stand.invoke()
    assert second["code"] == 0, second
    for letters, expected in [("a", "a"), ("", ""), ("abc", "")]:
        stand.select(letters)
        stand.phase = "done"
        result = stand.invoke()
        assert result["code"] == 0, result
        actual = [tid for call in result["calls"] if call["group"] == stand.target_group
                  for tid in call["ids"]]
        assert actual == [stand.ids["abc".index(x)] for x in expected], result
        names, rows = {}, []
        prefix = {"M01": ["1", "file", "s1", "2"],
                  "M02": ["1", "others", "s1", "2"],
                  "M03": ["1", "others", "s1", "1"],
                  "M04": ["control", "others", "s1", "1"]}[route]
        for line in (stand.out / "outcomes.tsv").read_text().splitlines():
            if line.startswith("# "):
                short, full = line[2:].split("\t")
                names[short] = full
            else:
                fields = line.split("\t")
                if fields[:4] == prefix:
                    rows.append((names[fields[4]], fields[5]))
        assert sorted(rows) == sorted((stand.ids["abc".index(x)], "passed") for x in letters)
        before = (stand.out / "outcomes.tsv").read_bytes()
        repeat = stand.invoke()
        assert repeat["code"] == 0, repeat
        assert repeat["calls"] == [], repeat
        assert (stand.out / "outcomes.tsv").read_bytes() == before


@pytest.mark.parametrize("original,wanted,expected", [
    ("abc", "ac", ["a", "c"]), ("ab", "b", ["b"]),
    ("ab", "c", ["c"]), ("ab", "ab", ["a", "b"])])
def test_ac10_cut_selection(monkeypatch, tmp_path, original, wanted, expected):
    """Q03: после CUT положенный retry выполняется только для актуального running.

    Ловит мутацию: исключённый running исполняется при сужении либо
    новый id теряется при восстановлении остатка старого задания.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    def first(job):
        if len(stand.calls) == 1:
            return [{"kind": "start", "id": "a"}], True
        raise measure.Interrupted(15)
    stand.reply = first
    with pytest.raises(measure.Interrupted):
        stand.request(original)
    stand.calls.clear()
    stand.reply = lambda job: (completed(job.ids), False)
    result = stand.request(wanted)
    assert [tid for key, group, ids in stand.calls for tid in ids] == expected
    assert result["results"]["part"]["tests"] == dict.fromkeys(wanted, measure.PASSED)


@pytest.mark.parametrize("finished", ["", "a"])
def test_ac10_return_running_after_exclusion(monkeypatch, tmp_path, finished):
    """Q04/Q07: незаконченный id возвращается после завершения соседей.

    Ловит мутацию: исключение running стирает право на retry либо
    возврат abc повторно запускает уже завершённого соседа.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    running = "b" if finished else "a"
    def first(job):
        if len(stand.calls) == 1:
            return completed(finished) + [{"kind": "start", "id": running}], True
        raise measure.Interrupted(15)
    stand.reply = first
    with pytest.raises(measure.Interrupted):
        stand.request("abc")
    stand.calls.clear()
    stand.reply = lambda job: (completed(job.ids), False)
    selected = "ac" if finished else "b"
    stand.request(selected)
    assert [tid for key, group, ids in stand.calls for tid in ids] == (["c"] if finished else ["b"])
    stand.calls.clear()
    result = stand.request("abc")
    assert [tid for key, group, ids in stand.calls for tid in ids] == (["b"] if finished else ["a", "c"])
    assert result["results"]["part"]["tests"] == dict.fromkeys("abc", measure.PASSED)


def test_ac10_cut_retry_does_not_stop_group(monkeypatch, tmp_path):
    """Q06: снятый retry(a) и завершённый timeout(b) не останавливают c.

    Ловит мутацию: окончательный timeout снятого retry увеличивает серию,
    поэтому c ошибочно получает STOPPED вместо фактического исполнения.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    def reply(job):
        if job.ids[0] == "a":
            return [{"kind": "start", "id": "a"}], True
        return completed("b", "timeout") + completed("c"), False
    stand.reply = reply
    result = stand.request("abc")
    assert [ids for key, group, ids in stand.calls] == [("a", "b", "c"), ("a",), ("b", "c")]
    assert result["results"]["part"]["tests"] == {
        "a": measure.TIMEOUT, "b": measure.TIMEOUT, "c": measure.PASSED}
    stand.calls.clear()
    again = stand.request("abc")
    assert stand.calls == []
    assert again["results"]["part"]["tests"] == result["results"]["part"]["tests"]


def test_ac10_empty_selection_and_group_isolation(monkeypatch, tmp_path):
    """Q11: пустой отбор не стирает готовые ab и не отдаёт их другой группе.

    Ловит мутацию: очищенная история повторяет ab; общий кэш по id
    ошибочно пропускает работу независимой группы.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "first")
    stand.request("ab")
    stand.calls.clear()
    before = snapshot(tmp_path / "state")
    result = stand.request("")
    assert result["results"] == {}
    assert stand.calls == []
    assert snapshot(tmp_path / "state") == before
    result = stand.request("abc")
    assert [tid for key, group, ids in stand.calls for tid in ids] == ["c"]
    assert result["results"]["part"]["tests"] == dict.fromkeys("abc", measure.PASSED)
    # Независимая группа имеет независимый ключ, чтобы не задавать конфликт ключей.
    stand.calls.clear()
    job = measure.Job(key="other", paths=("tests/test_sample.py",), ids=("a", "b"), group="second", seed="s1")
    measure.run_queue([job], [tmp_path / "copy"], "revision", tmp_path / "state", windows(),
        resume=dict(groups={"second": dict(ids=["a", "b"], continue_incomplete=False)},
                    basis=[], continued=set(), check_inputs=lambda: None))
    assert [tid for key, group, ids in stand.calls for tid in ids] == ["a", "b"]


@pytest.mark.parametrize("corruption", ["fingerprint", "invalid_json", "invalid_status"])
def test_ac10_conflict_preserves_whole_batch(monkeypatch, tmp_path, corruption):
    """C02: повреждённая вторая часть запрещает запись новой первой части пакета.

    Ловит мутацию: поочерёдная проверка частей успевает сохранить соседа
    до обнаружения конфликта либо принимает испорченный статус за отсутствующий.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import json
    stand = QueueStand(tmp_path, monkeypatch, "group")
    stand.request("b")
    status_path = tmp_path / "state" / "part.status.json"
    status = json.loads(status_path.read_text())
    if corruption == "invalid_json":
        status_path.write_text("{")
    else:
        status["fingerprint" if corruption == "fingerprint" else "status"] = "invalid"
        status_path.write_text(json.dumps(status))
    before = snapshot(tmp_path / "state")
    stand.calls.clear()
    jobs = [measure.Job(key=key, paths=("tests/test_sample.py",), ids=(tid,), group="group", seed="s1")
            for key, tid in [("fresh", "a"), ("part", "b")]]
    with pytest.raises(ValueError) as caught:
        measure.run_queue(jobs, [tmp_path / "copy"], "revision", tmp_path / "state", windows(),
            resume=dict(groups={"group": dict(ids=["a", "b"], continue_incomplete=False)},
                        basis=[], continued=set(), check_inputs=lambda: None))
    assert "part" in str(caught.value)
    assert stand.calls == []
    assert snapshot(tmp_path / "state") == before


@pytest.mark.parametrize("kind", ["collect", "call", "skipped", "stopped"])
def test_ac10_partial_mutation_outcomes(monkeypatch, tmp_path, kind):
    """Q13: завершённый failed сохраняется, незавершённый call не становится passed.

    Ловит мутацию: успешный call без teardown публикуется как passed,
    skipped превращается в failed либо STOPPED стирает завершённый исход.
    """
    assert hasattr(measure, "mutation_outcomes"), "нет mutation_outcomes"
    a, b = "tests/test_sample.py::test_a", "tests/test_sample.py::test_b"
    records = completed([a], "failed")
    status = measure.JOB_DONE
    if kind == "collect":
        records.append(dict(kind="collect-error", path="tests/test_sample.py"))
        status = measure.JOB_COLLECT_ERROR
    elif kind == "call":
        records.extend([dict(kind="start", id=b), dict(kind="stage", id=b,
            stage="call", outcome="passed", timeout=False)])
    elif kind == "skipped":
        records.extend(completed([b], "skipped"))
    else:
        status = measure.JOB_STOPPED
    result = dict(status=status, records=records)
    outcomes = measure.mutation_outcomes([a, b], result, ["tests/test_sample.py"])
    assert outcomes[a] == measure.FAILED
    if kind == "collect":
        assert outcomes[b] == measure.FAILED
    elif kind == "skipped":
        assert outcomes[b] == measure.SKIPPED
    elif kind == "call":
        assert b not in outcomes
    else:
        assert outcomes[b] == measure.TIMEOUT


@pytest.mark.parametrize("copies", [1, 3])
def test_ac10_split_parts_keep_keys(monkeypatch, tmp_path, copies):
    """Q02: готовые разделённые части читаются с другим числом копий без окна.

    Ловит мутацию: число копий входит в идентичность задания и повторяет
    готовые части вместо чтения прежних ключей и исходов.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    jobs = [measure.Job(key=tid, paths=("tests/test_sample.py",), ids=(tid,), group="group", seed="s1")
            for tid in "abc"]
    resume = dict(groups={"group": dict(ids=list("abc"), continue_incomplete=False)},
                  basis=[], continued=set(), check_inputs=lambda: None)
    first = measure.run_queue(jobs, [tmp_path / "copy"], "revision", tmp_path / "state", windows(), resume=resume)
    before = snapshot(tmp_path / "state")
    stand.calls.clear()
    again = measure.run_queue(jobs, [tmp_path / str(i) for i in range(copies)],
        "revision", tmp_path / "state", (), resume=resume)
    assert again["results"] == first["results"]
    assert again["windows"] == 0
    assert stand.calls == []
    assert snapshot(tmp_path / "state") == before


@pytest.mark.parametrize("finished", ["", "a"])
def test_ac10_cut_without_running(monkeypatch, tmp_path, finished):
    """Q05: CUT до старта или между тестами не порождает одиночного retry.

    Ловит мутацию: отсутствие running подменяется первым id, поэтому
    повторяется завершённый a либо создаётся выдуманный retry.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    def reply(job):
        if len(stand.calls) == 1:
            return completed(finished), True
        return completed(job.ids), False
    stand.reply = reply
    result = stand.request("ab")
    assert len(stand.calls) <= 2
    if finished:
        assert [ids for key, group, ids in stand.calls[1:]] in ([("b",)], [])
        assert result["results"]["part"]["tests"]["a"] == measure.PASSED
    else:
        assert [ids for key, group, ids in stand.calls[1:]] in ([("a", "b")], [])



def test_ac10_incomplete_continues_once_per_invocation(monkeypatch, tmp_path):
    """Q08: отсутствие records даёт одно продолжение, затем только новый failed во втором прогоне.

    Ловит мутацию: незаписанный b считается готовым либо бесконечно
    назначается заново в пределах одного вызова команды.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "others:1:s1:1")
    stand.reply = lambda job: (completed([t for t in job.ids if t == "a"], "failed"), False)
    continued = set()
    stand.request("ab", continued=continued, incomplete=True)
    stand.calls.clear()
    continued = set()
    stand.request("ab", continued=continued, incomplete=True)
    assert [tid for key, group, ids in stand.calls for tid in ids] == ["b"]
    stand.calls.clear()
    stand.request("ab", continued=continued, incomplete=True)
    assert stand.calls == []
    stand.reply = lambda job: (completed(job.ids, "failed"), False)
    result = stand.request("ab", incomplete=True)
    assert [tid for key, group, ids in stand.calls for tid in ids] == ["b"]
    assert result["results"]["part"]["tests"] == dict.fromkeys("ab", measure.FAILED)


@pytest.mark.parametrize("sequence,executed", [
    (["timeout", "timeout", "passed", "passed"], ["a", "b"]),
    (["timeout", "passed", "timeout", "passed"], ["a", "b", "c", "d"])])
def test_ac10_ordered_timeout_stop(monkeypatch, tmp_path, sequence, executed):
    """Q09: при продолжении серии timeout пропускаются c,d; passed сбрасывает серию.

    Ловит мутацию: серия теряется при чтении истории или считается
    по сумме timeout, игнорируя прошедший тест между ними.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    from orchestrator import config
    monkeypatch.setattr(config, "FULL_SUITE_TIMEOUT_SEC", 600)
    monkeypatch.setattr(config, "FULL_SUITE_LOCK_WAIT_SEC", 1200)
    tick = [0]
    class ClockWindow(Window):
        def __init__(self):
            self.deadline = tick[0] + 600
        def clock(self):
            return tick[0]
    def timed_windows():
        while True:
            yield ClockWindow()
    jobs = [measure.Job(key=tid, paths=("tests/test_sample.py",), ids=(tid,), group="group", seed="s1", limit=300)
            for tid in "abcd"]
    resume = dict(groups={"group": dict(ids=list("abcd"), continue_incomplete=True)},
                  basis=[], continued=set(), check_inputs=lambda: None)
    stand.reply = lambda job: ([], False)
    measure.run_queue(jobs, [tmp_path / "copy"], "revision", tmp_path / "state", timed_windows(), resume=resume)
    stand.calls.clear()
    def timed_reply(job):
        tick[0] += 300
        return completed(job.ids, sequence["abcd".index(job.ids[0])]), False
    stand.reply = timed_reply
    resume["continued"] = set()
    result = measure.run_queue(jobs, [tmp_path / "copy"], "revision", tmp_path / "state", timed_windows(), resume=resume)
    assert [tid for key, group, ids in stand.calls for tid in ids] == executed
    if len(executed) == 2:
        assert result["results"]["c"]["status"] == measure.JOB_STOPPED
        assert result["results"]["d"]["status"] == measure.JOB_STOPPED
    stand.calls.clear()
    resume["continued"] = set()
    again = measure.run_queue(jobs, [tmp_path / "copy"], "revision", tmp_path / "state", timed_windows(), resume=resume)
    assert stand.calls == []
    assert again["results"] == result["results"]


@pytest.mark.parametrize("change", ["delete", "replace"])
def test_ac10_recheck_after_window_release(monkeypatch, tmp_path, change):
    """C04: использованный failed исчезает или меняется при освобождении окна.

    Ловит мутацию: очередь возвращает устаревший failed и позволяет
    зависимую работу после изменения подтверждённого основания.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    stand.reply = lambda job: (completed(job.ids, "failed"), False)
    changed = []
    class ChangingWindow(Window):
        def close(self):
            path = tmp_path / "state" / "part.records.jsonl"
            assert path.exists()
            if change == "delete":
                path.unlink()
            else:
                path.write_text(path.read_text().replace('"failed"', '"passed"'))
            changed.append(snapshot(tmp_path / "state"))
    job = measure.Job(key="part", paths=("tests/test_sample.py",), ids=("a",), group="group", seed="s1")
    with pytest.raises(ValueError):
        measure.run_queue([job], [tmp_path / "copy"], "revision", tmp_path / "state", [ChangingWindow()],
            resume=dict(groups={"group": dict(ids=["a"], continue_incomplete=False)},
                        basis=[], continued=set(), check_inputs=lambda: None))
    assert len(changed) == 1
    assert snapshot(tmp_path / "state") == changed[0]
    assert len(stand.calls) == 1


@pytest.mark.parametrize("corrupt", [False, True])
def test_ac10_results_arriving_during_wait(monkeypatch, tmp_path, corrupt):
    """C03: готовый результат появляется при ожидании окна; чужой отпечаток отвергается.

    Ловит мутацию: очередь не перечитывает состояние после ожидания,
    повторяет готовую часть либо затирает конфликтующий статус.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import json
    stand = QueueStand(tmp_path, monkeypatch, "group")
    job = measure.Job(key="part", paths=("tests/test_sample.py",), ids=("a",), group="group", seed="s1")
    arrived = []
    def wait_windows():
        # Независимый старый клиент сохраняет реальный результат за время ожидания.
        measure.run_queue([job], [tmp_path / "other-copy"], "revision", tmp_path / "state", windows())
        stand.calls.clear()
        if corrupt:
            path = tmp_path / "state" / "part.status.json"
            value = json.loads(path.read_text())
            value["fingerprint"] = "foreign"
            path.write_text(json.dumps(value))
        arrived.append(snapshot(tmp_path / "state"))
        yield Window()
    resume = dict(groups={"group": dict(ids=["a"], continue_incomplete=False)},
                  basis=[], continued=set(), check_inputs=lambda: None)
    if corrupt:
        with pytest.raises(ValueError, match="part"):
            measure.run_queue([job], [tmp_path / "copy"], "revision", tmp_path / "state", wait_windows(), resume=resume)
    else:
        result = measure.run_queue([job], [tmp_path / "copy"], "revision", tmp_path / "state", wait_windows(), resume=resume)
        assert result["results"]["part"]["tests"] == {"a": measure.PASSED}
    assert len(arrived) == 1
    assert stand.calls == []
    assert snapshot(tmp_path / "state") == arrived[0]


@pytest.mark.parametrize("boundary", [1, 2, 4])
def test_ac10_interrupted_chain_recovers_confirmed_work(monkeypatch, tmp_path, boundary):
    """C06: сигнал до результата, между CUT/retry и после готового retry сохраняет цепочку.

    Ловит мутацию: регистрация без результата становится вечным running,
    готовый потомок повторяется либо прерывание теряет номер сигнала.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    def reply(job):
        if len(stand.calls) == boundary:
            raise measure.Interrupted(15)
        if len(stand.calls) == 1:
            return [{"kind": "start", "id": "a"}], True
        if len(stand.calls) == 3:
            return [{"kind": "start", "id": "b"}], True
        return completed(job.ids), False
    stand.reply = reply
    with pytest.raises(measure.Interrupted) as caught:
        stand.request("abc")
    assert caught.value.signum == 15
    confirmed = snapshot(tmp_path / "state")
    stand.calls.clear()
    stand.reply = lambda job: (completed(job.ids), False)
    result = stand.request("abc")
    actual = [tid for key, group, ids in stand.calls for tid in ids]
    assert actual == (["b", "c"] if boundary == 4 else ["a", "b", "c"])
    assert result["results"]["part"]["tests"] == dict.fromkeys("abc", measure.PASSED)
    after = snapshot(tmp_path / "state")
    assert all(after[name] == data for name, data in confirmed.items() if name.endswith(".records.jsonl"))
    stand.calls.clear()
    stand.request("abc")
    assert stand.calls == []


@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
def test_ac10_parallel_completed_failure_survives_stop(monkeypatch, tmp_path, order):
    """Q10: три старта, два принятых timeout, затем failed третьего задания.

    Ловит мутацию: остановка группы затирает уже начатый c либо при
    повторном чтении превращает его failed в STOPPED и теряет второй прогон.
    Barrier удерживает все три старта; события отмечают завершение заглушек
    заданий. Способ чтения словаря результата очередью не ограничен.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import threading
    stand = QueueStand(tmp_path, monkeypatch, "others:1:s1:1")
    barrier = threading.Barrier(3, timeout=5)
    accepted = {tid: threading.Event() for tid in "ab"}
    journal = []

    def run(copy, revision, job, window):
        tid = job.ids[0]
        journal.append(("start", tid))
        barrier.wait()
        predecessor = order[0] if tid == order[1] else order[1] if tid == "c" else None
        if predecessor is not None:
            assert accepted[predecessor].wait(5), "предшествующее задание не завершилось"
        records = completed(job.ids, "failed" if tid == "c" else "timeout")
        status = measure.job_status(job.ids, records, False)
        result = dict(status=status["status"], tests=status["tests"], records=records, seconds=0)
        journal.append(("finish", tid))
        if tid in accepted:
            accepted[tid].set()
        return result

    monkeypatch.setattr(measure, "run_job", run)
    jobs = [measure.Job(key=tid, paths=("tests/test_sample.py",), ids=(tid,),
                        group=stand.group, seed="s1") for tid in "abc"]
    resume = dict(groups={stand.group: dict(ids=list("abc"), continue_incomplete=True)},
                  basis=[], continued=set(), check_inputs=lambda: None)
    first = measure.run_queue(jobs, [tmp_path / tid for tid in "abc"], "revision",
                              tmp_path / "state", windows(), resume=resume)
    assert {tid for event, tid in journal[:3] if event == "start"} == set("abc")
    assert [tid for event, tid in journal if event == "finish"] == [*order, "c"]
    assert first["results"]["c"]["tests"] == {"c": measure.FAILED}
    assert first["results"]["c"]["status"] != measure.JOB_STOPPED
    before = snapshot(tmp_path / "state")
    monkeypatch.setattr(measure, "run_job", stand.run)
    again = measure.run_queue(jobs, [tmp_path / "copy"], "revision",
                              tmp_path / "state", (), resume=resume)
    assert stand.calls == []
    assert again["results"] == first["results"]
    assert snapshot(tmp_path / "state") == before
    # Второй прогон выбирается по публичному результату первого.
    failed = [tid for job in jobs for tid, value in again["results"][job.key]["tests"].items()
              if value == measure.FAILED]
    assert failed == ["c"]
    second = measure.Job(key="second", paths=("tests/test_sample.py",), ids=tuple(failed),
                         group="others:1:s1:2", seed="s1")
    measure.run_queue([second], [tmp_path / "copy"], "revision", tmp_path / "state", windows(),
        resume=dict(groups={second.group: dict(ids=failed, continue_incomplete=True)},
                    basis=[again["basis"]], continued=set(), check_inputs=lambda: None))
    assert [ids for key, group, ids in stand.calls] == [("c",)]


@pytest.mark.parametrize("change", ["child_fingerprint", "missing_parent", "parent_cut"])
def test_ac10_legacy_descendant_conflicts(monkeypatch, tmp_path, change):
    """C02/C03: сохранённый retry нельзя использовать без достоверного CUT-родителя.

    Ловит мутацию: испорченный потомок считается отсутствующим и
    перезаписывается либо удалённый/подменённый предок допускает чужой retry.
    Историю создаёт прежний публичный вызов без resume.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import json
    stand = QueueStand(tmp_path, monkeypatch, "group")
    job = measure.Job(key="part", paths=("tests/test_sample.py",), ids=("a", "b"), group="group", seed="s1")
    stand.reply = lambda job: (([{"kind": "start", "id": "a"}], True)
                               if job.key == "part" else (completed(job.ids), False))
    measure.run_queue([job], [tmp_path / "copy"], "revision", tmp_path / "state", windows())
    child = next(key for key, group, ids in stand.calls if key != "part" and ids == ("a",))
    state = tmp_path / "state"
    if change == "missing_parent":
        (state / "part.status.json").unlink()
    elif change == "parent_cut":
        # Статус всё ещё CUT, но его running теперь b; прежний retry(a) чужой.
        (state / "part.records.jsonl").write_text(json.dumps(dict(kind="start", id="b")) + "\n")
    else:
        path = state / (child + ".status.json")
        status = json.loads(path.read_text())
        status["fingerprint"] = "foreign"
        path.write_text(json.dumps(status))
    before = snapshot(state)
    stand.calls.clear()
    with pytest.raises(ValueError) as caught:
        stand.request("ab")
    assert child in str(caught.value) or "part" in str(caught.value)
    assert stand.calls == []
    assert snapshot(state) == before


@pytest.mark.parametrize("form", ["absent", "list", "sources"])
def test_ac10_legacy_inventory_shapes(monkeypatch, tmp_path, form):
    """C05: старый CUT с завершёнными retry/rest читается без повторной работы.

    Ловит мутацию: обязательная новая опись отвергает старый каталог либо
    несовместимый разбор списка/jobs повторяет уже подтверждённые a,b.
    Формы history_entry и jobs/sources/seeds фиксируют формат старого клиента.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import dataclasses
    import hashlib
    import json
    group = "file-1-s1-2"
    key = group + "-" + hashlib.sha256(group.encode()).hexdigest()[:12]
    stand = QueueStand(tmp_path, monkeypatch, group)
    job = measure.Job(key=key, paths=("tests/test_sample.py",), ids=("a", "b"), group=group, seed="s1")
    stand.reply = lambda item: (([{"kind": "start", "id": "a"}], True)
                                if item.key == key else (completed(item.ids), False))
    state = tmp_path / "state"
    old = measure.run_queue([job], [tmp_path / "copy"], "revision", state, windows())
    assert old["results"][key]["tests"] == dict.fromkeys("ab", measure.PASSED)
    if form != "absent":
        entry = dataclasses.asdict(job)
        entry["overlay"] = {}
        document = [entry] if form == "list" else dict(jobs=[entry], sources=[], seeds=[])
        (state / (key + ".jobs.json")).write_text(json.dumps(document))
    before = snapshot(state)
    stand.calls.clear()
    result = measure.run_queue([job], [tmp_path / "copy"], "revision", state, (),
        resume=dict(groups={group: dict(ids=list("ab"), continue_incomplete=False)},
                    basis=[], continued=set(), check_inputs=lambda: None))
    assert result["results"][key]["tests"] == dict.fromkeys("ab", measure.PASSED)
    assert stand.calls == []
    assert result["windows"] == 0
    assert snapshot(state) == before


@pytest.mark.parametrize("last", ["failed", "skipped"])
def test_ac10_command_incomplete_second_run_selection(monkeypatch, tmp_path, last):
    """Q08/Q13: у прочих a завершён failed, b без записей, c прошёл.

    Ловит мутацию: после доведения b второй прогон повторяет готового a
    либо запускает skipped(b) как failed; повтор команды снова назначает работу.
    """
    assert hasattr(measure, "cmd_measure"), "нет команды measure"
    from _resume_command import OtherCommandStand
    stand = OtherCommandStand(tmp_path, monkeypatch, "M03")
    stand.phase = "done"
    original = stand.run
    finish = False
    def run(copy, revision, job, window):
        result = original(copy, revision, job, window)
        if job.group == stand.target_group:
            records = []
            for tid in job.ids:
                letter = tid[-1]
                if letter == "b" and not finish:
                    continue
                records.extend(completed([tid], "failed" if letter == "a" else last if letter == "b" else "passed"))
            state = measure.job_status(job.ids, records, False)
            return dict(status=state["status"], tests=state["tests"], records=records, seconds=0)
        return result
    monkeypatch.setattr(measure, "run_job", run)
    first = stand.invoke()
    assert first["code"] == 0, first
    target = stand.target_group
    assert target is not None
    finish = True
    second = stand.invoke()
    assert second["code"] == 0, second
    assert [tid for call in second["calls"] if call["group"] == target for tid in call["ids"]] == [stand.ids[1]]
    # Группу второго прогона находим по реальному первому запуску a.
    repeats = {call["group"] for call in first["calls"]
               if call["ids"] == [stand.ids[0]] and call["group"] != target}
    assert len(repeats) == 1, first
    assert [tid for call in second["calls"] if call["group"] in repeats for tid in call["ids"]] == ([stand.ids[1]] if last == "failed" else [])
    repeat = stand.invoke()
    assert repeat["code"] == 0, repeat
    assert repeat["calls"] == [], repeat


@pytest.mark.parametrize("change", ["delete", "passed"])
def test_ac10_command_rechecks_before_passport(monkeypatch, tmp_path, change):
    """C04: перед проверочным вызовом публикации меняется использованный failed.

    Ловит мутацию: команда не передаёт basis перед публикацией либо
    игнорирует отказ очереди и выпускает паспорт по устаревшему failed.
    """
    assert hasattr(measure, "cmd_measure"), "нет команды measure"
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    from _resume_command import CommandStand
    stand = CommandStand(tmp_path, monkeypatch)
    stand.phase = "done"
    original = measure.run_queue
    altered = []
    def queue(jobs, copies, revision, state_dir, windows, *, resume=None):
        if not jobs and resume and resume["basis"] and not altered:
            path = Path(state_dir) / (stand.defining + ".records.jsonl")
            assert path.exists()
            assert '"failed"' in path.read_text()
            if change == "delete":
                path.unlink()
            else:
                path.write_text(path.read_text().replace('"failed"', '"passed"'))
            altered.append(snapshot(stand.out))
        return original(jobs, copies, revision, state_dir, windows, resume=resume)
    monkeypatch.setattr(measure, "run_queue", queue)
    result = stand.invoke()
    assert altered, "нет проверочного вызова перед публикацией"
    assert result["code"] == 2, result
    assert result["stderr"], result
    assert not (stand.out / "passport.json").exists()
    assert not (stand.out / "passport.md").exists()
    assert snapshot(stand.out) == altered[0]


@pytest.mark.parametrize("change", ["map", "plan", "parameters"])
def test_ac10_command_rechecks_inputs_after_wait(monkeypatch, tmp_path, change):
    """C07: совместимый каталог меняется во время ожидания следующего окна.

    Ловит мутацию: однократная проверка до замка допускает чужие входы,
    запускает задания и перезаписывает результаты по прежнему плану.
    """
    assert hasattr(measure, "cmd_measure"), "нет команды measure"
    from _resume_command import CommandStand
    stand = CommandStand(tmp_path, monkeypatch)
    first = stand.invoke()
    assert first["code"] == 143, first
    paths = {"map": stand.map_path, "plan": stand.out / "plan.json",
             "parameters": stand.out / "parameters.json"}
    # Имя файла параметров берётся из прежнего договора команды.
    path = paths[change]
    assert path.exists(), path
    observed = []
    original = stand.windows
    def windows_after_change(*args, **kwargs):
        import json
        if change == "parameters":
            value = json.loads(path.read_text())
            value["per_function"] += 1
            path.write_text(json.dumps(value))
        else:
            path.write_text(path.read_text() + " ")
        observed.append((snapshot(stand.out), path.read_bytes()))
        yield from original(*args, **kwargs)
    monkeypatch.setattr(measure, "lock_windows", windows_after_change)
    stand.phase = "done"
    result = stand.invoke()
    assert observed
    assert result["code"] == 2, result
    assert result["calls"] == [], result
    assert snapshot(stand.out) == observed[0][0]
    assert path.read_bytes() == observed[0][1]


@pytest.mark.parametrize("variant", ["projection", "overlap", "conflict", "source", "collision"])
def test_ac10_projection_provenance_and_key_collisions(monkeypatch, tmp_path, variant):
    """Q12/C05: прежние проекции проверяются по реальным источникам без двойного зачёта.

    Ловит мутацию: один источник засчитан дважды, несовместимые итоги
    молча объединены либо текущий ключ затирает ранее сохранённый retry.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import dataclasses
    from _legacy_history import projection
    state = tmp_path / "state"
    root, retry = projection(state, completed, overlap=variant in ("overlap", "conflict"),
                             conflict=variant == "conflict")
    stand = QueueStand(tmp_path, monkeypatch, root.group)
    if variant == "source":
        (state / (root.key + ".records.jsonl")).unlink()
    current = dataclasses.replace(root, key=retry.key) if variant == "collision" else root
    before = snapshot(state)
    resume = dict(groups={root.group: dict(ids=list("ab"), continue_incomplete=False)},
                  basis=[], continued=set(), check_inputs=lambda: None)
    if variant in ("source", "conflict"):
        with pytest.raises(ValueError) as caught:
            measure.run_queue([current], [tmp_path / "copy"], "revision", state, (), resume=resume)
        assert root.key in str(caught.value)
    else:
        result = measure.run_queue([current], [tmp_path / "copy"], "revision", state, (), resume=resume)
        assert result["results"][current.key]["tests"] == dict.fromkeys("ab", measure.PASSED)
        assert result["windows"] == 0
    assert stand.calls == []
    assert snapshot(state) == before



def test_ac10_stopped_history_blocks_returned_unstarted(monkeypatch, tmp_path):
    """Q09: после двух завершённых timeout(b,c) возвращённый a не запускается.

    Ловит мутацию: новый отбор abc перенумеровывает историю и запускает
    a прежде ранее зарегистрированных b,c, хотя группа уже остановлена.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    stand.reply = lambda job: (completed(job.ids, "timeout"), False)
    stand.request("bc")
    stand.calls.clear()
    result = stand.request("abc")
    assert stand.calls == []
    assert result["results"]["part"]["tests"] == dict(a=measure.NOT_RUN, b=measure.TIMEOUT, c=measure.TIMEOUT)
    assert result["results"]["part"]["status"] == measure.JOB_STOPPED


def test_ac10_excluded_running_survives_neighbor_retry(monkeypatch, tmp_path):
    """Q07: running(a) исключён, b проходит свой CUT/retry, затем возвращается a.

    Ловит мутацию: повтор b присваивает право на retry исключённого a;
    при возврате a пропускается или запускается готовый b.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    stand = QueueStand(tmp_path, monkeypatch, "group")
    def interrupted(job):
        if len(stand.calls) == 1:
            return [dict(kind="start", id="a")], True
        raise measure.Interrupted(15)
    stand.reply = interrupted
    with pytest.raises(measure.Interrupted):
        stand.request("abc")
    stand.calls.clear()
    def neighbor(job):
        if len(stand.calls) == 1:
            return [dict(kind="start", id="b")], True
        return completed(job.ids), False
    stand.reply = neighbor
    result = stand.request("b")
    assert [ids for key, group, ids in stand.calls] == [("b",), ("b",)]
    assert result["results"]["part"]["tests"] == {"b": measure.PASSED}
    stand.calls.clear()
    stand.reply = lambda job: (completed(job.ids), False)
    result = stand.request("abc")
    assert [tid for key, group, ids in stand.calls for tid in ids] == ["a", "c"]
    assert result["results"]["part"]["tests"] == dict.fromkeys("abc", measure.PASSED)



def test_ac10_command_signal_before_first_window(monkeypatch, tmp_path):
    """C06: SIGTERM перед первым окном не публикует параметры и не теряет возможность повтора.

    Ловит мутацию: Interrupted превращается в обычный отказ 2 либо
    неполный каталог после сигнала мешает следующему вызову той же команды.
    """
    assert hasattr(measure, "cmd_measure"), "нет команды measure"
    from _resume_command import CommandStand
    stand = CommandStand(tmp_path, monkeypatch)
    stand.phase = "done"
    def interrupted_windows(*args, **kwargs):
        raise measure.Interrupted(15)
        yield
    monkeypatch.setattr(measure, "lock_windows", interrupted_windows)
    first = stand.invoke()
    assert first["code"] == 143, first
    assert first["calls"] == []
    assert not (stand.out / "parameters.json").exists()
    monkeypatch.setattr(measure, "lock_windows", stand.windows)
    second = stand.invoke()
    assert second["code"] == 0, second
    assert (stand.out / "passport.json").exists()
    third = stand.invoke()
    assert third["code"] == 0, third
    assert third["calls"] == []


@pytest.mark.parametrize("change", ["retry", "parent"])
def test_ac10_descendant_changes_while_waiting(monkeypatch, tmp_path, change):
    """C03: чужой retry или смена running у CUT появляются внутри ожидания.

    Ловит мутацию: проверка только перед окном допускает работу по
    изменённой цепочке и перезаписывает чужое подтверждение.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import json
    stand = QueueStand(tmp_path, monkeypatch, "group")
    job = measure.Job(key="part", paths=("tests/test_sample.py",), ids=("a", "b"), group="group", seed="s1")
    state = tmp_path / "state"
    changed = []
    def waiting():
        stand.reply = lambda item: (([dict(kind="start", id="a")], True)
                                   if item.key == "part" else (completed(item.ids), False))
        measure.run_queue([job], [tmp_path / "neighbor"], "revision", state, windows())
        retry = next(key for key, group, ids in stand.calls if key != "part" and ids == ("a",))
        if change == "retry":
            path = state / (retry + ".status.json")
            value = json.loads(path.read_text())
            value["fingerprint"] = "foreign"
            path.write_text(json.dumps(value))
        else:
            (state / "part.records.jsonl").write_text(json.dumps(dict(kind="start", id="b")) + "\n")
        stand.calls.clear()
        changed.append(snapshot(state))
        yield Window()
    resume = dict(groups={"group": dict(ids=list("ab"), continue_incomplete=False)},
                  basis=[], continued=set(), check_inputs=lambda: None)
    with pytest.raises(ValueError, match="part"):
        measure.run_queue([job], [tmp_path / "copy"], "revision", state, waiting(), resume=resume)
    assert len(changed) == 1
    assert stand.calls == []
    assert snapshot(state) == changed[0]


def test_ac10_ready_map_arrives_while_waiting(monkeypatch, tmp_path):
    """C07: другой вызов публикует совместимую карту до выдачи окна.

    Ловит мутацию: команда повторно собирает готовую карту или переписывает
    её байты вместо использования результата соседнего вызова.
    """
    assert hasattr(measure, "cmd_measure"), "нет команды measure"
    from _resume_command import CommandStand
    stand = CommandStand(tmp_path, monkeypatch)
    stand.phase = "done"
    published = []
    original_windows = stand.windows
    def waiting(*args, **kwargs):
        stand.out.mkdir(parents=True, exist_ok=True)
        data = stand.map_path.read_bytes() + b"  \n"
        (stand.out / "map.json").write_bytes(data)
        published.append(data)
        yield from original_windows(*args, **kwargs)
    monkeypatch.setattr(measure, "lock_windows", waiting)
    result = measure.cmd_measure(["--map-only", "--rev", "revision", "--procs", "1", "--out", str(stand.out)])
    assert result == 0
    assert len(published) == 1
    assert stand.calls == []
    assert (stand.out / "map.json").read_bytes() == published[0]
    assert not (stand.out / "passport.json").exists()


@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
def test_ac10_command_parallel_timeouts_keep_failed_repeat(monkeypatch, tmp_path, order):
    """Q10: команда повторяет поздний failed после двух параллельных timeout.

    Ловит мутацию: остановка группы теряет завершённый c и команда не
    назначает ему второй прогон; повторное чтение превращает c в STOPPED.
    События управляют завершением run_job, результаты — обычные словари.
    """
    assert hasattr(measure, "cmd_measure"), "нет команды measure"
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import threading
    from _resume_command import CommandStand
    stand = CommandStand(tmp_path, monkeypatch)
    stand.phase = "done"
    stand.procs = 3
    barrier = threading.Barrier(3, timeout=5)
    finished = {letter: threading.Event() for letter in "ab"}
    journal = []
    groups = []
    target_overlay = []
    original = stand.run
    monkeypatch.setattr(measure, "make_copies", lambda *a, **k: [tmp_path / letter for letter in "abc"])
    def run(copy, revision, job, window):
        # Контрольная цена 300 заставляет настоящий split_job делить три id.
        if job.overlay and job.seed == "s1" and not target_overlay:
            target_overlay.append(job.overlay)
        if job.overlay and job.seed == "s1" and job.overlay == target_overlay[0]:
            if job.group not in groups:
                groups.append(job.group)
            if job.group == groups[0]:
                assert len(job.ids) == 1
                tid = job.ids[0]
                letter = tid[-1]
                stand.calls.append(dict(key=job.key, group=job.group, ids=list(job.ids)))
                journal.append(("start", letter))
                barrier.wait()
                predecessor = order[0] if letter == order[1] else order[1] if letter == "c" else None
                if predecessor is not None:
                    assert finished[predecessor].wait(5)
                records = completed([tid], "failed" if letter == "c" else "timeout")
                status = measure.job_status(job.ids, records, False)
                journal.append(("finish", letter))
                if letter in finished:
                    finished[letter].set()
                return dict(status=status["status"], tests=status["tests"], records=records, seconds=0)
        result = original(copy, revision, job, window)
        if not job.overlay:
            for row in result["records"]:
                if row["kind"] == "stage":
                    row["duration"] = 100
        return result
    monkeypatch.setattr(measure, "run_job", run)
    result = stand.invoke()
    assert result["code"] == 0, result
    assert {letter for event, letter in journal[:3] if event == "start"} == set("abc")
    assert [letter for event, letter in journal if event == "finish"] == [*order, "c"]
    assert len(groups) >= 2
    assert [tid for call in result["calls"] if call["group"] == groups[1] for tid in call["ids"]] == [stand.ids[2]]
    saved = snapshot(stand.out / "jobs")
    again = stand.invoke()
    assert again["code"] == 0, again
    assert again["calls"] == []
    assert snapshot(stand.out / "jobs") == saved


@pytest.mark.parametrize("level", ["rest", "rest_retry"])
@pytest.mark.parametrize("conflict", [False, True])
def test_ac10_nested_overlap_provenance(monkeypatch, tmp_path, level, conflict):
    """Q12: проекция b пересекает сохранённый rest либо его retry.

    Ловит мутацию: повторный источник удваивает зачёт b; несовместимый
    подтверждённый failed молча заменяет passed и затирает старые файлы.
    Источник создаёт старый публичный режим очереди, суффиксы не задаются.
    """
    assert "resume" in inspect.signature(measure.run_queue).parameters, "нет договора resume"
    import dataclasses
    import hashlib
    import json
    stand = QueueStand(tmp_path, monkeypatch, "group")
    root = measure.Job(key="part", paths=("tests/test_sample.py",), ids=tuple("abc"), group="group", seed="s1")
    history = []
    def reply(job):
        if job.ids == tuple("abc"):
            records, cut = [dict(kind="start", id="a")], True
        elif job.ids == tuple("bc") and level == "rest_retry":
            records, cut = [dict(kind="start", id="b")], True
        else:
            records, cut = completed(job.ids), False
        status = measure.job_status(job.ids, records, cut)
        history.append((job, dict(status=status["status"], tests=status["tests"], records=records, seconds=0)))
        return records, cut
    stand.reply = reply
    state = tmp_path / "state"
    measure.run_queue([root], [tmp_path / "copy"], "revision", state, windows())
    source, result = next((job, result) for job, result in history
                          if job.ids == (("b",) if level == "rest_retry" else ("b", "c")))
    projected = dataclasses.replace(source, key=source.key + "~selection", ids=("b",))
    records = completed("b", "failed" if conflict else "passed")
    status = measure.job_status(projected.ids, records, False)
    projected_result = dict(status=status["status"], tests=status["tests"], records=records, seconds=0)
    data = dict(revision="revision", paths=list(projected.paths), ids=list(projected.ids),
                select_paths=None, seed=projected.seed, record_map=projected.record_map, env={}, overlay={})
    fingerprint = hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    (state / (projected.key + ".status.json")).write_text(json.dumps(dict(status=status["status"], seconds=0, fingerprint=fingerprint)))
    (state / (projected.key + ".records.jsonl")).write_text("".join(json.dumps(row) + "\n" for row in records))
    sources = [dict(job=dataclasses.asdict(job), result=result) for job, result in history]
    projected_entry = dict(job=dataclasses.asdict(projected), result=projected_result)
    if conflict:
        sources.append(projected_entry)
    document = dict(jobs=[dataclasses.asdict(root), dataclasses.asdict(projected)],
                    sources=sources, seeds=[] if conflict else [projected_entry])
    (state / "part.jobs.json").write_text(json.dumps(document))
    before = snapshot(state)
    stand.calls.clear()
    resume = dict(groups={"group": dict(ids=list("abc"), continue_incomplete=False)},
                  basis=[], continued=set(), check_inputs=lambda: None)
    if conflict:
        with pytest.raises(ValueError, match="part"):
            measure.run_queue([root], [tmp_path / "copy"], "revision", state, (), resume=resume)
    else:
        result = measure.run_queue([root], [tmp_path / "copy"], "revision", state, (), resume=resume)
        assert result["results"][root.key]["tests"] == dict.fromkeys("abc", measure.PASSED)
        assert len([row for row in result["results"][root.key]["records"]
                    if row.get("id") == "b" and row.get("kind") == "stage" and row.get("stage") == "call"]) == 1
        assert result["windows"] == 0
    assert stand.calls == []
    assert snapshot(state) == before
