"""Публичное решение о готовности приёмочной планки.

Группа: долгоживущий
Красен до реализации: отсутствует orchestrator.test_submission.evaluate, проверяющая полноту сдачи тестов.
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


@pytest.mark.parametrize("field, value", [
    ("generation", "new-10"), ("task", "01J00000000000000000000001"),
    ("profile", "other"), ("verifier_version", "2"),
    ("basis_sha256", '0000000000000000000000000000000000000000000000000000000000000000'), ("spec_sha256", '0000000000000000000000000000000000000000000000000000000000000000'),
    ("submission_sha256", '0000000000000000000000000000000000000000000000000000000000000000'), ("confirmed", False),
])
def test_ac4_fact_binding_is_exact(source_context, field, value):
    """Факт другого поколения или снимка не подтверждает текущую обязанность.

    Группа: долгоживущий
    Ловит мутацию: сравнение generation по префиксу принимает new-10 для
    new-1; игнорирование привязки факта ошибочно оставляет outcome=ready.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    assert test_submission.evaluate(context) == {"outcome": "ready", "issues": []}
    context["verified_evidence"][0][field] = value
    verdict = test_submission.evaluate(context)
    assert verdict["outcome"] == "refuse"
    assert any(i["code"] == "evidence" and i["ac"] == 1
               and i["scenario"] == "trace-one" for i in verdict["issues"])
    assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])


@pytest.mark.parametrize("member", ["spec", "test", "helper"])
@pytest.mark.parametrize("approved, submitted, current, outcome", [
    (b"# A\n", b"# A\n", b"# A\n", "ready"),
    (b"# A\r\n", b"# A\r\n", b"# A\r\n", "ready"),
    (b"# A\n", b"# A\n", b"# A\r\n", "refuse"),
    (b"# A\r\n", b"# A\r\n", b"# A\n", "refuse"),
    (b"# A\n", b"# A\n", b"# B\n", "refuse"),
    (b"# A\r\n", b"# A\n", b"# A\r\n", "refuse"),
])
def test_ac5_snapshot_uses_original_bytes(source_context, member, approved, submitted, current, outcome):
    """Полный снимок сохраняет различие переносов у каждого входного объекта.

    Группа: долгоживущий
    Ловит мутацию: нормализация CRLF перед SHA-256 принимает изменённый
    снимок; проверка лишь первого файла пропускает изменение помощника.
    Источник диска уже прочитан вызывающим: evaluate получает исходные
    байты. Фактический выбор источника проверяется отдельным опытом AC-5.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    path = "docs/acceptance_tests/test_ac.py"
    helper = "docs/acceptance_tests/_helper.py"
    context["files"][helper] = list(b"VALUE = 1\n")
    original_spec = bytes(context["approved_spec"])
    original_files = {k: bytes(v) for k, v in context["files"].items()}
    submitted_files = dict(original_files)
    if member == "spec":
        context["approved_spec"] = list(original_spec + approved)
        context["current_spec"] = list(original_spec + current)
        submitted_spec = original_spec + submitted
    else:
        target = path if member == "test" else helper
        context["files"][target] = list(original_files[target] + current)
        submitted_files[target] = original_files[target] + submitted
        submitted_spec = original_spec
    delivery = json.loads(context["submission"])
    delivery["spec_sha256"] = hashlib.sha256(submitted_spec).hexdigest()
    delivery["files"] = {k: hashlib.sha256(v).hexdigest() for k, v in submitted_files.items()}
    context["submission"] = json.dumps(delivery, ensure_ascii=False)
    # Факт описывает текущие байты; отказ идентичности не маскируется
    # устаревшим свидетельством или потерянным помощником в его реестре.
    fact = context["verified_evidence"][0]
    fact["basis_sha256"] = hashlib.sha256(bytes(context["approved_spec"])).hexdigest()
    fact["spec_sha256"] = hashlib.sha256(bytes(context["current_spec"])).hexdigest()
    fact["submission_sha256"] = hashlib.sha256(context["submission"].encode()).hexdigest()
    fact["files"] = {k: hashlib.sha256(bytes(v)).hexdigest() for k, v in context["files"].items()}
    before = copy.deepcopy(context)
    verdict = test_submission.evaluate(context)
    assert context == before
    assert verdict["outcome"] == outcome
    if outcome == "ready":
        assert verdict["issues"] == []
    else:
        assert any(i["code"] == ("identity" if member == "spec" else "files")
                   for i in verdict["issues"])
        assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])


@pytest.mark.parametrize("member", ["spec", "test", "helper"])
@pytest.mark.parametrize("approved, submitted, current, outcome", [
    (b"# A\n", b"# A\n", b"# A\n", "ready"),
    (b"# A\r\n", b"# A\r\n", b"# A\r\n", "ready"),
    (b"# A\n", b"# A\n", b"# A\r\n", "refuse"),
    (b"# A\r\n", b"# A\r\n", b"# A\n", "refuse"),
    (b"# A\n", b"# A\n", b"# B\n", "refuse"),
    (b"# A\r\n", b"# A\n", b"# A\r\n", "refuse"),
])
def test_ac6_snapshot_uses_original_bytes(source_context, member, approved, submitted, current, outcome):
    """Полный снимок сохраняет различие переносов у каждого входного объекта.

    Группа: долгоживущий
    Ловит мутацию: нормализация CRLF перед SHA-256 принимает изменённый
    снимок; проверка лишь первого файла пропускает изменение помощника.
    Источник ссылок уже прочитан вызывающим: evaluate получает исходные
    байты. Фактический выбор источника проверяется отдельным опытом AC-6.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    path = "docs/acceptance_tests/test_ac.py"
    helper = "docs/acceptance_tests/_helper.py"
    context["files"][helper] = list(b"VALUE = 1\n")
    original_spec = bytes(context["approved_spec"])
    original_files = {k: bytes(v) for k, v in context["files"].items()}
    submitted_files = dict(original_files)
    if member == "spec":
        context["approved_spec"] = list(original_spec + approved)
        context["current_spec"] = list(original_spec + current)
        submitted_spec = original_spec + submitted
    else:
        target = path if member == "test" else helper
        context["files"][target] = list(original_files[target] + current)
        submitted_files[target] = original_files[target] + submitted
        submitted_spec = original_spec
    delivery = json.loads(context["submission"])
    delivery["spec_sha256"] = hashlib.sha256(submitted_spec).hexdigest()
    delivery["files"] = {k: hashlib.sha256(v).hexdigest() for k, v in submitted_files.items()}
    context["submission"] = json.dumps(delivery, ensure_ascii=False)
    # Факт описывает текущие байты; отказ идентичности не маскируется
    # устаревшим свидетельством или потерянным помощником в его реестре.
    fact = context["verified_evidence"][0]
    fact["basis_sha256"] = hashlib.sha256(bytes(context["approved_spec"])).hexdigest()
    fact["spec_sha256"] = hashlib.sha256(bytes(context["current_spec"])).hexdigest()
    fact["submission_sha256"] = hashlib.sha256(context["submission"].encode()).hexdigest()
    fact["files"] = {k: hashlib.sha256(bytes(v)).hexdigest() for k, v in context["files"].items()}
    before = copy.deepcopy(context)
    verdict = test_submission.evaluate(context)
    assert context == before
    assert verdict["outcome"] == outcome
    if outcome == "ready":
        assert verdict["issues"] == []
    else:
        assert any(i["code"] == ("identity" if member == "spec" else "files")
                   for i in verdict["issues"])
        assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])


