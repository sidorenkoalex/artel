"""Исполнитель замера `orchestrator/measure.py` на стенде: копии, замок, задание, очередь, сторож, сигналы, текст модуля.

Группа: разовый
Красен до реализации: узлов исполнителя (`measure.guarded`, `measure.lock_windows`, `measure.run_job`, `measure.run_queue`…) в `orchestrator/measure.py` базы нет — первое утверждение каждого теста `hasattr(measure, …)` падает провалом проверки.

Стенд — репозиторий git в `tmp_path` с двумя ревизиями (раздел критериев
разовой группы SPEC). Замок стенда — не замок машины: `config.LOGS`
подменён на каталог внутри `tmp_path`. Подмены разовой группы (окно 40 с,
если не сказано иное; `WINDOW_MARGIN_SEC` = 1, `LOCK_YIELD_SEC` = 0,2,
`LOCK_OWN_PAUSE_SEC` = 0,5, `LOCK_POLL_SEC` = 0,2, `JOB_LIMIT_MIN_SEC` = 4,
`JOB_LIMIT_PAD_SEC` = 2) ставит `tune`; дочерний сценарий
`_stand_child.py` получает их аргументом. Копии заводятся только внутри
`measure.guarded()` и до запроса окна. Подпункты AC-9 — отдельные
функции. Процессы стенда, оставшиеся после теста, снимает фикстура
`reaper` по файлам `PROBE_PID`.

Стенд идёт по настоящему времени: сторож окна, пределы заданий и моменты
проверки («в момент `W.deadline + 1,5`», «через 0,5 с — второй сигнал»)
называет сам SPEC. Паузы и ожидание событий процессов — помощником
песочницы `tests.sandbox.wait_processes_gone` (опрос с паузой, путь,
который рекомендует гейт формы), без своих `time.sleep`.
"""
import ast
import contextlib
import importlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests.sandbox import wait_processes_gone

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, changed_paths  # noqa: E402

HERE = Path(__file__).resolve().parent
CHILD = HERE / "_stand_child.py"

TOY = "def double(n):\n    return n * 2\n"

TEST_FAST = '''\
import json
import os
import sys

from orchestrator.toy import double


def test_e1():
    assert double(2) == 4


def test_e2():
    out = os.environ.get("PROBE_OUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"pycache": os.environ.get("PYTHONPYCACHEPREFIX"),
                                 "argv": sys.argv}) + "\\n")
    assert double(3) == 6
'''

TEST_SLOW = '''\
import time


def test_s1():
    assert True


def test_s2():
    time.sleep(8)


def test_s3():
    assert True
'''

TEST_HANG = '''\
import os
import signal
import time


def _probe():
    path = os.environ.get("PROBE_PID")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{os.getpid()}\\n")
    if os.environ.get("PROBE_STUBBORN"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    time.sleep(30)


def test_h1():
    _probe()


def test_h2():
    _probe()


def test_h3():
    _probe()
'''

TEST_BROKEN = '''\
import measure_stand_missing_module  # noqa: F401


def test_b1():
    assert True
'''

EXTRA = "def triple(n):\n    return n * 3\n"

TEST_EXTRA = '''\
from orchestrator.extra import triple


def test_x1():
    assert triple(2) == 6
'''

TEST_EXTRA_TWO = '''\
from orchestrator.toy import double


def test_x1():
    assert double(1) == 2


def test_x2():
    assert double(5) == 10
'''

E1 = "tests/test_fast.py::test_e1"
E2 = "tests/test_fast.py::test_e2"
S1, S2, S3 = ("tests/test_slow.py::test_s1", "tests/test_slow.py::test_s2",
              "tests/test_slow.py::test_s3")
H1, H2, H3 = ("tests/test_hang.py::test_h1", "tests/test_hang.py::test_h2",
              "tests/test_hang.py::test_h3")
X2 = "tests/test_extra.py::test_x2"

# Подмены разовой группы (раздел критериев разовой группы SPEC).
MEASURE_OVERRIDES = {
    "WINDOW_MARGIN_SEC": 1,
    "LOCK_YIELD_SEC": 0.2,
    "LOCK_OWN_PAUSE_SEC": 0.5,
    "LOCK_POLL_SEC": 0.2,
    "JOB_LIMIT_MIN_SEC": 4,
    "JOB_LIMIT_PAD_SEC": 2,
}

NODES = ("guarded", "lock_windows", "make_copies", "reset_copy", "run_job",
         "run_queue")

GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "stand",
           "GIT_AUTHOR_EMAIL": "stand@example.invalid",
           "GIT_COMMITTER_NAME": "stand",
           "GIT_COMMITTER_EMAIL": "stand@example.invalid",
           "GIT_CONFIG_NOSYSTEM": "1"}


