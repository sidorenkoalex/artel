"""Сохранённые A2, предварительные проверки и операторские остановки.

Группа: разовый
Зелёный с рождения: A2 уже имеет приоритет, прежние ручные отказы и auto действуют без новой check.
"""
import contextlib
import io
import json
import signal
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _stand import ACTIONS, Stand, document
from orchestrator import (artel, artifact_branch, auto, config, fsm, pause,
                          plan_route, runner, store)
from orchestrator.advance_gates import refusal_classes, spec_audit


@pytest.mark.parametrize("action", [
    "переход отклонён: зелёные AC SPEC — решение Оператора",
    "spec-audit отклонён",
    "approve возврата в аудит отклонён",
    "approve отклонён",
])
def test_ac14_operator_actions(action):
    """Каждый ручной отказ остаётся операторским даже без реализации D2.

    Ловит мутацию: одно действие таблицы получает платный повтор роли.
    """
    assert refusal_classes.refusal_class(action) == "чинит Оператор"


@pytest.mark.parametrize("action", [
    "переход отклонён: зелёные AC SPEC — оформление",
    "переход отклонён: зелёные AC SPEC — решение Оператора",
    "spec-audit отклонён",
    "approve возврата в аудит отклонён",
    "approve отклонён",
])
def test_ac14_not_unfinished_role(action):
    """Пять действий таблицы не продлевают роль как незавершённую.

    Ловит мутацию: отказ добавлен в подкласс, обходящий ограниченный повтор.
    """
    assert action not in refusal_classes.ROLE_NOT_FINISHED_REFUSAL_ACTIONS


@pytest.mark.parametrize("source", ["disk", "ref"])
@pytest.mark.parametrize("stage", [
    "analyst_submit", "operator_submit", "manual_audit", "audit_return", "spec_approve",
])
@pytest.mark.parametrize("defect,code", [
    ("protected", "protected_direct"), ("empty", "empty_zones"),
    ("profile", "profile_unavailable"), ("source", "spec_unavailable"),
])
def test_ac14_a2_precedes_d2(real_git, monkeypatch, source, stage, defect, code):
    """Два дефекта вместе дают единственное прежнее событие A2 на пяти входах.

    Ловит мутацию: D2 исполняется раньше A2, записывается второй отказ
    или недоступный выбранный источник подменяется допустимой копией.
    """
    zones = "skills/forbidden.md" if defect == "protected" else "" if defect == "empty" else "app/core.py"
    text = document("green_syntax", zones=zones)
    stand = Stand(real_git, monkeypatch)
    stand.prepare(source, stage, text)
    if defect == "profile":
        # Только доступность профиля на границе A2; само решение настоящее.
        monkeypatch.setattr(fsm, "_spec_zone_profile", lambda *a, **k: None)
    if defect == "source":
        if source == "ref":
            stand.put_ref({}, remove=["SPEC.md"])
        else:
            stand.disk.joinpath("SPEC.md").unlink()
        store.record_fixation(stand.conn, stand.id)
        stand.sha = artifact_branch.ref_head(stand.id)
    before, count = stand.snapshot(), len(stand.rows())
    _, output = stand.invoke()
    assert stand.snapshot() == before, output
    rows = stand.rows()[count:]
    assert len(rows) == 1, rows
    detail = json.loads(rows[0]["detail"])
    assert detail["reason_code"] == code
    assert detail["stage"] == stage
    assert detail["version"] == 1
    assert not detail["reason_code"].startswith("green_")
    expected_class = "чинит роль" if stage == "analyst_submit" and defect in ("protected", "empty") else "чинит Оператор"
    assert refusal_classes.refusal_class(rows[0]["action"]) == expected_class