@pytest.mark.parametrize("defect, expected, scenario", [
    ("none", "ready", None),
    ("missing-command", "refuse", "channel-command"),
    ("missing-trace", "refuse", "channel-trace"),
    ("no-command-fact", "refuse", "channel-command"),
    ("no-trace-fact", "refuse", "channel-trace"),
    ("wrong-passes", "refuse", "channel-command"),
    ("no-ordinary-path", "refuse", "channel-command"),
    ("setup-phase", "refuse", "channel-command"),
    ("before-begin", "refuse", "channel-command"),
    ("foreign-node", "refuse", "channel-command"),
    ("uncollected", "refuse", "channel-command"),
    ("missing-file", "refuse", None),
    ("whitespace-node", "refuse", "channel-command"),
])
def test_ac4_independent_effects_share_a_carrier(source_context, defect, expected, scenario):
    """Один носитель подтверждает команду и трассировку двумя независимыми фактами.

    Группа: долгоживущий
    Ловит мутацию: наличие source-факта для того же AC заменяет командный
    эффект; прошедший контроль wrong принимается по одному confirmed=True.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    fact = copy.deepcopy(context["verified_evidence"][0])

    def sha(value):
        return hashlib.sha256(bytes(value)).hexdigest()

    command_obligation = {
        "id": "channel-command", "ac": 1, "kind": "command",
        "effect": {"adapter": "command-result",
                   "input": {"operation": "read-state", "task": "sample"},
                   "expected": {"rc": 0, "value": "ready"}},
        "allowed_evidence": ["pytest"],
    }
    channel_trace = {
        "id": "channel-trace", "ac": 1, "kind": "rule",
        "effect": {"adapter": "source-trace",
                   "input": {"path": "docs/acceptance_tests/test_channel.py",
                             "name": "test_ac1_state", "parameters": [], "ac": 1},
                   "expected": {"covered": [1], "markers": []}},
        "allowed_evidence": ["source"],
    }
    channel_items = [command_obligation, channel_trace]
    command_spec = ("---\ntask: " + context["task"] + "\ntype: spec\n"
                    "author_role: analyst\nstatus: ready\nschema_version: 5\n"
                    "budget_usd: 25\nzones: sample.txt\n---\n"
                    "# SPEC: channel-complete\n\n## Контекст\n"
                    "Ожидаемые зелёные AC: 1\n\n## Требования\n"
                    "1. Прочитать состояние sample и проверить точную трассировку носителя.\n"
                    "\n## Критерии приёмки\n"
                    "AC-1. read-state(sample) возвращает rc=0,value=ready; "
                    "носитель test_ac1_state точно покрывает AC-1.\n"
                    "\n## Зелёный с рождения\nAC-1 — учебная команда работает на базе.\n"
                    "\n## Не входит\nИзменение продуктовой команды.\n"
                    "\n## Обязательства проверок\n```json\n"
                    + json.dumps({"version": 1, "items": channel_items})
                    + "\n```\n").encode()
    command_path = "docs/acceptance_tests/test_channel.py"
    adapter_path = "docs/acceptance_tests/_channel.py"
    command_source = ('"""Группа: разовый\n'
                      'Зелёный с рождения: учебная команда читает готовый временный стенд.\n"""\n'
                      "from _channel import read_state\n"
                      "def test_ac1_state():\n"
                      "    result = read_state('sample')\n"
                      "    assert result == {'rc': 0, 'value': 'ready'}\n").encode()
    adapter_source = b"import os, signal, subprocess, sys\nfrom pathlib import Path\ndef read_state(task):\n    script = Path(__file__).with_name('_read_state.py')\n    proc = subprocess.Popen([sys.executable, str(script), task],\n                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,\n                            text=True, start_new_session=True)\n    try:\n        out, _ = proc.communicate(timeout=5)\n    except BaseException:\n        try:\n            os.killpg(proc.pid, signal.SIGKILL)\n        except ProcessLookupError:\n            pass\n        proc.communicate()\n        raise\n    return {'rc': proc.returncode, 'value': out}\n"
    read_state_source = ("import sys\nfrom pathlib import Path\n"
                         "print(Path(__file__).with_name(sys.argv[1] + '.txt').read_text(), end='')\n").encode()
    command_files = {command_path: list(command_source),
                     adapter_path: list(adapter_source),
                     "docs/acceptance_tests/_read_state.py": list(read_state_source),
                     "docs/acceptance_tests/sample.txt": list(b"ready")}
    command_hashes = {key: sha(value) for key, value in command_files.items()}
    node = "test_channel.py::test_ac1_state"
    command_submission = {
        "task": context["task"], "protocol": 1, "status": "ready",
        "spec_sha256": sha(command_spec), "files": command_hashes,
        "evidence": [{"obligation": "channel-command", "kind": "command",
                      "type": "pytest", "path": command_path, "nodeid": node},
                     {"obligation": "channel-trace", "kind": "rule", "type": "source",
                      "path": command_path,
                      "selector": {"name": "test_ac1_state", "parameters": []}}],
    }
    command_raw = json.dumps(command_submission)
    def events(value, outcome):
        return [
            {"event": "begin", "nodeid": node},
            {"event": "call", "nodeid": node, "phase": "call",
             "adapter": "command-result",
             "input": {"operation": "read-state", "task": "sample"}},
            {"event": "observed", "nodeid": node,
             "result": {"rc": 0, "value": value}},
            {"event": "assertion", "nodeid": node,
             "address": "test_channel.py:7", "expected": {"rc": 0, "value": "ready"},
             "actual": {"rc": 0, "value": value}, "outcome": outcome},
            {"event": "end", "nodeid": node},
            {"event": "outcome", "nodeid": node, "outcome": outcome},
        ]
    command_fact = {
        "task": context["task"], "generation": "new-1",
        "basis_sha256": sha(command_spec), "spec_sha256": sha(command_spec),
        "submission_sha256": sha(command_raw.encode()), "files": command_hashes,
        "profile": "artel", "verifier_version": "1",
        "obligation": "channel-command", "kind": "command", "type": "pytest",
        "path": command_path, "nodeid": node,
        "effect": command_obligation["effect"], "confirmed": True,
        "observations": {"ordinary_path_verified": True,
                         "positive": events("ready", "passed"),
                         "negative": events("wrong", "failed")},
    }
    trace_fact = copy.deepcopy(fact)
    trace_fact.update({
        "basis_sha256": sha(command_spec), "spec_sha256": sha(command_spec),
        "submission_sha256": sha(command_raw.encode()), "files": command_hashes,
        "obligation": "channel-trace", "path": command_path,
        "selector": {"name": "test_ac1_state", "parameters": []},
        "effect": channel_trace["effect"],
    })
    command_context = copy.deepcopy(context)
    command_context.update({
        "approved_spec": list(command_spec), "current_spec": list(command_spec),
        "obligations": channel_items, "submission": command_raw,
        "files": command_files, "collected": [node],
        "verified_evidence": [command_fact, trace_fact],
    })
    delivery = json.loads(command_context["submission"])
    if defect in ("missing-command", "missing-trace"):
        delivery["evidence"] = [e for e in delivery["evidence"] if e["obligation"] != scenario]
    elif defect in ("no-command-fact", "no-trace-fact"):
        command_context["verified_evidence"] = [f for f in command_context["verified_evidence"]
                                               if f["obligation"] != scenario]
    elif defect == "wrong-passes":
        command_fact["observations"]["negative"] = events("wrong", "passed")
    elif defect == "no-ordinary-path":
        command_fact["observations"]["ordinary_path_verified"] = False
    elif defect == "setup-phase":
        command_fact["observations"]["positive"][1]["phase"] = "setup"
    elif defect == "before-begin":
        positive = command_fact["observations"]["positive"]
        positive[0], positive[1] = positive[1], positive[0]
    elif defect == "foreign-node":
        for event in command_fact["observations"]["negative"]:
            event["nodeid"] = "test_channel.py::test_ac1_other"
    elif defect == "uncollected":
        command_context["collected"] = ["test_channel.py::test_ac1_state[first]"]
    elif defect == "missing-file":
        del command_context["files"][command_path]
    elif defect == "whitespace-node":
        delivery["evidence"][0]["nodeid"] = " "
    command_context["submission"] = json.dumps(delivery)
    for verified in command_context["verified_evidence"]:
        verified["submission_sha256"] = sha(command_context["submission"].encode())
    before = copy.deepcopy(command_context)
    verdict = test_submission.evaluate(command_context)
    assert command_context == before
    assert verdict["outcome"] == expected
    if expected == "ready":
        assert verdict["issues"] == []
    else:
        assert verdict["issues"]
        assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])
        if scenario is not None:
            assert any(i["ac"] == 1 and i["scenario"] == scenario for i in verdict["issues"])