def git(repo, *args) -> str:
    """git в репозитории стенда; вывод строкой."""
    res = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
         "-C", str(repo), *args],
        capture_output=True, text=True, timeout=60, env=GIT_ENV,
        start_new_session=True)
    if res.returncode != 0:
        raise RuntimeError(f"git {args}: {res.stderr}")
    return res.stdout


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def stand(tmp_path):
    """Стенд: клон с двумя ревизиями и каталог `config.LOGS` стенда."""
    clone = tmp_path / "clone"
    clone.mkdir()
    git(clone, "init", "-q", "-b", "main")
    write(clone, "orchestrator/__init__.py", "")
    write(clone, "orchestrator/toy.py", TOY)
    write(clone, "tests/test_fast.py", TEST_FAST)
    write(clone, "tests/test_slow.py", TEST_SLOW)
    write(clone, "tests/test_hang.py", TEST_HANG)
    write(clone, "tests/test_broken.py", TEST_BROKEN)
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "первая")
    rev1 = git(clone, "rev-parse", "HEAD").strip()
    write(clone, "orchestrator/extra.py", EXTRA)
    write(clone, "tests/test_extra.py", TEST_EXTRA)
    git(clone, "add", "-A")
    git(clone, "commit", "-q", "-m", "вторая")
    rev2 = git(clone, "rev-parse", "HEAD").strip()
    logs = tmp_path / "logs"
    logs.mkdir()
    return SimpleNamespace(clone=clone, rev1=rev1, rev2=rev2, logs=logs,
                           lock=logs / "suite-run" / "lock.json")


@pytest.fixture
def reaper():
    """Перечень файлов `PROBE_PID`; на уборке — `SIGKILL` группам из них."""
    files = []
    yield files
    for path in files:
        for pid in pids_in(path):
            with contextlib.suppress(OSError):
                os.killpg(pid, signal.SIGKILL)
            with contextlib.suppress(OSError):
                os.kill(pid, signal.SIGKILL)


def load_measure():
    return importlib.import_module("orchestrator.measure")


def tune(monkeypatch, measure, stand, *, timeout=30, window=40):
    """Подмены разовой группы в процессе теста: замок стенда, окно и
    константы `measure`."""
    config = importlib.import_module("orchestrator.config")
    monkeypatch.setattr(config, "LOGS", stand.logs)
    monkeypatch.setattr(config, "FULL_SUITE_TIMEOUT_SEC", timeout)
    monkeypatch.setattr(config, "FULL_SUITE_LOCK_WAIT_SEC", timeout + window)
    for name, value in MEASURE_OVERRIDES.items():
        monkeypatch.setattr(measure, name, value)


class FakeWindow:
    """Подставное окно: срок, часы `time.monotonic`, `close()` без действия."""

    def __init__(self, deadline):
        self.taken_at = time.monotonic()
        self.deadline = deadline
        self.clock = time.monotonic

    def close(self):
        pass


def pids_in(path: Path) -> list:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []
    return [int(line) for line in text.split() if line.strip().isdigit()]


