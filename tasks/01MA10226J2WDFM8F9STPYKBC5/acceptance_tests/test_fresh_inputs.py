"""Повторное чтение текста, профиля, источника и приоритет прежних гейтов.

Группа: разовый
Красен до реализации: отсутствует поверхность A2; проверки наличия падают до матрицы входов.
"""
import json
import sys
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import artifact_branch, artifact_source, config, gitcmd, plan_route, store
from orchestrator.advance_gates import spec_audit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _a2 import (STAGES, check_refusal, check_success, connection_pair, decision,
                 invoke, prepare, snapshot, stand)
from _pult import artifact_text


def test_ac12_operator_submission_connection():
    """Без аналитика разрешение ведёт на гейт, отказ не меняет ничего.

    Ловит мутацию: проверяется только аналитический маршрут advance;
    контрольный отказ на операторском SPEC оказывается проигнорирован.
    """
    connection_pair("operator_submit")


@pytest.mark.parametrize("stage", ["analyst_submit", "operator_submit", "manual_audit", "audit_return", "spec_approve"])
@pytest.mark.parametrize("changed", ["text", "profile"])
def test_ac12_allowed_input_is_rechecked_and_repair_unlocks(stage, changed):
    """После разрешённой проверки меняется только текст или только профиль.

    Ловит мутацию: разрешение кешируется по задаче или SHA; новый запрет
    пропускается либо исправление не снимает ранее вычисленный отказ.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    with stand() as s:
        task, text = prepare(s, stage)
        assert decision(s, task, stage, text)["refusal"] is None
        if changed == "text":
            bad = text.replace("zones: app/core.py", "zones: skills/spec-authoring.md")
            s.commit_docs(task, {"SPEC.md": bad}, "запрещённая новая редакция")
            check_refusal(s, task, stage, bad)
            s.commit_docs(task, {"SPEC.md": text}, "исправлены зоны")
        else:
            with mock.patch.object(config, "PROTECTED_PATHS", (*config.PROTECTED_PATHS, "app/core.py")):
                check_refusal(s, task, stage, text)
        check_success(s, task, stage, text)


@pytest.mark.parametrize("stage", ["analyst_submit", "operator_submit", "manual_audit", "audit_return", "spec_approve"])
@pytest.mark.parametrize("foreign", [True, False])
def test_ac12_resolver_selects_one_source_without_fallback(stage, foreign):
    """Диск и ссылка несут противоположные тексты; отказ чтения не меняет источник.

    Ловит мутацию: обвязка всегда берёт ссылку, диск или при сбое чужую копию;
    решение, SHA и None в сохранённом событии расходятся с выбранным текстом.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    with stand() as s:
        task, good = prepare(s, stage)
        bad = good.replace("zones: app/core.py", "zones: skills/spec-authoring.md")
        # Обе копии самостоятельны; resolve задаёт предусмотренную ветку.
        disk = s.root / "tasks" / task / "SPEC.md"
        disk.parent.mkdir(parents=True, exist_ok=True)
        if foreign:
            s.commit_docs(task, {"SPEC.md": bad}, "текст ссылки")
        disk.write_text(good if foreign else bad, encoding="utf-8")
        if not foreign:
            for name in ("TZ.md", "ANSWER-1.md"):
                content = s.ref_text(task, name)
                if content is not None:
                    (disk.parent / name).write_text(content, encoding="utf-8")
        with mock.patch.object(artifact_source, "resolve", return_value=(s.ref(task), foreign)), \
                mock.patch.object(gitcmd, "on_foreign_branch", return_value=foreign):
            # Различие диска и ссылки здесь намеренно, фиксация берётся после него.
            store.record_fixation(store.db(), task)
            check_refusal(s, task, stage, bad)
            if foreign:
                original = artifact_branch.show

                def unread(tid, ref, rel):
                    if tid == task and rel.endswith("/SPEC.md"):
                        return None, "стенд: чтение выбранной ссылки недоступно"
                    return original(tid, ref, rel)

                with mock.patch.object(artifact_branch, "show", side_effect=unread):
                    # Сверка фиксации не является предметом сбоя чтения SPEC.
                    check_refusal(s, task, stage, None)
            else:
                disk.unlink()
                store.record_fixation(store.db(), task)
                check_refusal(s, task, stage, None)


