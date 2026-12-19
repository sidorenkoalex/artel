"""Разовые опыты AC-5. Запуск из worktree: python3 <этот файл>.

Все git-записи, очередь и БД изолированы в TemporaryDirectory.
Подменяются адрес клона, публичный git-транспорт (для отказов), соединение
БД и отсутствие живой канарейки. Правила note, окно, журнал и запрет роли
исполняются настоящим кодом. Постоянных тестов этот сценарий не добавляет.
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

CODE = subprocess.run(["git", "rev-parse", "HEAD"], check=True,
                      capture_output=True, text=True).stdout.strip()
SOURCE_HASH = hashlib.sha256(Path(notes.__file__).read_bytes()).hexdigest()
HEAD_SOURCE = subprocess.run(["git", "show", "HEAD:orchestrator/notes.py"], check=True,
                             capture_output=True).stdout
COMMITTED = hashlib.sha256(HEAD_SOURCE).hexdigest() == SOURCE_HASH
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
           GIT_TERMINAL_PROMPT="0")
REPEAT = "приоритет уже установлен"


def content(a="2", b="2"):
    return ("Вступление  \n\n## Бэклог\n\n| Ключ | П | Состояние |\n"
            "|---|---|---|\n"
            f"|AKEY|  {a}   |alpha|\n| BKEY | {b} |  beta  |\n"
            "| CKEY | 4 | untouched |\n\nХвост  \n")


def request(key="AKEY", value="2"):
    return {"kind": "set-priority", "key": key, "text": value}


def run_case(label, initial, queue=None, *, value="П2", key="AKEY",
             fault="", competitor=None, recover=False, window=False,
             role=False, fresh=None):
    with tempfile.TemporaryDirectory(prefix="priority-evidence-") as tmp:
        root = Path(tmp).resolve()
        origin, author, work = [root / name for name in ("origin.git", "author", "work")]
        origin.mkdir()
        author.mkdir()

        def git(repo, *args, check=True, name="Probe", email="probe@example.invalid"):
            assert Path(repo).resolve().is_relative_to(root), repo
            result = subprocess.run(
                ["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null",
                 "-c", f"user.name={name}", "-c", f"user.email={email}",
                 *map(str, args)], env=ENV, text=True, capture_output=True, timeout=15)
            if check:
                assert result.returncode == 0, (args, result.stderr)
            return result

        git(origin, "init", "--bare", "-q", "-b", "main")
        git(author, "init", "-q", "-b", "main")
        (author / "docs").mkdir()
        (author / notes.BACKLOG_REL).write_text(initial, encoding="utf-8")
        git(author, "add", ".")
        git(author, "commit", "-qm", "initial")
        git(author, "remote", "add", "origin", origin)
        git(author, "push", "-q", "origin", "main")
        git(root, "clone", "-q", origin, work)

        def publish(text):
            (author / notes.BACKLOG_REL).write_text(text, encoding="utf-8")
            git(author, "add", notes.BACKLOG_REL)
            git(author, "commit", "-qm", "concurrent author",
                name="Competitor", email="competitor@example.invalid")
            git(author, "push", "-q", "origin", "main")

        if fresh is not None:
            publish(fresh)
        pending = root / ".artel" / "notes-pending"
        pending.mkdir(parents=True)
        for i, entry in enumerate(queue or []):
            (pending / f"19000000000{i:02d}-probe.json").write_text(
                json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        store.create_schema(conn)
        events, phases = [], []
        moved = False
        output = io.StringIO()

        def snapshot():
            return {
                "origin_head": git(origin, "rev-parse", "main").stdout.strip(),
                "origin_text": git(origin, "show", f"main:{notes.BACKLOG_REL}").stdout,
                "history_author": git(origin, "log", "--reverse", "--format=%H %an <%ae> %s", "main").stdout,
                "work_head": git(work, "rev-parse", "HEAD").stdout.strip(),
                "work_text": (work / notes.BACKLOG_REL).read_text(encoding="utf-8"),
                "work_history_author": git(work, "log", "--reverse", "--format=%H %an <%ae> %s").stdout,
                "work_status": git(work, "status", "--porcelain").stdout,
                "pending": {p.name: p.read_text(encoding="utf-8") for p in sorted(pending.glob("*.json"))},
                "journal": [dict(row) for row in conn.execute("SELECT * FROM steps ORDER BY id")],
            }

        def transport(repo, *args, **kwargs):
            nonlocal moved
            assert Path(repo).resolve() == work, repo
            args = tuple(map(str, args))
            event = {"argv": args}
            if args[0] == "push":
                # Снимок ДО исхода отправки: удержание и вывод ещё не должны
                # сообщать об окончательном исполнении кандидатов.
                event["before_push"] = snapshot()
                event["output_before_push"] = output.getvalue()
                if competitor is not None and not moved:
                    publish(competitor)
                    moved = True
            if args[0] == fault:
                result = subprocess.CompletedProcess(args, 1, "", f"probe: {fault} refused")
            else:
                result = git(repo, *args, check=False)
            event.update(returncode=result.returncode, stderr=result.stderr)
            events.append(event)
            return result

        with ExitStack() as stack:
            # ROLE_HOME тоже адресован в стенд: среда самого запуска остаётся
            # ролью, а стенд моделирует обычный вызов и отдельный отказ роли.
            for obj, name, replacement in [
                (config, "ROOT", root), (config, "ROLE_HOME", root / "role-home"),
                (config, "DB", root / ".artel" / "state.db"),
                (workspace, "ensure_clone", lambda *a: (work, None)),
                (workspace, "repo", lambda *a: work),
                (store, "db", lambda: conn),
                (canary, "live_run_note", lambda *a, **kw: None),
                (gitcmd, "in_repo", transport),
            ]:
                stack.enter_context(patch.object(obj, name, replacement))
            stack.enter_context(patch.dict(os.environ, {config.ARTEL_ROLE_ENV: "developer" if role else ""}))
            if window:
                store.insert_task(conn, "01MA6P4V5KE6Y3CFAYVDJ9K5YF", "окно стенда", "in_dev",
                                  "task/probe", "artel", 25)
            store.journal(conn, None, "operator", "сторонняя запись", "sentinel")
            argv = ["--flush"] if queue is not None else ["--set-priority", key, "--text", value]
            for phase in range(2 if recover else 1):
                if phase:
                    fault = ""
                    argv = ["--flush"]
                before = snapshot()
                events.clear()
                output.seek(0)
                output.truncate()
                exit_code = 0
                with redirect_stdout(output):
                    try:
                        notes.cmd_note(argv)
                    except SystemExit as exc:
                        exit_code = exc.code
                after = snapshot()
                counts = {op: sum(op in e["argv"] for e in events)
                          for op in ("commit", "push", "fetch", "checkout")}
                successes = {op: sum(op in e["argv"] and e["returncode"] == 0 for e in events)
                             for op in counts}
                assert after["journal"][:len(before["journal"])] == before["journal"]
                phases.append({"argv": argv, "exit": exit_code, "output": output.getvalue(),
                               "before": before, "after": after, "counts": counts,
                               "successes": successes, "events": list(events)})
        conn.close()
        return {"case": label, "input": {"initial": initial, "queue": queue,
                                         "competitor": competitor, "fresh": fresh},
                "phases": phases}


def verify(case, *, counts, pending=0, own=0, foreign=0, repeats=0,
           priorities=("2", "2"), unchanged=False, refused=False, phase=0):
    result = case["phases"][phase]
    before, after = result["before"], result["after"]
    assert tuple(result["counts"][op] for op in ("commit", "push", "fetch")) == counts, case["case"]
    assert len(after["pending"]) == pending, case["case"]
    assert result["output"].count(REPEAT) == repeats, case["case"]
    assert bool(result["exit"]) == refused, (case["case"], result["exit"])
    added = after["journal"][len(before["journal"]):]
    assert len(added) == own, (case["case"], added)
    history_before = before["history_author"].splitlines()
    history_after = after["history_author"].splitlines()
    assert history_after[:len(history_before)] == history_before
    new_history = history_after[len(history_before):]
    assert len(new_history) == own + foreign, case["case"]
    owned = [line for line in new_history if f"<{notes.NOTE_AUTHOR_EMAIL}>" in line]
    assert len(owned) == own
    assert sum("<competitor@example.invalid>" in line for line in new_history) == foreign
    assert [row["action"].split()[-1] for row in added] == [line.split()[0] for line in owned]
    assert result["output"].count("отправлена в origin/main:") == own
    if unchanged:
        for field in ("origin_text", "origin_head", "history_author"):
            assert after[field] == before[field], (case["case"], field)
    if priorities is not None:
        for key, priority in zip(("AKEY", "BKEY"), priorities):
            assert notes.priority_change(after["origin_text"], key, priority)["outcome"] == "already"
    if not pending:
        assert after["work_head"] == after["origin_head"]
        assert after["work_text"] == after["origin_text"]
        assert not after["work_status"]
    if pending and before["pending"]:
        assert after["pending"] == before["pending"]
    for event in result["events"]:
        if "before_push" in event:
            assert event["before_push"]["pending"] == before["pending"]
            assert event["before_push"]["journal"] == before["journal"]
            assert REPEAT not in event["output_before_push"]
    result["result"] = "PASS"


def main():
    cases = []

    def case(*args, **kwargs):
        result = run_case(*args, **kwargs)
        cases.append(result)
        return result

    x = case("Конкурентное достижение цели, обычный вызов — цель 2", content("1"), competitor=content())
    verify(x, counts=(1, 1, 2), foreign=1, repeats=1)
    x = case("Конкурентное достижение цели, обычный вызов — контроль 3", content("1"), competitor=content("3"))
    verify(x, counts=(2, 2, 2), foreign=1, own=1)
    x = case("Конкурентное достижение цели, очередь — один запрос", content("1"), queue=[request()], competitor=content())
    verify(x, counts=(1, 1, 2), foreign=1, repeats=1)
    x = case("Конкурентное достижение цели, очередь — сосед", content("1"),
             queue=[request(), request("BKEY", "3")], competitor=content())
    verify(x, counts=(3, 2, 2), foreign=1, own=1, repeats=1, priorities=("2", "3"))
    x = case("Пустой пакет", content("П 2"), queue=[request(), request("BKEY")])
    verify(x, counts=(0, 0, 1), repeats=2, unchanged=True)
    x = case("Зависимый повтор и отказ отправки", content("1"),
             queue=[request(), request(), request("BKEY", "3")], fault="push", recover=True)
    verify(x, counts=(6, 3, 3), pending=3, priorities=("1", "2"), unchanged=True)
    verify(x, counts=(2, 1, 1), own=2, repeats=1, priorities=("2", "3"), phase=1)
    x = case("Порядок без конфликта", content(), queue=[request(value="3"), request()])
    verify(x, counts=(2, 1, 1), own=2)
    x = case("Исчезновение равенства после конфликта", content(),
             queue=[request(), request("BKEY", "3")], competitor=content("3"))
    verify(x, counts=(3, 2, 2), own=2, foreign=1, priorities=("2", "3"))
    assert x["phases"][0]["successes"]["push"] == 1
    for fault, label in (("fetch", "Неудачный fetch"), ("checkout", "Отказ checkout после успешного fetch, оба пути")):
        for queued in (False, True):
            x = case(label + (" — очередь" if queued else " — обычный вызов"), content(),
                     queue=[request()] if queued else None, fault=fault)
            verify(x, counts=(0, 0, 1), pending=1, unchanged=True, refused=not queued)
            result = x["phases"][0]
            assert result["successes"]["fetch"] == (fault == "checkout")
            assert result["counts"]["checkout"] == (fault == "checkout")
            for field in ("work_head", "work_text", "work_history_author", "work_status", "journal"):
                assert result["before"][field] == result["after"][field]
    for queued in (False, True):
        x = case("Успешные fetch и checkout освежают старый текст" + (" — очередь" if queued else " — обычный вызов"),
                 content("1"), queue=[request()] if queued else None, fresh=content())
        verify(x, counts=(0, 0, 1), repeats=1, unchanged=True)
    x = case("Сохранённые предохранители — окно", content(), window=True)
    verify(x, counts=(0, 0, 1), pending=1, unchanged=True)
    x = case("Сохранённые предохранители — роль", content(), role=True)
    verify(x, counts=(0, 0, 0), unchanged=True, refused=True)
    for key, value, initial in (("KEY", "2", content()), ("ABSENT", "2", content()),
                                 ("AKEY", "П5", content("П5")),
                                 ("AKEY", "2", content().replace("| Ключ | П |", "| Ключ | Другое |"))):
        x = case(f"Сохранённые предохранители — валидация {key}/{value}", initial, key=key, value=value)
        verify(x, counts=(0, 0, 1), unchanged=True, refused=True, priorities=None)
    x = case("Сохранённые предохранители — реальная смена", content("1"))
    verify(x, counts=(1, 1, 1), own=1)
    print(json.dumps({"head_sha": CODE, "code_sha": CODE if COMMITTED else None,
                      "worktree_matches_head": COMMITTED, "notes_sha256": SOURCE_HASH,
                      "result": "PASS", "cases": cases}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
