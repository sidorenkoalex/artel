"""Состояния решения гейта `scenario_gate` на выходе из `tests_writing` с кодовой веткой (AC-8).

Группа: разовый
Красен до реализации: функции scenario_limit.scenario_gate ещё нет — первое утверждение каждого теста (hasattr) падает провалом проверки.

Стенд — `ModuleSandbox` (настоящий git, `_stand.py`), тот же, что у
сценария AC-6. Ветка AC-6 — новый файл модуля с тремя сценариями
`real_git` (`test_ac1_one`, `test_flow`, `test_ac2_three`) и малой
`test_ac2_small`. Испорченный файл записей проектов проверяется прямым
вызовом гейта: на переходе его раньше останавливает гейт профиля.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from orchestrator import config, store, targets  # noqa: E402
from orchestrator.advance_gates import scenario_limit  # noqa: E402
from _stand import (BAD_FIELD, BROKEN_TARGETS, GOOD_FIELD, MODULE,  # noqa: E402
                    add_field, commit_module, declare, gate_actions,
                    module_stand, rows_after)

AC6_BRANCH = [("test_ac1_one", "real_git"), ("test_flow", "real_git"),
              ("test_ac2_three", "real_git"), ("test_ac2_small", "")]
AC1_DECLARATION = "- AC-1 — связка стенда журнала и диффа"


def exit_rows(box):
    """`advance` выхода из `tests_writing`: (записи журнала после него,
    текст записей и вывода)."""
    before = box.last_step_id()
    out = box.exit_tests_writing()
    return rows_after(box, before), out


@pytest.mark.parametrize("case", ["без объявления", "канарейка", "без поля"])
def test_ac8_unchecked_task_leaves_no_gate_records(case):
    """Ветка AC-6 у задачи без объявления, у канарейки и при записи без поля — ни одного из четырёх действий гейта.

    Сценарий (1): «без объявления» — поле в записи есть, записи
    `DECLARED_ACTION` нет; «канарейка» — поле и объявление есть,
    `is_canary=1`; «без поля» — объявление есть, поля в записи нет. После
    `advance` в журнале и выводе нет `REFUSAL_ACTION`,
    `GIT_REFUSAL_ACTION`, `RECORD_REFUSAL_ACTION`, `COUNTED_ACTION`.

    Ловит мутацию: гейт проверяет задачу без объявления, канарейку либо
    запись без поля — на трёх сценариях при пределе 2 появляется отказ.
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        if case != "без поля":
            add_field(GOOD_FIELD)
        if case != "без объявления":
            declare(box, AC1_DECLARATION)
        if case == "канарейка":
            box.set_row(is_canary=1)
        commit_module(box, AC6_BRANCH)

        rows, out = exit_rows(box)

        for action in gate_actions():
            assert not any(row["action"] == action for row in rows), (
                case, action, out)
            assert action not in out, (case, action, out)


