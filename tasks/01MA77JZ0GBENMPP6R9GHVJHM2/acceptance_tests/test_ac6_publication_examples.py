"""Различающие опыты публикации и повторов на временных origin.

Группа: разовый
Красен до реализации: новое решение и его подключение отсутствуют; первая проверка наличия поверхности падает утверждением.

Фикстура из нового файла модуля готовит среду, тестовые функции другого
файла не вызываются. Внешняя сеть закрыта GIT_ALLOW_PROTOCOL=file,
CI — дублёр; все отправки идут только во временные bare-репозитории.
"""

import json
import re

import pytest

from orchestrator import acceptance, config, fsm, github_adapter, pull, store
from tests.test_acceptance_branch_publication import publication_stand


def evidence(st, case, before, output, capsys):
    """Фактическая трасса и версии для отчёта прогона."""
    import hashlib
    import inspect

    versions = {module.__name__: hashlib.sha256(inspect.getsource(module).encode()).hexdigest()
                for module in (acceptance, github_adapter, fsm)}
    snapshot = dict(case=case, modules_sha256=versions, before=before,
                    after=st.refs(), head=st.head(), remote=st.remote(),
                    trace=st.trace, sends=sum(e[0] == "push" for e in st.trace),
                    state=dict(store.get_task(store.db(), st.task)),
                    output=output, journal=st.journal(),
                    extra=getattr(st, "extra_evidence", {}))
    with capsys.disabled():
        print(json.dumps(snapshot, ensure_ascii=False, default=str), flush=True)
    return snapshot


