"""Приёмка 01M91M3VG02BM68M0GAKXF13RT: суммарный расход — по задачам всех проектов (AC-3).

Группа: разовый
Зелёный с рождения: `store.total_spent` на коде базы уже суммирует `spent_usd` всех задач без фильтра по проекту, а `spend.charge_step` добавляет стоимость шага — задача это сохраняет (раздел SPEC «Зелёный с рождения»).

Долгоживущим сторожем свойства остаётся правленый класс
`tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest`
(требование 6 SPEC); этот файл — разовая приёмка на той же подготовке.
Песочница — местный класс `_MultitargetInvariantsTmpRootTest`; входы —
литералы, без настоящей базы пульта, записей проектов и сети.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from orchestrator import catalog, config, spend, store  # noqa: E402
from tests.sandbox import capture  # noqa: E402
from tests.test_multitarget_invariants import (  # noqa: E402
    _MultitargetInvariantsTmpRootTest)


@pytest.fixture
def pult():
    """Песочница `_MultitargetInvariantsTmpRootTest` после `setUp()` и `cmd_init`."""
    box = _MultitargetInvariantsTmpRootTest()
    box.setUp()
    try:
        capture(catalog.cmd_init)
        yield box
    finally:
        while box._cleanups:
            function, args, kwargs = box._cleanups.pop()
            function(*args, **kwargs)


def test_ac3_total_spent_sums_tasks_of_two_projects(pult):
    """Задача пульта ($30) и задача проекта `sled` ($50), шаг $2 на `sled`.

    Обе задачи заведены `store.insert_task` (пульта — в проекте
    `config.DEFAULT_TARGET`, вторая — в `sled`); траты выставлены `store.update_task` литералами,
    различными у двух задач. После `spend.charge_step` стоимостью 2.0 на
    задачу `sled` сумма `store.total_spent` — 82.0 (30 + 50 + 2), а не
    траты одной из задач.

    Ловит мутацию: `store.total_spent` считает траты только проекта задачи
    (52.0) либо только проекта по умолчанию (30.0); `spend.charge_step` не
    добавляет шаг к `spent_usd` либо сумма не видит последний шаг (80.0).
    """
    artel_id = "ARTEL-T001"
    store.insert_task(store.db(), artel_id, "Задача пульта", "in_dev",
                      f"task/{artel_id.lower()}", config.DEFAULT_TARGET, 25.0)
    sled_id = pult.second_target("sled", 1)
    store.insert_task(store.db(), sled_id, "Задача sled", "in_dev",
                      f"task/{sled_id.lower()}", "sled", 25.0)
    store.update_task(store.db(), artel_id, spent_usd=30.0)
    store.update_task(store.db(), sled_id, spent_usd=50.0)

    capture(spend.charge_step, store.db(), sled_id, "developer",
            {"usd": 2.0, "tokens": None}, "1/1")

    assert store.total_spent(store.db()) == pytest.approx(82.0)