@pytest.mark.parametrize("defect", [
    "none", "document", "deadline", "owner", "approval", "marker", "number",
    "no-approved", "false-approved", "no-permission",
    "missing-document", "wrong-document", "missing-deadline", "wrong-deadline",
    "missing-owner", "wrong-owner",
])
def test_ac4_deferred_document_has_a_real_address(source_context, defect):
    """Ручной факт AC-2 допускается по исходной пометке, без исполнения.

    Группа: долгоживущий
    Ловит мутацию: deferred_document принимается по одному имени вида,
    несмотря на потерю адреса, срока, владельца или исходной пометки.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    path = "docs/acceptance_tests/test_ac.py"
    document = path + "#AC-2"
    # Исходный носитель ANSWER-4, включая единственную ручную пометку.
    source = '''"""Красен до реализации: фикстура покрывает оба критерия SPEC_V2
песочницы — тест и manual-пометка, до появления реализации кода задачи.
Группа: разовый"""
import unittest


class AcceptanceTest(unittest.TestCase):
    def test_ac1_first_criterion(self):
        self.assertTrue(True)


# AC-2: manual — Оператор проверяет глазами на приёмке
'''
    if defect == "marker":
        source = source.replace("# AC-2: manual — Оператор проверяет глазами на приёмке", "")
    elif defect == "number":
        source = source.replace("# AC-2:", "# AC-12:")
    fields = {"document": document, "deadline": "acceptance", "owner": "Оператор"}
    obligation = {
        "id": "document-two", "ac": 2, "kind": "document",
        "effect": {"adapter": "deferred-location", "input": dict(fields),
                   "expected": dict(fields)},
        "allowed_evidence": [] if defect in ("approval", "no-permission") else ["deferred_document"],
    }
    spec = ("## Критерии приёмки\nAC-2. Документный факт на приёмке.\n"
            "## Обязательства проверок\n```json\n"
            + json.dumps({"version": 1, "items": [obligation]}, ensure_ascii=False)
            + "\n```\n").encode()
    files = {path: list(source.encode())}
    hashes = {path: hashlib.sha256(source.encode()).hexdigest()}
    evidence = {"obligation": "document-two", "kind": "document", "type": "deferred_document",
                "path": path, **fields}
    if defect in fields:
        del evidence[defect]
    delivery = {"task": context["task"], "protocol": 1, "status": "ready",
                "spec_sha256": hashlib.sha256(spec).hexdigest(), "files": hashes,
                "evidence": [evidence]}
    raw = json.dumps(delivery, ensure_ascii=False)
    fact = {
        "task": context["task"], "generation": context["generation"],
        "basis_sha256": hashlib.sha256(spec).hexdigest(),
        "spec_sha256": hashlib.sha256(spec).hexdigest(),
        "submission_sha256": hashlib.sha256(raw.encode()).hexdigest(),
        "files": hashes, "profile": context["profile"],
        "verifier_version": context["verifier_version"],
        "obligation": "document-two", "kind": "document", "type": "deferred_document",
        "path": path, **fields, "effect": obligation["effect"], "confirmed": True,
        "observations": {"present": defect != "marker", "ac": 12 if defect == "number" else 2,
                         **fields, "approved": defect != "approval"},
    }
    if defect == "no-approved":
        del fact["observations"]["approved"]
    elif defect == "false-approved":
        fact["observations"]["approved"] = False
    elif defect.startswith("missing-"):
        del fact["observations"][defect.removeprefix("missing-")]
    elif defect.startswith("wrong-"):
        field = defect.removeprefix("wrong-")
        fact["observations"][field] = {
            "document": path + "#AC-12", "deadline": "review", "owner": "Автор",
        }[field]
    context.update({"ac": [2], "approved_spec": list(spec), "current_spec": list(spec),
                    "obligations": [obligation], "files": files, "submission": raw,
                    "collected": [], "verified_evidence": [fact]})
    before = copy.deepcopy(context)
    verdict = test_submission.evaluate(context)
    assert context == before
    if defect == "none":
        assert verdict == {"outcome": "ready", "issues": []}
    else:
        assert verdict["outcome"] == "refuse"
        assert any(i["ac"] == 2 and i["scenario"] == "document-two" for i in verdict["issues"])
        assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])


@pytest.mark.parametrize("defect", [
    "none", "wrong-first", "wrong-second", "missing-first", "missing-second",
])
def test_ac4_two_command_results_need_independent_controls(source_context, defect):
    """Два результата одного узла требуют отдельных чувствительных сравнений.

    Группа: долгоживущий
    Ловит мутацию: успешное первое сравнение засчитывается за оба эффекта;
    пропускающий wrong второй контроль ошибочно допускает ready.
    Модель фактов не заменяет действительный опыт двух вызовов AC-4.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    path = "docs/acceptance_tests/test_channel.py"
    node = "test_channel.py::test_ac1_two_results"
    source = ('"""Группа: разовый\n'
              'Зелёный с рождения: учебные команды читают временные файлы.\n"""\n'
              'from _channel import read_state\n'
              'def test_ac1_two_results():\n'
              "    first = read_state('sample')\n"
              "    assert first == {'rc': 0, 'value': 'ready'}\n"
              "    second = read_state('sample_second')\n"
              "    assert second == {'rc': 0, 'value': 'ready_second'}\n").encode()
    adapter = b"import os, signal, subprocess, sys\nfrom pathlib import Path\ndef read_state(task):\n    script = Path(__file__).with_name('_read_state.py')\n    proc = subprocess.Popen([sys.executable, str(script), task],\n                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,\n                            text=True, start_new_session=True)\n    try:\n        out, _ = proc.communicate(timeout=5)\n    except BaseException:\n        try:\n            os.killpg(proc.pid, signal.SIGKILL)\n        except ProcessLookupError:\n            pass\n        proc.communicate()\n        raise\n    return {'rc': proc.returncode, 'value': out}\n"
    reader = ("import sys\nfrom pathlib import Path\n"
              "print(Path(__file__).with_name(sys.argv[1] + '.txt').read_text(), end='')\n").encode()
    files = {path: list(source), "docs/acceptance_tests/_channel.py": list(adapter),
             "docs/acceptance_tests/_read_state.py": list(reader),
             "docs/acceptance_tests/sample.txt": list(b"ready"),
             "docs/acceptance_tests/sample_second.txt": list(b"ready_second")}
    items = []
    evidence = []
    # Фиксированные два входа SPEC: независимый второй результат того же узла.
    for name, task, value in [("first", "sample", "ready"),
                              ("second", "sample_second", "ready_second")]:
        items.append({"id": name + "-command", "ac": 1, "kind": "command",
                      "effect": {"adapter": "command-result",
                                 "input": {"operation": "read-state", "task": task},
                                 "expected": {"rc": 0, "value": value}},
                      "allowed_evidence": ["pytest"]})
        evidence.append({"obligation": name + "-command", "kind": "command",
                         "type": "pytest", "path": path, "nodeid": node})
    if defect.startswith("missing-"):
        evidence = [e for e in evidence
                    if e["obligation"] != defect.removeprefix("missing-") + "-command"]
    spec = ("## Критерии приёмки\nAC-1. Два независимых результата учебной команды.\n"
            "## Обязательства проверок\n```json\n"
            + json.dumps({"version": 1, "items": items}) + "\n```\n").encode()
    hashes = {key: hashlib.sha256(bytes(value)).hexdigest() for key, value in files.items()}
    spec_hash = hashlib.sha256(spec).hexdigest()
    raw = json.dumps({"task": context["task"], "protocol": 1, "status": "ready",
                      "spec_sha256": spec_hash, "files": hashes, "evidence": evidence})

    def events(changed):
        result = [{"event": "begin", "nodeid": node}]
        outcome = "passed"
        for index, item in enumerate(items):
            expected = item["effect"]["expected"]
            actual = dict(expected)
            if changed == item["id"]:
                actual["value"] = "wrong"
            broken = defect == "wrong-" + item["id"].removesuffix("-command")
            comparison = "passed" if actual == expected or broken else "failed"
            result.extend([
                {"event": "call", "nodeid": node, "phase": "call",
                 "adapter": "command-result", "input": item["effect"]["input"]},
                {"event": "observed", "nodeid": node, "result": actual},
                {"event": "assertion", "nodeid": node,
                 "address": "test_channel.py:" + str(7 + 2 * index),
                 "expected": expected, "actual": actual, "outcome": comparison},
            ])
            if comparison == "failed":
                outcome = "failed"
                break
        result.extend([{"event": "end", "nodeid": node},
                       {"event": "outcome", "nodeid": node, "outcome": outcome}])
        return result

    facts = []
    for item in items:
        facts.append({"task": context["task"], "generation": context["generation"],
                      "basis_sha256": spec_hash, "spec_sha256": spec_hash,
                      "submission_sha256": hashlib.sha256(raw.encode()).hexdigest(),
                      "files": hashes, "profile": context["profile"],
                      "verifier_version": context["verifier_version"],
                      "obligation": item["id"], "kind": "command", "type": "pytest",
                      "path": path, "nodeid": node, "effect": item["effect"],
                      "confirmed": True,
                      "observations": {"ordinary_path_verified": True,
                                       "positive": events(None),
                                       "negative": events(item["id"])}})
    context.update({"approved_spec": list(spec), "current_spec": list(spec),
                    "obligations": items, "files": files, "submission": raw,
                    "collected": [node], "verified_evidence": facts})
    before = copy.deepcopy(context)
    verdict = test_submission.evaluate(context)
    assert context == before
    if defect == "none":
        assert verdict == {"outcome": "ready", "issues": []}
    else:
        selected = defect.split("-", 1)[1] + "-command"
        assert verdict["outcome"] == "refuse"
        assert any(i["code"] == "evidence" and i["ac"] == 1 and i["scenario"] == selected
                   for i in verdict["issues"])
        assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])