@pytest.mark.parametrize("case", [
    "already-published", "absent", "read-error", "push-fails-then-pending",
    "push-success-unobserved", "documents-unconfirmed", "ci-red", "ci-unknown",
    "ci-unavailable", "accept-red-after-push-failure", "accept-red-proven",
    "proof-absent", "proof-wrong",
])
def test_ac6_transport_and_ci_retries(publication_stand, monkeypatch, capsys, case):
    """Наблюдение origin и документов определяет, можно ли читать CI H1.

    Первый отказ отправки и повтор различают ошибку транспорта и
    ожидание опубликованной версии. Флаг применяется только к доказанной
    красноте; успешный exit code не заменяет повторного наблюдения SHA.
    Ловит мутацию: ошибка push или неизвестный CI объявлены краснотой,
    повтор без новой подтяжки не отправляет H1, код подтверждает документы.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    st = publication_stand("ci", case.startswith("proof") or case == "documents-unconfirmed", False)
    assert isinstance(st.prepare(), pull.Pulled), st.journal()
    h1 = st.head()
    git = st.sandbox.git
    if case == "already-published":
        git("push", "-q", "origin", f"{h1}:refs/heads/{st.branch}")
    if case == "absent":
        git("--git-dir", str(st.origin), "update-ref", "-d", f"refs/heads/{st.branch}")
    if case == "read-error":
        st.remote_error = "origin недоступен"
    if case in ("push-fails-then-pending", "accept-red-after-push-failure"):
        st.push_error = "транспорт отказал в отправке"
    if case == "push-success-unobserved":
        st.push_noop = True
    if case == "documents-unconfirmed":
        git("push", "-q", "origin", f"{h1}:refs/heads/{st.branch}")
        git("--git-dir", str(st.origin), "update-ref", "-d", st.docs_ref)
        st.docs_error = "документы не отправлены"
    if case in ("ci-red", "accept-red-proven"):
        st.ci_state = "red"
    if case == "ci-unknown":
        st.ci_state = "задание CI ожидает завершения"
    if case == "ci-unavailable":
        st.ci_state = "CI недоступен: ошибка доступа API"
    if case == "proof-absent":
        st.proof_error = "доказательство PLAN отсутствует"
    if case == "proof-wrong":
        st.docs_sha = st.h0  # В этой версии нет PLAN фикстуры: доказан другой комплект.
    before = st.refs()
    row_before = dict(store.get_task(store.db(), st.task))
    st.trace.clear()
    output = st.approve("проверка границы" if case == "accept-red-proven" else None)
    witness = evidence(st, case, before, output, capsys)
    queries = [e for e in st.trace if e[0] in ("proof", "job")]
    sends = [e for e in st.trace if e[0] == "push"]
    if case in ("already-published", "absent", "accept-red-proven"):
        assert witness["state"]["state"] == "merge_gate", witness
        assert queries and all(e[1:] == (h1, h1) for e in queries), witness
        code_sends = [e for e in sends if any(st.branch in a for a in e[1])]
        assert len(code_sends) == (0 if case == "already-published" else 1), witness
        if case == "accept-red-proven":
            assert "проверка границы" in st.journal()
            assert fsm.ACCEPTANCE_RED_ACCEPTED_ACTION in st.journal()
        return
    assert witness["state"]["state"] == "acceptance", witness
    assert fsm.ACCEPTANCE_RED_ACCEPTED_ACTION not in st.journal(), witness
    if case in ("read-error", "push-fails-then-pending", "push-success-unobserved",
                "documents-unconfirmed", "accept-red-after-push-failure"):
        assert not queries, witness
        for surface in (output, st.journal()):
            assert st.task in surface and "approve" in surface, witness
        if case != "documents-unconfirmed":
            assert st.refs() == before and dict(store.get_task(store.db(), st.task)) == row_before, witness
        else:
            assert re.search("документ", output, re.I), witness
        if case == "read-error":
            assert not sends, witness
    else:
        assert st.remote() == h1, witness
        assert all(e[1:] == (h1, h1) for e in queries), witness
        if case.startswith("proof"):
            assert [e for e in queries if e[0] == "proof"], witness
            assert not [e for e in queries if e[0] == "job"], witness
        else:
            assert [e for e in queries if e[0] == "job"], witness
            assert "машин" not in output.lower(), witness
    if case == "accept-red-after-push-failure":
        st.trace.clear()
        output = st.approve("проверка границы")
        witness = evidence(st, case + "-with-flag", before, output, capsys)
        assert witness["state"] == row_before and st.refs() == before, witness
        assert not [e for e in st.trace if e[0] in ("proof", "job")], witness
        assert fsm.ACCEPTANCE_RED_ACCEPTED_ACTION not in st.journal(), witness
    if case == "push-fails-then-pending":
        st.push_error = ""
        st.ci_state = "CI ещё не появился"
        st.trace.clear()
        output = st.approve(None)
        witness = evidence(st, case + "-retry", before, output, capsys)
        assert st.remote() == h1 and witness["state"]["state"] == "acceptance", witness
        assert [e for e in st.trace if e[0] == "job" and e[1:] == (h1, h1)], witness
        assert "машин" not in output.lower(), witness
        assert "approve" in output and "CI" in output and h1[:8] in output, witness


@pytest.mark.parametrize("case", [
    "pushurl-b", "pushurls-a-b", "read-and-push-b", "config-error",
    "tags-disabled", "follow-tags", "ambiguous-source",
])
def test_ac6_real_destinations_and_complete_ref_maps(publication_stand, capsys, case):
    """Настоящий Git с двумя bare-репозиториями различает адрес и состав отправки.

    Карты refs включают теги, main и документы. Положительный контроль
    с тем же аннотированным тегом доказывает, что общий запрет отправки
    не заменяет проверку допустимости. Рассматривается публикация внутри
    acceptance_suite; последующая запись паспорта перехода FSM сюда не входит.
    Ловит мутацию: доверие имени origin/первому pushurl меняет B;
    игнорирование followTags публикует посторонний тег вместе с H1.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    st = publication_stand("ci", False, False)
    assert isinstance(st.prepare(), pull.Pulled), st.journal()
    git = st.sandbox.git
    h1 = st.head()
    b = st.sandbox.root / ".artel" / "second-origin.git"
    git("init", "-q", "--bare", str(b))
    git("push", "-q", str(b), f"{st.h0}:refs/heads/{st.branch}",
        f"{config.MAIN_BRANCH}:refs/heads/{config.MAIN_BRANCH}", f"{st.docs_ref}:{st.docs_ref}")
    tag = "unrelated-release"
    git("tag", "-a", tag, h1, "-m", "не относится к публикации ветки")
    git("config", "push.followTags", "true" if case == "follow-tags" else "false")
    if case in ("pushurl-b", "pushurls-a-b"):
        if case == "pushurls-a-b":
            git("config", "--add", "remote.origin.pushurl", str(st.origin))
        git("config", "--add", "remote.origin.pushurl", str(b))
    if case == "read-and-push-b":
        git("config", "remote.origin.url", str(b))
    if case == "config-error":
        st.config_error = "конфигурация назначения недоступна"
    if case == "ambiguous-source":
        git("tag", st.branch, st.h0)
    before = st.refs()
    before_b = git("--git-dir", str(b), "for-each-ref", "--format=%(refname) %(objectname)")
    assert f"refs/tags/{tag}" in before[0]
    assert f"refs/tags/{tag}" not in before[1] + before_b
    assert git("config", "--get", "push.followTags").strip() == ("true" if case == "follow-tags" else "false")
    st.trace.clear()
    run = st.suite()
    after_b = git("--git-dir", str(b), "for-each-ref", "--format=%(refname) %(objectname)")
    st.extra_evidence = dict(origin_b_before=before_b, origin_b_after=after_b,
                             allowed_repo=str(st.origin), second_repo=str(b),
                             follow_tags=git("config", "--get", "push.followTags").strip(),
                             annotated_tag=git("rev-parse", f"refs/tags/{tag}").strip())
    witness = evidence(st, case, before, run.detail, capsys)
    assert after_b == before_b, witness
    # Своя tracking-ссылка origin может обновиться при штатном push;
    # собственные heads, теги и документы сравниваются без неё.
    local_before = [line for line in before[0].splitlines() if not line.startswith("refs/remotes/")]
    local_after = [line for line in st.refs()[0].splitlines() if not line.startswith("refs/remotes/")]
    assert local_after == local_before and st.head() == h1, witness
    sends = [e for e in st.trace if e[0] == "push"]
    if case in ("pushurl-b", "pushurls-a-b", "read-and-push-b", "config-error"):
        assert not sends and not [e for e in st.trace if e[0] in ("proof", "job")], witness
        assert st.refs() == before and not run.green, witness
        assert re.search("назнач|адрес|origin|конфигурац", run.detail, re.I), witness
    elif not sends:
        assert case in ("follow-tags", "ambiguous-source"), witness
        assert not run.green and st.refs() == before, witness
        assert not [e for e in st.trace if e[0] in ("proof", "job")], witness
        assert "approve" in run.detail, witness
    else:
        expected = before[1].replace(f"refs/heads/{st.branch} {st.h0}", f"refs/heads/{st.branch} {h1}")
        assert st.refs()[1] == expected, witness
        assert run.green and st.remote() == h1, witness
        assert len(sends) == 1, witness
        assert [e for e in st.trace if e[0] == "job" and e[1:] == (h1, h1)], witness


