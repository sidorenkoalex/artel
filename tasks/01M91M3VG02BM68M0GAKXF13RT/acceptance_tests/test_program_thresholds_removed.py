"""Приёмка 01M91M3VG02BM68M0GAKXF13RT: пороги расхода программы сняты (AC-1, AC-2).

Группа: разовый
Красен до реализации: на коде базы `runner._account_step` зовёт `budget.check_program_spend`, шаг 2099 → 2101 пишет запись «программа: порог расхода» (AC-1), а `config.PROGRAM_STOP_LOSS_USD` ещё есть (AC-2) — падают утверждения об их отсутствии.

Поведение снимается — после мержа проверять нечего, поэтому оба файла
критериев разовые (ADR-0033, п. 11 и А7а); долгоживущими сторожами
сохраняемого остаются уже существующие тесты `tests/`.

Песочница AC-1 — местный класс `_MultitargetTmpRootTest` из
`tests/test_multitarget.py` (БД, слой ролей и `templates/` во временном
каталоге, `workspace.ensure`/keychain/pre-flight подменены); процесс роли —
`FakeProc` с итогом запуска, собранным `tests.sandbox.event`, git —
`fake_git_config`. Сети, настоящей базы пульта и записей проектов нет.
"""
import sys
from pathlib import Path
from unittest import mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from orchestrator import (alerts, artifact_branch, budget, catalog,  # noqa: E402
                          config, runner, store)
from tests.sandbox import FakeProc, capture, capture_new_task_id, event  # noqa: E402
from tests.test_multitarget import (_MultitargetTmpRootTest,  # noqa: E402
                                    fake_git_config)

THRESHOLD_ACTION = "программа: порог расхода"
THRESHOLD_SOURCE = "budget.program_spend"


@pytest.fixture
def pult():
    """Песочница `_MultitargetTmpRootTest` после `setUp()`, `cmd_init` и задачи.

    Только готовит окружение: задача заведена `catalog.cmd_new`, её id —
    атрибут `TASK` песочницы. Уборка — действия `addCleanup` в обратном
    порядке, как у раннера unittest.
    """
    box = _MultitargetTmpRootTest()
    box.setUp()
    try:
        capture(catalog.cmd_init)
        _, box.TASK = capture_new_task_id(catalog.cmd_new, "Пороги программы")
        yield box
    finally:
        while box._cleanups:
            function, args, kwargs = box._cleanups.pop()
            function(*args, **kwargs)


def result_line(usd: float) -> str:
    """Итог запуска потока stream-json со стоимостью `usd`."""
    return event(type="result", subtype="success", is_error=False,
                 result="готово", total_cost_usd=usd)


def seed_plan_marker(task_id: str) -> None:
    """Маркер PLAN.md в каталоге документов задачи — приём
    `CmdRunCostTest.seed_plan_marker`: шаг developer завершается одной
    попыткой, задача остаётся в `in_dev`."""
    tdir = artifact_branch.docs_dir(task_id, config.DEFAULT_TARGET)
    tdir.mkdir(parents=True, exist_ok=True)
    (tdir / "PLAN.md").write_text("маркер\n", encoding="utf-8")


def run_step(task_id: str, usd: float) -> tuple[str, int]:
    """Шаг роли через `runner.cmd_run` стоимостью `usd`: (вывод, число попыток)."""
    seed_plan_marker(task_id)
    with mock.patch.object(runner.gitcmd, "git", fake_git_config), \
            mock.patch.object(runner, "spawn_agent") as popen:
        popen.side_effect = lambda *a, **k: FakeProc([result_line(usd)])
        out = capture(runner.cmd_run, task_id)
    return out, popen.call_count


def test_ac1_step_run_does_not_check_program_thresholds(pult):
    """Два шага через `runner.cmd_run` на суммах у старых порогов 70 % и 90 %.

    Задача в `in_dev` без потолка (`budget_usd=0`), `spent_usd=2099.0`;
    шаг стоимостью 2.0 доводит сумму до 2101.0. Затем `spent_usd` = 2699.0
    и второй шаг 2.0 (до 2701.0). Каждый шаг — одна попытка. После шагов
    нет записи журнала «программа: порог расхода», нет оповещения с
    источником `budget.program_spend`, вывод не говорит о «расходе
    программы»; сумма после первого шага — ровно 2101.0.

    Ловит мутацию: вызов `budget.check_program_spend` оставлен в
    `runner._account_step` либо перенесён в другое место учёта шага —
    появляется запись журнала порога и оповещение; снят заодно учёт
    стоимости шага — `store.total_spent` после первого шага не 2101.0.
    """
    conn = store.db()
    store.update_task(conn, pult.TASK, state="in_dev", budget_usd=0,
                      spent_usd=2099.0)

    out_first, attempts_first = run_step(pult.TASK, 2.0)
    total_after_first = store.total_spent(store.db())

    store.update_task(store.db(), pult.TASK, spent_usd=2699.0)
    out_second, attempts_second = run_step(pult.TASK, 2.0)

    conn = store.db()
    threshold_steps = [r["detail"] for r in store.task_steps(conn, pult.TASK)
                       if r["action"] == THRESHOLD_ACTION]
    assert threshold_steps == [], (
        f"шаг роли записал события порога программы: {threshold_steps}")
    program_alerts = conn.execute(
        "SELECT message FROM alerts WHERE source=?",
        (THRESHOLD_SOURCE,)).fetchall()
    assert [r["message"] for r in program_alerts] == []
    assert "расхода программы" not in out_first + out_second
    assert attempts_first == 1, "первый шаг — одна попытка"
    assert attempts_second == 1, "второй шаг — одна попытка"
    assert total_after_first == pytest.approx(2101.0)


def test_ac2_removed_names_gone_and_kept_names_present():
    """Состав модулей после задачи: снятое отсутствует, сохраняемое на месте.

    Нет `config.PROGRAM_STOP_LOSS_USD`, `config.PROGRAM_ALERT_RATIOS`,
    `budget.check_program_spend`, `runner._program_cost`; есть
    `budget.reseed_program_spend`, `store.total_spent`,
    `config.PROGRAM_SPEND_RESEED_TASK_ID == "PROGRAM-SPEND-RESEED"` и вид
    `threshold` в `alerts.KINDS`.

    Ловит мутацию: константы порогов, `check_program_spend` или
    `_program_cost` оставлены мёртвым кодом; заодно снят пересев
    (`reseed_program_spend`/`PROGRAM_SPEND_RESEED_TASK_ID`),
    `store.total_spent` или вид оповещения `threshold`.
    """
    assert not hasattr(config, "PROGRAM_STOP_LOSS_USD")
    assert not hasattr(config, "PROGRAM_ALERT_RATIOS")
    assert not hasattr(budget, "check_program_spend")
    assert not hasattr(runner, "_program_cost")
    assert hasattr(budget, "reseed_program_spend")
    assert hasattr(store, "total_spent")
    assert config.PROGRAM_SPEND_RESEED_TASK_ID == "PROGRAM-SPEND-RESEED"
    assert "threshold" in alerts.KINDS
