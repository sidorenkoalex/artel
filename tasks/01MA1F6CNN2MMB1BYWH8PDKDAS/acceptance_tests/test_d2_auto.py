"""Исправимый отказ аналитика получает ровно одну попытку роли.

Группа: разовый
Красен до реализации: аналитическое действие ещё операторское; настоящие advance не создают D2 и auto продвигает ошибочный SPEC без первой попытки аналитика.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _stand import ACTIONS, Stand, document
from orchestrator.advance_gates import refusal_classes


def test_ac8_analyst_refusal_class():
    """Ошибку оформления при сдаче аналитика чинит роль.

    Ловит мутацию: действие остаётся неизвестным и получает операторский класс.
    """
    assert refusal_classes.refusal_class(
        "переход отклонён: зелёные AC SPEC — оформление") == "чинит роль"


@pytest.mark.parametrize("repair", [True, False])
def test_ac8_one_analyst_attempt(real_git, monkeypatch, repair):
    """Одинаковый первый отказ ведёт к исправлению либо остановке после одного шага.

    Роль подменена, advance настоящий; аудитор вне сценария. Ловит мутацию:
    операторская классификация не даёт первого шага, бесконечный повтор
    вызывает второй шаг, исправление не позволяет пройти в аудит.
    """
    stand = Stand(real_git, monkeypatch)
    stand.prepare("ref", "analyst_submit", document("green_mismatch"))
    before = len(stand.rows())
    spent = stand.row()["spent_usd"]
    output = stand.run_auto(repair)
    assert stand.calls == ["analyst"], output
    rows = stand.rows()[before:]
    refusals = [r for r in rows if r["action"] == ACTIONS["analyst_submit"][1]]
    finished = [r for r in rows if r["actor"] == "analyst" and r["action"] == "agent run finished"]
    assert len(finished) == 1, rows
    assert refusals and refusals[0]["id"] < finished[0]["id"], rows
    for r in refusals:
        assert json.loads(r["detail"])["reason_code"] == "green_mismatch"
    assert stand.row()["spent_usd"] == pytest.approx(spent + 0.01)
    if repair:
        assert stand.row()["state"] == "spec_audit", output
        assert len(refusals) == 1, rows
    else:
        assert stand.row()["state"] == "spec_writing", output
        assert len(refusals) >= 2, rows
        assert refusals[-1]["id"] > finished[0]["id"]
        assert any(r["action"] == "auto остановлен" and ACTIONS["analyst_submit"][1] in r["detail"] for r in rows), rows
