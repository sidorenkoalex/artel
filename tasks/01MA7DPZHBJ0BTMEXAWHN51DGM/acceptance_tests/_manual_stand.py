"""Временный стенд AC-6: настоящие ссылки и лок, без сети и запуска ролей."""

import hashlib
import io
import json
from contextlib import redirect_stdout
from pathlib import Path

from orchestrator import artifact_branch, config, fsm_autogate, store, workspace
from orchestrator import manual_check
from scripts import guard


MANUAL = "# AC-2: manual — отдельная ручная сверка\n"
OTHER = "# AC-4: manual — другая ручная сверка\n"
PLANK = ('"""Образец.\n\nГруппа: разовый\n"""\n'
         'def test_ac1_sum():\n    assert 1 + 1 == 2\n')
SHARED = ('"""Общий модуль образца."""\n\n'
          'def test_ac1_shared():\n'
          '    """Сумма образца.\n\n'
          '    Группа: долгоживущий\n'
          '    Ловит мутацию: неверная сумма не совпадает с ожиданием.\n'
          '    """\n    assert 1 + 1 == 2\n')
LONG = ('"""Образец.\n\nГруппа: долгоживущий\n"""\n'
        'def test_ac1_long():\n'
        '    """Сумма образца.\n\n'
        '    Ловит мутацию: неверная сумма не совпадает с ожиданием.\n'
        '    """\n    assert 1 + 1 == 2\n')


