"""Сохранение допустимых маршрутов пяти входов на автономных документах.

Группа: разовый
Зелёный с рождения: готовые SPEC уже проходят advance, ручной аудит и approve; новая check не требуется тестам.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _stand import Stand, assert_entry, document
from orchestrator import artifact_branch
from orchestrator.advance_gates import spec_audit


@pytest.mark.parametrize("source", ["disk", "ref"])
@pytest.mark.parametrize("stage,repeat,expected", [
    ("analyst_submit", False, "spec_audit"),
    ("analyst_submit", True, "spec_audit"),
    ("operator_submit", False, "spec_gate"),
])
def test_ac11_ready_submission(real_git, monkeypatch, source, stage, repeat, expected):
    """Первичная/повторная сдача аналитика и прямой гейт сохраняют маршрут.

    Ловит мутацию: согласованный список запрещён или прямая сдача
    ошибочно отправляется в аудит; бюджет не применяется до входа.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare(source, stage, document(), repeat=repeat)
    before = len(stand.rows())
    result, output = stand.invoke()
    assert result is False, output
    assert stand.row()["state"] == expected, output
    assert stand.row()["budget_usd"] == 31
    rows = stand.rows()[before:]
    assert not any("отклонён" in r["action"] for r in rows), rows
    if expected == "spec_audit":
        assert_entry(stand, before)
    else:
        assert not any(r["action"] == spec_audit.ENTRY_ACTION for r in rows)


@pytest.mark.parametrize("source", ["disk", "ref"])
def test_ac12_manual_audit_preserves_counter(real_git, monkeypatch, source):
    """Повторный ручной аудит берёт текущий текст, сохраняя возвраты по fail.

    Ловит мутацию: счётчик обнуляется или запись входа содержит sha старой редакции.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare(source, "manual_audit", document(marker="новый текст"), repeat=True, passed=True)
    before = len(stand.rows())
    counter = spec_audit.return_count(stand.conn, stand.id)
    assert counter > 0
    _, output = stand.invoke()
    assert stand.row()["state"] == "spec_audit", output
    assert stand.row()["budget_usd"] == 31
    assert spec_audit.return_count(stand.conn, stand.id) == counter
    assert_entry(stand, before)


@pytest.mark.parametrize("source", ["disk", "ref"])
@pytest.mark.parametrize("stage,kind,schema,skip,expected", [
    ("spec_approve", "good", 5, False, "tests_writing"),
    ("spec_approve", "old", 1, False, "in_dev"),
    ("spec_approve", "old", 5, True, "in_dev"),
    ("audit_return", "good", 5, False, "spec_audit"),
])
def test_ac13_approve_and_return(real_git, monkeypatch, source, stage, kind, schema, skip, expected):
    """Одобрение старой схемы и skip_tests сохраняет путь; ответ возвращает аудитора.

    Ловит мутацию: обязательная строка ломает старые SPEC, skip_tests
    игнорируется или новый вход аудитора получает прежнюю редакцию.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare(source, stage, document(kind, schema=schema, skip=skip), passed=True, new_sha=True)
    before = len(stand.rows())
    _, output = stand.invoke()
    assert stand.row()["state"] == expected, output
    assert stand.row()["fixed_sha"] == artifact_branch.ref_head(stand.id)
    assert not any("отклонён" in r["action"] for r in stand.rows()[before:])
    if stage == "audit_return":
        assert stand.row()["escalated_from"] is None
        assert stand.row()["answer_baseline"] is None
        assert_entry(stand, before)
