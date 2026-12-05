"""Строка `doctor` «цель CI:» проверки `suite-cost:<проект>` и оповещение `suite.goal`.

Группа: долгоживущий
Красен до реализации: ни `config.SUITE_COST_CI_GOAL_SEC`, ни функции `goal_line` модуля `orchestrator.doctor.suite_cost` ещё нет — первое утверждение каждого теста (`hasattr`) падает провалом проверки.

Малые тесты функции поверхности `goal_line(seconds, tail)` без базы и
один сценарий подключения строки цели к `check_suite_cost` в лёгкой
песочнице с БД (фикстура `initialized_tmp_root`): сводки пишет
`store.insert_suite_cost`, время — подмена `store.now` фикстурой
`monkeypatch` возрастающими метками одного условного дня.
"""
import json

import pytest

from orchestrator import acceptance, alerts, config, store
from orchestrator import suite_cost as core
from orchestrator.doctor import suite_cost

DAY = "2026-01-15"  # прошлый день: возраст сводки в хвосте не отрицателен
GOAL_SOURCE = "suite.goal"
COST_SOURCE = "suite.cost"
DURATION_SOURCE = "suite.duration"
TAIL = "сводка abc123, возраст 2 ч"
REASON = "нет артефакта"  # без «), » и « — »: хвост режется однозначно


def _goal_ready() -> bool:
    return (hasattr(config, "SUITE_COST_CI_GOAL_SEC")
            and hasattr(suite_cost, "goal_line"))


def test_ac1_goal_line_level_by_goal_and_rounding():
    """Уровень, статус и слово строки цели на границах 75 % и 85 % цели 600 с.

    Сценарий: цель — 600; при 449 с — `ok`/`OK`/«в норме»; 450 с —
    `warn`/`WARN`/«предупреждение»; 509 с — `WARN`; 509.6 с — `warn`,
    `WARN`, в тексте «510 с из цели 600 с», конец «предупреждение»;
    510 с — `warn`/`ALERT`/«тревога». Подменённая цель — соседний тест.

    Ловит мутацию: уровень считается от предела задания 2400 (510 с —
    «в норме», статус `ok`); строгое сравнение вместо нестрогого (450 —
    `OK`, 510 — `WARN`); `int(seconds)` вместо округления (509.6 →
    «509 с из цели»); уровень по округлённой длительности (509.6 →
    `ALERT`, «тревога»).
    """
    assert _goal_ready(), "цели SUITE_COST_CI_GOAL_SEC или goal_line ещё нет"
    assert config.SUITE_COST_CI_GOAL_SEC == 600

    status, text, level = suite_cost.goal_line(449, TAIL)
    assert (status, level) == ("ok", core.OK), text
    assert text.endswith("в норме"), text

    status, text, level = suite_cost.goal_line(450, TAIL)
    assert (status, level) == ("warn", core.WARN), text
    assert text.endswith("предупреждение"), text

    status, text, level = suite_cost.goal_line(509, TAIL)
    assert level == core.WARN, text

    status, text, level = suite_cost.goal_line(509.6, TAIL)
    assert (status, level) == ("warn", core.WARN), text
    assert "510 с из цели 600 с" in text, text
    assert text.endswith("предупреждение"), text

    status, text, level = suite_cost.goal_line(510, TAIL)
    assert (status, level) == ("warn", core.ALERT), text
    assert text.endswith("тревога"), text


def test_ac1_goal_line_reads_goal_at_call_time(monkeypatch):
    """Цель, подменённая после загрузки модуля, действует на уровень и текст строки.

    Сценарий: `config.SUITE_COST_CI_GOAL_SEC` подменён на 1000; при
    510 с — статус `ok`, уровень `OK`, в тексте «510 с из цели 1000 с» и
    «(51.0 %)», конец «в норме», «600» в тексте нет.

    Ловит мутацию: цель прочитана один раз при загрузке модуля (уровень
    `ALERT`, «из цели 600 с»); уровень от новой цели, а G и P в тексте —
    от литерала 600 (в тексте «600» и «(85.0 %)»).
    """
    assert _goal_ready(), "цели SUITE_COST_CI_GOAL_SEC или goal_line ещё нет"
    monkeypatch.setattr(config, "SUITE_COST_CI_GOAL_SEC", 1000)

    status, text, level = suite_cost.goal_line(510, TAIL)
    assert (status, level) == ("ok", core.OK), text
    assert "510 с из цели 1000 с" in text, text
    assert "(51.0 %)" in text, text
    assert text.endswith("в норме"), text
    assert "600" not in text, text


