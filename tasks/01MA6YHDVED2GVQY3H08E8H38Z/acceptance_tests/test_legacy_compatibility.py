"""Разовый полный argv старого парсера и независимость результата от уборки.

Группа: разовый
Красен до реализации: рабочего приёмника ещё нет; без него база безусловно удаляет успешный неподтверждённый клон.
"""

import contextlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

from orchestrator import canary, catalog, config
from orchestrator.providers import codex

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _legacy_entry import OLD_ENTRY


ENTRY = '''
import argparse, json, os, subprocess, sys
from pathlib import Path
from types import SimpleNamespace
config = SimpleNamespace()
codex_provider = SimpleNamespace(set_codex_home_override=lambda path: None)
def drive(template):
    settings = json.loads(template.read_text())
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                          text=True, check=True, timeout=10,
                          start_new_session=True).stdout.strip()
    payload = {"task_id": "01LEGACYFIXTURE", "head": head, "outcome": "killed",
               "escalated": False, "steps": [],
               "metrics": {"steps": 1, "cost_usd": 0.0, "review_iterations": 0,
                           "escalations": [], "dev_retries": 0, "outcome": "killed",
                           "kill_note": "штатно", "test_author_visited": False,
                           "ceiling_exhausted": False, "ceiling_raise": None}}
    message = None
    if settings["confirm"]:
        message = {"source_run_id": os.environ["ARTEL_CANARY_RUN_ID"],
                   "run_id": os.environ["ARTEL_CANARY_RUN_ID"],
                   "clone": os.environ["ARTEL_CANARY_CLONE"],
                   "origin": os.environ["ARTEL_CANARY_ORIGIN"],
                   "final": True, "role_state": "never_started"}
        os.write(int(os.environ["ARTEL_CANARY_CLEANUP_FD"]),
                 (json.dumps(message) + "\\n").encode())
    Path(settings["evidence"]).write_text(json.dumps({"payload": payload,
        "message": message, "argv": sys.argv[1:], "cwd": str(Path.cwd()),
        "mark": Path("checked-mark.txt").read_text()}))
    return payload
''' + OLD_ENTRY + '\nif __name__ == "__main__":\n    sys.exit(main())\n'