@pytest.mark.parametrize("failure", ["прерывание планки H1", "отказ чтения перечня планки H1"])
def test_ac6_same_head_after_unfinished_plank_then_success(publication_stand, monkeypatch, capsys, failure):
    """Fresh при повторе не заменяет исполнение планки именно H1.

    Одна фикстура сохраняет H1/H0 на обоих отрицательных повторах,
    в том числе с флагом. Затем раннер подтверждает ту же H1: разрешены
    отправка и CI без новой подтяжки; целевой SHA виден в трассе раннера.
    Ловит мутацию: H1 либо Fresh считаются доказательством планки;
    после реального завершения проверки прежний отказ сохраняется навсегда.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    st = publication_stand("ci", True, False)
    git = st.sandbox.git
    # Подтверждаем H0 штатной приёмкой ДО продвижения origin/main.
    git("--git-dir", str(st.origin), "update-ref", f"refs/heads/{config.MAIN_BRANCH}", st.main_before)
    initial = st.approve(None)
    assert store.get_task(store.db(), st.task)["state"] == "merge_gate", (initial, st.journal())
    assert st.head() == st.h0
    store.set_state(store.db(), st.task, "acceptance", "test", expected_state="merge_gate")
    git("--git-dir", str(st.origin), "update-ref", f"refs/heads/{config.MAIN_BRANCH}", st.main_after)
    git("fetch", "-q", "origin", config.MAIN_BRANCH)
    st.trace.clear()
    st.plank_error = failure
    # Прерывание на границе раннера после настоящего merge, до подтверждения.
    if failure.startswith("прерывание"):
        with pytest.raises(OSError, match=re.escape(failure)):
            st.prepare()
    else:
        from orchestrator.advance_gates import acceptance as acceptance_gates
        with monkeypatch.context() as patch:
            patch.setattr(acceptance_gates, "long_lived_targets", lambda *a: (None, failure))
            refused = st.prepare()
        assert isinstance(refused, pull.Refused), refused
    h1 = st.head()
    assert h1 != st.h0 and st.remote() == st.h0
    assert not [e for e in st.trace if e == ("plank-green", h1)]
    before = st.refs()
    row_before = dict(store.get_task(store.db(), st.task))
    assert isinstance(st.prepare(), pull.Fresh)
    for reason in (None, "проверка границы"):
        st.trace.clear()
        output = st.approve(reason)
        witness = evidence(st, failure, before, output, capsys)
        assert st.head() == h1 and st.remote() == st.h0, witness
        assert st.refs() == before and witness["state"] == row_before, witness
        assert not [e for e in st.trace if e[0] in ("push", "proof", "job")], witness
        assert re.search("планк|провер", output, re.I) and "approve" in output, witness
        assert re.search("планк|провер", st.journal(), re.I) and "approve" in st.journal(), witness
    st.plank_error = ""
    st.trace.clear()
    output = st.approve(None)
    witness = evidence(st, failure + "-completed", before, output, capsys)
    assert st.head() == h1 and st.remote() == h1, witness
    assert witness["state"]["state"] == "merge_gate", witness
    checks = [i for i, e in enumerate(st.trace) if e == ("plank-green", h1)]
    sends = [i for i, e in enumerate(st.trace) if e[0] == "push" and any(st.branch in a for a in e[1])]
    queries = [i for i, e in enumerate(st.trace) if e[0] in ("proof", "job")]
    assert checks and len(sends) == 1 and queries, witness
    assert checks[0] < sends[0] < min(queries), witness
    assert all(st.trace[i][1:] == (h1, h1) for i in queries), witness


@pytest.mark.parametrize("moment", ["push", "remote-read", "job"])
def test_ac6_head_races_do_not_accept_old_ci(publication_stand, capsys, moment):
    """H2 с тем же деревом появляется перед отправкой, чтением CI или в ответе CI.

    Инъекция ставится на внешней границе; равное дерево не делает
    новый коммит прежней проверенной версией. Наблюдается точный SHA.
    Ловит мутацию: проверяется только дерево либо голова до запроса,
    и зелёный результат H1 принимается после перехода локальной головы к H2.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    st = publication_stand("ci", False, False)
    assert isinstance(st.prepare(), pull.Pulled), st.journal()
    h1 = st.head()
    before = st.refs()
    changed = []

    def change(event):
        if event != moment or changed:
            return
        if moment == "remote-read" and st.remote() != h1:
            return
        changed.append(event)
        st.sandbox.git("-C", str(st.wt), "commit", "-q", "--allow-empty", "-m", "Смена версии")
        changed.append(st.head())

    st.inject = change
    st.trace.clear()
    output = st.approve(None)
    witness = evidence(st, moment, before, output, capsys)
    assert len(changed) == 2 and st.head() != h1, witness
    assert st.remote() != changed[1], witness
    assert witness["state"]["state"] == "acceptance", witness
    assert not [e for e in st.trace if e[0] in ("proof", "job") and e[1] == changed[1]], witness
    if moment != "job":
        assert not [e for e in st.trace if e[0] in ("proof", "job")], witness
    assert "approve" in output and re.search("голов|верси|sha", output, re.I), witness
    st.inject = None
    st.trace.clear()
    output = st.approve(None)
    witness = evidence(st, moment + "-retry-new-head", st.refs(), output, capsys)
    assert witness["state"]["state"] == "acceptance", witness
    assert not [e for e in st.trace if e[0] in ("push", "proof", "job")], witness