@pytest.mark.parametrize("defect", [
    "none", "added", "removed", "omitted-helper", "duplicate-path", "foreign-spec",
])
def test_ac5_file_inventory_and_spec_identity(source_context, defect):
    """Полный реестр включает помощник и принадлежит согласованному SPEC.

    Группа: долгоживущий
    Ловит мутацию: сравнение только перечисленных автором файлов пропускает
    добавленный файл и забытый помощник; JSON-дубликат пути теряется при разборе.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    helper = "docs/acceptance_tests/_helper.py"
    extra = "docs/acceptance_tests/_extra.py"
    context["files"][helper] = list(b"VALUE = 1\n")
    delivery = json.loads(context["submission"])
    delivery["files"] = {key: hashlib.sha256(bytes(value)).hexdigest()
                         for key, value in context["files"].items()}
    if defect == "added":
        context["files"][extra] = list(b"SECOND = 2\n")
    elif defect == "removed":
        del context["files"][helper]
    elif defect == "omitted-helper":
        del delivery["files"][helper]
    elif defect == "foreign-spec":
        delivery["spec_sha256"] = hashlib.sha256(
            bytes(context["approved_spec"]) + b"<!-- another spec -->\n").hexdigest()
    raw = json.dumps(delivery, ensure_ascii=False)
    if defect == "duplicate-path":
        entry = json.dumps(helper) + ": " + json.dumps(delivery["files"][helper])
        raw = raw.replace(entry, entry + ", " + entry)
    context["submission"] = raw
    fact = context["verified_evidence"][0]
    # Факт актуален: дефект принадлежит сдаче, не устаревшему наблюдению.
    fact["submission_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
    fact["files"] = {key: hashlib.sha256(bytes(value)).hexdigest()
                     for key, value in context["files"].items()}
    before = copy.deepcopy(context)
    verdict = test_submission.evaluate(context)
    assert context == before
    if defect == "none":
        assert verdict == {"outcome": "ready", "issues": []}
    else:
        assert verdict["outcome"] == "refuse"
        assert verdict["issues"]
        assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])
        if defect == "foreign-spec":
            assert any(i["code"] == "identity" for i in verdict["issues"])
        elif defect != "duplicate-path":
            assert any(i["code"] == "files" for i in verdict["issues"])


@pytest.mark.parametrize("defect", [
    "none", "added", "removed", "omitted-helper", "duplicate-path", "foreign-spec",
])
def test_ac6_file_inventory_and_spec_identity(source_context, defect):
    """Полный реестр включает помощник и принадлежит согласованному SPEC.

    Группа: долгоживущий
    Ловит мутацию: сравнение только перечисленных автором файлов пропускает
    добавленный файл и забытый помощник; JSON-дубликат пути теряется при разборе.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    helper = "docs/acceptance_tests/_helper.py"
    extra = "docs/acceptance_tests/_extra.py"
    context["files"][helper] = list(b"VALUE = 1\n")
    delivery = json.loads(context["submission"])
    delivery["files"] = {key: hashlib.sha256(bytes(value)).hexdigest()
                         for key, value in context["files"].items()}
    if defect == "added":
        context["files"][extra] = list(b"SECOND = 2\n")
    elif defect == "removed":
        del context["files"][helper]
    elif defect == "omitted-helper":
        del delivery["files"][helper]
    elif defect == "foreign-spec":
        delivery["spec_sha256"] = hashlib.sha256(
            bytes(context["approved_spec"]) + b"<!-- another spec -->\n").hexdigest()
    raw = json.dumps(delivery, ensure_ascii=False)
    if defect == "duplicate-path":
        entry = json.dumps(helper) + ": " + json.dumps(delivery["files"][helper])
        raw = raw.replace(entry, entry + ", " + entry)
    context["submission"] = raw
    fact = context["verified_evidence"][0]
    # Факт актуален: дефект принадлежит сдаче, не устаревшему наблюдению.
    fact["submission_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
    fact["files"] = {key: hashlib.sha256(bytes(value)).hexdigest()
                     for key, value in context["files"].items()}
    before = copy.deepcopy(context)
    verdict = test_submission.evaluate(context)
    assert context == before
    if defect == "none":
        assert verdict == {"outcome": "ready", "issues": []}
    else:
        assert verdict["outcome"] == "refuse"
        assert verdict["issues"]
        assert all(i["reason"].strip() and i["action"].strip() for i in verdict["issues"])
        if defect == "foreign-spec":
            assert any(i["code"] == "identity" for i in verdict["issues"])
        elif defect != "duplicate-path":
            assert any(i["code"] == "files" for i in verdict["issues"])


@pytest.mark.parametrize("defect", [
    "valid", "bool-protocol", "float-protocol", "string-protocol",
    "null-status", "list-files", "object-evidence", "extra-field",
    "nan-protocol", "infinite-protocol", "duplicate-task",
    "duplicate-evidence-kind", "duplicate-selector-name", "duplicate-evidence",
])
def test_ac3_submission_schema_rejects_ambiguous_json(source_context, defect):
    """Полные факты не исправляют неверную схему авторского JSON.

    Группа: долгоживущий
    Ловит мутацию: bool принимается как версия 1 либо JSON-дубликат
    внутри evidence теряется при разборе, и некорректная сдача получает ready.
    """
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    context = copy.deepcopy(source_context)
    delivery = json.loads(context["submission"])
    if defect == "bool-protocol":
        delivery["protocol"] = True
    elif defect == "float-protocol":
        delivery["protocol"] = 1.0
    elif defect == "string-protocol":
        delivery["protocol"] = "1"
    elif defect == "null-status":
        delivery["status"] = None
    elif defect == "list-files":
        delivery["files"] = list(delivery["files"].items())
    elif defect == "object-evidence":
        delivery["evidence"] = delivery["evidence"][0]
    elif defect == "extra-field":
        delivery["valid"] = True
    elif defect == "duplicate-evidence":
        delivery["evidence"].append(copy.deepcopy(delivery["evidence"][0]))
    raw = json.dumps(delivery, ensure_ascii=False)
    if defect == "nan-protocol":
        raw = raw.replace('"protocol": 1', '"protocol": NaN')
    elif defect == "infinite-protocol":
        raw = raw.replace('"protocol": 1', '"protocol": Infinity')
    elif defect == "duplicate-task":
        pair = '"task": ' + json.dumps(delivery["task"])
        raw = raw.replace(pair, pair + ", " + pair)
    elif defect == "duplicate-evidence-kind":
        raw = raw.replace('"kind": "rule"', '"kind": "rule", "kind": "rule"')
    elif defect == "duplicate-selector-name":
        pair = '"name": "test_ac1_sample"'
        raw = raw.replace(pair, pair + ", " + pair)
    context["submission"] = raw
    # Свидетельство связано с точными новыми байтами: проверяется схема,
    # а не отказ из-за старой суммы авторского документа.
    context["verified_evidence"][0]["submission_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
    before = copy.deepcopy(context)
    verdict = test_submission.evaluate(context)
    assert context == before
    if defect == "valid":
        assert verdict == {"outcome": "ready", "issues": []}
    else:
        assert verdict["outcome"] == "refuse"
        assert verdict["issues"]
        assert all(issue["reason"].strip() and issue["action"].strip()
                   for issue in verdict["issues"])


@pytest.mark.parametrize("delivery", ["ready-missing-command", "draft-complete"])
def test_ac7_refusal_preserves_draft(delivery):
    """Неполная сдача останавливает настоящий переход с сохранением исходного комплекта.

    Группа: долгоживущий
    Ловит мутацию: advance принимает draft или неполный ready и меняет строку/лок/PR.
    Проверяется связка команда — FSM — БД — настоящие ссылки Git.
    """
    import re
    from unittest.mock import patch
    from orchestrator import config, fsm, github_adapter, runner, store
    from tests.sandbox import ARTEL_TEST_PROFILE
    from tests.test_acceptance_tests_flow import LockTest

    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission
    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    def channel(task):
        def sha(value):
            return hashlib.sha256(bytes(value)).hexdigest()
        command_obligation = {
            "id": "channel-command", "ac": 1, "kind": "command",
            "effect": {"adapter": "command-result",
                       "input": {"operation": "read-state", "task": "sample"},
                       "expected": {"rc": 0, "value": "ready"}},
            "allowed_evidence": ["pytest"],
        }
        channel_trace = {
            "id": "channel-trace", "ac": 1, "kind": "rule",
            "effect": {"adapter": "source-trace",
                       "input": {"path": "docs/acceptance_tests/test_channel.py",
                                 "name": "test_ac1_state", "parameters": [], "ac": 1},
                       "expected": {"covered": [1], "markers": []}},
            "allowed_evidence": ["source"],
        }
        channel_items = [command_obligation, channel_trace]
        command_spec = ("---\ntask: " + task + "\ntype: spec\n"
                        "author_role: analyst\nstatus: ready\nschema_version: 5\n"
                        "budget_usd: 25\nzones: sample.txt\n---\n"
                        "# SPEC: channel-complete\n\n## Контекст\n"
                        "Ожидаемые зелёные AC: 1\n\n## Требования\n"
                        "1. Прочитать состояние sample и проверить точную трассировку носителя.\n"
                        "\n## Критерии приёмки\n"
                        "AC-1. read-state(sample) возвращает rc=0,value=ready; "
                        "носитель test_ac1_state точно покрывает AC-1.\n"
                        "\n## Зелёный с рождения\nAC-1 — учебная команда работает на базе.\n"
                        "\n## Не входит\nИзменение продуктовой команды.\n"
                        "\n## Обязательства проверок\n```json\n"
                        + json.dumps({"version": 1, "items": channel_items})
                        + "\n```\n").encode()
        command_path = "docs/acceptance_tests/test_channel.py"
        adapter_path = "docs/acceptance_tests/_channel.py"
        command_source = ('"""Группа: разовый\n'
                          'Зелёный с рождения: учебная команда читает готовый временный стенд.\n"""\n'
                          "from _channel import read_state\n"
                          "def test_ac1_state():\n"
                          "    result = read_state('sample')\n"
                          "    assert result == {'rc': 0, 'value': 'ready'}\n").encode()
        adapter_source = b"import os, signal, subprocess, sys\nfrom pathlib import Path\ndef read_state(task):\n    script = Path(__file__).with_name('_read_state.py')\n    proc = subprocess.Popen([sys.executable, str(script), task],\n                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,\n                            text=True, start_new_session=True)\n    try:\n        out, _ = proc.communicate(timeout=5)\n    except BaseException:\n        try:\n            os.killpg(proc.pid, signal.SIGKILL)\n        except ProcessLookupError:\n            pass\n        proc.communicate()\n        raise\n    return {'rc': proc.returncode, 'value': out}\n"
        read_state_source = ("import sys\nfrom pathlib import Path\n"
                             "print(Path(__file__).with_name(sys.argv[1] + '.txt').read_text(), end='')\n").encode()
        command_files = {command_path: list(command_source),
                         adapter_path: list(adapter_source),
                         "docs/acceptance_tests/_read_state.py": list(read_state_source),
                         "docs/acceptance_tests/sample.txt": list(b"ready")}
        command_hashes = {key: sha(value) for key, value in command_files.items()}
        node = case.tdir.relative_to(case.root).as_posix() + "/acceptance_tests/test_channel.py::test_ac1_state"
        command_submission = {
            "task": task, "protocol": 1, "status": "ready",
            "spec_sha256": sha(command_spec), "files": command_hashes,
            "evidence": [{"obligation": "channel-command", "kind": "command",
                          "type": "pytest", "path": command_path, "nodeid": node},
                         {"obligation": "channel-trace", "kind": "rule", "type": "source",
                          "path": command_path,
                          "selector": {"name": "test_ac1_state", "parameters": []}}],
        }
        return command_spec, {k.removeprefix("docs/"): bytes(v) for k, v in command_files.items()}, command_submission

    components = re.search(r"(?m)^    components:\n(?:^      .*\n|^ *#.*\n)+", config.TARGETS.read_text())[0]
    case = LockTest("runTest")
    try:
        case.setUp()
        config.TARGETS.write_text(config.TARGETS.read_text().replace(ARTEL_TEST_PROFILE, components))
        spec, files, submission = channel(case.TASK)
        case.on_artifact_branch()
        (case.tdir / "SPEC.md").write_bytes(spec)
        case.commit_task_dir("исходный согласуемый SPEC")
        assert runner.step_role(case.row()) is None, "для входа Оператора без ТЗ аудит неприменим"
        first = case.capture(fsm.cmd_advance, case.TASK)
        assert case.state() == "spec_gate", first
        second = case.capture(fsm.cmd_approve, case.TASK, case.head())
        assert case.state() == "tests_writing", second
        if delivery == "ready-missing-command":
            submission["evidence"] = submission["evidence"][1:]
        elif delivery == "draft-complete":
            submission["status"] = "draft"
        case.on_artifact_branch()
        for rel, content in files.items():
            destination = case.tdir / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        (case.tdir / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
        case.commit_task_dir("сдача вложенной планки")
        before = dict(case.row())
        docs_head = case.head()
        code_head = case.git("rev-parse", case.code_branch).strip()
        evaluations = []
        evaluate = test_submission.evaluate
        def observed(context):
            snapshot = copy.deepcopy(context)
            result = evaluate(context)
            evaluations.append((snapshot, copy.deepcopy(result)))
            return result
        effects = []
        def hosting(conn, task_id, row):
            effects.append((dict(row), copy.deepcopy(evaluations)))
        with patch.object(test_submission, "evaluate", side_effect=observed), patch.object(
                github_adapter, "ensure_draft_mr", side_effect=hosting):
            output = case.capture(fsm.cmd_advance, case.TASK)
        assert evaluations, output
        contexts = [item for item in evaluations if item[0]["task"] == case.TASK
                    and item[0]["mode"] == "transition"]
        assert contexts, evaluations
        context, verdict = contexts[-1]
        assert verdict == evaluate(context)
        assert verdict["outcome"] == "refuse"
        assert dict(case.row()) == before
        assert case.head() == docs_head
        assert case.git("rev-parse", case.code_branch).strip() == code_head
        assert not effects
        assert case.row()["tests_locked_sha"] is None
        journal = "\n".join(str(dict(row)) for row in store.task_steps(store.db(), case.TASK))
        for issue in verdict["issues"]:
            for field in ("reason", "action"):
                assert issue[field] in output
                assert issue[field] in journal
            if issue["scenario"] is not None:
                assert issue["scenario"] in output
                assert issue["scenario"] in journal
        if delivery == "ready-missing-command":
            assert any(i["scenario"] == "channel-command" and i["ac"] == 1
                       for i in verdict["issues"])
        else:
            assert any(i["code"] == "status" for i in verdict["issues"])
        case.on_artifact_branch()
        for rel, data in files.items():
            assert (case.tdir / rel).read_bytes() == data
        assert json.loads((case.tdir / "TEST-SUBMISSION.json").read_text()) == submission
    finally:
        case.doCleanups()


def test_ac8_ready_locks_verified_snapshot():
    """Полная сдача связывает проверку с единственной фиксацией и открытием PR.

    Группа: долгоживущий
    Ловит мутацию: advance фиксирует иной снимок либо открывает PR до подтверждённого ready.
    Проверяется связка команда — FSM — БД — настоящие ссылки Git.
    """
    import re
    from unittest.mock import patch
    from orchestrator import config, fsm, github_adapter, runner, store
    from tests.sandbox import ARTEL_TEST_PROFILE
    from tests.test_acceptance_tests_flow import LockTest

    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission
    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    delivery = "channel-complete"  # полный вход с двумя независимыми эффектами.
    def channel(task):
        def sha(value):
            return hashlib.sha256(bytes(value)).hexdigest()
        command_obligation = {
            "id": "channel-command", "ac": 1, "kind": "command",
            "effect": {"adapter": "command-result",
                       "input": {"operation": "read-state", "task": "sample"},
                       "expected": {"rc": 0, "value": "ready"}},
            "allowed_evidence": ["pytest"],
        }
        channel_trace = {
            "id": "channel-trace", "ac": 1, "kind": "rule",
            "effect": {"adapter": "source-trace",
                       "input": {"path": "docs/acceptance_tests/test_channel.py",
                                 "name": "test_ac1_state", "parameters": [], "ac": 1},
                       "expected": {"covered": [1], "markers": []}},
            "allowed_evidence": ["source"],
        }
        channel_items = [command_obligation, channel_trace]
        command_spec = ("---\ntask: " + task + "\ntype: spec\n"
                        "author_role: analyst\nstatus: ready\nschema_version: 5\n"
                        "budget_usd: 25\nzones: sample.txt\n---\n"
                        "# SPEC: channel-complete\n\n## Контекст\n"
                        "Ожидаемые зелёные AC: 1\n\n## Требования\n"
                        "1. Прочитать состояние sample и проверить точную трассировку носителя.\n"
                        "\n## Критерии приёмки\n"
                        "AC-1. read-state(sample) возвращает rc=0,value=ready; "
                        "носитель test_ac1_state точно покрывает AC-1.\n"
                        "\n## Зелёный с рождения\nAC-1 — учебная команда работает на базе.\n"
                        "\n## Не входит\nИзменение продуктовой команды.\n"
                        "\n## Обязательства проверок\n```json\n"
                        + json.dumps({"version": 1, "items": channel_items})
                        + "\n```\n").encode()
        command_path = "docs/acceptance_tests/test_channel.py"
        adapter_path = "docs/acceptance_tests/_channel.py"
        command_source = ('"""Группа: разовый\n'
                          'Зелёный с рождения: учебная команда читает готовый временный стенд.\n"""\n'
                          "from _channel import read_state\n"
                          "def test_ac1_state():\n"
                          "    result = read_state('sample')\n"
                          "    assert result == {'rc': 0, 'value': 'ready'}\n").encode()
        adapter_source = b"import os, signal, subprocess, sys\nfrom pathlib import Path\ndef read_state(task):\n    script = Path(__file__).with_name('_read_state.py')\n    proc = subprocess.Popen([sys.executable, str(script), task],\n                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,\n                            text=True, start_new_session=True)\n    try:\n        out, _ = proc.communicate(timeout=5)\n    except BaseException:\n        try:\n            os.killpg(proc.pid, signal.SIGKILL)\n        except ProcessLookupError:\n            pass\n        proc.communicate()\n        raise\n    return {'rc': proc.returncode, 'value': out}\n"
        read_state_source = ("import sys\nfrom pathlib import Path\n"
                             "print(Path(__file__).with_name(sys.argv[1] + '.txt').read_text(), end='')\n").encode()
        command_files = {command_path: list(command_source),
                         adapter_path: list(adapter_source),
                         "docs/acceptance_tests/_read_state.py": list(read_state_source),
                         "docs/acceptance_tests/sample.txt": list(b"ready")}
        command_hashes = {key: sha(value) for key, value in command_files.items()}
        node = case.tdir.relative_to(case.root).as_posix() + "/acceptance_tests/test_channel.py::test_ac1_state"
        command_submission = {
            "task": task, "protocol": 1, "status": "ready",
            "spec_sha256": sha(command_spec), "files": command_hashes,
            "evidence": [{"obligation": "channel-command", "kind": "command",
                          "type": "pytest", "path": command_path, "nodeid": node},
                         {"obligation": "channel-trace", "kind": "rule", "type": "source",
                          "path": command_path,
                          "selector": {"name": "test_ac1_state", "parameters": []}}],
        }
        return command_spec, {k.removeprefix("docs/"): bytes(v) for k, v in command_files.items()}, command_submission

    components = re.search(r"(?m)^    components:\n(?:^      .*\n|^ *#.*\n)+", config.TARGETS.read_text())[0]
    case = LockTest("runTest")
    try:
        case.setUp()
        config.TARGETS.write_text(config.TARGETS.read_text().replace(ARTEL_TEST_PROFILE, components))
        spec, files, submission = channel(case.TASK)
        case.on_artifact_branch()
        (case.tdir / "SPEC.md").write_bytes(spec)
        case.commit_task_dir("исходный согласуемый SPEC")
        assert runner.step_role(case.row()) is None, "для входа Оператора без ТЗ аудит неприменим"
        first = case.capture(fsm.cmd_advance, case.TASK)
        assert case.state() == "spec_gate", first
        second = case.capture(fsm.cmd_approve, case.TASK, case.head())
        assert case.state() == "tests_writing", second
        if delivery == "ready-missing-command":
            submission["evidence"] = submission["evidence"][1:]
        elif delivery == "draft-complete":
            submission["status"] = "draft"
        case.on_artifact_branch()
        for rel, content in files.items():
            destination = case.tdir / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        (case.tdir / "TEST-SUBMISSION.json").write_text(json.dumps(submission))
        case.commit_task_dir("сдача вложенной планки")
        before = dict(case.row())
        docs_head = case.head()
        code_head = case.git("rev-parse", case.code_branch).strip()
        evaluations = []
        evaluate = test_submission.evaluate
        def observed(context):
            snapshot = copy.deepcopy(context)
            result = evaluate(context)
            evaluations.append((snapshot, copy.deepcopy(result)))
            return result
        effects = []
        def hosting(conn, task_id, row):
            effects.append((dict(row), copy.deepcopy(evaluations)))
        with patch.object(test_submission, "evaluate", side_effect=observed), patch.object(
                github_adapter, "ensure_draft_mr", side_effect=hosting):
            output = case.capture(fsm.cmd_advance, case.TASK)
        assert evaluations, output
        contexts = [item for item in evaluations if item[0]["task"] == case.TASK
                    and item[0]["mode"] == "transition"]
        assert contexts, evaluations
        context, verdict = contexts[-1]
        assert verdict == evaluate(context)
        assert verdict == {"outcome": "ready", "issues": []}
        assert case.state() == "in_dev", output
        locked = case.row()["tests_locked_sha"]
        assert locked
        prefix = case.tdir.relative_to(case.root).as_posix()
        for rel, data in files.items():
            assert case.git("show", f"{locked}:{prefix}/{rel}").encode() == data
        assert case.git("show", f"{locked}:{prefix}/SPEC.md").encode() == spec
        assert json.loads(case.git("show", f"{locked}:{prefix}/TEST-SUBMISSION.json")) == submission
        assert len(effects) == 1
        assert effects[0][0]["tests_locked_sha"] == locked
        assert any(item[1]["outcome"] == "ready" for item in effects[0][1])
        case.on_artifact_branch()
        for rel, data in files.items():
            assert (case.tdir / rel).read_bytes() == data
    finally:
        case.doCleanups()


@pytest.mark.parametrize("kind, defect", [
    ("rule", "complete"), ("rule", "only-rule"), ("rule", "draft-only-rule"),
    ("rule", "missing"), ("rule", "other-fact"), ("rule", "lost-selector"),
    ("command", "missing"), ("migration", "missing"), ("fault", "missing"), ("race", "missing"),
    ("command", "other-fact"), ("migration", "other-fact"), ("fault", "other-fact"),
    ("race", "other-fact"),
    ("command", "no-parameter"), ("migration", "no-parameter"), ("fault", "no-parameter"),
    ("race", "no-parameter"),
    ("command", "wrong-parameter"), ("migration", "wrong-parameter"),
    ("fault", "wrong-parameter"), ("race", "wrong-parameter"),
    ("command", "absent-file"), ("migration", "absent-file"), ("fault", "absent-file"),
    ("race", "absent-file"),
    ("command", "promise"), ("migration", "promise"), ("fault", "promise"), ("race", "promise"),
    ("migration", "blank"), ("fault", "blank"), ("race", "blank"),
    ("command", "small"), ("migration", "small"), ("fault", "small"), ("race", "small"),
    ("migration", "lost-generation"), ("migration", "lost-old-row"),
    ("migration", "second-migration-change"), ("migration", "rows-reordered"),
    ("migration", "duplicate-row"), ("migration", "broken-chain"),
    ("fault", "no-injection"), ("fault", "wrong-recovery"), ("fault", "missing-injection"),
    ("race", "double-effect"), ("race", "no-sequential"), ("race", "no-outside-barrier"),
    ("race", "sequential"), ("race", "outside-barrier"), ("race", "missing-end"),
    ("race", "mixed-experiment"), ("race", "seq-gap"), ("race", "wrong-actual"),
    ("race", "bool-count"), ("race", "no-observed"), ("race", "no-end"),
    ("race", "setup-error"), ("race", "import-error"), ("race", "timeout"),
    ("race", "skipped"), ("race", "xfail"),
])
def test_ac4_five_independent_obligations(source_context, kind, defect):
    """Для одного AC проверяются пять различных эффектов и точные параметры узлов.

    Группа: долгоживущий
    Красен до реализации: отсутствует evaluate для проверки фактов сдачи.
    Ловит мутацию: достаточно одного факта AC либо confirmed без проверки
    наблюдений. Неполная сдача должна отказать с адресом каждой потери.
    """
    # Модель границы evaluate. Вложенные исходники обозначают адреса
    # сравнений наблюдателя. Реальные вызовы и сбор проверяются отдельно.
    def sha(data):
        return hashlib.sha256(bytes(data)).hexdigest()

    def row(name, state, protocol, lock, tree):
        return dict(id=name, state=state, protocol=protocol, lock=lock, tree=tree)

    old = [row("old-writing", "tests_writing", None, None, [65]),
           row("old-dev", "in_dev", None, "old-lock", [66]),
           row("old-done", "done", None, "done-lock", [67])]
    operations = ["migrate", "create", "read-before-author", "close", "reopen-new-session",
                  "delete-submission-and-section", "read", "migrate", "close",
                  "reopen-new-session", "read"]
    migration = dict(rows=old, operations=operations, create=[
        dict(id="new", state="spec_writing", has_tests_stage=True),
        dict(id="no-stage", state="spec_writing", has_tests_stage=False)])

    def reopen(control):
        rows = copy.deepcopy(old)
        steps, reads = [], []
        for index, operation in enumerate(operations):
            step = dict(operation=operation, before=copy.deepcopy(rows), success=True)
            if index == 0:
                rows = [dict(r, protocol=0) for r in rows]
            elif index == 1:
                rows.extend(row(r["id"], r["state"], 1, None, []) for r in migration["create"])
            elif index == 4 and control == "lost-generation":
                rows[3]["protocol"] = 0
                step["injection"] = dict(kind=control, row="new", field="protocol", before=1, after=0)
            elif index == 4 and control == "lost-old-row":
                rows.pop(1)
            elif index == 7 and control == "second-migration-change":
                rows[2]["tree"] = [68]
            if operation in ("read-before-author", "read"):
                reads.append(next(r["protocol"] for r in rows if r["id"] == "new"))
            step["after"] = copy.deepcopy(rows)
            steps.append(step)
        result = dict(rows=[r for r in rows if r["id"].startswith("old-")],
                      new_protocol_at_reads=reads, no_stage_new_gate=False,
                      reopen_count=2, migrate_count=2)
        return result, {"steps": steps}

    fault = dict(state="tests_writing", delivery="channel-complete", point="base-outcome",
                 injection="separately-approved-no-green-spec-and-red-marker")

    def rejection(control):
        injected = control != "no-injection"
        locks = int(control == "wrong-recovery")
        first = dict(outcome="refuse", state="tests_writing", transitions=0, locks=locks, prs=0,
                     developer_calls=0, unchanged=["task", "git", "refs", "draft"])
        before = dict(state="tests_writing", source_bytes=dict(spec=[65, 10], test=[65, 10],
                                                              helper=[65, 10]),
                      locks=0, prs=0, developer_calls=0, journal=[])
        step = dict(operation="first", reached=True, injection=fault["injection"] if injected else None,
                    before=before, after=dict(before, locks=locks, journal=["submission-refusal"]),
                    result=first)
        return dict(point_reached=True, injected=injected, first=first,
                    failure_class="unexpected-green"), {"steps": [step]}

    overlap = ["A.begin", "A.barrier", "B.begin", "B.end", "A.release", "A.end"]
    orders = {"sequential": ["A.begin", "A.barrier", "A.release", "A.end", "B.begin", "B.end"],
              "outside-barrier": ["A.begin", "B.begin", "B.end", "A.barrier", "A.release", "A.end"]}
    race = dict(state="tests_writing", source="refs", delivery="channel-complete",
                operations=[dict(id=op, command="advance") for op in ("A", "B")],
                barrier="A-after-read-before-fixation", schedule=overlap)

    def advances(control):
        extra = int(control == "double-effect")
        result = dict(operations=[
            dict(id="A", state="in_dev", new_transitions=1, new_locks=1, new_prs=1, developer_calls=0),
            dict(id="B", state="tests_writing", new_transitions=0, new_locks=extra, new_prs=0,
                 outcome="lease-refusal", developer_calls=0)],
            final=dict(state="in_dev", transitions=1, locks=1 + extra, prs=1,
                       lock_matches_snapshot=True, developer_calls=0))
        schedule = [dict(event=label[2:], op=label[0], seq=n)
                    for n, label in enumerate(orders.get(control, overlap), 1)]
        return result, {"schedule": schedule}

    def read_state(control):
        return {"rc": 0, "value": "wrong" if control else "ready"}, {}

    # Однотипные поля факта пересчитываются после изменения сдачи.
    context = copy.deepcopy(source_context)
    trace = context["obligations"][0]
    trace.update(ac=12, id="check-rule")
    trace["effect"]["input"].update(ac=12, name="test_ac12_sample")
    trace["effect"]["expected"]["covered"] = [12]
    fact = context["verified_evidence"][0]
    fact.update(obligation=trace["id"], effect=trace["effect"])
    fact["selector"]["name"] = "test_ac12_sample"
    fact["observations"]["positive"]["covered"] = [12]
    fact["observations"]["negative"]["missing_selected_ac"] = 12
    path = fact["path"]
    context["files"][path] = list(bytes(context["files"][path]).replace(b"ac1_", b"ac12_"))
    evidence = [{k: fact[k] for k in ("obligation", "kind", "path", "type", "selector")}]
    selected = "check-" + kind

    def add(name, adapter, contract, case, request, observe, controls):
        filename = "test_" + name + ".py"
        path = "docs/acceptance_tests/" + filename
        node = filename + "::test_case[second]"
        expected = observe(None)[0]
        effect = dict(adapter=adapter, input=request, expected=expected)
        if contract:
            effect.update(input=dict(contract=contract, cases=[dict(case=case, request=request)]),
                          expected=dict(cases=[dict(case=case, result=expected)]))
        identifier = "check-" + name
        context["obligations"].append(dict(id=identifier, ac=12, kind=name, effect=effect,
                                           allowed_evidence=["pytest"]))
        entry = dict(obligation=identifier, kind=name, path=path, type="pytest", nodeid=node)
        evidence.append(entry)
        # Макет входа наблюдателя. Зависимость observe задаётся стендом,
        # её результат и адрес конкретного assert находятся в событиях.
        call = f"observe({adapter!r}, {request!r})"
        small = kind == name and defect == "small"
        if small:
            call = repr(expected)
        source = ('"""Группа: разовый\nПроверка AC-12."""\n'
                  'import pytest\n@pytest.mark.parametrize("variant", ["second"])\n'
                  'def test_case(variant, observe):\n'
                  f'    result = {call}\n'
                  f'    assert result == {expected!r}\n')
        context["files"][path] = list(source.encode())
        context["collected"].append(node)

        def experiment(control):
            result, detail = observe(control)
            status = "failed" if control and control not in orders else "passed"
            events = [dict(event="begin"),
                      dict(event="call", adapter=adapter, input=request, phase="call"),
                      dict(event="observed", result=result),
                      dict(event="assertion", address=filename + ":7", expected=expected,
                           actual=result, outcome=status),
                      dict(event="end"), dict(event="outcome", outcome=status)]
            if not contract:
                return [dict(e, nodeid=node) for e in events]
            for seq, event in enumerate(events, 1):
                event.update(seq=seq, experiment=name + "-" + (control or "positive"), nodeid=node)
            sample = dict(case=case, request=request, result=result, events=events, **detail)
            if control:
                sample["control"] = control
            return sample

        observations = dict(ordinary_path_verified=not small, positive=experiment(None))
        if contract:
            observations["negatives"] = [experiment(control) for control in controls]
        else:
            observations["negative"] = experiment("result-change")
        context["verified_evidence"].append(dict(entry, confirmed=True, observations=observations,
                                                 effect=effect))

    add("command", "command-result", None, None, dict(operation="read-state", task="sample"),
        read_state, [])
    add("migration", "reopened-state", "version-persistence", "migrate-reopen-repeat",
        migration, reopen, ["lost-generation", "lost-old-row", "second-migration-change"])
    add("fault", "recovery-state", "independent-gates", "unexpected-green",
        fault, rejection, ["no-injection", "wrong-recovery"])
    add("race", "overlapping-state", "concurrency", "two-advances",
        race, advances, ["sequential", "outside-barrier", "double-effect"])
    items = context["obligations"]
    spec = ("## Критерии приёмки\nAC-12. Пять независимых эффектов.\n"
            "## Обязательства проверок\n```json\n"
            + json.dumps(dict(version=1, items=items)) + "\n```\n").encode()
    context.update(ac=[12], approved_spec=list(spec), current_spec=list(spec))
    hashes = {path: sha(data) for path, data in context["files"].items()}
    delivery = dict(task=context["task"], protocol=1, status="ready",
                    spec_sha256=sha(spec), files=hashes, evidence=evidence)
    # Разорвать все ссылки между ожидаемыми и наблюдаемыми полями.
    context = json.loads(json.dumps(context))
    facts = context["verified_evidence"]
    entry = next(e for e in evidence if e["obligation"] == selected)
    witness = next(f for f in facts if f["obligation"] == selected)
    observations = witness["observations"]
    positive = observations["positive"]
    negatives = observations.get("negatives", [])
    missing = [selected]
    if defect in ("only-rule", "draft-only-rule"):
        missing = sorted(e["obligation"] for e in evidence[1:])
        delivery["evidence"] = evidence[:1]
        if defect == "draft-only-rule":
            delivery["status"] = "draft"
    elif defect == "missing":
        evidence.remove(entry)
    elif defect == "other-fact":
        witness["kind"] = "command" if kind == "rule" else "rule"
    elif defect == "lost-selector":
        entry["selector"]["name"] = "test_ac11_sample"
    elif defect == "wrong-parameter":
        i = context["collected"].index(entry["nodeid"])
        context["collected"][i] = entry["nodeid"].replace("[second]", "[first]")
    elif defect == "no-parameter":
        entry["nodeid"] = entry["nodeid"].split("[")[0]
    elif defect == "absent-file":
        entry["path"] = "docs/acceptance_tests/test_absent.py"
    elif defect == "promise":
        entry["nodeid"] = "test_case()"
    elif defect == "blank":
        entry["nodeid"] = " "
    elif defect in ("lost-generation", "lost-old-row", "second-migration-change",
                    "no-injection", "wrong-recovery", "double-effect"):
        events = next(n["events"] for n in negatives if n["control"] == defect)
        events[3]["outcome"] = events[-1]["outcome"] = "passed"
    elif defect == "rows-reordered":
        positive["steps"][-1]["after"].reverse()
        positive["result"]["rows"].reverse()
        positive["events"][2]["result"]["rows"].reverse()
        positive["events"][3]["actual"]["rows"].reverse()
    elif defect == "duplicate-row":
        positive["steps"][-1]["after"].append(old[0].copy())
        positive["steps"][-1]["after"][-1]["protocol"] = 0
    elif defect == "broken-chain":
        positive["steps"][5]["before"][3]["protocol"] = 0
    elif defect == "missing-injection":
        positive["steps"][0]["injection"] = None
    elif defect in ("no-sequential", "no-outside-barrier"):
        negatives.remove(next(n for n in negatives if n["control"] == defect[3:]))
    elif defect in orders:
        positive["schedule"] = advances(defect)[1]["schedule"]
    elif defect == "missing-end":
        positive["schedule"].pop()
    elif defect == "mixed-experiment":
        positive["events"][2]["experiment"] = negatives[0]["events"][2]["experiment"]
    elif defect == "seq-gap":
        positive["events"][-1]["seq"] += 1
    elif defect == "wrong-actual":
        positive["events"][3]["actual"]["final"]["locks"] = 2
    elif defect == "bool-count":
        positive["events"][2]["result"]["final"]["locks"] = True
    elif defect in ("no-observed", "no-end"):
        positive["events"].pop(2 if defect == "no-observed" else 4)
        for seq, event in enumerate(positive["events"], 1):
            event["seq"] = seq
    elif defect in ("setup-error", "import-error", "timeout", "skipped", "xfail"):
        negatives[-1]["events"][-1]["outcome"] = defect
    else:
        assert defect in ("complete", "small", "rows-reordered")

    raw = json.dumps(delivery)
    context["submission"] = raw
    for observed in facts:
        observed.update(task=context["task"], generation=context["generation"],
                        profile=context["profile"], verifier_version=context["verifier_version"],
                        basis_sha256=sha(spec), spec_sha256=sha(spec),
                        submission_sha256=sha(raw.encode()), files=hashes.copy())
    before = copy.deepcopy(context)
    assert importlib.util.find_spec("orchestrator.test_submission") is not None, "модуля ещё нет"
    from orchestrator import test_submission

    assert hasattr(test_submission, "evaluate"), "функции ещё нет"
    verdict = test_submission.evaluate(context)
    assert context == before
    if defect in ("complete", "rows-reordered"):
        assert verdict == {"outcome": "ready", "issues": []}
    else:
        assert verdict["outcome"] == "refuse"
        issues = verdict["issues"]
        addresses = [(i["code"], i["ac"], i["scenario"]) for i in issues]
        expected = [("evidence", 12, scenario) for scenario in missing]
        if defect == "draft-only-rule":
            expected.insert(0, ("status", None, None))
        assert addresses == expected
        assert all(i["reason"].strip() and i["action"].strip() for i in issues)