@pytest.mark.parametrize("kind", ["operator", "unavailable"])
def test_ac14_auto_stops_on_new_operator_event(real_git, monkeypatch, kind):
    """Auto читает новое событие текущего advance и не вызывает роль.

    Операторский D2 задаётся записью в подменённом advance; потеря SPEC
    проходит настоящий A2. Ловит мутацию: старое событие принято за новое
    либо операторский отказ ведёт к вызову/списанию аналитика.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare("ref", "analyst_submit", document("green_mismatch"))
    calls = []
    if kind == "operator":
        def advance(tid, **kwargs):
            calls.append(tid)
            store.journal(stand.conn, tid, "fsm", ACTIONS["operator_submit"][1],
                          json.dumps({"version": 1, "stage": "operator_submit",
                                      "reason_code": "green_mismatch",
                                      "spec_sha": "a" * 64, "explanation": "исправьте список"}))
            return False
        monkeypatch.setattr(fsm, "cmd_advance", advance)
    else:
        stand.put_ref({}, remove=["SPEC.md"])
        store.record_fixation(stand.conn, stand.id)
    count, spent = len(stand.rows()), stand.row()["spent_usd"]
    old_signal = signal.getsignal(signal.SIGTERM)
    try:
        auto.cmd_auto(stand.id)
    finally:
        signal.signal(signal.SIGTERM, old_signal)
    rows = stand.rows()[count:]
    assert stand.row()["state"] == "spec_writing"
    assert stand.row()["spent_usd"] == spent
    assert not any(r["action"] == "agent run finished" for r in rows)
    refusals = [r for r in rows if "отклонён" in r["action"]]
    assert len(refusals) == 1, rows
    assert refusal_classes.refusal_class(refusals[0]["action"]) == "чинит Оператор"
    assert any(r["action"] == "auto остановлен" and refusals[0]["action"] in r["detail"] for r in rows), rows
    if kind == "operator":
        assert calls == [stand.id]
    else:
        assert json.loads(refusals[0]["detail"])["reason_code"] == "spec_unavailable"


def test_ac14_first_document_waits(real_git, monkeypatch):
    """До первого документа без фиксации advance ждёт, не создавая отказ D2/A2.

    Ловит мутацию: отсутствие первого SPEC ошибочно считается потерей источника.
    """
    stand = Stand(real_git, monkeypatch)
    # Даже пустая ссылка отсутствует: это первый визит до первого документа.
    before, count = stand.snapshot(), len(stand.rows())
    from orchestrator import artifact_source
    monkeypatch.setattr(artifact_source, "resolve", lambda *a: (stand.ref, False))
    stand.stage = "operator_submit"
    _, output = stand.invoke()
    assert stand.snapshot() == before
    assert not stand.rows()[count:]
    assert "ещё не ready" in output


@pytest.mark.parametrize("note", [False, True])
def test_ac14_fixation_before_d2(real_git, monkeypatch, note):
    """Изменённая ссылка без подтверждения новой головы сохраняет прежний отказ.

    Ловит мутацию: D2 маскирует расхождение фиксации либо note обходит его.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare("ref", "spec_approve", document("green_syntax"), new_sha=True)
    before, count = stand.snapshot(), len(stand.rows())
    _, output = stand.invoke(note=note, sha=False)
    assert stand.snapshot() == before, output
    rows = stand.rows()[count:]
    assert rows and all("green_syntax" not in r["detail"] for r in rows)
    assert "sha" in output.lower() or "фиксац" in output.lower(), output
    assert not any(r["action"] == "указание Оператора на гейте SPEC" for r in rows)


def test_ac14_answer_before_return(real_git, monkeypatch):
    """Возврат аудитора без обязательного ANSWER не доходит до ошибочного D2.

    Ловит мутацию: снята проверка baseline либо эскалация очищена до ответа.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare("ref", "audit_return", document("green_syntax"))
    stand.put_ref({}, remove=["ANSWER-1.md"])
    stand.disk.joinpath("ANSWER-1.md").unlink()
    store.record_fixation(stand.conn, stand.id)
    stand.sha = artifact_branch.ref_head(stand.id)
    before, count = stand.snapshot(), len(stand.rows())
    _, output = stand.invoke(sha=False)
    assert stand.snapshot() == before, output
    rows = stand.rows()[count:]
    assert len(rows) == 1 and rows[0]["action"] == "approve отклонён: нет ANSWER", rows


@pytest.mark.parametrize("command", ["approve", "spec-audit"])
def test_ac14_operator_rights_before_d2(real_git, monkeypatch, command):
    """CLI процесса роли не выполняет операторскую команду над ошибочным SPEC.

    Ловит мутацию: операторские права проверяются после исполнения команды.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare("ref", "spec_approve", document("green_syntax"))
    before, count = stand.snapshot(), len(stand.rows())
    monkeypatch.setenv(config.ARTEL_ROLE_ENV, "analyst")
    monkeypatch.setattr(sys, "argv", ["artel.py", command, stand.id])
    with pytest.raises(SystemExit, match="недоступна процессу роли"):
        artel.main()
    assert stand.snapshot() == before
    assert stand.rows()[count:] == []