def gone(pid: int) -> bool:
    """«Процесса нет» — `os.kill(pid, 0)` бросает `ProcessLookupError`."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


POLL_PAUSE = 0.05


def wait_until(predicate, seconds: float) -> bool:
    """Истинно, как только `predicate()` истинно; не больше `seconds`
    секунд опросом с паузой `POLL_PAUSE` помощника песочницы."""
    polls = max(1, int(max(0.0, seconds) / POLL_PAUSE))
    return wait_processes_gone([predicate], lambda check: not check(),
                               polls=polls, pause=POLL_PAUSE)


def pause(seconds: float) -> None:
    """Пауза по настоящему времени — помощником песочницы."""
    wait_processes_gone([None], lambda _none: True, polls=1,
                        pause=max(0.0, seconds))


def sleep_until(moment: float) -> None:
    pause(moment - time.monotonic())


def lock_record(stand):
    try:
        return json.loads(stand.lock.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def porcelain(repo, *extra) -> list:
    return [line for line in git(repo, "status", "--porcelain", *extra)
            .splitlines() if line.strip()]


def worktrees(repo) -> list:
    return [line for line in git(repo, "worktree", "list").splitlines()
            if line.strip()]


def in_thread(fn, *args):
    """Поток-демон с вызовом `fn(*args)`; итог или исключение — в `box`."""
    box = {}

    def target():
        try:
            box["value"] = fn(*args)
        except BaseException as exc:  # noqa: BLE001 — сохраняется для разбора
            box["error"] = exc

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    return thread, box


def by_kind(records, kind, tid=None):
    return [r for r in records if r.get("kind") == kind
            and (tid is None or r.get("id") == tid)]


def stages(records, tid, name):
    return [r for r in by_kind(records, "stage", tid) if r.get("stage") == name]


def test_ac8_nodes_directly_on_second_revision(stand, monkeypatch, tmp_path):
    """Узлы напрямую на второй ревизии: копии, замок с основанием, сброс с наложением, задание, уборка.

    Внутри `measure.guarded()` заводятся две копии второй ревизии, берётся
    окно «проба узлов»; наложение заменяет `tests/test_extra.py` текстом с
    `test_x1`, `test_x2` и удаляет `orchestrator/extra.py`; затем мусор
    `junk.txt` и `orchestrator/junk_dir/x.py` и сброс без наложения;
    задание из `test_e2` и `test_x2` дважды подряд. После выхода — ни
    замка, ни копий, стенд чист.

    Ловит мутацию: наложение без удаления файла (`orchestrator/extra.py` на
    месте); сброс без `clean -ffdx` (`junk.txt` на месте либо `DirtyCopy`);
    id в командной строке (в `argv` есть `::`); отбор мимо файла перечня
    (записи `test_e1`/`test_x1`); общий каталог байткода у заданий (два
    одинаковых `pycache`); копии или замок не убираются на выходе.
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    suite_lock = importlib.import_module("orchestrator.suite_lock")
    tune(monkeypatch, measure, stand)
    probe = tmp_path / "probe.jsonl"
    overlay = {"tests/test_extra.py": TEST_EXTRA_TWO.encode("utf-8"),
               "orchestrator/extra.py": None}

    with measure.guarded():
        copies = measure.make_copies(stand.clone, stand.rev2, 2)
        assert len(copies) == 2
        windows = iter(measure.lock_windows("проба узлов", 1))
        window = next(windows)
        record = lock_record(stand)
        assert record is not None, "файла замка стенда нет"
        assert record["reason"] == "проба узлов"
        assert record["kind"] == suite_lock.KIND_EXTERNAL

        copy = Path(copies[0])
        measure.reset_copy(copy, stand.rev2, overlay)
        assert (copy / "tests/test_extra.py").read_text(
            encoding="utf-8") == TEST_EXTRA_TWO
        assert not (copy / "orchestrator/extra.py").exists()
        assert sorted(line[3:] for line in porcelain(copy)) == [
            "orchestrator/extra.py", "tests/test_extra.py"]

        (copy / "junk.txt").write_text("junk", encoding="utf-8")
        (copy / "orchestrator/junk_dir").mkdir()
        (copy / "orchestrator/junk_dir/x.py").write_text("x = 1\n",
                                                         encoding="utf-8")
        measure.reset_copy(copy, stand.rev2, {})
        assert porcelain(copy, "--ignored") == []
        assert not (copy / "junk.txt").exists()
        assert not (copy / "orchestrator/junk_dir/x.py").exists()
        assert (copy / "orchestrator/extra.py").is_file()

        job = measure.Job(key="e", paths=("tests/test_fast.py",
                                          "tests/test_extra.py"),
                          ids=(E2, X2), env={"PROBE_OUT": str(probe)},
                          overlay=overlay, limit=10)
        out = measure.run_job(copy, stand.rev2, job, window)
        assert out["status"] == measure.JOB_DONE, out
        test_records = [r for r in out["records"]
                        if r.get("kind") in ("start", "stage")]
        assert {r["id"] for r in test_records} == {E2, X2}
        assert len(by_kind(out["records"], "start")) == 2
        assert {r["outcome"] for r in by_kind(out["records"], "stage")} == {
            "passed"}

        measure.run_job(copy, stand.rev2, job, window)
        lines = [json.loads(line) for line in
                 probe.read_text(encoding="utf-8").splitlines() if line]
        assert len(lines) == 2
        for line in lines:
            assert not any("::" in arg for arg in line["argv"]), line["argv"]
        caches = [line["pycache"] for line in lines]
        assert caches[0] and caches[1] and caches[0] != caches[1]
        for cache in caches:
            assert not Path(cache).resolve().is_relative_to(copy.resolve())
        measure.reset_copy(copy, stand.rev2, {})
        assert list(copy.rglob("__pycache__")) == []

    assert not stand.lock.exists()
    assert len(worktrees(stand.clone)) == 1
    assert porcelain(stand.clone) == []
    for made in copies:
        assert not Path(made).exists()


