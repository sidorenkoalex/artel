"""Цикл `auto`: остановка на повторном отказе серверной проверки при
отправке документов задачи (`orchestrator/auto.py`).

Связка «команда `auto` — журнал задачи — алерт»: песочница
`light_transition` (БД и пути во временном каталоге, git подменён), шаг
роли и статус CI подменены заготовками, сон опроса CI — без настоящей
паузы. Отказы отправки пишутся в журнал литералами записи — действием и
началом текста, которые пишет запись исхода отправки.
"""
import pytest

from orchestrator import auto, ci, runner, store, zone_lock
from tests.sandbox import TimeWithSleep

FAILED_ACTION = "push артефактной ветки FAILED"
HOOK_REASON = "отказ серверной проверки"


def hook_refusal_detail(number: int) -> str:
    return (f"{HOOK_REASON}: Error: commit author does not match the pushing "
            f"account (№{number}); pre-receive hook declined — сервер "
            f"отклонил содержимое коммитов")


@pytest.mark.parametrize("state, refusals_before, expected_runs", [
    ("in_dev", 2, 1),
    ("in_dev", 0, 2),
    ("verifying", 1, 0),
])
def test_auto_stops_on_second_hook_refusal(light_transition, monkeypatch,
                                           state, refusals_before,
                                           expected_runs):
    """`auto` останавливается с алертом на втором подряд отказе хука, последний из которых записан после старта.

    `in_dev`, два отказа до старта: подменённый шаг роли пишет третий —
    цикл делает ровно один шаг и останавливается на верху следующей
    итерации. `in_dev`, отказов до старта нет: одного отказа, записанного
    первым шагом, мало — роль получает второй шаг, его отказ останавливает
    цикл. `verifying`, один отказ до старта: подменённый статус CI на
    первом опросе пишет второй и отвечает «проверки идут» — цикл
    останавливается до повторного опроса. Запись «auto остановлен» несёт
    «серверной проверкой» и текст последнего отказа; вывод называет
    `artel.py log <id>` и `artel.py auto <id>`; открыт алерт `attention`
    задачи; состояние прежнее.

    Ловит мутацию: проверка повтора не вызвана из цикла (шаг роли или
    опрос CI сверх ожидаемого — заготовка валит тест); число записей
    журнала на старте не учтено (остановка до первого шага при двух
    отказах до старта); хватает одного отказа (остановка после первого
    шага без отказов до старта); текст отказа не попал в причину
    остановки; остановка без алерта; проверка стоит после ветки
    `verifying` (второй опрос CI); подсказка остановки потеряна или без
    номера задачи.
    """
    sb = light_transition
    task = sb.TASK
    monkeypatch.setattr(auto, "time", TimeWithSleep(lambda _seconds: None))
    for number in range(refusals_before):
        store.journal(store.db(), task, "orchestrator", FAILED_ACTION,
                      hook_refusal_detail(number))
    written = []

    def fake_run(task_id, session_id=None):
        assert len(written) < max(expected_runs, 1), \
            "цикл запустил лишний шаг роли"
        conn = store.db()
        role = runner.step_role(store.get_task(conn, task_id))
        written.append(hook_refusal_detail(10 + len(written)))
        store.journal(conn, task_id, "orchestrator", FAILED_ACTION,
                      written[-1])
        store.journal(conn, task_id, role, "agent run finished",
                      "rc=0, заготовка шага")

    def fake_status(branch, repo=None):
        assert not written, "цикл опросил CI второй раз"
        written.append(hook_refusal_detail(20))
        store.journal(store.db(), task, "orchestrator", FAILED_ACTION,
                      written[-1])
        return ci.VERIFYING_RUNNING, "проверки идут"

    monkeypatch.setattr(runner, "cmd_run", fake_run)
    monkeypatch.setattr(ci, "verifying_status", fake_status)
    sb.set_state(state)

    out = sb.capture(auto.cmd_auto, task)

    assert len(written) == max(expected_runs, 1), out
    conn = store.db()
    stops = [r["detail"] for r in store.task_steps(conn, task)
             if r["action"] == zone_lock.AUTO_STOPPED_ACTION]
    assert stops, f"записи «auto остановлен» нет: {out}"
    assert "серверной проверкой" in stops[-1], stops[-1]
    assert written[-1] in stops[-1], stops[-1]
    assert f"artel.py log {task}" in out, out
    assert f"artel.py auto {task}" in out, out
    attention = [a for a in store.open_alerts(conn, "attention")
                 if a["target"] == task]
    assert attention, "алерт attention задачи не открыт"
    assert sb.state() == state
