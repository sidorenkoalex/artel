"""Изолированные документы, БД и git; команды и решение A2/D2 настоящие.

Разовый стенд: resolver выбирает дисковый путь совместимости либо
настоящую ссылку документов. Остальные чтения и фиксация не подменяются.
Ссылка записывается локальной плотницкой операцией без отправки наружу.
"""
import contextlib
import hashlib
import importlib.util
import io
import json
import signal

from orchestrator import (artifact_branch, artifact_source, auto, config,
                          fsm, gitcmd, github_adapter, runner, store)
from orchestrator.advance_gates import spec_audit

TASK = "01J000000000000000000000001"
ACTIONS = {
    "analyst_submit": ("fsm", "переход отклонён: зелёные AC SPEC — оформление"),
    "operator_submit": ("fsm", "переход отклонён: зелёные AC SPEC — решение Оператора"),
    "manual_audit": ("operator", "spec-audit отклонён"),
    "audit_return": ("operator", "approve возврата в аудит отклонён"),
    "spec_approve": ("operator", "approve отклонён"),
}


def document(kind="good", *, budget=31, zones="app/core.py", schema=5,
             skip=False, marker="текущая редакция"):
    """Шесть AC и контролируемое расхождение; иной бюджет заметен в БД."""
    context = "Ожидаемые зелёные AC: 6"
    green = "AC-6 — совместимость"
    if kind == "green_range":
        green += "\nAC-1–AC-5 проверяют новые контракты"
    elif kind == "green_syntax":
        context = "Ожидаемые зелёные AC: 6,6"
    elif kind == "green_mismatch":
        green = "AC-1, AC-6 — совместимость"
    elif kind == "old":
        context = "Старая редакция без ожидания."
    skip_line = "skip_tests: документационная задача\n" if skip else ""
    return (f"---\ntask: {TASK}\ntype: spec\nauthor_role: analyst\n"
            f"status: ready\nschema_version: {schema}\nzones: {zones}\n"
            f"budget_usd: {budget}\n{skip_line}---\n\n# SPEC: стенд\n\n"
            f"## Контекст\n{marker}.\n{context}\n\n## Требования\n1. Свойство.\n\n"
            "## Критерии приёмки\n"
            + "\n".join(f"AC-{n}. Свойство {n}." for n in range(1, 7))
            + f"\n\n## Зелёный с рождения\n{green}\n\n## Не входит\nНичего.\n")


def decision(text):
    """Безопасная загрузка новой поверхности в красной фазе."""
    assert importlib.util.find_spec("orchestrator.spec_green_check") is not None, "модуля ещё нет"
    from orchestrator import spec_green_check
    assert hasattr(spec_green_check, "check"), "функции ещё нет"
    return spec_green_check.check(text)