def test_ac9_a_queue_state_dir_and_counts(stand, monkeypatch, tmp_path):
    """Очередь с каталогом состояния: повтор вызова исполняет только новые задания и задание с иным перечнем id.

    Три вызова `run_queue` с одним каталогом: «a», «b»; затем «a», «b»,
    «c», «d»; затем «b» с иным перечнем id. Шпион `run_job` считает вызовы
    и передаёт их настоящему узлу; окна — `measure.lock_windows` (окно
    40 с).

    Ловит мутацию: каталог состояния не читается (второй вызов исполняет
    «a» и «b» заново) либо читается без сверки отпечатка (третий вызов не
    исполняет «b»); число окон или секунды под замком не те (`windows` ≠ 1
    либо `lock_seconds` вне 0…40).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    tune(monkeypatch, measure, stand)
    real_run_job = measure.run_job
    calls = []

    def spy(copy, revision, job, window):
        calls.append(job.key)
        return real_run_job(copy, revision, job, window)

    monkeypatch.setattr(measure, "run_job", spy)
    state = tmp_path / "state"
    probe = tmp_path / "probe.jsonl"
    a = measure.Job(key="a", paths=("tests/test_fast.py",), ids=(E1,))
    b = measure.Job(key="b", paths=("tests/test_slow.py",), ids=(S1,))
    c = measure.Job(key="c", paths=("tests/test_slow.py",), ids=(S3,))
    d = measure.Job(key="d", paths=("tests/test_fast.py",), ids=(E2,),
                    env={"PROBE_OUT": str(probe)})
    b_other = measure.Job(key="b", paths=("tests/test_slow.py",), ids=(S3,))

    with measure.guarded():
        copies = measure.make_copies(stand.clone, stand.rev1, 1)
        rounds = [([a, b], ["a", "b"]), ([a, b, c, d], ["c", "d"]),
                  ([a, b_other, c, d], ["b"])]
        for jobs, executed in rounds:
            calls.clear()
            out = measure.run_queue(jobs, copies, stand.rev1, state,
                                    measure.lock_windows("проба очереди", 1))
            assert sorted(calls) == executed
            assert set(out["results"]) == {job.key for job in jobs}
            for key in out["results"]:
                assert out["results"][key]["status"] == measure.JOB_DONE
            assert out["windows"] == 1
            assert 0 < out["lock_seconds"] < 40
    assert not stand.lock.exists()


def test_ac9_b_cut_job_continued_under_one_key(stand, monkeypatch):
    """Задание из `test_s1`…`test_s3` с пределом 5 с снято на `test_s2`; повтор и продолжение дают один итог.

    `test_s2` спит 8 с: снятие по пределу застаёт его идущим; он
    исполняется отдельным заданием, `test_s3` — продолжением.

    Ловит мутацию: продолжение теряет тесты без записи начала (`test_s3` —
    `NOT_RUN`); итог расщепляется по ключам продолжений (в `results` иные
    ключи кроме «s»); снятый шедший тест не повторяется (`test_s2` —
    `NOT_RUN`).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    tune(monkeypatch, measure, stand)
    job = measure.Job(key="s", paths=("tests/test_slow.py",),
                      ids=(S1, S2, S3), limit=5)
    with measure.guarded():
        copies = measure.make_copies(stand.clone, stand.rev1, 1)
        out = measure.run_queue([job], copies, stand.rev1,
                                stand.logs.parent / "state-b",
                                measure.lock_windows("проба продолжения", 1))
    assert set(out["results"]) == {"s"}
    result = out["results"]["s"]
    assert result["tests"] == {S1: "passed", S2: "passed", S3: "passed"}
    assert result["status"] == measure.JOB_DONE
    assert len(by_kind(result["records"], "start", S2)) == 2


def test_ac9_c_group_stop_between_jobs_and_retry(stand, monkeypatch, tmp_path):
    """Остановка группы: следующее задание группы и отдельный повтор шедшего теста не исполняются.

    `stack.PER_TEST_TIMEOUT_SEC` = 6, одна копия. Задание группы «g» из
    `test_h1`, `test_h2` (предел 20 с) даёт два `TIMEOUT`, задание той же
    группы из `test_h3` остановлено. Задание группы «g2» из `test_h1`…
    `test_h3` (предел 15 с) снято на `test_h3`; повтор `test_h3`
    остановлен с группой до начала. Сначала тест проверяет ветку снятия
    (у `test_h2` одна запись начала и `teardown`, у `test_h3` запись
    начала), иначе падает с сообщением о медленном старте.

    Ловит мутацию: остановка группы не действует на следующие задания
    (есть записи `test_h3` во втором задании «g»); отдельный повтор не
    останавливается с группой (у `test_h3` две записи начала, исход
    `TIMEOUT`, время вызова 20 с и больше).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    stack = importlib.import_module("orchestrator.stack")
    tune(monkeypatch, measure, stand)
    monkeypatch.setattr(stack, "PER_TEST_TIMEOUT_SEC", 6)

    first = measure.Job(key="ga", paths=("tests/test_hang.py",),
                        ids=(H1, H2), group="g", limit=20)
    second = measure.Job(key="gb", paths=("tests/test_hang.py",), ids=(H3,),
                         group="g", limit=20)
    whole = measure.Job(key="g2", paths=("tests/test_hang.py",),
                        ids=(H1, H2, H3), group="g2", limit=15)
    with measure.guarded():
        copies = measure.make_copies(stand.clone, stand.rev1, 1)
        out = measure.run_queue([first, second], copies, stand.rev1,
                                tmp_path / "state-g",
                                measure.lock_windows("проба группы", 1))
        assert out["results"]["ga"]["tests"] == {H1: measure.TIMEOUT,
                                                 H2: measure.TIMEOUT}
        assert out["results"]["gb"]["status"] == measure.JOB_STOPPED
        assert out["results"]["gb"]["tests"] == {H3: measure.NOT_RUN}
        for result in out["results"].values():
            assert by_kind(result["records"], "start", H3) == []
            assert by_kind(result["records"], "stage", H3) == []

        started = time.monotonic()
        out = measure.run_queue([whole], copies, stand.rev1,
                                tmp_path / "state-g2",
                                measure.lock_windows("проба повтора", 1))
        spent = time.monotonic() - started

    records = out["results"]["g2"]["records"]
    assert (len(by_kind(records, "start", H2)) == 1
            and stages(records, H2, "teardown")
            and by_kind(records, "start", H3)), (
        "медленный старт pytest (дольше 3 с): при снятии шёл не test_h3 — "
        "ветка снятия не та, итог не проверяется")
    result = out["results"]["g2"]
    assert result["tests"] == {H1: measure.TIMEOUT, H2: measure.TIMEOUT,
                               H3: measure.NOT_RUN}
    assert result["status"] == measure.JOB_STOPPED
    assert stages(records, H3, "teardown") == []
    assert len(by_kind(records, "start", H3)) == 1
    assert spent < 20, f"вызов run_queue занял {spent:.1f} с"


def test_ac9_d_window_watchdog_kills_groups_and_releases(stand, monkeypatch,
                                                        tmp_path, reaper):
    """Сторож окна в срок снимает упрямые группы заданий обоих потоков одновременно и снимает замок.

    Окно 6 с; два задания (`test_h1`, `test_h2`, упрямые к `SIGTERM`) идут
    `run_job` в двух потоках с подставным окном на 60 с позже срока W —
    ни `run_job`, ни основной поток в срок W группы не снимают.

    Ловит мутацию: сторожа нет либо он привязан к потоку `run_job`
    (процессы и замок живы); сторож снимает замок, не снимая групп;
    снимает группы по очереди (замок снят позже срока плюс 5 с); снимает
    замок раньше срока (файла нет за 0,5 с до срока); окно сторожа по
    `FULL_SUITE_TIMEOUT_SEC` (сработал бы через 30 с, а не через 6).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    tune(monkeypatch, measure, stand, timeout=30, window=6)
    pid_file = tmp_path / "pids.txt"
    reaper.append(pid_file)
    env = {"PROBE_PID": str(pid_file), "PROBE_STUBBORN": "1"}
    jobs = [measure.Job(key=f"w{n}", paths=("tests/test_hang.py",), ids=(tid,),
                        env=env, limit=30) for n, tid in ((1, H1), (2, H2))]
    threads = []
    with measure.guarded():
        copies = measure.make_copies(stand.clone, stand.rev1, 2)
        windows = iter(measure.lock_windows("проба сторожа", 1))
        w = next(windows)
        fake = FakeWindow(w.deadline + 60)
        for copy, job in zip(copies, jobs):
            threads.append(in_thread(measure.run_job, copy, stand.rev1, job,
                                     fake))
        assert wait_until(lambda: len(pids_in(pid_file)) == 2,
                          w.deadline - 0.5 - time.monotonic()), (
            "процессы заданий не стартовали до срока окна")
        pids = pids_in(pid_file)
        sleep_until(w.deadline - 0.5)
        assert stand.lock.exists(), "замок снят раньше срока окна"
        sleep_until(w.deadline + measure.WINDOW_RELEASE_SLACK_SEC)
        assert [pid for pid in pids if not gone(pid)] == [], (
            "процессы заданий живы после срока окна плюс отсрочка")
        assert not stand.lock.exists(), "замок не снят в срок окна плюс 5 с"
        for thread, _box in threads:
            thread.join(timeout=10)