def test_ac6_remote_diverges_between_check_and_send(publication_stand, capsys):
    """Параллельный коммит на origin появляется после предпроверки отправки.

    Настоящий push обязан отказать без перезаписи истории; ожидаемая
    разница refs состоит только в инъекции конкурента, без документов.
    Ловит мутацию: force превращает отказ транспорта в перезапись
    конкурентной головы H2 проверяемой H1 и разрешает ошибочное чтение CI.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    st = publication_stand("ci", False, False)
    assert isinstance(st.prepare(), pull.Pulled), st.journal()
    git = st.sandbox.git
    tree = git("rev-parse", f"{st.h0}^{{tree}}").strip()
    concurrent = git("commit-tree", tree, "-p", st.h0, "-m", "Конкурент").strip()
    git("push", "-q", "origin", f"{concurrent}:refs/heads/concurrent")
    before = st.refs()
    injected = []

    def diverge(event):
        if event == "push" and not injected:
            injected.append(event)
            git("--git-dir", str(st.origin), "update-ref", f"refs/heads/{st.branch}", concurrent)

    st.inject = diverge
    st.trace.clear()
    output = st.approve(None)
    witness = evidence(st, "diverged-before-send", before, output, capsys)
    assert injected and st.remote() == concurrent, witness
    expected = before[1].replace(f"refs/heads/{st.branch} {st.h0}",
                                 f"refs/heads/{st.branch} {concurrent}")
    assert st.refs() == (before[0], expected), witness
    assert witness["state"]["state"] == "acceptance", witness
    assert not [e for e in st.trace if e[0] in ("proof", "job")], witness
    assert "approve" in output and "approve" in st.journal(), witness


@pytest.mark.parametrize("barrier", ["manual", "fixation", "manifest", "pull", "dirty", "plan"])
def test_ac6_earlier_refusal_prevents_new_publication(publication_stand, monkeypatch, capsys, barrier):
    """Ранний отказ сохраняет остановку до новых отправок и запросов CI.

    Подменены лишь старые гейты или их входы; итог нового решения
    не подменяется. Для dirty/PLAN проверка проходит по реальному Git.
    Ловит мутацию: публикация перенесена в начало approve перед
    manual, фиксацией, манифестом, подтяжкой или проверкой дерева.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    from orchestrator import manual_check
    from orchestrator.advance_gates import acceptance as acceptance_gates

    st = publication_stand("ci", True, False)
    assert isinstance(st.prepare(), pull.Pulled), st.journal()
    calls = []

    def refused(*args, **kwargs):
        calls.append(barrier)
        print("ранний отказ: " + barrier)
        return True

    if barrier == "manual":
        monkeypatch.setattr(manual_check, "approve_refuses", refused)
    elif barrier == "fixation":
        monkeypatch.setattr(fsm, "confirm_fixation", lambda *a: not refused())
    elif barrier == "manifest":
        monkeypatch.setattr(acceptance_gates, "_long_lived_manifest_refuses", refused)
    elif barrier == "pull":
        monkeypatch.setattr(pull, "evaluate", lambda *a, **kw: (refused(), pull.Refused("конфликт подтяжки"))[1])
    elif barrier == "dirty":
        (st.wt / "feature.txt").write_text("незакоммиченная правка\n", encoding="utf-8")
    else:
        protected = next(p for p in config.PROTECTED_PATHS if p.endswith(".md") and "*" not in p)
        (st.wt / protected).write_text("несовместимое содержимое\n", encoding="utf-8")
        st.sandbox.git("-C", str(st.wt), "add", protected)
        st.sandbox.git("-C", str(st.wt), "commit", "-qm", "Несовместимое приложение")
    before = st.refs()
    st.trace.clear()
    output = st.approve(None)
    witness = evidence(st, barrier, before, output, capsys)
    assert st.refs() == before and witness["state"]["state"] == "acceptance", witness
    assert not [e for e in st.trace if e[0] in ("push", "proof", "job")], witness
    if barrier in ("manual", "fixation", "manifest", "pull"):
        assert calls == [barrier], witness