def test_ac6_old_argv_and_success_result_are_independent_of_cleanup_confirmation(real_git, monkeypatch):
    """Четыре локальных запуска: оба старых argv, с подтверждением и без него.

    Ловит мутацию: добавочный CLI-флаг отвергает старый parse_args; успех
    без сообщения ошибочно удаляет пару; безусловный запрет оставляет
    подтверждённую пару. Принятый результат обязан остаться прежним.
    """
    assert hasattr(canary, "cleanup_decision"), "cleanup_decision ещё нет"
    sandbox = real_git
    sandbox.use_role_map()
    temp_root = sandbox.root / ".artel" / "compat-tmp"
    temp_root.mkdir(parents=True)
    home = sandbox.root / ".artel" / "compat-home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(tempfile, "tempdir", str(temp_root))
    monkeypatch.setenv("TMPDIR", str(temp_root))
    monkeypatch.delenv("PYTHONPATH", raising=False)
    monkeypatch.setattr(catalog, "cmd_init", lambda: None)
    entry = sandbox.root / canary.CANARY_DRIVE_ENTRY
    entry.parent.mkdir(parents=True, exist_ok=True)
    (entry.parent / "__init__.py").write_text("")
    entry.write_text(ENTRY, encoding="utf-8")
    mark = sandbox.root / "checked-mark.txt"
    mark.write_text("проверяемый коммит")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "strict old entry")
    target = sandbox.git("rev-parse", "HEAD").strip()
    mark.write_text("следующий коммит не должен исполняться")
    sandbox.git("add", "-A")
    sandbox.git("commit", "-q", "-m", "different next revision")

    original_popen = subprocess.Popen
    original_decision = canary.cleanup_decision
    original_read = canary._read_drive_result
    saved_home = codex.codex_home_override()
    processes, launches, decisions, accepted = [], [], [], []

    def launch(argv, *args, **kwargs):
        kwargs.setdefault("start_new_session", True)
        proc = original_popen(argv, *args, **kwargs)
        processes.append(proc)
        if list(argv[:3]) == [sys.executable, "-m", canary.CANARY_DRIVE_MODULE]:
            env = kwargs["env"]
            launches.append({"argv": list(argv), "cwd": str(kwargs["cwd"]),
                             "venv": str(config.VENV_DIR),
                             "run_id": env.get("ARTEL_CANARY_RUN_ID"),
                             "clone": env.get("ARTEL_CANARY_CLONE"),
                             "origin": env.get("ARTEL_CANARY_ORIGIN"), "proc": proc})
        return proc

    def observe(run, confirmation):
        result = original_decision(run, confirmation)
        decisions.append(json.loads(json.dumps({"run": run,
                         "confirmation": confirmation, "result": result})))
        return result

    def read_result(path):
        result = original_read(path)
        try:
            raw = path.read_text()
        except FileNotFoundError:
            raw = None
        accepted.append({"raw": raw,
                         "value": json.loads(json.dumps(result[0])), "problem": result[1]})
        return result

    try:
        # false/true фиксируют оба входа, а не условный пропуск старой версии.
        for with_profile in (False, True):
            for confirmed in (False, True):
                launches.clear()
                decisions.clear()
                accepted.clear()
                evidence = home / f"old-result-{with_profile}-{confirmed}.json"
                template = home / "legacy.md"
                template.write_text(json.dumps({"confirm": confirmed,
                                                "evidence": str(evidence)}))
                profile = home / ".artel-canary-codex" / ".codex"
                codex.set_codex_home_override(profile if with_profile else home / "other-profile")
                output = io.StringIO()
                failure = None
                with mock.patch.object(subprocess, "Popen", launch), \
                     mock.patch.object(canary, "cleanup_decision", observe), \
                     mock.patch.object(canary, "_read_drive_result", read_result), \
                     contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                    try:
                        result = canary._run_task_in_ephemeral_clone(
                            template, f"compat-{with_profile}-{confirmed}", target, sandbox.root)
                    except canary.CanaryDriveFailed as exc:
                        failure = exc
                failure_diagnostics = {"output": output.getvalue(), "accepted": accepted}
                if failure is not None:
                    failure_diagnostics["reason"] = failure.reason
                    failure_diagnostics["files"] = {
                        str(path): path.read_text(encoding="utf-8", errors="replace")
                        for path in failure.diag_dir.rglob("*") if path.is_file()}
                    print(json.dumps(failure_diagnostics, ensure_ascii=False))
                assert len(launches) == 1
                call = launches[0]
                argv = call["argv"]
                assert "--result" in argv
                result_path = argv[argv.index("--result") + 1]
                expected = [sys.executable, "-m", "orchestrator.canary_drive",
                            "--template", str(template), "--result", result_path,
                            "--venv-dir", call["venv"]]
                if with_profile:
                    expected += ["--codex-home", str(profile)]
                assert argv == expected, {"actual_argv": argv, "expected_argv": expected,
                                          "diagnostics": failure_diagnostics}
                assert failure is None, failure_diagnostics
                assert call["proc"].returncode == 0
                report = json.loads(evidence.read_text())
                assert report["argv"] == argv[3:]
                assert report["cwd"] == call["cwd"] == call["clone"]
                assert report["mark"] == "проверяемый коммит"
                assert report["payload"]["head"] == target
                assert accepted and accepted[-1]["problem"] is None
                assert accepted[-1]["value"] == report["payload"]
                assert json.loads(accepted[-1]["raw"]) == report["payload"]
                task, _title, _expected, steps, metrics, actual, mismatch, normal, _diag = result
                assert task == report["payload"]["task_id"]
                assert steps == report["payload"]["steps"]
                assert all(metrics[key] == value for key, value in report["payload"]["metrics"].items())
                assert metrics["code_sha"] == metrics["target_sha"] == target
                assert actual is False and mismatch is False and normal is True
                relevant = [item for item in decisions
                            if item["run"]["run_id"] == call["run_id"]
                            and item["run"]["process_state"] in ("started", "unknown")]
                assert relevant, "нет рабочего решения после созданного старого ведущего"
                for item in relevant:
                    assert item["result"] == {"remove": confirmed,
                                               "reason": "confirmed" if confirmed else "unconfirmed"}
                    if confirmed:
                        assert item["confirmation"] == report["message"]
                    else:
                        assert item["confirmation"] is None
                clone, origin = Path(call["clone"]), Path(call["origin"])
                assert clone.exists() is (not confirmed)
                assert origin.exists() is (not confirmed)
                assert (report["message"] is not None) is confirmed
                diagnostics = output.getvalue()
                for path in (sandbox.root / ".artel").rglob("*"):
                    if path.is_file() and not path.is_relative_to(temp_root) and ".git" not in path.parts:
                        diagnostics += path.read_text(encoding="utf-8", errors="replace")
                if not confirmed:
                    assert Path(result_path).is_file()
                    assert str(clone) in diagnostics and str(origin) in diagnostics
                    assert any(word in diagnostics for word in ("unconfirmed", "неподтвержд", "неизвест"))
                print(json.dumps({"profile": with_profile, "confirmed": confirmed,
                                  "argv": argv, "run_id": call["run_id"], "sha": target,
                                  "code": call["proc"].returncode, "result": report,
                                  "accepted": accepted, "decisions": relevant,
                                  "clone_exists": clone.exists(), "origin_exists": origin.exists(),
                                  "diagnostics": output.getvalue()}, ensure_ascii=False))
    finally:
        codex.set_codex_home_override(saved_home)
        for proc in reversed(processes):
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            proc.wait(timeout=5)