def test_ac9_e_run_job_watches_window_deadline(stand, monkeypatch, tmp_path):
    """`run_job` без замка и сторожа снимает задание в срок подставного окна.

    Задание из `test_h1` (предел 30 с, без `PROBE_STUBBORN`), окно со
    сроком через 3 с по `time.monotonic`.

    Ловит мутацию: `run_job` не следит за сроком окна (задание идёт до
    предела 30 с; итог позже 7 с от вызова).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    liveness = importlib.import_module("orchestrator.liveness")
    tune(monkeypatch, measure, stand)
    job = measure.Job(key="d", paths=("tests/test_hang.py",), ids=(H1,),
                      limit=30)
    with measure.guarded():
        copies = measure.make_copies(stand.clone, stand.rev1, 1)
        started = time.monotonic()
        out = measure.run_job(copies[0], stand.rev1, job,
                              FakeWindow(time.monotonic() + 3))
        spent = time.monotonic() - started
    assert out["status"] == measure.JOB_CUT
    assert out["tests"][H1] == measure.NOT_RUN
    assert spent <= 3 + liveness.GROUP_TERMINATE_GRACE_SEC + 1, spent


def test_ac9_f_closed_window_stops_its_watchdog(stand, monkeypatch, tmp_path,
                                              reaper):
    """Окно, закрытое раньше срока, не снимает в свой старый срок ни группы, ни замок следующего окна.

    Окно 10 с. W1 взято, через 3 с запрошено W2 (запрос закрывает W1).
    `run_job` из `test_h1` в потоке с окном на 60 с позже W2. В момент
    `W1.deadline + 1,5` (раньше `W2.deadline`) процесс жив, файл замка есть
    и его `pid` — процесс теста.

    Ловит мутацию: сторож закрытого раньше срока окна не остановлен — в
    старый срок он снимает группы и замок следующего окна (процесс мёртв
    или файла замка нет в `W1.deadline + 1,5`).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    tune(monkeypatch, measure, stand, timeout=30, window=10)
    pid_file = tmp_path / "pids.txt"
    reaper.append(pid_file)
    job = measure.Job(key="f", paths=("tests/test_hang.py",), ids=(H1,),
                      env={"PROBE_PID": str(pid_file)}, limit=30)
    with measure.guarded():
        copies = measure.make_copies(stand.clone, stand.rev1, 1)
        windows = iter(measure.lock_windows("проба закрытия", 1))
        w1 = next(windows)
        pause(3)
        w2 = next(windows)
        assert w2.deadline > w1.deadline + 1.5
        thread, _box = in_thread(measure.run_job, copies[0], stand.rev1, job,
                                 FakeWindow(w2.deadline + 60))
        assert wait_until(lambda: len(pids_in(pid_file)) == 1,
                          w1.deadline + 1.5 - time.monotonic()), (
            "процесс задания не стартовал до проверки")
        pid = pids_in(pid_file)[0]
        sleep_until(w1.deadline + 1.5)
        assert not gone(pid), "процесс задания снят в старый срок окна W1"
        record = lock_record(stand)
        assert record is not None, "замок снят в старый срок окна W1"
        assert record["pid"] == os.getpid()
    thread.join(timeout=10)