@pytest.mark.parametrize("scope", ["autogate", "canary", "verifying", "merge_gate", "local", "external"])
def test_ac6_other_routes_do_not_gain_publication(publication_stand, monkeypatch, capsys, scope):
    """Общий узел приёмки за пределами ручной области не отправляет H1.

    Сохраняются прежние обработчики результата; наблюдается только
    отсутствие нового побочного действия, не повторный разбор CI.
    Ловит мутацию: публикация подключена без ограничения актора,
    состояния, проекта, канарейки или источника полного набора.
    """
    assert hasattr(github_adapter, "acceptance_publication_decision"), "функции решения ещё нет"
    from orchestrator import workspace

    st = publication_stand("ci", False, False)
    assert isinstance(st.prepare(), pull.Pulled), st.journal()
    if scope == "canary":
        store.update_task(store.db(), st.task, is_canary=True)
    elif scope in ("verifying", "merge_gate"):
        store.update_task(store.db(), st.task, state=scope)
    elif scope == "local":
        text = config.TARGETS.read_text().replace("full_suite: ci", "full_suite: local")
        config.TARGETS.write_text(text.replace("        ci_job: suite\n", ""))
    elif scope == "external":
        text = config.TARGETS.read_text()
        config.TARGETS.write_text(text + text.split("targets:\n", 1)[1].replace("  artel:", "  external:"))
        project = st.sandbox.root / ".artel" / "projects" / "external"
        project.mkdir(parents=True, exist_ok=True)
        (project / "repo").symlink_to(st.sandbox.root, target_is_directory=True)
        store.update_task(store.db(), st.task, target="external")
        monkeypatch.setattr(workspace, "path", lambda *a: st.wt)
    before = st.refs()
    st.trace.clear()
    st.active = True
    try:
        run = acceptance.acceptance_suite(store.db(), st.wt, st.task, st.branch,
                                           st.sandbox.root,
                                           actor="autogate" if scope == "autogate" else "operator")
    finally:
        st.active = False
    witness = evidence(st, scope, before, run.detail, capsys)
    assert not [e for e in st.trace if e[0] == "push"], witness
    assert st.refs() == before and st.remote() == st.h0, witness
