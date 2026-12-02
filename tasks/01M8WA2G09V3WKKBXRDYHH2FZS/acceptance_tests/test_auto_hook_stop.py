"""Планка AC-5: остановка цикла `auto` на повторном отказе серверной проверки (`orchestrator/auto.py`).

Группа: разовый
Красен до реализации: функции `artifact_branch.repeated_hook_refusal` и константы `PUSH_REASON_HOOK` в базе нет — первая проверка теста «имя есть» падает провалом утверждения; цикл базы проверку повтора не зовёт.

Тест перенесён в разовую планку решением Оператора (ANSWER-3, вариант 2):
критерий требует, чтобы тест сам получал строку вызовом
`artifact_branch.repeated_hook_refusal`, а долгоживущему файлу импорт
`orchestrator.artifact_branch` запрещён признаком «git-модуль».

Связка «команда `auto` — журнал задачи — алерт»: песочница `light_transition`
(БД и пути во временном каталоге, git подменён), шаг роли и статус CI
подменены заготовками, сон опроса CI — без настоящей паузы.
"""
import pytest

from orchestrator import (artifact_branch, auto, ci, runner, store,
                          zone_lock)
from tests.sandbox import TimeWithSleep

FAILED_ACTION = "push артефактной ветки FAILED"


def journal_hook_refusal(task_id: str, number: int) -> None:
    """Пишет в журнал задачи отказ отправки документов причиной хука."""
    store.journal(store.db(), task_id, "orchestrator", FAILED_ACTION,
                  f"{artifact_branch.PUSH_REASON_HOOK}: Error: commit author "
                  f"does not match the pushing account (№{number}); "
                  f"pre-receive hook declined")


@pytest.mark.parametrize("state, refusals_before", [
    ("in_dev", 2),
    ("verifying", 1),
])
def test_ac5_auto_stops_on_second_hook_refusal(light_transition, monkeypatch,
                                               state, refusals_before):
    """Цикл `auto` останавливается с алертом на втором подряд отказе хука, записанном после старта.

    `in_dev`: в журнале до старта два отказа хука; подменённый шаг роли
    пишет третий и состояние не меняет — цикл делает ровно один шаг и
    останавливается на верху следующей итерации. `verifying`: до старта
    один отказ; подменённый статус CI на первом опросе пишет второй и
    отвечает «проверки идут» — цикл останавливается до повторного опроса.
    Причина остановки несёт «серверной проверкой» и итог
    `repeated_hook_refusal` на журнале задачи с `since` сразу после записи
    старта; вывод называет `artel.py log <id>` и `artel.py auto <id>`;
    открыт алерт `attention` задачи; состояние прежнее.

    Ловит мутацию: проверка повтора не вызвана из цикла (шаг роли
    запускается второй раз / CI опрашивается второй раз — заготовка валит
    тест); `since` не передан (в `in_dev` остановка до первого шага —
    шагов 0); текст отказа не попал в причину записи «auto остановлен»;
    остановка без алерта (нет открытого `attention` задачи); проверка
    стоит после ветки `verifying` или рядом с пределом шагов (в
    `verifying` второй опрос CI); подсказка остановки потеряна или без
    номера задачи (в выводе нет `artel.py log <id>`/`artel.py auto <id>`).
    """
    assert hasattr(artifact_branch, "repeated_hook_refusal"), \
        "repeated_hook_refusal ещё нет"
    assert hasattr(artifact_branch, "PUSH_REASON_HOOK"), \
        "PUSH_REASON_HOOK ещё нет"
    sb = light_transition
    task = sb.TASK
    pauses = []
    monkeypatch.setattr(auto, "time", TimeWithSleep(pauses.append))
    for number in range(refusals_before):
        journal_hook_refusal(task, number)

    role_runs = []

    def fake_run(task_id, session_id=None):
        role_runs.append(task_id)
        assert len(role_runs) == 1, "цикл запустил второй шаг роли"
        conn = store.db()
        role = runner.step_role(store.get_task(conn, task_id))
        journal_hook_refusal(task_id, 10 + len(role_runs))
        store.journal(conn, task_id, role, "agent run finished",
                      "rc=0, заготовка шага")

    ci_polls = []

    def fake_status(branch, repo=None):
        ci_polls.append(branch)
        assert len(ci_polls) == 1, "цикл опросил CI второй раз"
        journal_hook_refusal(task, 20 + len(ci_polls))
        return ci.VERIFYING_RUNNING, "проверки идут"

    monkeypatch.setattr(runner, "cmd_run", fake_run)
    monkeypatch.setattr(ci, "verifying_status", fake_status)
    sb.set_state(state)

    out = sb.capture(auto.cmd_auto, task)

    if state == "verifying":
        assert len(ci_polls) == 1, out
        assert role_runs == [], out
    else:
        assert len(role_runs) == 1, out
    conn = store.db()
    rows = [{"action": r["action"], "detail": r["detail"]}
            for r in store.task_steps(conn, task)]
    stops = [i for i, r in enumerate(rows)
             if r["action"] == zone_lock.AUTO_STOPPED_ACTION]
    starts = [i for i, r in enumerate(rows)
              if r["action"] == zone_lock.AUTO_START_ACTION]
    assert stops, f"записи «auto остановлен» нет: {out}"
    assert starts, "записи старта auto нет"
    last_stop = stops[-1]
    since = starts[-1] + 1
    expected = artifact_branch.repeated_hook_refusal(rows[:last_stop], since)
    assert expected is not None, rows
    stop_detail = rows[last_stop]["detail"]
    assert "серверной проверкой" in stop_detail, stop_detail
    assert expected in stop_detail, stop_detail
    assert f"artel.py log {task}" in out, out
    assert f"artel.py auto {task}" in out, out
    attention = [a for a in store.open_alerts(conn, "attention")
                 if a["target"] == task]
    assert attention, "алерт attention задачи не открыт"
    assert sb.state() == state