def test_ac9_g_guarded_exit_stops_watchdog(stand, monkeypatch):
    """Выход из `measure.guarded()` останавливает сторожа: замок, взятый после выхода, переживает срок окна.

    Окно 4 с; через 0,5 с после взятия — штатный выход; тест сам берёт
    замок стенда с основанием «после»; в момент `W.deadline + 1,5` файл
    замка есть, основание — «после».

    Ловит мутацию: сторож не остановлен выходом из `measure.guarded()` — в
    срок снимает замок, взятый уже не узлами (файла замка нет).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    suite_lock = importlib.import_module("orchestrator.suite_lock")
    tune(monkeypatch, measure, stand, timeout=30, window=4)
    with measure.guarded():
        windows = iter(measure.lock_windows("проба выхода", 1))
        w = next(windows)
        pause(0.5)
    try:
        assert suite_lock.acquire(None, kind=suite_lock.KIND_EXTERNAL,
                                  reason="после") is None
        sleep_until(w.deadline + 1.5)
        record = lock_record(stand)
        assert record is not None, "замок «после» снят сторожем"
        assert record["reason"] == "после"
    finally:
        suite_lock.release()


def test_ac9_h_collect_error_does_not_stop_other_tests(stand, monkeypatch):
    """Ошибка сбора одного файла не останавливает тесты другого.

    Копия первой ревизии; задание с путями `tests/test_broken.py` и
    `tests/test_fast.py` и перечнем id из `test_e1`.

    Ловит мутацию: нет ключа `--continue-on-collection-errors` — pytest
    прерывается на сборе (`JOB_COLLECT_ERROR`, у `test_e1` нет записей).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    tune(monkeypatch, measure, stand)
    job = measure.Job(key="z", paths=("tests/test_broken.py",
                                      "tests/test_fast.py"),
                      ids=(E1,), limit=10)
    with measure.guarded():
        copies = measure.make_copies(stand.clone, stand.rev1, 1)
        out = measure.run_job(copies[0], stand.rev1, job,
                              FakeWindow(time.monotonic() + 60))
    assert out["status"] == measure.JOB_DONE, out
    assert out["tests"][E1] == "passed"
    assert any(r.get("path") == "tests/test_broken.py"
               for r in by_kind(out["records"], "collect-error"))


def child_args(stand, tmp_path, mode, **paths) -> dict:
    return {"mode": mode, "clone": str(stand.clone), "revision": stand.rev1,
            "logs": str(stand.logs),
            "config": {"FULL_SUITE_TIMEOUT_SEC": 30,
                       "FULL_SUITE_LOCK_WAIT_SEC": 70},
            "measure": dict(MEASURE_OVERRIDES),
            **{k: str(v) for k, v in paths.items()}}


def start_child(args: dict, tmp_path: Path) -> subprocess.Popen:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(CODE_ROOT)
    log = open(tmp_path / f"child-{args['mode']}.log", "ab")
    return subprocess.Popen([sys.executable, str(CHILD), json.dumps(args)],
                            cwd=tmp_path, env=env, stdout=log, stderr=log,
                            start_new_session=True)


