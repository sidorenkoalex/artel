"""Допуск публикации проверяемой головы на ручной приёмке.

Группа: долгоживущий
Красен до реализации: отсутствуют поверхности решения, подтверждения и подсказки; тесты сначала проверяют их наличие утверждением.
"""

import re
from unittest import mock

import pytest

from orchestrator import acceptance, ci, github_adapter


@pytest.mark.parametrize("changes,missing,action", [
    ({}, [], "publish"),
    ({"full_suite": "both"}, [], "publish"),
    ({"remote_head": "1111111111111111111111111111111111111111"}, [], "ready"),
    ({"remote_head": "1111111111111111111111111111111111111111",
      "confirmed_changes": False, "fast_forward": False}, [], "ready"),
    ({"remote_head": ""}, [], "publish"),
    ({"remote_head": "", "fast_forward": False}, [], "publish"),
    ({"remote_head": "", "remote_error": "origin недоступен"}, [], "refuse"),
    ({"remote_error": "origin недоступен"}, [], "refuse"),
    ({"remote_head": None}, [], "refuse"),
    ({}, ["remote_head"], "refuse"),
    ({"remote_error": None}, [], "refuse"),
    ({}, ["remote_error"], "refuse"),
    ({"remote_head": "1111111111111111111111111111111111111111",
      "allowed_source": False}, [], "refuse"),
    ({"precheck_reason": "планка H1 не подтверждена"}, [], "refuse"),
    ({"head": ""}, [], "refuse"),
    ({"head": None}, [], "refuse"),
    ({}, ["head"], "refuse"),
    ({"owned_branch": False}, [], "refuse"),
    ({"owned_branch": None}, [], "refuse"),
    ({}, ["owned_branch"], "refuse"),
    ({"allowed_source": False}, [], "refuse"),
    ({"allowed_source": None}, [], "refuse"),
    ({}, ["allowed_source"], "refuse"),
    ({"allowed_destination": False}, [], "refuse"),
    ({"allowed_destination": None}, [], "refuse"),
    ({}, ["allowed_destination"], "refuse"),
    ({"confirmed_changes": False}, [], "refuse"),
    ({"confirmed_changes": None}, [], "refuse"),
    ({}, ["confirmed_changes"], "refuse"),
    ({"fast_forward": False}, [], "refuse"),
    ({"fast_forward": None}, [], "refuse"),
    ({}, ["fast_forward"], "refuse"),
    ({"project": "external"}, [], "skip"),
    ({"actor": "autogate"}, [], "skip"),
    ({"actor": "developer"}, [], "skip"),
    ({"is_canary": True}, [], "skip"),
    ({"state": "verifying"}, [], "skip"),
    ({"state": "merge_gate"}, [], "skip"),
    ({"state": "review"}, [], "skip"),
    ({"state": "in_dev"}, [], "skip"),
    ({"state": "done"}, [], "skip"),
    ({"state": "tests_writing"}, [], "skip"),
    ({"state": "spec_writing"}, [], "skip"),
    ({"state": "spec_audit"}, [], "skip"),
    ({"state": "spec_gate"}, [], "skip"),
    ({"state": "changes_requested"}, [], "skip"),
    ({"state": "escalated"}, [], "skip"),
    ({"state": "awaiting_human"}, [], "skip"),
    ({"state": "killed"}, [], "skip"),
    ({"full_suite": "local"}, [], "skip"),
])
def test_ac1_publication_decision(changes, missing, action):
    """H1 отличается от H0; изменяется ровно одно условие допуска.

    Равная и достоверно отсутствующая удалённая голова проверяются
    отдельно от ошибки чтения. Повтор использует те же факты, без
    события новой подтяжки; неизвестность права не даёт разрешения.
    Ловит мутацию: доверие имени ветки, вершине вместо подтверждения
    изменений или первому адресу даёт publish вместо refuse; публикация
    только после новой подтяжки теряет publish на повторе.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    facts = dict(
        project="artel", actor="operator", state="acceptance",
        is_canary=False, full_suite="ci",
        head="1111111111111111111111111111111111111111",
        remote_head="0000000000000000000000000000000000000000",
        remote_error="", owned_branch=True, allowed_source=True,
        allowed_destination=True, confirmed_changes=True,
        fast_forward=True, precheck_reason="",
    )
    facts.update(changes)
    for key in missing:
        facts.pop(key)
    for _ in range(2):  # Первый вызов и повтор после прерывания, сведения одинаковы.
        with mock.patch("subprocess.Popen", side_effect=AssertionError("решение запускает процесс")), \
                mock.patch.object(ci, "job_full_suite", side_effect=AssertionError("решение читает CI")), \
                mock.patch.object(ci, "full_suite_publication", side_effect=AssertionError("решение читает proof")):
            result = github_adapter.acceptance_publication_decision(dict(facts))
        assert result["action"] == action, (facts, result)
        assert isinstance(result["reason"], str)
        if action == "refuse":
            assert result["reason"].strip(), (facts, result)


@pytest.mark.parametrize("expected,changes,confirmed,subject", [
    ("1111111111111111111111111111111111111111", {}, True, ""),
    ("2222222222222222222222222222222222222222", {
        "head": "2222222222222222222222222222222222222222",
        "remote_head": "2222222222222222222222222222222222222222"}, True, ""),
    ("", {}, False, "голов|верси|sha|коммит"),
    ("1111111111111111111111111111111111111111", {"head": ""}, False, "голов|верси|sha|коммит"),
    ("1111111111111111111111111111111111111111", {
        "head": "2222222222222222222222222222222222222222"}, False, "голов|верси|sha|коммит"),
    ("1111111111111111111111111111111111111111", {"remote_head": ""}, False, "голов|origin|sha|коммит|публик"),
    ("1111111111111111111111111111111111111111", {
        "remote_head": "0000000000000000000000000000000000000000"}, False, "голов|origin|sha|коммит|публик"),
    ("1111111111111111111111111111111111111111", {"remote_error": "нет доступа к origin"}, False, "доступ|origin|чтен|ошиб"),
    ("1111111111111111111111111111111111111111", {"publication_error": "push rejected"}, False, "push|отправ|публик|ошиб"),
    ("1111111111111111111111111111111111111111", {"documents_confirmed": False}, False, "документ"),
    ("1111111111111111111111111111111111111111", {"documents_confirmed": None}, False, "документ"),
    ("1111111111111111111111111111111111111111", {"documents_error": "не отправлены документы"}, False, "документ"),
    ("1111111111111111111111111111111111111111", {
        "documents_required": False, "documents_confirmed": False}, True, ""),
])
def test_ac2_confirmation_requires_same_version_and_documents(expected, changes, confirmed, subject):
    """Успешная отправка не доказывает наблюдение H1 и её документов.

    При положительном контроле обе головы совпадают с ожидаемой,
    документы подтверждены. Отдельно меняются локальная/удалённая
    версия, ошибки и подтверждение документов.
    Ловит мутацию: доверие exit code, сравнение только remote либо
    смешение кода с документами возвращает True на отрицательном входе.
    """
    assert hasattr(github_adapter, "acceptance_publication_confirmation"), "функции подтверждения ещё нет"
    observed = dict(
        head="1111111111111111111111111111111111111111",
        remote_head="1111111111111111111111111111111111111111",
        remote_error="", publication_error="", documents_required=True,
        documents_confirmed=True, documents_error="",
    )
    observed.update(changes)
    result = github_adapter.acceptance_publication_confirmation(expected, observed)
    assert result["confirmed"] is confirmed, (observed, result)
    assert isinstance(result["reason"], str)
    if not confirmed:
        assert re.search(subject, result["reason"], re.IGNORECASE), result


@pytest.mark.parametrize("condition,detail,step", [
    ("publication_refused", "origin недоступен", "устран|исправ|восстанов|провер"),
    ("documents_unconfirmed", "документы не подтверждены", "восстанов|подтверд|провер"),
    ("head_changed", "версия изменилась", "заново|повтор|перепровер"),
    ("ci_pending", "задание ожидает запуска", "дожд|жд|заверш|появ"),
    ("ci_unavailable", "API не отвечает", "восстанов|провер|обеспеч"),
])
@pytest.mark.parametrize("task_id,sha", [
    ("T301", "1111111111111111111111111111111111111111"),
    ("T902", ""),
])
def test_ac3_retry_hint_names_actual_obstacle(condition, detail, step, task_id, sha):
    """Подсказка различает отказ публикации, документы, смену головы и CI.

    Каждое условие получает известный SHA и отдельно неизвестную голову;
    причина сохраняется, следующий шаг относится к этому препятствию.
    Ловит мутацию: универсальный совет ждать машину теряет условие
    повтора; ожидание CI при неизвестной голове скрывает неизвестность.
    """
    assert hasattr(acceptance, "acceptance_retry_hint"), "функции подсказки ещё нет"
    hint = acceptance.acceptance_retry_hint(task_id, sha, condition, detail)
    assert isinstance(hint, str) and hint.strip()
    assert task_id in hint and detail in hint
    assert "approve" in hint
    assert "--accept-red" not in hint
    if sha:
        assert sha[:8] in hint
        # Перенесённая причина сама по себе не является следующим шагом.
        guidance = hint.replace(detail, "")
        assert re.search(step, guidance, re.IGNORECASE), hint
    else:
        assert re.search(r"голов|sha|верси|коммит", hint, re.IGNORECASE), hint
        assert re.search(r"не установлен|не определ|неизвест|не прочитан", hint, re.IGNORECASE), hint
        assert not re.search(r"(дожд|жд).{0,40}\bCI\b", hint, re.IGNORECASE), hint
    if condition == "ci_pending":
        assert not re.search(r"когда машин|машин.{0,30}освобод|освобождени.{0,30}машин", hint, re.I), hint
        assert not re.search(r"вручную.{0,30}(push|отправ)|git push", hint, re.IGNORECASE), hint
    if condition == "publication_refused":
        assert not re.search(r"(дожд|жд).{0,30}\bCI\b", hint, re.IGNORECASE), hint


@pytest.fixture
def publication_stand(real_git, monkeypatch):
    """Локальная история и настоящие записи Пульта, внешнее CI — дублёр.

    Подготовка отложена до вызова фабрики из теста. Общая песочница
    изолирует БД/пути, собственный HOME изолирует Git. Полный набор и
    исполнение вложенной планки заменены на границе раннера; их
    целевой SHA и завершение наблюдаемы. Git, сбор происхождения,
    решения, публикация, проверка PLAN и переход FSM настоящие.
    """
    import os
    import signal
    import subprocess
    from types import SimpleNamespace

    from orchestrator import checkpoint, ci, config, fsm, store, workspace
    from tests.sandbox import artel_target_entry, capture

    s = real_git
    home = s.root / ".artel" / "isolated-home"
    home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file")
    for name in tuple(os.environ):
        if name.startswith("GIT_CONFIG_KEY_") or name.startswith("GIT_CONFIG_VALUE_"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("GIT_CONFIG_COUNT", raising=False)
    state = SimpleNamespace(trace=[], active=False, push_error="", push_noop=False,
                            remote_error="", config_error="", docs_error="",
                            plank_error="", ci_state="green", proof_error="",
                            inject=None, task="T901", branch="task/t901-publication")

    def bounded_run(args, **kwargs):
        """Граница процессов: предел и уборка всей группы, запись отправок."""
        check = kwargs.pop("check", False)
        capture_output = kwargs.pop("capture_output", False)
        timeout = min(kwargs.pop("timeout", 10) or 10, 10)
        data = kwargs.pop("input", None)
        if capture_output:
            kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if data is not None:
            kwargs["stdin"] = subprocess.PIPE
        kwargs["start_new_session"] = True
        words = [str(x) for x in args]
        is_push = "push" in words
        if state.active and state.remote_error and "ls-remote" in words:
            return subprocess.CompletedProcess(args, 1, "", state.remote_error)
        if state.active and state.config_error and ("config" in words or "get-url" in words):
            return subprocess.CompletedProcess(args, 1, "", state.config_error)
        if state.active and is_push:
            state.trace.append(("push", tuple(words)))
            if state.inject is not None:
                state.inject("push")
            if state.docs_error and any("refs/artifacts/" in arg for arg in words):
                return subprocess.CompletedProcess(args, 1, "", state.docs_error)
            if state.push_error or state.push_noop:
                return subprocess.CompletedProcess(args, int(bool(state.push_error)), "", state.push_error)
        with subprocess.Popen(args, **kwargs) as process:
            try:
                stdout, stderr = process.communicate(data, timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()
                raise
            result = subprocess.CompletedProcess(args, process.returncode, stdout, stderr)
        if check:
            result.check_returncode()
        if state.active and "ls-remote" in words:
            state.trace.append(("remote-read", result.stdout, result.returncode))
            if state.inject is not None:
                state.inject("remote-read")
        elif state.active and any(word in words for word in (
                "get-url", "config", "rev-list", "merge-base", "rev-parse", "log")):
            state.trace.append(("git-facts", tuple(words), result.returncode, result.stdout))
        return result

    monkeypatch.setattr(subprocess, "run", bounded_run)

    def build(mode, appendices, unconfirmed):
        s.use_role_map()
        protected = next(p for p in config.PROTECTED_PATHS
                         if p.endswith(".md") and "*" not in p)
        protected_path = s.root / protected
        protected_path.parent.mkdir(parents=True, exist_ok=True)
        protected_path.write_text("до приложения\n", encoding="utf-8")
        script = s.root / "scripts" / "plan_appendix_ci.py"
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text("# fixture publisher, never executed\n", encoding="utf-8")
        s.git("add", protected, "scripts/plan_appendix_ci.py")
        s.git("commit", "-qm", "База для проверки публикации")
        origin = s.add_synced_origin()
        state.origin = origin
        entry = artel_target_entry(url=str(origin))
        prefix, fields = entry.split("    test_profile:\n", 1)
        entry = prefix + "    components:\n      app:\n"
        entry += "".join("  " + line + "\n" for line in fields.splitlines()
                         if "install:" not in line)
        entry += f"        full_suite: {mode}\n        ci_job: suite\n"
        config.TARGETS.write_text("targets:\n" + entry, encoding="utf-8")
        store.insert_task(store.db(), state.task, "Публикация", "acceptance",
                          state.branch, "artel", config.DEFAULT_BUDGET_USD)
        wt, error = workspace.ensure(state.task, state.branch, "artel")
        if error:
            raise RuntimeError(error)
        state.wt = wt
        state.sandbox = s
        feature = wt / "feature.txt"
        feature.write_text("подтверждённый код\n", encoding="utf-8")
        s.git("-C", str(wt), "add", "feature.txt")
        s.git("-C", str(wt), "commit", "-qm", "T901: код")
        state.h0 = s.git("-C", str(wt), "rev-parse", "HEAD").strip()
        s.git("push", "-q", "origin", f"{state.h0}:refs/heads/{state.branch}")
        docs = s.root / ".artel" / "projects" / "artel" / "tasks" / state.task
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "SPEC.md").write_text(
            "---\ntask: T901\ntype: spec\nauthor_role: analyst\nstatus: ready\n"
            "schema_version: 5\nzones: feature.txt\n---\n# SPEC\n"
            "## Критерии приёмки\nAC-1. Код проверен.\n", encoding="utf-8")
        capture(checkpoint.commit_step_artifacts, store.db(), state.task, "analyst")
        plank = docs / "acceptance_tests"
        plank.mkdir(parents=True, exist_ok=True)
        (plank / "test_fixture.py").write_text(
            '"""Образец вложенной планки.\nГруппа: разовый\nКрасен до реализации: образец.\n"""\n'
            'def test_ac1_fixture():\n    assert False, "исполняется только дублёром раннера"\n',
            encoding="utf-8")
        capture(checkpoint.commit_step_artifacts, store.db(), state.task, "test_author")
        diff = (f"diff --git a/{protected} b/{protected}\n"
                f"--- a/{protected}\n+++ b/{protected}\n@@ -1 +1 @@\n"
                "-до приложения\n+после приложения\n")
        plan = ("---\ntask: T901\ntype: plan\nauthor_role: developer\n"
                "status: ready\nschema_version: 2\n---\n# PLAN\n## Подход\nФикстура.\n")
        if appendices:
            plan += f"\n## Приложение 1\n```diff\n{diff}```\n"
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "PLAN.md").write_text(plan, encoding="utf-8")
        capture(checkpoint.commit_step_artifacts, store.db(), state.task, "developer")
        state.docs_ref = f"refs/artifacts/{state.task}"
        state.docs_sha = s.git("rev-parse", state.docs_ref).strip()
        s.git("push", "-q", "origin", f"{state.docs_ref}:{state.docs_ref}")
        store.record_fixation(store.db(), state.task)
        state.diff = diff
        if unconfirmed:
            feature.write_text("неподтверждённый код\n", encoding="utf-8")
            s.git("-C", str(wt), "add", "feature.txt")
            s.git("-C", str(wt), "commit", "-qm", "T901: код")
            state.u = s.git("-C", str(wt), "rev-parse", "HEAD").strip()
        state.main_before = s.git("rev-parse", config.MAIN_BRANCH).strip()
        (s.root / "main-feature.txt").write_text("новая база\n", encoding="utf-8")
        s.git("add", "main-feature.txt")
        s.git("commit", "-qm", "Обновление базы")
        s.git("push", "-q", "origin", config.MAIN_BRANCH)
        state.main_after = s.git("rev-parse", config.MAIN_BRANCH).strip()

        def head():
            return s.git("-C", str(wt), "rev-parse", "HEAD").strip()

        def remote():
            return s.git("--git-dir", str(origin), "for-each-ref", "--format=%(objectname)",
                         f"refs/heads/{state.branch}").strip()

        def refs():
            return (s.git("for-each-ref", "--format=%(refname) %(objectname)"),
                    s.git("--git-dir", str(origin), "for-each-ref", "--format=%(refname) %(objectname)"))

        def plank_run(*args, **kwargs):
            sha = head()
            state.trace.append(("plank-start", sha))
            if state.plank_error:
                state.trace.append(("plank-refused", sha, state.plank_error))
                raise OSError(state.plank_error)
            state.trace.append(("plank-green", sha))
            return True, "1 passed"

        def proof(sha, **kwargs):
            state.trace.append(("proof", sha, remote()))
            if state.inject is not None:
                state.inject("proof")
            if state.proof_error:
                return None, state.proof_error
            import hashlib
            return ci.CiPublication(state.docs_sha, ci.PUBLICATION_APPLIED,
                                     (hashlib.sha256(diff.encode()).hexdigest(),)), ""

        def job(target, sha, name):
            state.trace.append(("job", sha, remote()))
            if state.inject is not None:
                state.inject("job")
            if state.ci_state == "green" or sha == state.h0:
                return ci.JobSuite(ci.JOB_GREEN, "", 17, 1)
            if state.ci_state == "red":
                return ci.JobSuite(ci.JOB_RED, "", 17, 1, ("fixture::broken",))
            return ci.JobSuite(ci.JOB_UNKNOWN, state.ci_state)

        def local(*args, **kwargs):
            state.trace.append(("local-suite", head()))
            return acceptance.FullSuiteRun(True, acceptance.FULL_SUITE_GREEN,
                                            "1 passed", None, "локальный набор зелёный")

        def approve(reason):
            state.active = True
            try:
                return capture(lambda: fsm.cmd_approve(state.task, accept_red=reason))
            finally:
                state.active = False

        def journal():
            return "\n".join(f"{row['action']} {row['detail']}"
                             for row in store.task_steps(store.db(), state.task))

        def prepare():
            from orchestrator import pull
            base = s.git("rev-parse", f"refs/remotes/origin/{config.MAIN_BRANCH}").strip()
            return pull.evaluate(store.db(), state.task, store.get_task(store.db(), state.task),
                                 "acceptance",
                                 origin_main_source=lambda name: (None, config.MAIN_BRANCH),
                                 origin_main_sha=lambda name: base,
                                 read_branch_text_or_refuse=lambda c, t, ref, name: s.git(
                                     "show", f"{ref}:" + "/".join(("tasks", t, name))),
                                 repo_path=s.root)

        def suite():
            from orchestrator import appendix_tree
            state.active = True
            try:
                with appendix_tree.suite_tree(store.db(), state.task, wt, branch=state.branch) as tree:
                    if tree.root is None:
                        raise RuntimeError(tree.refusal)
                    return acceptance.acceptance_suite(store.db(), tree.root, state.task,
                                                       state.branch, s.root, actor="operator")
            finally:
                state.active = False

        monkeypatch.setattr(acceptance, "run", plank_run)
        monkeypatch.setattr(acceptance, "full_suite", local)
        monkeypatch.setattr(ci, "job_full_suite", job)
        monkeypatch.setattr(ci, "full_suite_publication", proof)
        monkeypatch.setattr(ci, "gh", lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, "", "внешний API отключён"))
        monkeypatch.setattr(github_adapter, "undraft_mr", lambda *args: None)
        state.head, state.remote, state.refs = head, remote, refs
        state.approve, state.journal, state.prepare, state.suite = approve, journal, prepare, suite
        return state

    return build


@pytest.mark.parametrize("mode,appendices", [("ci", True), ("both", False)])
def test_ac4_approve_publishes_before_reading_ci(publication_stand, mode, appendices):
    """Штатная подтяжка создаёт H1, до CI её видит локальный origin.

    Связка approve → проверка H1 → публикация → CI → merge_gate.
    В ci проверяется и ранний запрос доказательства PLAN, в both —
    сохранение локальной части. Полный набор и хостинг заменены.
    Ловит мутацию: запрос proof/job перед публикацией видит H0;
    пропущенная локальная часть both не оставляет вызова local-suite.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    assert hasattr(github_adapter, "acceptance_publication_confirmation"), "функции подтверждения ещё нет"
    from orchestrator import store

    st = publication_stand(mode, appendices, False)
    output = st.approve(None)
    h1 = st.head()
    facts = dict(project="artel", actor="operator", state="acceptance",
                 is_canary=False, full_suite=mode, head=h1, remote_head=st.h0,
                 remote_error="", owned_branch=True, allowed_source=True,
                 allowed_destination=True, confirmed_changes=True,
                 fast_forward=True, precheck_reason="")
    decision = github_adapter.acceptance_publication_decision(facts)
    confirmation = github_adapter.acceptance_publication_confirmation(h1, dict(
        head=h1, remote_head=st.remote(), remote_error="", publication_error="",
        documents_required=True, documents_confirmed=True, documents_error=""))
    assert h1 != st.h0, (output, st.trace)
    assert decision["action"] == "publish" and confirmation["confirmed"], (output, st.trace)
    assert store.get_task(store.db(), st.task)["state"] == "merge_gate", (output, st.journal())
    pushes = [event for event in st.trace if event[0] == "push" and
              any(st.branch in arg for arg in event[1])]
    assert len(pushes) == 1, st.trace
    for event in pushes:
        assert not any(arg in ("-f", "--force", "--mirror") or arg.startswith("+")
                       or arg.startswith("--force-with-lease") for arg in event[1]), event
    queries = [event for event in st.trace if event[0] in ("proof", "job")]
    assert queries and all(event[1:] == (h1, h1) for event in queries), st.trace
    assert any(event[0] == "job" for event in queries), st.trace
    if appendices:
        assert any(event[0] == "proof" for event in queries), st.trace
    if mode == "both":
        assert any(event[0] == "local-suite" for event in st.trace), st.trace
    assert any(event == ("plank-green", h1) for event in st.trace), st.trace
    assert st.trace.index(("plank-green", h1)) < st.trace.index(pushes[0]), st.trace
    assert st.trace.index(pushes[0]) < st.trace.index(queries[0]), st.trace
    reads = [i for i, event in enumerate(st.trace) if event[0] == "remote-read"
             and event[2] == 0 and h1 in event[1]]
    assert any(st.trace.index(pushes[0]) < i < st.trace.index(queries[0]) for i in reads), st.trace