def test_ac2_goal_line_text_prefix_share_and_tail():
    """Текст строки цели: префикс «цель CI:», доля от цели, хвост дословно, округление.

    Сценарий: `goal_line(470.0, TAIL)` — текст начинается с «цель CI:»
    (не с «CI:»), содержит «470 с из цели 600 с», «78.3 %» и `TAIL`,
    кончается «предупреждение», «2400» в нём нет; `goal_line(469.6,
    TAIL)` — «470 с из цели 600 с», «78.3 %», без «469 с».

    Ловит мутацию: доля посчитана от предела задания (в тексте «19.6 %»
    вместо «78.3 %»); текст начинается с «CI:»; `tail` не вставлен в
    текст; `int(seconds)` вместо округления (469.6 → «469 с»).
    """
    assert hasattr(suite_cost, "goal_line"), "функции goal_line ещё нет"

    status, text, level = suite_cost.goal_line(470.0, TAIL)
    assert text.startswith("цель CI:"), text
    assert not text.startswith("CI:"), text
    assert "470 с из цели 600 с" in text, text
    assert "78.3 %" in text, text
    assert TAIL in text, text
    assert text.endswith("предупреждение"), text
    assert "2400" not in text, text

    status, text, level = suite_cost.goal_line(469.6, TAIL)
    assert "470 с из цели 600 с" in text, text
    assert "78.3 %" in text, text
    assert "469 с" not in text, text


@pytest.fixture
def clock(initialized_tmp_root, monkeypatch):
    """Подменённые часы `store.now`: словарь с текущей меткой под ключом `now`."""
    current = {"now": f"{DAY} 09:00:00Z"}
    monkeypatch.setattr(store, "now", lambda: current["now"])
    return current


def _at(clock: dict, hhmm: str) -> None:
    clock["now"] = f"{DAY} {hhmm}:00Z"


def _summary(conn, target: str, sha: str, job_seconds, reason: str = "") -> None:
    store.insert_suite_cost(conn, target, sha,
                            json.dumps({"job_seconds": job_seconds}), reason)


def _lines(checks: list, target: str) -> list:
    return [c for c in checks if c.name == f"suite-cost:{target}"]


def _opened(conn, target: str, source: str) -> list:
    return [row for row in alerts.open_alerts(conn)
            if row["target"] == target and row["source"] == source]


def _tail(detail: str) -> str:
    return detail[detail.index("), ") + 3:detail.rindex(" — ")]


def _goal_message(target: str) -> str:
    return (f"задание CI проекта {target} у цели длительности — строка "
            f"«цель CI:» `suite-cost:{target}` в `doctor`")


def _ci_and_goal(checks: list, target: str) -> tuple:
    mine = _lines(checks, target)
    ci = [c for c in mine if c.detail.startswith("CI:")]
    goal = [c for c in mine if c.detail.startswith("цель CI:")]
    assert len(ci) == 1 and len(goal) == 1, [(c.status, c.detail) for c in mine]
    return ci[0], goal[0]


def _equals_goal_line(ci, goal, job_seconds) -> None:
    expected = suite_cost.goal_line(float(job_seconds), _tail(ci.detail))
    assert (goal.status, goal.detail) == tuple(expected[:2]), (goal, expected)


def _no_fail(checks: list) -> None:
    assert all(c.status != "fail" for c in checks), checks