def test_ac8_bad_field_without_declaration_reads_journal_first():
    """Негодное поле записи у задачи без объявления — выход в `in_dev` без записей гейта.

    Сценарий (2): запись артели несёт `scenarios: {fixtures: 5}` (yamlmini
    читает строкой — `record_rules` даёт причину «ожидается
    отображение»), объявления нет, ветка AC-6. `advance` переводит задачу
    в `in_dev`, записей четырёх действий гейта нет.

    Ловит мутацию: запись проекта читается и разбирается `record_rules`
    раньше проверки журнала — задача без объявления получает отказ
    `RECORD_REFUSAL_ACTION`.
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        add_field(BAD_FIELD)
        _rules, reason = scenario_limit.record_rules(
            targets.target(config.DEFAULT_TARGET))
        assert reason and "ожидается отображение" in reason, reason
        commit_module(box, AC6_BRANCH)

        rows, out = exit_rows(box)

        assert box.state() == "in_dev", out
        for action in gate_actions():
            assert not any(row["action"] == action for row in rows), (
                action, out)


@pytest.mark.parametrize("declared", [False, True])
def test_ac8_broken_targets_file_direct_call(declared):
    """Прямой вызов гейта при испорченном файле записей: без объявления — `None`, с объявлением — отказ записи.

    Сценарий (3): `scenario_gate(conn, task_id, t)` на стенде, `t` — строка
    `store.get_task`, файл записей проектов испорчен (`targets.target`
    бросает `TargetsError`). (3а) объявления нет — исход `None` без
    исключения, записей четырёх действий в журнале нет; (3б) объявление
    есть — `GateRefusal` с `RECORD_REFUSAL_ACTION` и непустой деталью,
    записи `COUNTED_ACTION` нет.

    Ловит мутацию: запись проекта читается раньше журнала (исключение
    либо отказ в 3а); `TargetsError` проглочен (в 3б исход `None`).
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        if declared:
            declare(box, AC1_DECLARATION)
        original = config.TARGETS.read_text(encoding="utf-8")
        config.TARGETS.write_text(BROKEN_TARGETS, encoding="utf-8")
        try:
            with pytest.raises(targets.TargetsError):
                targets.target(config.DEFAULT_TARGET)
            before = box.last_step_id()
            conn = store.db()
            result = scenario_limit.scenario_gate(
                conn, box.TASK, store.get_task(conn, box.TASK))
        finally:
            config.TARGETS.write_text(original, encoding="utf-8")

        actions = {row["action"] for row in rows_after(box, before)}
        if not declared:
            assert result is None, result
            assert not actions & set(gate_actions()), actions
        else:
            assert result is not None
            assert result.action == scenario_limit.RECORD_REFUSAL_ACTION
            assert result.detail
            assert scenario_limit.COUNTED_ACTION not in actions, actions


def test_ac8_bad_field_with_declaration_refused_by_record():
    """Объявление есть, поле негодно — отказ `RECORD_REFUSAL_ACTION` с «scenarios».

    Сценарий (4): запись артели несёт `scenarios: {fixtures: 5}`, в
    журнале объявление AC-1, ветка AC-6. `advance` — отказ действием
    `RECORD_REFUSAL_ACTION`, деталь содержит «scenarios».

    Ловит мутацию: причина `gate_setup` не доходит до `gate_refusal`
    (негодное поле читается как отсутствующее — отказа нет либо идёт
    отказ находок).
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        add_field(BAD_FIELD)
        declare(box, AC1_DECLARATION)
        commit_module(box, AC6_BRANCH)

        rows, out = exit_rows(box)

        details = [row["detail"] or "" for row in rows
                   if row["action"] == scenario_limit.RECORD_REFUSAL_ACTION]
        assert details and "scenarios" in details[0], out
        assert box.state() == "tests_writing", out


def test_ac8_git_failure_refused_not_skipped(monkeypatch):
    """`branch_verdict` с непустым `git_failure` — отказ `GIT_REFUSAL_ACTION` с названием, без записи счёта.

    Сценарий (5): объявление и годное поле; `scenario_limit.branch_verdict`
    подменён по строковому пути атрибута исходом с названием
    непрочитанного. `advance` — отказ `GIT_REFUSAL_ACTION`, деталь
    содержит название, записи `COUNTED_ACTION` нет.

    Ловит мутацию: `git_failure` проглочен и гейт молча пропускает (запись
    счёта, выход в `in_dev`).
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    failure = "дифф ветки стенда не прочитан"
    monkeypatch.setattr(
        "orchestrator.advance_gates.scenario_limit.branch_verdict",
        lambda *args, **kwargs: (failure, [], [], 0))
    with module_stand() as box:
        add_field(GOOD_FIELD)
        declare(box, AC1_DECLARATION)
        commit_module(box, AC6_BRANCH)

        rows, out = exit_rows(box)

        details = [row["detail"] or "" for row in rows
                   if row["action"] == scenario_limit.GIT_REFUSAL_ACTION]
        assert details and failure in details[0], out
        assert not any(row["action"] == scenario_limit.COUNTED_ACTION
                       for row in rows), out
        assert box.state() == "tests_writing", out