def test_ac5_unconfirmed_middle_commit_refuses_without_effects(publication_stand):
    """Подтверждённая H0 и штатная подтяжка окружают неподтверждённый U.

    Связка approve → история/журнал → отказ → неизменные БД и ссылки.
    Оформление U как коммита Пульта не заменяет происхождение; вывод и
    журнал сохраняют причину и шаг повтора реальных функций решения.
    Ловит мутацию: проверяется только вершина H1 — появляются push/CI;
    отказ только в stdout теряет причину и подсказку в журнале.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    assert hasattr(acceptance, "acceptance_retry_hint"), "функции подсказки ещё нет"
    from orchestrator import config, pull, store

    st = publication_stand("ci", False, True)
    conn = store.db()
    base = st.sandbox.git("rev-parse", f"refs/remotes/origin/{config.MAIN_BRANCH}").strip()
    # Настоящая штатная подтяжка и раннер, готовый вердикт происхождения не подставляется.
    outcome = pull.evaluate(conn, st.task, store.get_task(conn, st.task), "acceptance",
                            origin_main_source=lambda name: (None, config.MAIN_BRANCH),
                            origin_main_sha=lambda name: base,
                            read_branch_text_or_refuse=lambda c, t, ref, name: st.sandbox.git(
                                "show", f"{ref}:" + "/".join(("tasks", t, name))),
                            repo_path=st.sandbox.root)
    assert isinstance(outcome, pull.Pulled), (outcome, st.journal())
    h1 = st.head()
    assert st.u != h1 and st.remote() == st.h0
    before = dict(store.get_task(conn, st.task)), st.refs()
    st.trace.clear()
    facts = dict(project="artel", actor="operator", state="acceptance",
                 is_canary=False, full_suite="ci", head=h1, remote_head=st.h0,
                 remote_error="", owned_branch=True, allowed_source=True,
                 allowed_destination=True, confirmed_changes=False,
                 fast_forward=True, precheck_reason="")
    expected = github_adapter.acceptance_publication_decision(facts)
    assert expected["action"] == "refuse"
    hint = acceptance.acceptance_retry_hint(st.task, h1, "publication_refused", expected["reason"])
    output = st.approve(None)
    assert not [event for event in st.trace if event[0] in ("push", "proof", "job")], st.trace
    assert (dict(store.get_task(conn, st.task)), st.refs()) == before, (output, st.journal())
    for surface in (output, st.journal()):
        assert expected["reason"] in surface, surface
        assert hint in surface, surface