def test_ac3_goal_line_wired_to_check_and_goal_alert_after_ack(clock):
    """Сценарий подключения строки цели к `check_suite_cost` и правило оповещения `suite.goal`.

    Связка: сводка в БД → строки `check_suite_cost` → оповещения в
    таблице `alerts` с метками подменённых часов. Проекты A, B, C; шаги
    1–10 критерия: строка цели между «CI:» и «локальный прогон:» и равна
    `goal_line` на длительности сводки и хвосте строки «CI:»; оповещение
    `suite.goal` только с «тревоги», одно открытое на проект, после
    подтверждения — только по сводке, записанной строго позже самого
    позднего подтверждения `suite.goal` этого проекта; `suite.cost` —
    по прежнему правилу; без длительности и без сводок строки цели нет.

    Ловит мутацию: сравнение `recorded_at` с меткой заведения вместо
    подтверждения (шаг 4 — открыто новое оповещение); sha или
    длительность в тексте оповещения ломают дедуп (шаг 3 — второе
    открытое с другим `id`); строка цели без сводки CI (шаг 10 — строка
    «цель CI:» у C) или без длительности (шаг 9); строка цели собрана
    другим путём — «из предела» или хвост, собранный заново без причины
    (шаги 1, 2, 7 — неравенство `goal_line`); `recorded_at >= ack_ts`
    (шаг 5 — открыто после подтверждения той же меткой); сравнение с
    самым ранним подтверждением (шаг 6 — открыто после 10:50);
    подтверждения без отбора по проекту или источнику (шаг 7 — у A нет
    оповещения); правило подтверждения применено к `suite.cost` (шаг 8 —
    `suite.cost` не открыт); оповещение с уровня «предупреждение» (шаг
    1); вид `incident` или источник `suite.cost` (шаг 2); длительность,
    доля или sha в тексте оповещения (шаг 2).
    """
    assert hasattr(suite_cost, "goal_line"), "функции goal_line ещё нет"
    conn = store.db()

    # 1) 10:00 — сводка A 470, «предупреждение», оповещения нет.
    _at(clock, "10:00")
    sha1 = "1111aaaa2222bbbb3333cccc4444dddd5555eeee"
    _summary(conn, "A", sha1, 470)
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    lines = _lines(checks, "A")
    assert len(lines) == 3, [(c.status, c.detail) for c in lines]
    assert lines[0].detail.startswith(
        "CI: попытка задания 470 с из предела 2400 с (19.6 %)"), lines[0].detail
    assert lines[0].status == "ok", lines[0]
    assert lines[1].detail.startswith("цель CI:"), lines[1].detail
    assert lines[2].detail.startswith("локальный прогон:"), lines[2].detail
    assert sha1[:12] in _tail(lines[0].detail), lines[0].detail
    _equals_goal_line(lines[0], lines[1], 470)
    assert lines[1].status == "warn", lines[1]
    assert lines[1].detail.endswith("предупреждение"), lines[1].detail
    assert _opened(conn, "A", GOAL_SOURCE) == []
    assert _opened(conn, "A", COST_SOURCE) == []

    # 2) 10:10 — сводка A 520 с причиной, «тревога», одно оповещение.
    _at(clock, "10:10")
    sha2 = "2222bbbb3333cccc4444dddd5555eeee6666ffff"
    _summary(conn, "A", sha2, 520, REASON)
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    ci, goal = _ci_and_goal(checks, "A")
    assert f"отчёта junit нет: {REASON}" in _tail(ci.detail), ci.detail
    _equals_goal_line(ci, goal, 520)
    opened = _opened(conn, "A", GOAL_SOURCE)
    assert len(opened) == 1, [dict(r) for r in opened]
    first_id = opened[0]["id"]
    assert opened[0]["kind"] == "trigger", dict(opened[0])
    assert opened[0]["message"] == _goal_message("A"), opened[0]["message"]
    for part in ("520", "86.7", sha2[:12]):
        assert part not in opened[0]["message"], (part, opened[0]["message"])
    assert _opened(conn, "A", COST_SOURCE) == []

    # 3) 10:15 — сводка A 530 до подтверждения: то же оповещение.
    _at(clock, "10:15")
    _summary(conn, "A", "3333cccc4444dddd5555eeee6666ffff7777aaaa", 530)
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    ci, goal = _ci_and_goal(checks, "A")
    assert goal.detail.endswith("тревога"), goal.detail
    assert [r["id"] for r in _opened(conn, "A", GOAL_SOURCE)] == [first_id]
    assert _opened(conn, "A", COST_SOURCE) == []

    # 4) 10:20 — подтверждено; сводка 10:15 раньше подтверждения — нового нет.
    _at(clock, "10:20")
    assert alerts.ack(conn, first_id, "operator", "отложено до части 2") is None
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    ci, goal = _ci_and_goal(checks, "A")
    assert goal.detail.endswith("тревога"), goal.detail
    assert _opened(conn, "A", GOAL_SOURCE) == []
    assert _opened(conn, "A", COST_SOURCE) == []

    # 5) 10:30 — сводка A 540 позже подтверждения: новое; подтверждение
    # той же меткой 10:30 — повторная проверка нового не заводит.
    _at(clock, "10:30")
    _summary(conn, "A", "4444dddd5555eeee6666ffff7777aaaa8888bbbb", 540)
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    opened = _opened(conn, "A", GOAL_SOURCE)
    assert len(opened) == 1, [dict(r) for r in opened]
    assert alerts.ack(conn, opened[0]["id"], "operator", "отложено") is None
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    assert _opened(conn, "A", GOAL_SOURCE) == []
    assert _opened(conn, "A", COST_SOURCE) == []

    # 6) 10:40 — сводка A 550: новое; подтверждено в 10:50 — нового нет.
    _at(clock, "10:40")
    _summary(conn, "A", "5555eeee6666ffff7777aaaa8888bbbb9999cccc", 550)
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    opened = _opened(conn, "A", GOAL_SOURCE)
    assert len(opened) == 1, [dict(r) for r in opened]
    _at(clock, "10:50")
    assert alerts.ack(conn, opened[0]["id"], "operator", "отложено") is None
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    assert _opened(conn, "A", GOAL_SOURCE) == []
    assert _opened(conn, "A", COST_SOURCE) == []

    # 7) Чужой проект и чужой источник подтверждения не учитываются.
    _at(clock, "11:00")
    _summary(conn, "B", "6666ffff7777aaaa8888bbbb9999cccc0000dddd", 600)
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    opened_b = _opened(conn, "B", GOAL_SOURCE)
    assert len(opened_b) == 1, [dict(r) for r in opened_b]
    assert alerts.raise_alert(conn, "A", "trigger", DURATION_SOURCE,
                              "набор проекта A медленнее калибровки")
    _at(clock, "11:10")
    _summary(conn, "A", "7777aaaa8888bbbb9999cccc0000dddd1111eeee", 2100)
    _at(clock, "11:15")
    assert alerts.ack(conn, opened_b[0]["id"], "operator", "отложено") is None
    duration = _opened(conn, "A", DURATION_SOURCE)
    assert len(duration) == 1, [dict(r) for r in duration]
    assert alerts.ack(conn, duration[0]["id"], "operator", "отложено") is None
    _at(clock, "11:20")
    for _ in range(2):
        checks = suite_cost.check_suite_cost(conn)
        _no_fail(checks)
    opened = _opened(conn, "A", GOAL_SOURCE)
    assert len(opened) == 1, [dict(r) for r in opened]
    assert _opened(conn, "B", GOAL_SOURCE) == []
    ci, goal = _ci_and_goal(checks, "A")
    _equals_goal_line(ci, goal, 2100)
    assert ci.status == "warn", ci
    assert ci.detail.endswith("тревога"), ci.detail
    cost = _opened(conn, "A", COST_SOURCE)
    assert len(cost) == 1, [dict(r) for r in cost]

    # 8) 11:30 — подтверждены suite.cost и suite.goal A; той же сводкой
    # suite.cost открывается снова, suite.goal — нет.
    _at(clock, "11:30")
    assert alerts.ack(conn, cost[0]["id"], "operator", "отложено") is None
    assert alerts.ack(conn, opened[0]["id"], "operator", "отложено") is None
    _at(clock, "11:40")
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    assert len(_opened(conn, "A", COST_SOURCE)) == 1
    assert _opened(conn, "A", GOAL_SOURCE) == []

    # 9) 11:50 — сводка A без длительности: строки цели нет, «CI:» — пропуск.
    _at(clock, "11:50")
    _summary(conn, "A", "8888bbbb9999cccc0000dddd1111eeee2222ffff", None)
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    mine = _lines(checks, "A")
    assert not [c for c in mine if c.detail.startswith("цель CI:")], mine
    ci = [c for c in mine if c.detail.startswith("CI:")]
    assert len(ci) == 1 and ci[0].status == "skip", ci

    # 10) Проект C — только запись локального прогона, сводок CI нет.
    task_id = "TASKC0LOCAL"
    store.insert_task(conn, task_id, "Задача C", "in_dev", "task/c", "C", 10.0)
    store.journal(conn, task_id, "test", acceptance.SUITE_DURATION_ACTION,
                  json.dumps({"duration_seconds": 300}))
    checks = suite_cost.check_suite_cost(conn)
    _no_fail(checks)
    mine = _lines(checks, "C")
    assert len(mine) == 2, [(c.status, c.detail) for c in mine]
    assert not [c for c in mine if c.detail.startswith("цель CI:")], mine
    ci = [c for c in mine if c.detail.startswith("CI:")]
    assert len(ci) == 1 and ci[0].status == "skip", ci
    assert _opened(conn, "C", GOAL_SOURCE) == []
