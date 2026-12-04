"""Тесты `orchestrator/fsm.py`: подключение проверки отметок manual-критериев
(`manual_check.approve_refuses`) первым действием `approve` на приёмке и на
гейте мержа.

Группа: долгоживущий

Красен до реализации: модуля `orchestrator.manual_check` ещё нет — первая
строка каждого теста `assert importlib.util.find_spec(…) is not None`
падает провалом проверки.

Предмет — связка «команда `approve` — обработчик состояния — проверка
отметок — журнал БД»: БД — фикстура `tmp_root` со схемой и задачей проекта
по умолчанию; решение проверки (`manual_check.approve_refusal`,
`manual_check.pending`), сверка фиксации (`fsm.confirm_fixation`) и
следующий шаг обработчика (`pull.evaluate` на приёмке,
`merge_after.merge_gate_refuses` на гейте мержа) подменены через атрибуты
модулей. Сама `manual_check.approve_refuses` — настоящая: подмену общей
песочницы (требование 7 SPEC) тест снимает перезагрузкой модуля и
утверждает это до вызова `approve`.
"""
import importlib
import importlib.util

import pytest

from orchestrator import config, fsm, merge_after, pull, store

TASK = "T001"
BRANCH = "task/t001-zadacha"
REASON = "причина-проверки"


class Reached(Exception):
    """Обработчик дошёл до следующего шага после проверки отметок."""


def load_manual_check():
    """Модуль `orchestrator.manual_check` с настоящими функциями: подмена
    атрибута модуля общей песочницей снимается перезагрузкой модуля."""
    import orchestrator.manual_check as manual_check
    return importlib.reload(manual_check)


def seed_task(state: str):
    conn = store.db()
    store.create_schema(conn)
    store.insert_task(conn, TASK, "Задача", state, BRANCH,
                      config.DEFAULT_TARGET, 25.0)
    return conn


def refusal_rows(conn, prefix: str) -> list:
    return [row for row in store.task_steps(conn, TASK)
            if row["action"] == "approve отклонён"
            and (row["detail"] or "").startswith(prefix)]


def patch_decision(monkeypatch, mc, reason) -> None:
    monkeypatch.setattr(mc, "approve_refusal", lambda conn, task_id, t: reason)
    monkeypatch.setattr(mc, "pending", lambda conn, task_id, t: ([], "", None))
    monkeypatch.setattr(fsm, "confirm_fixation", lambda *args, **kwargs: True)


def test_ac12_acceptance_approve_refused_before_pull_main(tmp_root, monkeypatch,
                                                          capsys):
    """`approve` в `acceptance` при причине проверки отметок отказывает до
    подтяжки main — и без флага, и с `--accept-red`.

    Ловит мутацию: проверка стоит после подтяжки main (`pull.evaluate`
    вызван) или не стоит вовсе; `--accept-red` снимает проверку; отказ без
    записи журнала с причиной; подмена общей песочницы накрыла тест
    задачи, и `approve_refuses` — не настоящая функция.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    assert mc.approve_refuses.__module__ == "orchestrator.manual_check"
    assert mc.approve_refuses.__qualname__ == "approve_refuses"
    conn = seed_task("acceptance")
    patch_decision(monkeypatch, mc, REASON)
    pulls = []

    def no_pull(*args, **kwargs):
        pulls.append(args)
        raise AssertionError("подтяжка main начата при отказе проверки")

    monkeypatch.setattr(pull, "evaluate", no_pull)

    for count, kwargs in enumerate(({}, {"accept_red": "основание"}), start=1):
        fsm.cmd_approve(TASK, **kwargs)
        out = capsys.readouterr().out

        assert store.get_task(conn, TASK)["state"] == "acceptance", kwargs
        assert f"approve отклонён: {REASON}" in out, (kwargs, out)
        assert len([row for row in refusal_rows(conn, REASON)
                    if row["detail"] == REASON]) == count, kwargs
    assert pulls == []


def test_ac12_acceptance_approve_passes_to_pull_main(tmp_root, monkeypatch):
    """`approve` в `acceptance` без причины проверки доходит до подтяжки
    main и не пишет отказа проверки отметок.

    Ловит мутацию: проверка отказывает всегда или пишет запись «approve
    отклонён» о manual-критериях без причины.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    assert mc.approve_refuses.__module__ == "orchestrator.manual_check"
    assert mc.approve_refuses.__qualname__ == "approve_refuses"
    conn = seed_task("acceptance")
    patch_decision(monkeypatch, mc, None)
    pulls = []

    def reach(*args, **kwargs):
        pulls.append(args)
        raise Reached()

    monkeypatch.setattr(pull, "evaluate", reach)

    with pytest.raises(Reached):
        fsm.cmd_approve(TASK)

    assert len(pulls) == 1
    assert refusal_rows(conn, "manual-критери") == []


def test_ac13_merge_gate_approve_refused_with_every_flag(tmp_root, monkeypatch,
                                                         capsys):
    """`approve` на `merge_gate` при причине проверки отметок отказывает до
    зависимостей мержа — без флага и с `--fixes-main`, `--during-canary`,
    `--fresh-suite`.

    Ловит мутацию: проверка только на приёмке (`merge_gate_refuses`
    вызван); флаг гейта мержа снимает проверку; отказ без записи журнала с
    причиной.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    assert mc.approve_refuses.__module__ == "orchestrator.manual_check"
    assert mc.approve_refuses.__qualname__ == "approve_refuses"
    conn = seed_task("merge_gate")
    patch_decision(monkeypatch, mc, REASON)
    gates = []

    def no_gate(*args, **kwargs):
        gates.append(args)
        raise AssertionError("зависимости мержа сверены при отказе проверки")

    monkeypatch.setattr(merge_after, "merge_gate_refuses", no_gate)

    variants = ({}, {"fixes_main": "основание"},
                {"during_canary": "основание"}, {"fresh_suite": True})
    for count, kwargs in enumerate(variants, start=1):
        fsm.cmd_approve(TASK, **kwargs)
        out = capsys.readouterr().out

        assert store.get_task(conn, TASK)["state"] == "merge_gate", kwargs
        assert f"approve отклонён: {REASON}" in out, (kwargs, out)
        assert len([row for row in refusal_rows(conn, REASON)
                    if row["detail"] == REASON]) == count, kwargs
    assert gates == []


def test_ac13_merge_gate_approve_passes_to_merge_dependencies(tmp_root,
                                                              monkeypatch):
    """`approve` на `merge_gate` без причины проверки доходит до сверки
    зависимостей мержа и не пишет отказа проверки отметок.

    Ловит мутацию: проверка гейта мержа отказывает всегда или пишет запись
    «approve отклонён» о manual-критериях без причины.
    """
    assert importlib.util.find_spec("orchestrator.manual_check") is not None, \
        "модуля ещё нет"
    mc = load_manual_check()
    assert mc.approve_refuses.__module__ == "orchestrator.manual_check"
    assert mc.approve_refuses.__qualname__ == "approve_refuses"
    conn = seed_task("merge_gate")
    patch_decision(monkeypatch, mc, None)
    gates = []

    def reach(*args, **kwargs):
        gates.append(args)
        raise Reached()

    monkeypatch.setattr(merge_after, "merge_gate_refuses", reach)

    with pytest.raises(Reached):
        fsm.cmd_approve(TASK)

    assert len(gates) == 1
    assert refusal_rows(conn, "manual-критери") == []
