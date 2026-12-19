"""Разовая проверка исправления ANSWER-2 разработчиком; исходники не меняются.

Запуск из worktree. Git, очередь и БД ограничены временным стендом.
Производный сценарий reviewer_probe.py; исходный сценарий и свидетельство сохранены.
Утверждения проверяют отсутствие ложного успеха и сохранность удержания.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import ExitStack, redirect_stdout
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
from orchestrator import canary, config, gitcmd, notes, store, workspace

ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
TEXT = "## Бэклог\n\n| Ключ | П | Состояние |\n|---|---|---|\n| AKEY | 2 | alpha |\n"
REQUEST = {"kind": "set-priority", "key": "AKEY", "text": "2"}


def reproduce(mode, flush=False):
    with tempfile.TemporaryDirectory(prefix="review-priority-") as tmp:
        root = Path(tmp).resolve()
        origin, author, work = [root / name for name in ("origin.git", "author", "work")]
        origin.mkdir()
        author.mkdir()

        def git(repo, *argv, check=True):
            assert Path(repo).resolve().is_relative_to(root)
            result = subprocess.run(["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null",
                                     "-c", "user.name=Reviewer probe", "-c", "user.email=probe@example.invalid",
                                     *map(str, argv)], env=ENV, capture_output=True, text=True, timeout=15)
            if check:
                assert result.returncode == 0, (argv, result.stderr)
            return result

        git(origin, "init", "--bare", "-q", "-b", "main")
        git(author, "init", "-q", "-b", "main")
        (author / "marker").write_text("isolated origin\n")
        if mode == "nested":
            (author / "docs").mkdir()
            (author / notes.BACKLOG_REL).write_text(TEXT.replace("| 2 |", "| 1 |"))
        git(author, "add", ".")
        git(author, "commit", "-qm", "initial")
        git(author, "remote", "add", "origin", origin)
        git(author, "push", "-q", "origin", "main")
        git(root, "clone", "-q", origin, work)
        if mode != "nested":
            (work / "docs").mkdir()
            (work / notes.BACKLOG_REL).write_text(TEXT)
            if mode == "ignored":
                with (work / ".git/info/exclude").open("a") as stream:
                    stream.write("\n/docs/backlog.md\n")
        pending = root / ".artel/notes-pending"
        pending.mkdir(parents=True)
        if flush:
            (pending / "1900000000000-probe.json").write_text(json.dumps(REQUEST))
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        store.create_schema(conn)
        store.journal(conn, None, "operator", "сторонняя запись", "sentinel")
        events, inner = [], {}
        nested, triggered = False, False
        window_calls = 0

        def snapshot():
            blob = git(origin, "show", f"main:{notes.BACKLOG_REL}", check=False)
            return {"origin_text": blob.stdout if blob.returncode == 0 else None,
                    "origin_head": git(origin, "rev-parse", "main").stdout.strip(),
                    "origin_history": git(origin, "log", "--format=%H %an <%ae> %s").stdout,
                    "work_text": (work / notes.BACKLOG_REL).read_text(),
                    "work_head": git(work, "rev-parse", "HEAD").stdout.strip(),
                    "pending": {p.name: p.read_text() for p in pending.glob("*.json")},
                    "journal": [dict(row) for row in conn.execute("SELECT * FROM steps ORDER BY id")]}

        def transport(repo, *argv, **kwargs):
            assert Path(repo).resolve() == work
            if (mode == "clean-failed" and argv[0] == "clean") or (nested and argv[0] == "push"):
                result = subprocess.CompletedProcess(argv, 1, "", "controlled refusal")
            else:
                result = git(repo, *argv, check=False)
            events.append({"nested": nested, "argv": argv, "returncode": result.returncode})
            return result

        def invoke(argv):
            output = io.StringIO()
            code = 0
            with redirect_stdout(output):
                try:
                    notes.cmd_note(argv)
                except SystemExit as exc:
                    code = exc.code
            return {"exit": code, "output": output.getvalue()}

        def window_probe(*args, **kwargs):
            nonlocal window_calls, nested, triggered
            if not nested:
                window_calls += 1
            if mode == "nested" and window_calls == 2 and not triggered:
                triggered = True
                nested = True
                inner.update(invoke(["--set-priority", "AKEY", "--text", "2"]))
                nested = False
            return None

        with ExitStack() as stack:
            for obj, attr, replacement in [
                (config, "ROOT", root), (config, "ROLE_HOME", root / "role-home"),
                (config, "DB", root / ".artel/state.db"),
                (workspace, "ensure_clone", lambda *a: (work, None)),
                (workspace, "repo", lambda *a: work), (store, "db", lambda: conn),
                (canary, "live_run_note", window_probe), (gitcmd, "in_repo", transport),
            ]:
                stack.enter_context(patch.object(obj, attr, replacement))
            stack.enter_context(patch.dict(os.environ, {config.ARTEL_ROLE_ENV: ""}))
            before = snapshot()
            outcome = invoke(["--flush"] if flush else ["--set-priority", "AKEY", "--text", "2"])
            after = snapshot()
        conn.close()
        assert "приоритет уже установлен" not in outcome["output"]
        assert "удержанная запись исполнена" not in outcome["output"]
        outer_events = [e for e in events if not e["nested"]]
        if mode == "nested":
            assert triggered and inner["exit"]
            assert outcome["exit"] == 0 and "отправлена" in outcome["output"]
            assert "| 2 |" in after["origin_text"] and after["work_text"] == after["origin_text"]
            assert after["work_head"] == after["origin_head"]
            assert len(after["pending"]) == 1  # Запрос вложенного отказавшего вызова.
            assert sum(e["argv"][0] == "fetch" for e in outer_events) == 2
            assert sum("commit" in e["argv"] for e in outer_events) == 1
            assert sum(e["argv"][0] == "push" for e in outer_events) == 1
            assert len(after["origin_history"].splitlines()) == len(before["origin_history"].splitlines()) + 1
            assert after["journal"][:-1] == before["journal"]
            assert after["origin_head"] in after["journal"][-1]["action"]
            assert sum("commit" in e["argv"] for e in events if e["nested"]) == 3
            assert all(e["returncode"] != 0 for e in events if e["nested"] and e["argv"][0] == "push")
        else:
            assert before["origin_head"] == after["origin_head"]
            assert before["origin_history"] == after["origin_history"]
            assert before["journal"] == after["journal"]
            assert before["work_head"] == after["work_head"]
            assert before["work_text"] == after["work_text"]
            assert after["origin_text"] is None
            assert after["pending"] == before["pending"]
            assert (outcome["exit"] == 0) == flush
            assert "не прочитан в полученной ревизии" in (str(outcome["exit"]) + outcome["output"])
            assert "отправлена в" not in outcome["output"]
            assert not any("commit" in e["argv"] or "push" in e["argv"] for e in events)
            assert all(e["returncode"] == 0 for e in events if e["argv"][0] in ("fetch", "checkout"))
        return {"mode": mode, "flush": flush, "before": before, "after": after,
                "outcome": outcome, "inner": inner, "events": events, "result": "PASS"}


if __name__ == "__main__":
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    head_source = subprocess.run(["git", "show", "HEAD:orchestrator/notes.py"], capture_output=True, check=True).stdout
    committed = head_source == Path(notes.__file__).read_bytes()
    result = {"head_sha": head, "code_sha": head if committed else None,
              "worktree_matches_head": committed, "source_sha256": hashlib.sha256(Path(notes.__file__).read_bytes()).hexdigest(),
              "cases": [reproduce(mode, flush) for mode in ("ignored", "clean-failed") for flush in (False, True)]
                       + [reproduce("nested")]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
