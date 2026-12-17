"""Новые отказы D2: настоящие команды после A2, неизменность БД и git.

Группа: разовый
Красен до реализации: новой check нет; после её добавления команды базы пропускают ошибочный зелёный раздел вместо отказа D2.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _stand import Stand, assert_d2_refusal, decision, document


@pytest.mark.parametrize("source", ["disk", "ref"])
@pytest.mark.parametrize("reason", ["green_range", "green_syntax", "green_mismatch"])
@pytest.mark.parametrize("stage,repeat", [
    ("analyst_submit", False), ("analyst_submit", True), ("operator_submit", False),
])
def test_ac5_advance_refuses_selected_text(real_git, monkeypatch, source, reason, stage, repeat):
    """Advance проверяет выбранную редакцию при первой, повторной и прямой сдаче.

    Другая копия остаётся допустимой. Ловит мутацию: D2 подключён лишь
    к аналитику/первой сдаче или считывает запасную копию; меняется состояние.
    """
    text = document(reason)
    expected = decision(text)
    assert expected["reason_code"] == reason
    stand = Stand(real_git, monkeypatch)
    stand.prepare(source, stage, text, repeat=repeat)
    before, count = stand.snapshot(), len(stand.rows())
    result, output = stand.invoke()
    assert result is False
    assert_d2_refusal(stand, before, count, output, expected)


@pytest.mark.parametrize("source", ["disk", "ref"])
@pytest.mark.parametrize("reason", ["green_range", "green_syntax", "green_mismatch"])
def test_ac6_manual_audit_after_pass(real_git, monkeypatch, source, reason):
    """После pass текущий ошибочный SPEC с иным бюджетом не начинает новый аудит.

    Ловит мутацию: доверие старому pass/фиксации либо применение бюджета
    до сверки; отказ должен совпасть с чистым решением для нового текста.
    """
    text = document(reason, budget=37, zones="app/next.py", marker="редакция после pass")
    expected = decision(text)
    assert expected["reason_code"] == reason
    stand = Stand(real_git, monkeypatch)
    stand.prepare(source, "manual_audit", text, passed=True)
    before, count = stand.snapshot(), len(stand.rows())
    _, output = stand.invoke()
    assert_d2_refusal(stand, before, count, output, expected)


@pytest.mark.parametrize("source", ["disk", "ref"])
@pytest.mark.parametrize("stage", ["spec_approve", "audit_return"])
@pytest.mark.parametrize("new_sha", [False, True])
@pytest.mark.parametrize("reason", ["green_range", "green_syntax", "green_mismatch"])
def test_ac7_approve_refuses_before_effects(real_git, monkeypatch, source, stage, new_sha, reason):
    """Подтверждаемая редакция после pass/эскалации проверяется до эффектов approve.

    При возврате ANSWER уже есть; на гейте сравниваются попытки с note и
    без него. Ловит мутацию: снятие эскалации, легитимация нового SHA,
    запись note или применение зон/бюджета до отказа D2.
    """
    text = document(reason, budget=37, zones="app/next.py", marker="новая подтверждаемая редакция")
    expected = decision(text)
    assert expected["reason_code"] == reason
    stand = Stand(real_git, monkeypatch)
    stand.prepare(source, stage, text, passed=True, new_sha=new_sha)
    before, count = stand.snapshot(), len(stand.rows())
    _, output = stand.invoke()
    assert_d2_refusal(stand, before, count, output, expected)
    if stage == "spec_approve":
        count = len(stand.rows())
        _, with_note = stand.invoke(note=True)
        assert_d2_refusal(stand, before, count, with_note, expected)
        assert with_note == output
        assert not any(r["action"] == "указание Оператора на гейте SPEC" for r in stand.rows())

# AC-10: manual — содержательное соответствие свободного текста PLAN контракту, примерам, реальным исходам и границам D3/D4 требует человеческого вердикта; SPEC не задаёт машинно читаемой формы примеров, а проверка слов/заголовков не проверяет их смысл.
