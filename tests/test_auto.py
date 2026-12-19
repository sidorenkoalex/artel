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


@pytest.mark.parametrize("initial_state", ["spec_writing", "spec_audit"])
def test_ac2_rounds_explanation_precedes_next_role(light_transition, monkeypatch, initial_state):
    """Первое пояснение приходит до роли либо до выхода без роли.

    Группа: долгоживущий
    Красен до реализации: explain отсутствует, raise_once не доставляет пояснение.
    Связка: auto — имитация переходов и платного шага — настоящая
    raise_once — вывод и БД light_transition. До порога первая сверка
    без маркера молчит; на пороге полный текст присутствует в обоих
    каналах, повторная сверка не меняет ни один из них. Длинная метка
    первого возврата проверяет доставку ограниченного пояснения.
    Ловит мутацию: печать до проверки порога нарушает пустой контроль;
    печать после роли отсутствует при входе в роль; потерянный хвост
    либо только печать не совпадают с explain; повторная печать видна
    в отдельном захвате; добавленная пауза не даёт штатной цепочки шагов.
    """
    from contextlib import redirect_stdout
    from io import StringIO
    import signal
    from orchestrator import config, fsm, merge_ci, rounds

    assert callable(getattr(rounds, "explain", None)), "нет rounds.explain"
    assert callable(getattr(rounds, "explanation_limit", None)), "нет границы L"
    sb = light_transition
    conn = store.db()
    task = sb.TASK
    limit = rounds.explanation_limit()
    sb.set_state(initial_state)
    sb.tdir.mkdir(parents=True, exist_ok=True)
    (sb.tdir / "TZ.md").write_text("# Синтетическое ТЗ\n", encoding="utf-8")
    monkeypatch.setattr(merge_ci, "settle", lambda conn: None)
    monkeypatch.setattr(auto, "time", TimeWithSleep(lambda seconds: None))
    # Значения конфигурации задают порог; два возврата — вход AC-2.
    for _ in range(config.ROUNDS_ALERT_SPEC_AUDITS - 1):
        store.journal(conn, task, "fsm", "state -> spec_audit", "вход")
    for number, code in enumerate(["a" * (limit + 1), "scope"], 1):
        decision = ("возврат из spec_gate: # Решение Оператора на гейте SPEC\n"
                    "\n## Решения\n\n### Решение 1\n"
                    f"Текст: [spec:{code}] проверка\n"
                    "Утверждения о коде и поведении: нет\n"
                    "Чем проверяется: AC-2; временный дублёр\n"
                    "Существующие тесты: нет\n"
                    "Прежние решения: первое решение\n"
                    "Зоны: выполнимо в зонах SPEC\n")
        store.journal(conn, task, "operator", "state -> spec_writing", decision)
    for _ in range(config.ROUNDS_ALERT_ESCALATIONS - 1):
        store.journal(conn, task, "analyst", "state -> escalated", "вопрос")
    store.journal(conn, task, "analyst", "agent run finished", "rc=0, стоимость $2.0000")
    before = [dict(r) for r in store.task_steps(conn, task)]
    assert not any(r["action"] == "круги до кода: оповещение" for r in before)
    control = StringIO()
    with redirect_stdout(control):
        rounds.raise_once(conn, task)
    assert control.getvalue() == "", "пояснение напечатано до порога без прежнего маркера"

    calls = []
    role_observation = []
    output = StringIO()

    def advance(task_id, session_id=None):
        calls.append("advance")
        assert len(calls) <= 4, "лишний переход"
        state = store.get_task(conn, task_id)["state"]
        if len(calls) == 1:
            target = "spec_audit" if initial_state == "spec_writing" else "escalated"
            store.set_state(conn, task_id, target, "fsm", expected_state=state,
                            detail="синтетический переход через порог")
        elif "role" in calls:
            store.set_state(conn, task_id, "spec_gate", "fsm", expected_state=state,
                            detail="результат третьего аудита после сигнала")
        return False

    def run_role(task_id, session_id=None):
        calls.append("role")
        assert calls == ["advance", "advance", "role"]
        assert runner.step_role(store.get_task(conn, task_id)) == "spec_auditor"
        rows = [dict(r) for r in store.task_steps(conn, task_id)]
        marks = [r for r in rows if r["action"] == "круги до кода: оповещение"]
        assert len(marks) == 1, "перед ролью нет записи пояснения"
        snapshot = [r for r in rows if r["id"] < marks[0]["id"]]
        expected = rounds.explain(task_id, snapshot, max(r["id"] for r in snapshot))
        assert expected and output.getvalue().count(expected) == 1
        original = rounds.alert_text(task_id, rounds.count(snapshot, 0))
        assert marks[0]["detail"].startswith(original)
        assert marks[0]["detail"][len(original):].strip() == expected.strip()
        assert marks[0]["detail"][len(original):].count(expected) == 1
        role_observation.append((marks[0]["id"], expected))
        store.journal(conn, task_id, "spec_auditor", "agent run finished",
                      "rc=0, стоимость $7.0000")

    monkeypatch.setattr(fsm, "cmd_advance", advance)
    monkeypatch.setattr(runner, "cmd_run", run_role)
    previous_signal = signal.getsignal(signal.SIGTERM)
    try:
        with redirect_stdout(output):
            auto.cmd_auto(task)
    finally:
        signal.signal(signal.SIGTERM, previous_signal)
    rows = [dict(r) for r in store.task_steps(conn, task)]
    marks = [r for r in rows if r["action"] == "круги до кода: оповещение"]
    assert len(marks) == 1, output.getvalue()
    snapshot = [r for r in rows if r["id"] < marks[0]["id"]]
    cutoff = max(r["id"] for r in snapshot)
    expected = rounds.explain(task, snapshot, cutoff)
    assert expected and len(expected) <= limit
    assert "перечень усечён и неполон" in expected.lower()
    assert output.getvalue().count(expected) == 1
    original = rounds.alert_text(task, rounds.count(snapshot, 0))
    detail = marks[0]["detail"]
    assert detail.startswith(original)
    assert detail[len(original):].strip() == expected.strip()
    assert detail[len(original):].count(expected) == 1
    alerts_before = [dict(a) for a in store.open_alerts(conn) if a["source"] == "rounds"]
    if initial_state == "spec_writing":
        assert calls == ["advance", "advance", "role", "advance"]
        assert role_observation == [(marks[0]["id"], expected)]
        later = [r["id"] for r in rows if r["action"] == "agent run finished"
                 and r["actor"] == "spec_auditor"]
        assert len(later) == 1 and cutoff < marks[0]["id"] < later[0]
        assert sb.state() == "spec_gate"
    else:
        assert calls == ["advance"] and role_observation == []
        assert sb.state() == "escalated"
    repeat = StringIO()
    with redirect_stdout(repeat):
        rounds.raise_once(conn, task)
    assert repeat.getvalue() == ""
    assert [dict(r) for r in store.task_steps(conn, task)
            if r["action"] == "круги до кода: оповещение"] == marks
    assert [dict(a) for a in store.open_alerts(conn) if a["source"] == "rounds"] == alerts_before
