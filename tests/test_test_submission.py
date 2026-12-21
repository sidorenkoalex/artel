"""Публичное решение о готовности приёмочной планки.

Группа: долгоживущий
"""

import copy
import hashlib
import importlib.util
import json

import pytest


@pytest.fixture
def source_context():
    """Согласованный читаемый носитель с независимым фактом трассировки."""
    def sha(data):
        return hashlib.sha256(bytes(data)).hexdigest()
    
    obligation = {
        "id": "trace-one", "ac": 1, "kind": "rule",
        "effect": {"adapter": "source-trace",
                   "input": {"path": "docs/acceptance_tests/test_ac.py",
                             "name": "test_ac1_sample", "parameters": [], "ac": 1},
                   "expected": {"covered": [1], "markers": []}},
        "allowed_evidence": ["source"],
    }
    basis = {"version": 1, "items": [obligation]}
    spec = ("## Критерии приёмки\nAC-1. Источник покрывает номер 1.\n"
            "## Обязательства проверок\n```json\n"
            + json.dumps(basis, ensure_ascii=False) + "\n```\n").encode()
    path = "docs/acceptance_tests/test_ac.py"
    source = 'def test_ac1_sample():\n    """Группа: разовый."""\n    assert True\n'.encode()
    files = {path: list(source)}
    submission = {
        "task": "01J00000000000000000000000", "protocol": 1, "status": "ready",
        "spec_sha256": sha(spec), "files": {path: sha(source)},
        "evidence": [{"obligation": "trace-one", "kind": "rule", "type": "source",
                      "path": path,
                      "selector": {"name": "test_ac1_sample", "parameters": []}}],
    }
    raw = json.dumps(submission, ensure_ascii=False)
    fact = {
        "task": submission["task"], "generation": "new-1",
        "basis_sha256": sha(spec), "spec_sha256": sha(spec),
        "submission_sha256": sha(raw.encode()), "files": {path: sha(source)},
        "profile": "artel", "verifier_version": "1",
        "obligation": "trace-one", "kind": "rule", "type": "source", "path": path,
        "selector": {"name": "test_ac1_sample", "parameters": []},
        "effect": obligation["effect"], "confirmed": True,
        "observations": {"readable": True, "parsed": True, "admissible": True,
                         "positive": {"covered": [1], "markers": []},
                         "negative": {"changed_ac": 11, "covered": [11],
                                      "missing_selected_ac": 1}},
    }
    context = {
        "task": submission["task"], "state": "tests_writing", "protocol": 1,
        "generation": "new-1", "has_tests_stage": True, "mode": "transition",
        "approved_spec": list(spec), "current_spec": list(spec), "ac": [1],
        "obligations": [obligation], "submission": raw, "files": files,
        "collected": [], "escalations": [], "verified_evidence": [fact],
        "profile": "artel", "verifier_version": "1",
    }
    return context


@pytest.mark.parametrize("changes, expected", [
    ({"protocol": 0, "obligations": [], "submission": None}, "legacy"),
    ({"protocol": 0, "generation": "legacy", "submission": None}, "legacy"),
    ({"protocol": 1, "obligations": [], "submission": None}, "refuse"),
    ({"protocol": 2, "obligations": [], "submission": None}, "refuse"),
    ({"protocol": None, "obligations": [], "submission": None}, "refuse"),
    ({"has_tests_stage": False}, "legacy"),
    ({"state": "in_dev"}, "not_applicable"),
])
def test_ac1_protocol_is_trusted_context(source_context, changes, expected):
    """Удаление авторской сдачи не понижает установленную версию задачи.

    Ловит мутацию: отсутствие сдачи ошибочно включает legacy для protocol=1;
    проверка префикса generation ошибочно отказывает protocol=0, new-1.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    context.update(changes)
    before = copy.deepcopy(context)
    verdict = test_submission.evaluate(context)
    assert verdict["outcome"] == expected
    assert context == before
    if expected in ("legacy", "not_applicable"):
        assert verdict["issues"] == []
    else:
        assert verdict["issues"]
        for issue in verdict["issues"]:
            assert issue["reason"].strip()
            assert issue["action"].strip()
        if changes["protocol"] == 2:
            assert any(i["code"] == "protocol" for i in verdict["issues"])


@pytest.mark.parametrize("raw, status, escalations, expected", [
    (None, "ready", [], "ready"),
    (None, "draft", [], "refuse"),
    (None, "escalate", [], "escalate"),
    (None, "unknown", [], "refuse"),
    (None, "ready", ["blocked"], "escalate"),
    ("{", None, [], "refuse"),
    ("{", None, ["blocked"], "escalate"),
    ("[]", None, [], "refuse"),
    ("null", None, [], "refuse"),
    ("absent", None, [], "refuse"),
])
def test_ac3_explicit_readiness_and_escalation(source_context, raw, status, escalations, expected):
    """Полные факты не заменяют ready и не скрывают явную эскалацию.

    Ловит мутацию: draft принимается по истинности строки status; ошибка
    JSON перекрывает внешний сигнал эскалации вместо штатного маршрута.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    submission = json.loads(context["submission"])
    if status is not None:
        submission["status"] = status
        context["submission"] = json.dumps(submission, ensure_ascii=False)
    else:
        context["submission"] = None if raw == "absent" else raw
    context["escalations"] = escalations
    if context["submission"] is not None:
        for fact in context["verified_evidence"]:
            fact["submission_sha256"] = hashlib.sha256(context["submission"].encode()).hexdigest()
    verdict = test_submission.evaluate(context)
    assert verdict["outcome"] == expected
    if expected == "ready":
        assert verdict["issues"] == []
    else:
        assert verdict["issues"]
        assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])
    if expected == "escalate":
        assert any(i["code"] == "escalation" for i in verdict["issues"])


