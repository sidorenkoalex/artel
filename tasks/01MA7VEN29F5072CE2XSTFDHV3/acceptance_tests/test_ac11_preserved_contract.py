"""Разовая сверка сохранённого договора и два прохода doctor после смерти владельца.

Группа: разовый
Зелёный с рождения: AC-11 сохраняет поставленные правила cleanup_decision и адресную защиту пары.
"""
import contextlib
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from unittest import mock

from orchestrator import canary, config, doctor, liveness, store
from orchestrator.doctor import orphans

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, changed_paths


def test_ac11_existing_checks_and_their_infrastructure_are_preserved(capfd):
    """Существующие проверки решения, повторного сигнала и своей строки исполняются без копирования.

    Зелёный с рождения: проверяется сохранённый набор; процессную часть защиты
    после смерти владельца дополняет второй метод этого разового файла.
    """
    paths = ["tests/test_canary_cleanup_contract.py", "tests/test_canary_parallel.py",
             "tests/test_canary_run_task.py"]
    assert not set(paths).intersection(changed_paths())
    nodes = [
        paths[0] + "::test_ac1_cleanup_requires_complete_final_confirmation",
        paths[0] + "::test_ac2_only_registered_retained_pair_is_protected",
        paths[1] + "::StopTest::test_killed_child_with_own_row_gets_no_duplicate",
        paths[1] + "::StopTest::test_second_signal_does_not_interrupt_stop",
        paths[2] + "::RunTaskBodyTest::test_signal_before_task_exits_without_row",
    ]
    proc = subprocess.Popen([sys.executable, "-m", "pytest", *nodes,
                             "-p", "no:cacheprovider", "-p", "timeout", "-o", "timeout=120", "-q"],
                            cwd=CODE_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=True)
    try:
        output, _ = proc.communicate(timeout=100)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(timeout=10)
    with capfd.disabled():
        print(output.decode())
    assert proc.returncode == 0, output.decode()


def test_ac11_two_doctor_passes_keep_only_the_unconfirmed_pair(tmp_root, monkeypatch, capfd):
    """Умерший владелец оставил реальную регистрацию; обе починки сохраняют A и убирают C.

    Зелёный с рождения: поиск и повторная проверка удаления уже используют
    адресную регистрацию, переживающую своего владельца. Смежные починки
    doctor изолированы; поиск, защита, удаление и повторный поиск настоящие.
    """
    base = tmp_root.root / "doctor-temp"
    base.mkdir()
    clone, origin, ordinary = [base / name for name in (
        "artel-canary-A", "artel-canary-origin-A", "artel-canary-C")]
    for path in (clone, origin, ordinary):
        path.mkdir()
    script = """
import os,sys
from pathlib import Path
from orchestrator import canary,liveness
clone,origin,root=map(Path,sys.argv[1:])
for path in (clone,origin):
    (path/liveness.CANARY_OWNER_MARKER).write_text(str(os.getpid()))
run=canary._CleanupRun(clone,origin,root)
with run.channel({}):
    run.run['process_state']='started'
run.cleanup()
print('retained',flush=True)
"""
    proc = subprocess.Popen([sys.executable, "-c", script, str(clone), str(origin), str(tmp_root.root)],
                            cwd=CODE_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            start_new_session=True)
    try:
        output, _ = proc.communicate(timeout=15)
        assert proc.returncode == 0 and b"retained" in output, output.decode()
        assert liveness.owner_pid(clone) == proc.pid
        assert not liveness.owner_alive(clone) and not liveness.owner_alive(origin)
        with contextlib.closing(store.db()) as conn:
            store.create_schema(conn)
        monkeypatch.setattr(tempfile, "tempdir", str(base))
        # Не вызываем внешние сервисы, поиск чужих процессов и остальные
        # починки. Проверяемая починка _fix_orphan_temp_dirs остаётся настоящей.
        for name in ("_fix_ignored_artifact_files", "_fix_project_clones",
                     "_fix_unsent_closed_refs", "_fix_unsent_open_refs",
                     "_fix_dead_lease_groups", "_fix_hung_test_runs",
                     "_fix_compose_stands", "_fix_canary_live", "fix_models_local", "_fix_git_hooks"):
            monkeypatch.setattr(doctor, name, lambda *args, **kwargs: None)
        monkeypatch.setattr(doctor.project_checks, "fix_commit_authors", lambda: None)
        monkeypatch.setattr(doctor, "all_checks", orphans.check_orphans)
        assert ordinary in orphans.orphan_temp_dirs()
        for number in (1, 2):
            doctor.cmd_doctor(fix=True)
            found = orphans.orphan_temp_dirs()
            assert clone.is_dir() and origin.is_dir()
            assert clone not in found and origin not in found
            assert not ordinary.exists()
            with capfd.disabled():
                print("doctor", number, "pair retained; ordinary removed; owner reaped")
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait(timeout=10)