class Stand:
    def __init__(self, box, monkeypatch, scenario, from_branch, task="T902"):
        self.box, self.scenario, self.from_branch = box, scenario, from_branch
        self.task = task
        self.branch = f"task/manual-markers-stand-{task.lower()}"
        self.ref = f"refs/artifacts/{self.task}"
        self.prefix = f"tasks/{self.task}/acceptance_tests/"
        self.conn = store.db()
        self.work = box.root / ".artel" / task / "work"
        self.work.parent.mkdir(parents=True, exist_ok=True)
        self.code = {}
        self.shared = "tests/test_shared.py"
        self.long = f"tests/test_{self.task.lower()}_fixture.py"
        self.layout = ("shared_long" if scenario == "shared_long" else
                       "shared" if scenario in ("shared", "shared_literal") else
                       "long" if scenario in ("long", "long_collect_failure", "long_run_failure") else "plank")
        # Общий файл существует уже в базе, без внесения кода вне функций задачей.
        if self.layout.startswith("shared"):
            path = box.root / self.shared
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(SHARED, encoding="utf-8")
            box.git("add", self.shared)
            box.git("commit", "-qm", "база общего файла")
            self.code[self.shared] = SHARED
        box.git("worktree", "add", "-q", "-b", self.branch, str(self.work))
        store.insert_task(self.conn, self.task, "Стенд ручных пометок", "in_dev",
                          self.branch, config.DEFAULT_TARGET, 10, is_canary=True)
        monkeypatch.setattr(workspace, "ensure", lambda *args: (self.work, None))
        # is_canary исключает отправку; дополнительных remote у стенда нет.
        self.original = {"markers.py": MANUAL, "test_ac1.py": PLANK}
        criteria = [1, 2]
        if scenario in ("two", "two_reverse", "shared", "shared_long", "shared_literal"):
            self.original["markers.py"] = OTHER + MANUAL if scenario == "two_reverse" else MANUAL + OTHER
            criteria.append(4)
        if scenario in ("lost_test", "kept_test", "new_manual"):
            self.original["test_ac2.py"] = PLANK.replace("ac1_sum", "ac2_old")
        if scenario == "new_manual":
            del self.original["markers.py"]
        if scenario == "unconfirmed":
            del self.original["markers.py"]
        if scenario == "missing3":
            criteria.append(3)
            self.original["test_ac3.py"] = PLANK.replace("ac1_sum", "ac3_old")
        if self.layout != "plank":
            del self.original["test_ac1.py"]
            if self.layout in ("long", "shared_long"):
                long_text = LONG
                if self.layout == "shared_long":
                    criteria.append(3)
                    long_text = LONG.replace("ac1_long", "ac3_long")
                self.code[self.long] = long_text
                self.write_code(self.long, long_text, commit=True)
            whole = ({self.long: hashlib.sha256(self.code[self.long].encode()).hexdigest()}
                     if self.long in self.code else {})
            functions = {}
            for name, text in self.code.items():
                found, reason = guard.long_lived_function_digests(name, text.encode())
                if found is None:
                    raise RuntimeError(reason)
                functions.update(found)
            self.original[guard.LONG_LIVED_MANIFEST_NAME] = guard.render_long_lived_manifest(whole)
            self.original[guard.LONG_LIVED_FUNCTIONS_MANIFEST_NAME] = guard.render_long_lived_functions_manifest(functions)
        self.spec = (f"---\ntask: {self.task}\ntype: spec\nstatus: ready\nschema_version: 2\n---\n"
                     "## Критерии приёмки\n" + "".join(f"AC-{n}. Критерий стенда.\n" for n in criteria))
        self.locked = self.commit_docs(self.original, self.spec)
        store.update_task(self.conn, self.task, tests_locked_sha=self.locked)
        self.candidate = dict(self.original)
        if self.layout == "plank":
            self.candidate["test_ac1.py"] = PLANK.replace("1 + 1 == 2", "2 + 2 == 4")
        else:
            changed_path = self.shared if self.layout.startswith("shared") else self.long
            text = self.code[changed_path].replace("1 + 1 == 2", "2 + 2 == 4")
            if scenario == "shared_literal":
                text = text.replace("    assert 2 + 2 == 4", "    example = '''\n# AC-4: ci — пример\n'''\n    assert 2 + 2 == 4")
            if scenario == "long_collect_failure":
                text += "\ninvalid syntax!\n"
            if scenario == "long_run_failure":
                text = text.replace("2 + 2 == 4", "2 + 2 == 5")
            self.write_code(changed_path, text, commit=from_branch)
            self.code[changed_path] = text
        if scenario in ("shadow", "conflict"):
            self.candidate["test_ac1.py"] += (
                "example = '''\n# AC-2: skip — пример\n'''\n" if scenario == "shadow"
                else "# AC-2: skip — конфликт\n")
        if scenario in ("conflict_reason", "conflict_reason_reverse"):
            other = "# AC-2: manual — иная сверка\n"
            self.candidate["markers.py"] = other + MANUAL if scenario.endswith("reverse") else MANUAL + other
        if scenario in ("lost_test", "new_manual"):
            del self.candidate["test_ac2.py"]
            self.candidate["markers.py"] = MANUAL
        if scenario == "unconfirmed":
            self.candidate["markers.py"] = MANUAL
            reference = {**self.original, "markers.py": MANUAL}
            self.commit_docs(reference, self.spec)  # В текущей ссылке есть, в локе нет.
        if scenario == "missing3":
            del self.candidate["test_ac3.py"]
        if scenario == "drop_candidate":
            del self.candidate["markers.py"]
        if scenario == "replace_candidate":
            self.candidate["markers.py"] = "# иной файл\n"
        if scenario in ("drop_reference", "replace_reference"):
            reference = dict(self.original)
            if scenario == "drop_reference":
                del reference["markers.py"]
            else:
                reference["markers.py"] = "# другой источник\n"
            self.commit_docs(reference, self.spec)
            if from_branch:
                # Произвольная старая дисковая копия не заменяет голову ссылки.
                self.materialize(self.candidate)
                self.candidate = reference
        if from_branch:
            self.commit_docs(self.candidate, self.spec)
        else:
            self.materialize(self.candidate)

    def write_code(self, rel, text, commit):
        path = self.work / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        if commit:
            self.box.git("-C", str(self.work), "add", rel)
            self.box.git("-C", str(self.work), "commit", "-qm", "правка образца")

    def commit_docs(self, sources, spec):
        current = artifact_branch.read_tree(self.task)
        files = {self.prefix + name: text for name, text in sources.items()}
        files[f"tasks/{self.task}/SPEC.md"] = spec
        removed = [name for name in current if name.startswith(self.prefix) and name not in files]
        if all(current.get(name) == text for name, text in files.items()) and not removed:
            return artifact_branch.ref_head(self.task)
        sha = artifact_branch.commit_files(self.task, files, "снимок стенда", remove=removed)
        if not sha:
            raise RuntimeError("не удалось подготовить ссылку документов стенда")
        store.record_fixation(self.conn, self.task)
        return sha

    def materialize(self, sources):
        target = self.work / "tasks" / self.task / "acceptance_tests"
        target.mkdir(parents=True, exist_ok=True)
        for name, text in sources.items():
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def row(self):
        return store.get_task(self.conn, self.task)

    def snapshot(self):
        row = self.row()
        code_sha = self.box.git("rev-parse", self.branch).strip()
        return {"locked": row["tests_locked_sha"], "fixed": row["fixed_sha"],
                "docs": artifact_branch.ref_head(self.task),
                "code": code_sha,
                "code_files": {path: self.box.git("show", f"{code_sha}:{path}")
                               for path in self.code},
                "locked_tree": self.box.git("ls-tree", "-r", row["tests_locked_sha"]),
                "locked_files": {rel: artifact_branch.show(self.task, row["tests_locked_sha"], rel)[0]
                                 for rel in artifact_branch.ls_tree(self.task, row["tests_locked_sha"], self.prefix)}}

    def call(self, module):
        before = self.snapshot()
        buf, code = io.StringIO(), 0
        with redirect_stdout(buf):
            try:
                module.cmd_amend_tests(self.task, "независимая правка стенда", from_branch=self.from_branch)
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 1
                print(exc)
        return {"command": f"amend-tests {self.task} --reason 'независимая правка стенда'"
                           + (" --from-branch" if self.from_branch else ""),
                "code": code, "output": buf.getvalue(), "before": before, "after": self.snapshot(),
                "journal": [dict(row) for row in store.task_steps(self.conn, self.task)]}

    def obligations(self):
        numbers, reason = fsm_autogate.acceptance_manual_numbers(self.conn, self.task, self.row())
        pending, head, pending_reason = manual_check.pending(self.conn, self.task, self.row())
        return {"manual": numbers, "pending": pending, "head": head,
                "reason": reason, "pending_reason": pending_reason}

    def save(self, path, protocol):
        path.write_text(json.dumps(protocol, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Протокол AC-6: {path}")