def test_ac12_auto_and_manual_events_keep_same_identity():
    """Один текст в одной задаче проверяется как сдача и как одобрение.

    Ловит мутацию: стадия попадает в хеш или код причины; ручной отказ
    маскируется автоматическим действием, note меняет событие.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    with stand() as s:
        task, text = prepare(s, "analyst_submit", zones="skills/spec-authoring.md")
        automatic = check_refusal(s, task, "analyst_submit", text)
        s.set_state(task, "spec_gate")
        manual = check_refusal(s, task, "spec_approve", text)
        assert automatic["detail"]["spec_sha"] == manual["detail"]["spec_sha"]
        assert automatic["detail"]["reason_code"] == manual["detail"]["reason_code"]
        assert automatic["detail"]["stage"] != manual["detail"]["stage"]
        assert automatic["action"] != manual["action"]
        note = s.scratch / "gate-note.txt"
        note.write_text("Сверить входы и выходы.\n", encoding="utf-8")
        assert check_refusal(s, task, "spec_approve", text, note=str(note)) == manual


@pytest.mark.parametrize("obstacle", ["fail", "answer", "sha"])
def test_ac12_existing_gate_has_priority_then_exposes_a2(obstacle):
    """Два одновременных нарушения: сначала прежний гейт, затем только A2.

    Ловит мутацию: проверка зон заслоняет непринятый fail, ANSWER или SHA.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    stage = "audit_return" if obstacle == "answer" else "spec_approve"
    with stand() as s:
        task, text = prepare(s, stage, zones="skills/spec-authoring.md")
        kwargs = {}
        if obstacle == "fail":
            store.journal(store.db(), task, "fsm", spec_audit.VERDICT_ACTION,
                          "вердикт fail; сигналы: нет")
        elif obstacle == "answer":
            store.update_task(store.db(), task, answer_baseline=1)
        else:
            kwargs["sha"] = "0" * 40
        before = snapshot(s, task)
        count = len(s.steps(task))
        output = invoke(s, task, stage, **kwargs)
        assert snapshot(s, task) == before
        expected_word = {"fail": "fail", "answer": "ANSWER", "sha": "sha"}[obstacle]
        assert expected_word in output, output
        new = [r for r in s.steps(task)[count:]
               if not (r["actor"] == "lease" and r["action"] == "lease взят")]
        assert len(new) == 1
        # Старый отказ не выдаётся за событие нового контракта.
        try:
            data = json.loads(new[0]["detail"])
        except ValueError:
            data = None
        assert not (isinstance(data, dict) and data.get("version") == 1 and data.get("stage") == stage)
        if obstacle == "fail":
            kwargs = {"accept_audit_fail": "Оператор принял замечания для проверки зон"}
        elif obstacle == "answer":
            s.add_answer(task, 2, "Вопрос закрыт.")
        else:
            kwargs = {}
        check_refusal(s, task, stage, text, **kwargs)


def test_ac12_plan_describes_observed_contract_and_common_surface():
    """Факт поставки: PLAN называет наблюдаемые стадии, действия и поля D4.

    Ловит мутацию: PLAN описывает прежнее неструктурированное событие или
    пропускает ручной вход; реально полученное действие/стадия в нём отсутствуют.
    """
    assert hasattr(plan_route, "spec_zone_decision"), "функции ещё нет"
    plan = artifact_text("PLAN.md")
    assert plan, "PLAN с описанием общего места ещё не создан"
    for name in ("spec_zone_decision", "spec_zone_refusal_event", "version", "stage",
                 "reason_code", "spec_sha", "explanation", "D2", "D4"):
        assert name in plan, name
    for stage in STAGES:
        with stand() as s:
            task, text = prepare(s, stage, zones="skills/spec-authoring.md")
            event = check_refusal(s, task, stage, text)
            for value in (stage, event["actor"], event["action"], event["detail"]["reason_code"]):
                assert value in plan, value
    for gate in ("fail", "ANSWER", "SHA"):
        assert gate.lower() in plan.lower(), gate