class Stand:
    """Тонкая надстройка RealGitSandbox: только данные и внешние заглушки."""

    def __init__(self, sandbox, monkeypatch):
        self.root = sandbox.root
        self.conn = store.db()
        self.id = TASK
        self.branch = "task/fixture-green"
        self.ref = artifact_branch.branch_name(self.id)
        self.disk = self.root / "tasks" / self.id
        self.disk.mkdir(parents=True, exist_ok=True)
        self.patches = monkeypatch
        self.calls = []
        self.git("checkout", "-b", self.branch)
        store.insert_task(self.conn, self.id, "Сверка зелёных", "spec_writing",
                          self.branch, config.DEFAULT_TARGET, 25)
        store.update_task(self.conn, self.id, zones="app/previous.py")
        # Ни публикаций, ни платных процессов при ошибочном продвижении.
        monkeypatch.setattr(github_adapter, "ensure_draft_mr", lambda *a, **k: None)
        monkeypatch.setattr(github_adapter, "ensure_head_in_origin", lambda *a, **k: (True, ""))
        monkeypatch.setattr(runner, "cmd_run", self.unexpected_run)
        self.original_role = runner.step_role

    def unexpected_run(self, *a, **k):
        raise AssertionError("неожиданный запуск роли в стенде")

    def git(self, *args):
        result = gitcmd.in_repo(self.root, *args)
        if result.returncode:
            raise RuntimeError(f"git {args}: {result.stderr}")
        return result.stdout.strip()

    def put_ref(self, files, remove=()):
        parent = artifact_branch.ref_head(self.id) or None
        sha = artifact_branch.write_commit(
            self.root, {f"tasks/{self.id}/{name}": text for name, text in files.items()},
            "fixture documents", "Fixture", "fixture@example.invalid", parent=parent,
            remove=[f"tasks/{self.id}/{name}" for name in remove])
        if not sha:
            raise RuntimeError("не удалось записать временные документы")
        self.git("update-ref", self.ref, sha)
        return sha

    def prepare(self, source, stage, text, *, repeat=False, passed=False,
                new_sha=False):
        self.source, self.stage, self.text = source, stage, text
        old = document(marker="прежняя прошедшая редакция")
        self.put_ref({"SPEC.md": old})
        self.disk.joinpath("SPEC.md").write_text(old, encoding="utf-8")
        if stage == "analyst_submit":
            tz = "# ТЗ\nЗоны: app/core.py\n"
            self.put_ref({"TZ.md": tz})
            self.disk.joinpath("TZ.md").write_text(tz, encoding="utf-8")
        state = ("spec_writing" if stage.endswith("submit") else
                 "escalated" if stage == "audit_return" else "spec_gate")
        if repeat or passed or stage == "audit_return":
            store.journal(self.conn, self.id, "fsm", "state -> spec_audit", "прежний визит")
            spec_audit.record_entry(self.conn, self.id, spec_text=old)
            if passed:
                store.journal(self.conn, self.id, "fsm", spec_audit.VERDICT_ACTION,
                              "вердикт pass; сигналы: нет")
            if repeat:
                store.journal(self.conn, self.id, "fsm", spec_audit.RETURN_ACTION,
                              "вердикт fail; возврат аналитику")
        store.update_task(self.conn, self.id, state=state)
        if state != "spec_writing" or repeat:
            store.journal(self.conn, self.id, "fsm", "state -> " + state, "возврат из аудита" if repeat else "вход на гейт")
        if repeat and stage == "analyst_submit":
            store.journal(self.conn, self.id, "analyst", "agent run finished", "готов повторный SPEC")
        if stage == "audit_return":
            store.update_task(self.conn, self.id, escalated_from="spec_audit", answer_baseline=0)
            answer = (f"---\ntask: {self.id}\ntype: answer\nauthor_role: operator\n"
                      "status: ready\nschema_version: 2\n---\n# ANSWER-1\n## Ответы\nИсправить текст.\n")
            self.put_ref({"ANSWER-1.md": answer})
            self.disk.joinpath("ANSWER-1.md").write_text(answer, encoding="utf-8")
            store.journal(self.conn, self.id, "operator", "ANSWER-1 создан", "ответ на вопрос")
        store.record_fixation(self.conn, self.id)
        self.replace(text)
        if new_sha and source == "disk":
            self.put_ref({"SPEC.md": document(marker="другая допустимая копия после фиксации")})
        if not new_sha:
            store.record_fixation(self.conn, self.id)
        # Выбор источника — единственная подмена маршрута чтения.
        self.patches.setattr(artifact_source, "resolve", lambda conn, tid: (self.ref, source == "ref"))
        self.sha = artifact_branch.ref_head(self.id)

    def replace(self, text):
        self.text = text
        if self.source == "ref":
            self.put_ref({"SPEC.md": text})
        else:
            self.disk.joinpath("SPEC.md").write_text(text, encoding="utf-8")

    def rows(self):
        """Журнал поведения: служебные события взятия lease исключены."""
        return [dict(r) for r in store.task_steps(self.conn, self.id) if r["actor"] != "lease"]

    def row(self):
        return dict(store.get_task(self.conn, self.id))

    def snapshot(self):
        return (self.row(), self.git("show-ref"), self.git("rev-parse", "HEAD"),
                self.git("status", "--porcelain"),
                {p.name: p.read_bytes() for p in self.disk.iterdir() if p.is_file()})

    def invoke(self, *, note=False, sha=True):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            if self.stage.endswith("submit"):
                result = fsm.cmd_advance(self.id)
            elif self.stage == "manual_audit":
                result = fsm.cmd_spec_audit(self.id)
            else:
                kwargs = {"sha": self.sha} if sha else {}
                if note:
                    path = self.root / ".artel" / "operator-note.txt"
                    path.write_text("Уточнение без расширения зон.", encoding="utf-8")
                    kwargs["note"] = str(path)
                result = fsm.cmd_approve(self.id, **kwargs)
        return result, output.getvalue()

    def run_auto(self, repair):
        """Один подменённый аналитик; аудитор находится за границей сценария."""
        def role(row):
            return None if row["state"] == "spec_audit" else self.original_role(row)

        def run(tid, **kwargs):
            self.calls.append(role(store.get_task(self.conn, tid)))
            assert self.calls == ["analyst"], "цикл вызвал роль повторно"
            if repair:
                self.replace(document())
            store.journal(self.conn, tid, "analyst", "agent run finished", "rc=0; подмена роли")
            store.update_task(self.conn, tid, spent_usd=self.row()["spent_usd"] + 0.01)
            store.record_fixation(self.conn, tid)
            return True

        self.patches.setattr(runner, "step_role", role)
        self.patches.setattr(runner, "cmd_run", run)
        old_signal = signal.getsignal(signal.SIGTERM)
        output = io.StringIO()
        try:
            with contextlib.redirect_stdout(output):
                auto.cmd_auto(self.id)
        finally:
            signal.signal(signal.SIGTERM, old_signal)
        return output.getvalue()


def assert_d2_refusal(stand, before, before_rows, output, expected):
    """Наблюдаемый отказ целиком, включая отсутствие побочных эффектов."""
    assert expected["refusal"], expected
    assert stand.snapshot() == before
    rows = stand.rows()[before_rows:]
    assert len(rows) == 1, rows
    event = rows[0]
    actor, action = ACTIONS[stand.stage]
    assert (event["actor"], event["action"]) == (actor, action)
    detail = json.loads(event["detail"])
    assert detail["version"] == 1
    assert detail["stage"] == stand.stage
    assert detail["reason_code"] == expected["reason_code"]
    assert detail["spec_sha"] == hashlib.sha256(stand.text.encode("utf-8")).hexdigest()
    assert detail["explanation"] == expected["refusal"]
    assert expected["refusal"] in output
    assert not any(r["action"] == spec_audit.ENTRY_ACTION for r in rows)


def assert_entry(stand, before_rows):
    rows = stand.rows()[before_rows:]
    entries = [r for r in rows if r["action"] == spec_audit.ENTRY_ACTION]
    assert len(entries) == 1, rows
    assert spec_audit.entry(stand.conn, stand.id)["sha"] == spec_audit.blob_sha(stand.text)