def stop_child(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        with contextlib.suppress(OSError):
            os.killpg(proc.pid, signal.SIGKILL)
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(timeout=10)


def test_ac10_sigterm_cleans_up_queue(stand, tmp_path, reaper):
    """`SIGTERM` дочернему сценарию посреди очереди: код 143, ни замка, ни копии, ни процесса задания.

    Сценарий в `measure.guarded()` заводит копию (путь — в файл отчёта),
    берёт окно и запускает очередь с упрямым заданием `test_h1`. Тест
    дожидается номера процесса задания, проверяет замок стенда за
    сценарием, шлёт `SIGTERM` и через 0,5 с второй.

    Ловит мутацию: обработчик `SIGTERM` не ставится (код −15); повторный
    сигнал не игнорируется — действие по умолчанию (код −15) либо
    прерывание уборки (замок, копия или процесс остались); уборка не
    снимает группу идущего задания (процесс `test_h1` жив); замок или
    копия остаются после сигнала.
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    pid_file = tmp_path / "pids.txt"
    report = tmp_path / "report.json"
    reaper.append(pid_file)
    args = child_args(stand, tmp_path, "queue", state=tmp_path / "state",
                      pid_file=pid_file, report=report)
    proc = start_child(args, tmp_path)
    try:
        assert wait_until(lambda: bool(pids_in(pid_file)), 30), (
            "задание сценария не стартовало: "
            + (tmp_path / "child-queue.log").read_text(errors="replace"))
        pid = pids_in(pid_file)[0]
        record = lock_record(stand)
        assert record is not None, "файла замка стенда нет"
        assert record["pid"] == proc.pid
        copy = json.loads(report.read_text(encoding="utf-8"))["copy"]

        os.kill(proc.pid, signal.SIGTERM)
        first = time.monotonic()
        pause(0.5)
        with contextlib.suppress(ProcessLookupError):
            os.kill(proc.pid, signal.SIGTERM)
        try:
            code = proc.wait(timeout=max(0.0, first + 15 - time.monotonic()))
        except subprocess.TimeoutExpired:
            code = None
        assert code == 128 + signal.SIGTERM, code
        assert wait_until(lambda: not stand.lock.exists()
                          and not Path(copy).exists() and gone(pid), 2), (
            f"после выхода: замок {stand.lock.exists()}, копия "
            f"{Path(copy).exists()}, процесс жив {not gone(pid)}")
    finally:
        stop_child(proc)


def test_ac11_module_text_nodes_and_call_sites():
    """Разбор `ast` модуля: узлы есть, замок, копии, pytest и сигналы — только внутри узлов; диспетчер не тронут.

    Ловит мутацию: pytest запускается своей командой (константа
    `"pytest"`, вызова `place_command` в `run_job` нет); второй путь взятия
    замка или запуска pytest мимо узлов (вызов в функции верхнего уровня
    вне перечня); обработчики сигналов, поставленные в другом узле;
    команда в диспетчере (`orchestrator/artel.py` в диффе); на коде базы
    тест зелёный на пустом месте (первое утверждение).
    """
    source = (Path(CODE_ROOT) / "orchestrator" / "measure.py").read_text(
        encoding="utf-8")
    tree = ast.parse(source)
    functions = {node.name: node for node in tree.body
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    classes = {node.name: node for node in tree.body
               if isinstance(node, ast.ClassDef)}
    missing = [name for name in NODES if name not in functions]
    assert missing == [] and "Window" in classes, (
        f"узлов верхнего уровня нет: {missing}, Window: {'Window' in classes}")

    allowed = set(NODES) | {"Window"}
    watched = {"_base_copy", "place_command", "place_env",
               "terminate_process_group"}

    def called(call):
        func = call.func
        if isinstance(func, ast.Attribute):
            if (func.attr in ("acquire", "release")
                    and isinstance(func.value, ast.Name)
                    and func.value.id == "suite_lock"):
                return f"suite_lock.{func.attr}"
            if (func.attr == "signal" and isinstance(func.value, ast.Name)
                    and func.value.id == "signal"):
                return "signal.signal"
            return func.attr if func.attr in watched else None
        if isinstance(func, ast.Name) and func.id in watched:
            return func.id
        return None

    sites = []
    for top in tree.body:
        owner = getattr(top, "name", "<уровень модуля>")
        for node in ast.walk(top):
            if isinstance(node, ast.Call):
                name = called(node)
                if name is not None:
                    sites.append((node.lineno, owner, name))
    print("места вызова (строка, функция верхнего уровня, вызов):")
    for site in sites:
        print(f"  {site[0]}: {site[1]} — {site[2]}")

    outside = [s for s in sites if s[2] != "signal.signal" and s[1] not in allowed]
    assert outside == [], f"вызовы вне узлов: {outside}"
    signal_outside = [s for s in sites
                      if s[2] == "signal.signal" and s[1] != "guarded"]
    assert signal_outside == [], f"signal.signal вне guarded: {signal_outside}"
    in_run_job = {name for _line, owner, name in sites if owner == "run_job"}
    assert "place_command" in in_run_job, "в run_job нет вызова place_command"
    assert "place_env" in in_run_job, "в run_job нет вызова place_env"
    pytest_constants = [node.lineno for node in ast.walk(tree)
                        if isinstance(node, ast.Constant)
                        and node.value == "pytest"]
    assert pytest_constants == [], (
        f"строковая константа \"pytest\" в строках {pytest_constants}")
    assert "orchestrator/artel.py" not in changed_paths()


def test_ac12_sigint_and_sighup_restore_handlers(stand, tmp_path):
    """`SIGINT` и `SIGHUP` дочернему сценарию в `measure.guarded()`: коды 130 и 129, обработчики восстановлены.

    Ловит мутацию: обработчик `SIGHUP` не ставится (код −1); `SIGINT` идёт
    как `KeyboardInterrupt`, а не `measure.Interrupted` (код −2 либо иной,
    не 130); обработчики не восстанавливаются на выходе (признак ложен).
    """
    measure = load_measure()
    assert hasattr(measure, "guarded"), "узла measure.guarded ещё нет"
    assert hasattr(measure, "Interrupted"), "исключения Interrupted ещё нет"
    for signum, expected in ((signal.SIGINT, 130), (signal.SIGHUP, 129)):
        ready = tmp_path / f"ready-{int(signum)}"
        report = tmp_path / f"report-{int(signum)}.json"
        args = child_args(stand, tmp_path, "signal", ready=ready,
                          report=report)
        proc = start_child(args, tmp_path)
        try:
            assert wait_until(ready.exists, 20), (
                "сценарий не вошёл в guarded: "
                + (tmp_path / "child-signal.log").read_text(errors="replace"))
            os.kill(proc.pid, signum)
            try:
                code = proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                code = None
            assert code == expected, (signum, code)
            data = json.loads(report.read_text(encoding="utf-8"))
            assert data["signum"] == int(signum)
            assert data["restored"] is True
        finally:
            stop_child(proc)


def test_ac13_copy_failure_dirty_copy_and_git_timeout(stand, monkeypatch):
    """Сбои копий и git: отказ копии, нечистая копия по `status`, истёкший срок git.

    (а) Копия на несуществующей ревизии — `CopyFailed` с текстом, учёт
    клона чист. (б) Шпион `gitcmd.read` отвечает на `status` строкой
    ` M tests/test_fast.py`, прочее передаёт настоящей функции —
    `DirtyCopy` с этим путём, у каждого вызова срок `GIT_TIMEOUT_SEC`.
    (в) Шпион бросает `gitcmd.Timeout` на первом вызове — `GitTimeout` с
    командой и путём копии.

    Ловит мутацию: отказ копии теряется либо оставляет копию в учёте клона
    (вход (а)); пустой `status --porcelain` не проверяется (вход (б):
    исключения нет); git под замком без срока либо мимо `gitcmd.read`
    (вход (б): `timeout` не тот или шпион не вызван); `status` без срока;
    срок git выходит наружу `gitcmd.Timeout` без команды и копии (вход (в)).
    """
    measure = load_measure()
    for name in NODES:
        assert hasattr(measure, name), f"узла measure.{name} ещё нет"
    gitcmd = importlib.import_module("orchestrator.gitcmd")
    tune(monkeypatch, measure, stand)
    real_read = gitcmd.read

    with measure.guarded():
        with pytest.raises(measure.CopyFailed) as failed:
            measure.make_copies(stand.clone, "0" * 40, 1)
        assert str(failed.value).strip()
        assert len(worktrees(stand.clone)) == 1

        copy = Path(measure.make_copies(stand.clone, stand.rev2, 1)[0])
        seen = []

        def dirty(repo, *args, **kwargs):
            seen.append((args, kwargs))
            if "status" in [str(a) for a in args]:
                text = kwargs.get("text", False)
                out = " M tests/test_fast.py\n"
                return subprocess.CompletedProcess(
                    ["git", *args], 0, out if text else out.encode(),
                    "" if text else b"")
            return real_read(repo, *args, **kwargs)

        monkeypatch.setattr(gitcmd, "read", dirty)
        try:
            with pytest.raises(measure.DirtyCopy) as dirty_copy:
                measure.reset_copy(copy, stand.rev2, {})
        finally:
            monkeypatch.setattr(gitcmd, "read", real_read)
        assert list(dirty_copy.value.paths) == ["tests/test_fast.py"]
        assert any("status" in [str(a) for a in args] for args, _kw in seen)
        assert seen and all(kw.get("timeout") == measure.GIT_TIMEOUT_SEC
                            for _args, kw in seen), seen

        first_args = []

        def expired(repo, *args, **kwargs):
            first_args.append(args)
            raise gitcmd.Timeout("срок истёк")

        monkeypatch.setattr(gitcmd, "read", expired)
        try:
            with pytest.raises(measure.GitTimeout) as timed_out:
                measure.reset_copy(copy, stand.rev2, {})
        finally:
            monkeypatch.setattr(gitcmd, "read", real_read)
        assert Path(timed_out.value.copy) == copy
        assert first_args and str(first_args[0][0]) in str(
            timed_out.value.command)


def test_ac14_foreign_lock_survives_guarded_exit(stand, monkeypatch):
    """Замок, взятый не узлами, переживает выход из `measure.guarded()` — штатный и исключением.

    Ловит мутацию: уборка снимает любой замок процесса
    (`suite_lock.release()` без учёта взятого узлами) — замок «чужой»
    исчезает.
    """
    measure = load_measure()
    assert hasattr(measure, "guarded"), "узла measure.guarded ещё нет"
    suite_lock = importlib.import_module("orchestrator.suite_lock")
    tune(monkeypatch, measure, stand)
    try:
        with measure.guarded():
            assert suite_lock.acquire(None, kind=suite_lock.KIND_EXTERNAL,
                                      reason="чужой") is None
        record = lock_record(stand)
        assert record is not None, "замок «чужой» снят штатным выходом"
        assert record["reason"] == "чужой"
    finally:
        suite_lock.release()

    try:
        with pytest.raises(RuntimeError):
            with measure.guarded():
                assert suite_lock.acquire(None, kind=suite_lock.KIND_EXTERNAL,
                                          reason="чужой") is None
                raise RuntimeError("выход исключением")
        record = lock_record(stand)
        assert record is not None, "замок «чужой» снят выходом исключением"
        assert record["reason"] == "чужой"
    finally:
        suite_lock.release()
