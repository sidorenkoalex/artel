"""Ключи заданий очереди исполнителя замера `orchestrator/measure.py` (свойство вне долгоживущих тестов задачи 01M937CKM7PQARC36DT4VAC25E).

Малый тест на литералах: `measure.run_job` подменён шпионом, окна — подставной
итератор; без git, без дочерних процессов, без ожидания по часам.
"""
import importlib

import pytest

pytestmark = pytest.mark.size("small")

MODULE = "orchestrator.measure"


def test_executor_keys_continuation_key_distinct_from_submitted(
        monkeypatch, tmp_path):
    """Ключи заданий очереди: пустой и с «/» отклоняются, повтор ключа поданных заданий — отказ до окна, ключ продолжения не совпадает с поданным.

    Поданы задания «c» и «c~retry»; первое снимается посреди второго теста —
    ключ отдельного повтора выводится из «c», но занятым поданным ключом
    «c~retry» он быть не может: файлы состояния повтора затёрли бы итог
    поданного задания.

    Ловит мутацию: ключ продолжения без сверки с поданными ключами (повтор
    шедшего теста получает ключ «c~retry» и исполняется под ним); повтор
    ключа поданных заданий принят (очередь запрашивает окно); `Job` принимает
    пустой ключ или ключ с «/».
    """
    measure = importlib.import_module(MODULE)
    config = importlib.import_module("orchestrator.config")
    monkeypatch.setattr(config, "FULL_SUITE_LOCK_WAIT_SEC", 1900)
    monkeypatch.setattr(config, "FULL_SUITE_TIMEOUT_SEC", 900)

    for wrong in ("", "a/b"):
        with pytest.raises(ValueError):
            measure.Job(key=wrong, paths=("tests/test_a.py",),
                        ids=("tests/test_a.py::t1",))

    def stage(tid, name):
        return {"kind": "stage", "id": tid, "stage": name,
                "outcome": "passed", "timeout": False, "duration": 0.01}

    def full(tid):
        return [{"kind": "start", "id": tid}, stage(tid, "setup"),
                stage(tid, "call"), stage(tid, "teardown")]

    t1, t2 = "tests/test_c.py::t1", "tests/test_c.py::t2"
    other = "tests/test_o.py::t1"
    calls = []

    def spy(copy, revision, job, window):
        calls.append(job)
        if job.key == "c":
            records, cut = full(t1) + [{"kind": "start", "id": t2}], True
        else:
            records, cut = full(job.ids[0]), False
        status = measure.job_status(job.ids, records, cut)
        return {"status": status["status"], "records": records,
                "tests": status["tests"], "seconds": 1}

    monkeypatch.setattr(measure, "run_job", spy)

    class Window:
        """Окно со сроком 1000 и часами 0."""

        deadline = 1000

        def clock(self):
            return 0

        def close(self):
            pass

    requests = []

    def windows():
        while True:
            requests.append(1)
            yield Window()

    copies = [tmp_path / "copy"]
    twin = measure.Job(key="c", paths=("tests/test_c.py",), ids=(t1,))
    with pytest.raises(ValueError):
        measure.run_queue([twin, twin], copies, "r1", tmp_path / "dup",
                          windows())
    assert requests == []

    jobs = [measure.Job(key="c", paths=("tests/test_c.py",), ids=(t1, t2)),
            measure.Job(key="c~retry", paths=("tests/test_o.py",),
                        ids=(other,))]
    out = measure.run_queue(jobs, copies, "r1", tmp_path / "state", windows())
    keys = [job.key for job in calls]
    assert keys.count("c~retry") == 1
    retry = [job for job in calls if tuple(job.ids) == (t2,)]
    assert len(retry) == 1 and retry[0].key not in ("c", "c~retry")
    assert out["results"]["c"]["tests"] == {t1: "passed", t2: "passed"}
    assert out["results"]["c~retry"]["tests"] == {other: "passed"}
