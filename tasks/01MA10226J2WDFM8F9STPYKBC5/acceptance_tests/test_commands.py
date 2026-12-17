"""Подключение поверхности A2 к настоящим входам FSM.

Группа: разовый
Красен до реализации: поверхность spec_zone_decision отсутствует; проверки наличия дают AssertionError до вызова команды.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _a2 import check_refusal, connection_pair, prepare, stand


@pytest.mark.parametrize("source", ["spec", "operator"])
def test_ac4_advance_connection_and_budget_priority(source):
    """Разрешение, принудительный отказ и восстановление на независимых копиях.

    Ловит мутацию: advance игнорирует поверхность либо перезаписывает потолок
    Оператора; контрольный отказ пропадает или меняется бюджет.
    """
    connection_pair("analyst_submit", source)


def test_ac5_advance_preserves_state_and_journals_once():
    """Защищённая вторая зона и новый бюджет не успевают изменить задачу.

    Ловит мутацию: бюджет или вход записаны раньше отказа; снимок отличается.
    """
    with stand() as s:
        task, text = prepare(s, "analyst_submit", zones="app/core.py, skills/spec-authoring.md")
        check_refusal(s, task, "analyst_submit", text)


def test_ac6_manual_audit_connection_and_new_revision():
    """Повтор после pass использует новую разрешённую редакцию и новый визит.

    Ловит мутацию: ручной аудит не учитывает отказ общей поверхности.
    """
    connection_pair("manual_audit")


def test_ac7_manual_audit_preserves_pass_state():
    """Новый запрещённый SPEC после pass остаётся на гейте со старым бюджетом.

    Ловит мутацию: spec-audit пишет бюджет или визит до проверки зон.
    """
    with stand() as s:
        task, text = prepare(s, "manual_audit", zones="templates/SPEC.md")
        check_refusal(s, task, "manual_audit", text)


def test_ac8_audit_return_connection():
    """Ответ разрешает возврат только при разрешении общей поверхности.

    Ловит мутацию: approve снимает эскалацию независимо от решения A2.
    """
    connection_pair("audit_return")


@pytest.mark.parametrize("missing", [False, True])
def test_ac9_audit_return_preserves_escalation_and_answer(missing):
    """ANSWER есть; отсутствие SPEC и запрещённая зона сохраняют эскалацию.

    Ловит мутацию: отсутствие текста считают старой схемой или очищают
    answer_baseline до отказа; снимок и JSON с None это обнаруживают.
    """
    with stand() as s:
        task, text = prepare(s, "audit_return", zones="tests/test_invariants.py",
                             text_missing=missing)
        check_refusal(s, task, "audit_return", text)


def test_ac10_mixed_form_gate_connection():
    """Приложение в ТЗ при разрешённых прямых зонах проходит штатный гейт.

    Ловит мутацию: любое упоминание защищённого пути запрещает смешанную
    форму либо гейт игнорирует контрольный отказ общей поверхности.
    """
    connection_pair("spec_approve", "operator")


@pytest.mark.parametrize("zones", ["", "app/core.py, skills/spec-authoring.md"])
def test_ac11_gate_refusal_and_note_have_identical_event(zones):
    """После pass и актуальной фиксации note не меняет единственный отказ.

    Ловит мутацию: старый pass разрешает зоны или note записывается до отказа;
    число записей, полный detail и снимок состояния расходятся.
    """
    with stand() as s:
        task, text = prepare(s, "spec_approve", zones=zones)
        s.add_answer(task, 1, "Согласовано продолжение проверки текущей редакции.")
        plain = check_refusal(s, task, "spec_approve", text)
        note = s.scratch / "note.txt"
        note.write_text("Проверить обе разрешённые ветви поведения.\n", encoding="utf-8")
        noted = check_refusal(s, task, "spec_approve", text, note=str(note))
        assert noted == plain