@pytest.mark.parametrize("defect", [
    "empty", "missing-ac", "duplicate-id", "unknown-kind", "empty-effect",
    "empty-allowed", "unknown-allowed",
])
def test_ac2_obligations_are_complete_and_unambiguous(source_context, defect):
    """Согласованное основание с дефектом не становится полным по числу AC.

    Ловит мутацию: проверяется только первая обязанность либо уникальность
    пары ac/id; повтор одного id у разных AC ошибочно пропускается.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    item = context["obligations"][0]
    if defect == "empty":
        context["ac"] = [1, 12]
        context["obligations"] = []
    elif defect == "missing-ac":
        context["ac"] = [1, 12]
    elif defect == "duplicate-id":
        context["ac"] = [1, 12]
        item["id"] = "same"
        other = copy.deepcopy(item)
        other["ac"] = 12
        context["obligations"].append(other)
    elif defect == "unknown-kind":
        item["kind"] = "unknown"
    elif defect == "empty-effect":
        item["effect"] = {}
    elif defect == "empty-allowed":
        item["allowed_evidence"] = []
    else:
        item["allowed_evidence"] = ["promise"]
    # Меняется согласованный образец, а не байты после согласования:
    # все зависимые отпечатки должны описывать именно этот вход.
    basis = {"version": 1, "items": context["obligations"]}
    ac_text = "".join(f"AC-{ac}. Источник покрывает номер {ac}.\n" for ac in context["ac"])
    spec = ("## Критерии приёмки\n" + ac_text
            + "## Обязательства проверок\n```json\n"
            + json.dumps(basis, ensure_ascii=False) + "\n```\n").encode()
    context["approved_spec"] = list(spec)
    context["current_spec"] = list(spec)
    digest = hashlib.sha256(spec).hexdigest()
    submission = json.loads(context["submission"])
    submission["spec_sha256"] = digest
    if defect == "duplicate-id":
        submission["evidence"][0]["obligation"] = "same"
    context["submission"] = json.dumps(submission, ensure_ascii=False)
    for fact in context["verified_evidence"]:
        fact["basis_sha256"] = digest
        fact["spec_sha256"] = digest
        fact["submission_sha256"] = hashlib.sha256(context["submission"].encode()).hexdigest()
        if context["obligations"]:
            fact["effect"] = copy.deepcopy(context["obligations"][0]["effect"])
        if defect == "duplicate-id":
            fact["obligation"] = "same"
    verdict = test_submission.evaluate(context)
    assert verdict["outcome"] == "refuse"
    issues = verdict["issues"]
    if defect in ("empty", "missing-ac", "duplicate-id", "unknown-kind"):
        assert any(i["code"] == "obligations" for i in issues)
    assert all(i["reason"].strip() and i["action"].strip() for i in issues)
    if defect == "missing-ac":
        assert any(i["ac"] == 12 for i in issues)


@pytest.mark.parametrize("defect", [
    "foreign-task", "unsupported-protocol", "duplicate-status", "duplicate-path",
])
def test_ac3_author_identity_and_duplicate_fields(source_context, defect):
    """Корректные независимые факты не легализуют чужую или неоднозначную сдачу.

    Ловит мутацию: JSON разбирается с молчаливым последним значением дубля;
    совпадающие повторные status или путь ошибочно принимаются как ready.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    submission = json.loads(context["submission"])
    if defect == "foreign-task":
        submission["task"] = "01J00000000000000000000001"
    elif defect == "unsupported-protocol":
        submission["protocol"] = 2
    raw = json.dumps(submission, ensure_ascii=False)
    if defect == "duplicate-status":
        raw = raw[:-1] + ', "status": "ready"}'
    elif defect == "duplicate-path":
        path, digest = next(iter(submission["files"].items()))
        pair = json.dumps(path) + ': ' + json.dumps(digest)
        raw = raw.replace(pair, pair + ', ' + pair, 1)
    context["submission"] = raw
    for fact in context["verified_evidence"]:
        fact["submission_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
    verdict = test_submission.evaluate(context)
    assert verdict["outcome"] == "refuse"
    assert verdict["issues"]
    assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])