def test_ac8_one_scenario_counted_by_fsm():
    """Один сценарий с меткой названного критерия и малая функция — прохода и запись счёта «сценариев 1 из 2» от «fsm».

    Сценарий (6): объявление AC-1, годное поле; ветка — `test_ac1_one(real_git)`
    и `test_ac2_small()`. `advance` — отказов гейта нет, есть запись
    `COUNTED_ACTION` от имени «fsm» с «сценариев 1 из 2».

    Ловит мутацию: запись счёта не пишется при проходе либо пишется не от
    «fsm»; малая функция идёт в счёт («сценариев 2 из 2»).
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        add_field(GOOD_FIELD)
        declare(box, AC1_DECLARATION)
        commit_module(box, [("test_ac1_one", "real_git"),
                            ("test_ac2_small", "")])

        rows, out = exit_rows(box)

        refusals = set(gate_actions()[:3])
        assert not any(row["action"] in refusals for row in rows), out
        counted = [row for row in rows
                   if row["action"] == scenario_limit.COUNTED_ACTION]
        assert len(counted) == 1, out
        assert counted[0]["actor"] == "fsm"
        assert "сценариев 1 из 2" in (counted[0]["detail"] or "")


DECLARATION_3 = ("- AC-1 — связка стенда один\n- AC-2 — связка стенда два\n"
                 "- Предел сценариев: 3 — три сценария нужны стенду")


@pytest.mark.parametrize("names, refused", [
    (["test_ac1_a", "test_ac1_b", "test_ac2_a"], False),
    (["test_ac1_a", "test_ac1_b", "test_ac2_a", "test_ac2_b"], True)])
def test_ac8_limit_taken_from_declaration(names, refused):
    """Предел — из строки «Предел сценариев: 3» объявления: три сценария проходят, четыре — отказ «при пределе 3».

    Сценарий (7): объявление AC-1, AC-2 и «Предел сценариев: 3 —
    <обоснование>», годное поле; ветка — сценарии с метками AC-1/AC-2
    (`real_git`). Три — отказа нет, задача в `in_dev`, запись
    `COUNTED_ACTION` от «fsm» с «при пределе 3»; четыре (отдельный стенд)
    — отказ `REFUSAL_ACTION`, деталь «сценариев 4 при пределе 3», строка
    подсказки «дальше:» — «не больше 3». При `DEFAULT_LIMIT` три сценария
    дали бы отказ «при пределе 2».

    Ловит мутацию: предел взят `DEFAULT_LIMIT`, а не из объявления (три
    сценария получают отказ, подсказка «не больше 2»).
    """
    assert hasattr(scenario_limit, "scenario_gate"), "функции ещё нет"
    with module_stand() as box:
        add_field(GOOD_FIELD)
        declare(box, DECLARATION_3)
        commit_module(box, [(name, "real_git") for name in names])

        rows, out = exit_rows(box)

        if not refused:
            assert box.state() == "in_dev", out
            assert not any(row["action"] == scenario_limit.REFUSAL_ACTION
                           for row in rows), out
            counted = [row for row in rows
                       if row["action"] == scenario_limit.COUNTED_ACTION]
            assert counted and counted[0]["actor"] == "fsm", out
            assert "при пределе 3" in (counted[0]["detail"] or ""), out
            return
        assert box.state() == "tests_writing", out
        details = [row["detail"] or "" for row in rows
                   if row["action"] == scenario_limit.REFUSAL_ACTION]
        assert details and "сценариев 4 при пределе 3" in details[0], out
        hints = [line for line in out.splitlines() if "дальше:" in line]
        assert any("не больше 3" in line for line in hints), out
        assert MODULE in details[0]
