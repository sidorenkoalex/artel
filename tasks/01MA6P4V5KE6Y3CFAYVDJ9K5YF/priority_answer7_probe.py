"""Разовые опыты ANSWER-7: эквивалентная конкурентная публикация после commit.

Четыре варианта direct/flush × Competitor/та же идентичность и сообщение.
Изолированный bare origin, клоны, очередь и SQLite in-memory; код 0 = PASS.
Исходные сценарии и закреплённые проверки не меняются.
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
TEXT = "## Бэклог\n\n| Ключ | П | Состояние |\n|---|---|---|\n| AKEY | 1 | alpha |\n"
REQUEST = {"kind": "set-priority", "key": "AKEY", "text": "2"}


def reproduce(mode):
    with tempfile.TemporaryDirectory(prefix="priority-answer7-") as tmp:
        root = Path(tmp).resolve()
        origin, author, work = [root / name for name in ("origin.git", "author", "work")]
        origin.mkdir()
        author.mkdir()

        def git(repo, *argv, check=True):
            assert Path(repo).resolve().is_relative_to(root)
            result = subprocess.run(
                ["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null",
                 "-c", "user.name=Reviewer probe", "-c", "user.email=probe@example.invalid",
                 *map(str, argv)], env=ENV, capture_output=True, text=True, timeout=15)
            if check:
                assert result.returncode == 0, (argv, result.stderr)
            return result

        git(origin, "init", "--bare", "-q", "-b", "main")
        git(author, "init", "-q", "-b", "main")
        (author / "docs").mkdir()
        (author / notes.BACKLOG_REL).write_text(TEXT)
        git(author, "add", ".")
        git(author, "commit", "-qm", "initial")
        git(author, "remote", "add", "origin", origin)
        git(author, "push", "-q", "origin", "main")
        git(root, "clone", "-q", origin, work)
        pending = root / ".artel/notes-pending"
        pending.mkdir(parents=True)
        for i in range(0 if mode.startswith("direct-") else 1):
            (pending / f"190000000000{i}-probe.json").write_text(json.dumps(REQUEST))
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        store.create_schema(conn)
        store.journal(conn, None, "operator", "сторонняя запись", "sentinel")
        events = []
        triggered = False
        injections = []

        def snapshot():
            fetched = git(work, "rev-parse", "--verify", "FETCH_HEAD", check=False)
            return {
                "origin_text": git(origin, "show", f"main:{notes.BACKLOG_REL}").stdout,
                "origin_head": git(origin, "rev-parse", "main").stdout.strip(),
                "origin_history": git(origin, "log", "--format=%H %an <%ae> %s").stdout,
                "work_text": (work / notes.BACKLOG_REL).read_text(),
                "work_head": git(work, "rev-parse", "HEAD").stdout.strip(),
                "work_history": git(work, "log", "--format=%H %an <%ae> %s").stdout,
                "fetch_head": fetched.stdout.strip() if fetched.returncode == 0 else None,
                "pending": {p.name: p.read_text() for p in sorted(pending.glob("*.json"))},
                "journal": [dict(row) for row in conn.execute("SELECT * FROM steps ORDER BY id")],
            }

        def invoke():
            output = io.StringIO()
            code = 0
            with redirect_stdout(output):
                try:
                    notes.cmd_note(["--set-priority", "AKEY", "--text", "2"]
                                   if mode.startswith("direct-") else ["--flush"])
                except SystemExit as exc:
                    code = exc.code
            return {"exit": code, "output": output.getvalue()}

        def record(argv, result, actor):
            events.append({"actor": actor, "argv": argv, "returncode": result.returncode,
                           "stdout": result.stdout, "stderr": result.stderr})

        def transport(repo, *argv, **kwargs):
            nonlocal triggered
            assert Path(repo).resolve() == work
            actor = "outer"
            result = git(repo, *argv, check=False)
            record(argv, result, actor)
            if ("commit" in argv and result.returncode == 0
                    and (not triggered or mode == "direct-reset-always")):
                triggered = True
                before_reset = snapshot()
                same_identity = mode.endswith("same-identity")
                name = notes.NOTE_AUTHOR_NAME if same_identity else "Competitor"
                email = notes.NOTE_AUTHOR_EMAIL if same_identity else "competitor@example.invalid"
                message = argv[-1] if same_identity else "competitor publishes target"
                (author / notes.BACKLOG_REL).write_text(TEXT.replace("| 1 |", "| 2 |"))
                for injected in [
                    ("add", notes.BACKLOG_REL),
                    ("-c", f"user.name={name}", "-c", f"user.email={email}",
                     "commit", "--date=2000-01-01T00:00:00+00:00", "-qm", message),
                    ("push", "-q", "origin", "main"),
                ]:
                    record(injected, git(author, *injected), "competitor")
                foreign = git(author, "rev-parse", "HEAD").stdout.strip()
                own = before_reset["work_head"]
                assert own != foreign
                for injected in [("fetch", "-q", "origin", "main"),
                                 ("checkout", "-q", "-f", "-B", "main", "FETCH_HEAD")]:
                    record(injected, git(repo, *injected), "interleaved-checkout")
                own_object = git(work, "cat-file", "-p", own).stdout
                foreign_object = git(work, "cat-file", "-p", foreign).stdout
                # Один родитель и ровно то же дерево не доказывают авторство операции.
                assert own_object.splitlines()[:2] == foreign_object.splitlines()[:2]
                if same_identity:
                    fmt = "--format=%an <%ae>%n%cn <%ce>%n%B"
                    assert git(work, "show", "-s", fmt, own).stdout == git(work, "show", "-s", fmt, foreign).stdout
                injections.append({"committed": before_reset, "replaced": snapshot(),
                                   "own_object": own_object, "foreign_object": foreign_object})
            return result

        with ExitStack() as stack:
            for obj, attr, replacement in [
                (config, "ROOT", root), (config, "ROLE_HOME", root / "role-home"),
                (config, "DB", root / ".artel/state.db"),
                (workspace, "ensure_clone", lambda *a: (work, None)),
                (workspace, "repo", lambda *a: work), (store, "db", lambda: conn),
                (canary, "live_run_note", lambda *a, **kw: None),
                (gitcmd, "in_repo", transport),
            ]:
                stack.enter_context(patch.object(obj, attr, replacement))
            stack.enter_context(patch.dict(os.environ, {config.ARTEL_ROLE_ENV: ""}))
            before = snapshot()
            outcome = invoke()
            after = snapshot()
        conn.close()
        assert triggered
        outer = [e for e in events if e["actor"] == "outer"]
        counts = {name: sum(("commit" in e["argv"] if name == "commit" else e["argv"][0] == name)
                            for e in outer) for name in ("fetch", "commit", "push")}
        assert all(x["replaced"]["pending"] == before["pending"] for x in injections)
        assert all(x["replaced"]["journal"] == before["journal"] for x in injections)
        assert outcome["exit"] == 0
        assert counts == {"fetch": 2, "commit": 1, "push": 0}
        assert len(injections) == 1
        own = injections[0]["committed"]["work_head"]
        foreign = injections[0]["replaced"]["origin_head"]
        assert own != foreign
        assert after["origin_head"] == after["work_head"] == foreign
        assert after["origin_text"] == after["work_text"] == TEXT.replace("| 1 |", "| 2 |")
        assert len(after["origin_history"].splitlines()) == len(before["origin_history"].splitlines()) + 1
        assert own not in after["origin_history"]
        assert after["journal"] == before["journal"]
        assert not after["pending"]
        assert "отправлена" not in outcome["output"]
        assert own not in outcome["output"] and foreign not in outcome["output"]
        assert "приоритет уже установлен" in outcome["output"]
        if mode.startswith("flush-"):
            assert "удержанная запись исполнена" in outcome["output"]
        else:
            assert "без изменений" in outcome["output"]
        return {"mode": mode, "request": REQUEST, "before": before, "after": after,
                "injections": injections, "outcome": outcome, "counts": counts,
                "events": events, "result": "PASS"}


if __name__ == "__main__":
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                          text=True, check=True, timeout=15).stdout.strip()
    source = Path(notes.__file__).read_bytes()
    saved = subprocess.run(["git", "show", "HEAD:orchestrator/notes.py"],
                           capture_output=True, check=True, timeout=15).stdout
    result = {"head_sha": head, "code_sha": head if source == saved else None,
              "worktree_matches_head": source == saved,
              "source_sha256": hashlib.sha256(source).hexdigest(),
              "cases": [reproduce(mode) for mode in ("direct-competitor", "flush-competitor", "direct-same-identity", "flush-same-identity")]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
