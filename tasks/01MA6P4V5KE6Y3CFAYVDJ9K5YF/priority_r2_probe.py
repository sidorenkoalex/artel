"""Разовые опыты ANSWER-4 на изолированных origin; код и планка не меняются.

Запуск из worktree: python3 <каталог документов>/priority_r2_probe.py.
Производный сценарий developer: код 0 означает исправленное поведение.
Исходный reviewer_r2_probe.py сохранён без изменений.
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
    with tempfile.TemporaryDirectory(prefix="review-priority-r2-") as tmp:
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
        for i in range(0 if mode == "direct-reset-before-push" else (1 if mode == "nested-flush" else 2)):
            (pending / f"190000000000{i}-probe.json").write_text(json.dumps(REQUEST))
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        store.create_schema(conn)
        store.journal(conn, None, "operator", "сторонняя запись", "sentinel")
        events, inner, intermediate = [], {}, {}
        nested, triggered = False, False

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
                                   if mode == "direct-reset-before-push" else ["--flush"])
                except SystemExit as exc:
                    code = exc.code
            return {"exit": code, "output": output.getvalue()}

        def record(argv, result, actor):
            events.append({"actor": actor, "argv": argv, "returncode": result.returncode,
                           "stdout": result.stdout, "stderr": result.stderr})

        def transport(repo, *argv, **kwargs):
            nonlocal triggered, nested
            assert Path(repo).resolve() == work
            actor = "nested" if nested else "outer"
            if mode in ("reset-before-push", "direct-reset-before-push") and argv[0] == "push" and not triggered:
                triggered = True
                intermediate["assembled"] = snapshot()
                for injected in [("fetch", "-q", "origin", "main"),
                                 ("checkout", "-q", "-f", "-B", "main", "FETCH_HEAD")]:
                    result = git(repo, *injected)
                    record(injected, result, "interleaved-checkout")
                intermediate["before_push"] = snapshot()
            if nested and argv[0] == "push":
                result = subprocess.CompletedProcess(argv, 1, "", "controlled nested push refusal")
            else:
                result = git(repo, *argv, check=False)
            record(argv, result, actor)
            if (mode == "nested-flush" and argv[0] == "checkout"
                    and result.returncode == 0 and not triggered):
                triggered = True
                intermediate["after_checkout"] = snapshot()
                nested = True
                inner.update(invoke())
                nested = False
                intermediate["after_nested"] = snapshot()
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
        assert triggered and outcome["exit"] == 0
        outer = [e for e in events if e["actor"] == "outer"]
        if mode == "nested-flush":
            middle = intermediate["after_nested"]
            assert middle["origin_head"] == middle["fetch_head"] == before["origin_head"]
            assert middle["work_head"] != middle["origin_head"]
            assert "| 2 |" in middle["work_text"]
            assert middle["pending"] == before["pending"]
            assert after["origin_text"] == before["origin_text"] == TEXT
            assert after["origin_head"] == before["origin_head"]
            assert after["origin_history"] == before["origin_history"]
            assert after["pending"] == before["pending"]
            assert after["journal"] == before["journal"]
            assert "приоритет уже установлен" not in outcome["output"]
            assert "удержанная запись исполнена" not in outcome["output"]
            assert "отправлена" not in outcome["output"]
            assert not any("commit" in e["argv"] or e["argv"][0] == "push" for e in outer)
            pushes = [e for e in events if e["actor"] == "nested" and e["argv"][0] == "push"]
            assert len(pushes) == 3 and all(e["returncode"] != 0 for e in pushes)
        else:
            assembled = intermediate["assembled"]["work_head"]
            assert assembled != before["origin_head"]
            assert intermediate["before_push"]["work_head"] == before["origin_head"]
            assert intermediate["before_push"]["pending"] == before["pending"]
            assert after["origin_text"] == TEXT.replace("| 1 |", "| 2 |")
            assert after["origin_head"] == assembled
            assert assembled in after["origin_history"]
            assert notes.NOTE_AUTHOR_NAME in after["origin_history"]
            assert notes.NOTE_AUTHOR_EMAIL in after["origin_history"]
            assert not after["pending"]
            assert "отправлена" in outcome["output"]
            assert after["journal"][:-1] == before["journal"]
            assert assembled in after["journal"][-1]["action"]
            if mode == "reset-before-push":
                assert "приоритет уже установлен; удержанная запись исполнена" in outcome["output"]
            else:
                assert "приоритет уже установлен" not in outcome["output"]
            pushes = [e for e in outer if e["argv"][0] == "push"]
            assert len(pushes) == 1 and pushes[0]["returncode"] == 0
            assert pushes[0]["argv"][-1] == assembled + ":main"
        return {"mode": mode, "request": REQUEST, "before": before, "after": after,
                "intermediate": intermediate, "outcome": outcome, "inner": inner,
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
              "cases": [reproduce(mode) for mode in ("nested-flush", "reset-before-push", "direct-reset-before-push")]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
