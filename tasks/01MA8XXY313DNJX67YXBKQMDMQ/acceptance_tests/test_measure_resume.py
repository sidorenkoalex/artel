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
                            "outcome": outcome if stage == "call" else "passed",
                            "timeout": outcome == "timeout" and stage == "call"})
    return records


class QueueStand:
    def __init__(self, root, monkeypatch, group):
        self.root = root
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