def test_ac14_resume_same_visit(real_git, monkeypatch):
    """Resume снимает паузу того же аудита даже с ошибочным D2 в текущем тексте.

    Ловит мутацию: resume создаёт новый вход аудита или заново применяет D2.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare("ref", "manual_audit", document("green_syntax"))
    store.update_task(stand.conn, stand.id, state="spec_audit", paused=1)
    spec_audit.record_entry(stand.conn, stand.id, spec_text=stand.text)
    entry = spec_audit.entry(stand.conn, stand.id)
    count = len(stand.rows())
    pause.cmd_resume(stand.id)
    assert stand.row()["state"] == "spec_audit"
    assert not stand.row()["paused"]
    assert spec_audit.entry(stand.conn, stand.id) == entry
    assert not any(r["action"] == spec_audit.ENTRY_ACTION or "отклонён" in r["action"] for r in stand.rows()[count:])


@pytest.mark.parametrize("source", ["disk", "ref"])
def test_ac14_questions_before_submission(real_git, monkeypatch, source):
    """Неотвеченный батч вопросов эскалирует раньше сдачи ошибочного SPEC.

    Ловит мутацию: D2 заслоняет QUESTIONS и оставляет задачу в spec_writing.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare(source, "analyst_submit", document("green_syntax"))
    questions = (f"---\ntask: {stand.id}\ntype: questions\nauthor_role: analyst\n"
                 "status: draft\nschema_version: 2\n---\n# QUESTIONS\n## Вопросы\n"
                 "1. Какой вариант?\n"
                 "   - A) Сохранить.\n"
                 "     - ломается: ничего\n     - ослабляется: ничего\n"
                 "     - цена: один шаг\n     - чьё решение: Оператор\n"
                 "   - B) Изменить.\n"
                 "     - ломается: ничего\n     - ослабляется: ничего\n"
                 "     - цена: два шага\n     - чьё решение: Оператор\n"
                 "   - дефолт: A.\n")
    stand.put_ref({"QUESTIONS.md": questions})
    stand.disk.joinpath("QUESTIONS.md").write_text(questions, encoding="utf-8")
    store.record_fixation(stand.conn, stand.id)
    count = len(stand.rows())
    _, output = stand.invoke()
    assert stand.row()["state"] == "escalated", output
    assert stand.row()["escalated_from"] == "spec_writing"
    assert stand.row()["answer_baseline"] == 0
    assert not any("green_syntax" in r["detail"] or r["action"] == spec_audit.ENTRY_ACTION for r in stand.rows()[count:])


@pytest.mark.parametrize("note", [False, True])
def test_ac14_division_and_note(real_git, monkeypatch, note):
    """Некорректная рамка деления сохраняет отказ; note не запускает деление.

    Ловит мутацию: проверка деления исчезла либо note обходит прежний запрет.
    """
    stand = Stand(real_git, monkeypatch)
    division = ("\n## Деление\n\n### Первая часть\n\nЗоны: app/core.py\n"
                "Порядок: первая, без зависимостей\nРамка: неверно\n\nСделать первую часть.\n"
                "\n### Вторая часть\n\nЗоны: app/core.py\n"
                "Порядок: после части 1\n\nСделать вторую часть.\n")
    # Без note сам D2 допустим: сохраняется именно прежний контроль деления.
    text = document("green_syntax" if note else "good") + division
    stand.prepare("ref", "spec_approve", text)
    before, count = stand.snapshot(), len(stand.rows())
    if note:
        with pytest.raises(SystemExit, match="делени"):
            stand.invoke(note=True)
    else:
        _, output = stand.invoke(sha=False)
        assert "деление" in output.lower(), output
    assert stand.snapshot() == before
    assert not any(r["action"] == "указание Оператора на гейте SPEC" for r in stand.rows()[count:])
