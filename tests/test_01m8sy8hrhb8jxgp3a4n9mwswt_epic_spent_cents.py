"""Потрачено по эпику округляется до центов; проверка запуска `run` видит ту же сумму.

Группа: долгоживущий
Красен до реализации: `budget.epic_spent` суммирует дробные доллары без округления — $4,10 + $3,53 + $0,37 даёт 7.999999999999999, $0,10 + $0,20 даёт 0.30000000000000004, а $0,01 + $0,70 + $9,29 = 9.999999999999998 пропускает `run` мимо исчерпанного конверта $10.

Публичная поверхность: `budget.epic_spent(conn, epic_id)`,
`budget.epic_envelope_warning(spent, envelope)`, константа
`budget.EPIC_ALERT_RATIO`; эпик заводится командой `epic new … --envelope`
через диспетчер `artel.main()`, задача эпика — `store.insert_task` и
колонки `tasks.epic_id`/`tasks.spent_usd`; шаг роли — `runner.cmd_run`.

Связка, которую держит файл: «сумма трат эпика — БД песочницы — проверка
перед стартом `run` — журнал». Основа — фикстура `light_transition`
(лёгкая песочница переходов, без настоящего git и базы пульта). Агент
(`runner.spawn_agent`), подготовка рабочего каталога (`workspace.ensure`)
и предполёт (`doctor.preflight_checks`) подменены; дошедший до предполёта
`run` останавливается меткой `ReachedPreflight`.

Раскладки трат по задачам и id задач порождаются модулем `random` при
каждом запуске; зерно печатается и входит в текст провала.

Провалидировано временным стабом (`round(…, 2)` в `epic_spent`, сравнение
в целых центах в `epic_envelope_warning`; удалён, не закоммичен): все
методы зелёные; стаб с округлением вверх плюс цент красит AC-1 и успех AC-3.
"""
import io
import os
import random
import sys
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

import pytest

from orchestrator import artel, budget, config, runner, store, workspace

pytestmark = pytest.mark.size("medium")

ULID_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
STEP_STATES = ("tests_writing", "review")
REFUSAL_WORDS = "исчерпан конверт эпика"


class ReachedPreflight(Exception):
    """`run` прошёл проверки до предполёта — дальше сценарию идти незачем."""


class Pult:
    """Сценарий над лёгкой песочницей переходов: эпики, задачи, `run`."""

    def __init__(self, seed: int):
        self.seed = seed
        self.rng = random.Random(seed)
        self.counter = 0
        self.spawn = mock.Mock(side_effect=AssertionError("агент запущен"))
        self.ensure = mock.Mock(side_effect=AssertionError("рабочий каталог готовится"))
        self.preflight = mock.Mock(side_effect=ReachedPreflight())

    def msg(self, text: str) -> str:
        return f"зерно {self.seed}: {text}"

    def new_epic(self, envelope=None) -> str:
        self.counter += 1
        title = f"Эпик центов {self.seed:x}-{self.counter}"
        argv = ["artel.py", "epic", "new", config.DEFAULT_TARGET, title,
                "--goal", "Цель сценария"]
        if envelope is not None:
            argv += ["--envelope", f"{envelope}"]
        buf = io.StringIO()
        with mock.patch.object(sys, "argv", argv), \
                redirect_stdout(buf), redirect_stderr(buf):
            artel.main()
        row = store.db().execute("SELECT id FROM epics WHERE title=?",
                                 (title,)).fetchone()
        assert row is not None, self.msg(f"эпик «{title}» не заведён:\n{buf.getvalue()}")
        return row["id"]

    def new_task(self, state: str, epic_id: str, spent: float = 0.0) -> str:
        task_id = "01" + "".join(self.rng.choices(ULID_ALPHABET, k=24))
        conn = store.db()
        store.insert_task(conn, task_id, f"Задача {task_id[-6:]}", state,
                          f"task/{task_id.lower()}-centy",
                          config.DEFAULT_TARGET, 1000.0)
        store.update_task(conn, task_id, spent_usd=spent, epic_id=epic_id)
        return task_id

    def mark_started(self, task_id: str) -> None:
        role = runner.step_role(store.get_task(store.db(), task_id)) or "developer"
        store.journal(store.db(), task_id, role, "agent run started",
                      "попытка 1/3, шаг сценария")

    def epic_with_spent(self, spents, envelope=None) -> str:
        """Эпик, по стартовавшим задачам которого потрачено `spents` (порядок случайный)."""
        epic_id = self.new_epic(envelope)
        shuffled = list(spents)
        self.rng.shuffle(shuffled)
        for spent in shuffled:
            self.mark_started(self.new_task("in_dev", epic_id, spent))
        return epic_id

    def run(self, task_id: str) -> dict:
        """`run` задачи: исход (`preflight` | `exit` | `return`), текст и
        записи журнала задачи, добавленные этим вызовом (без записей lease)."""
        before = len(store.task_steps(store.db(), task_id))
        buf = io.StringIO()
        outcome, text = "return", ""
        with mock.patch.object(runner, "spawn_agent", self.spawn), \
                mock.patch.object(workspace, "ensure", self.ensure), \
                mock.patch("orchestrator.doctor.preflight_checks", self.preflight), \
                redirect_stdout(buf), redirect_stderr(buf):
            try:
                runner.cmd_run(task_id)
            except ReachedPreflight:
                outcome = "preflight"
            except SystemExit as exc:
                outcome, text = "exit", str(exc)
        rows = [r for r in store.task_steps(store.db(), task_id)[before:]
                if r["actor"] != "lease"]
        return {"outcome": outcome, "text": f"{buf.getvalue()}\n{text}",
                "rows": rows}

    def started(self, task_id: str) -> int:
        return sum(1 for r in store.task_steps(store.db(), task_id)
                   if r["action"] == "agent run started")


@pytest.fixture
def pult(light_transition):
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    with mock.patch.dict(os.environ, {config.ARTEL_ROLE_ENV: ""}):
        yield Pult(seed)


def rows_text(rows) -> str:
    return "\n".join(f"{r['actor']} | {r['action']} | {r['detail']}" for r in rows)


def split_cents(rng, cents: int, parts: int) -> list:
    """`cents` по `parts` задачам (целые центы, в долларах)."""
    cuts = sorted(rng.randrange(cents + 1) for _ in range(parts - 1))
    bounds = [0, *cuts, cents]
    return [(bounds[i + 1] - bounds[i]) / 100 for i in range(parts)]


@pytest.mark.parametrize("spents, expected", [
    ((4.10, 3.53, 0.37), 8.0),
    ((0.10, 0.20), 0.3),
])
def test_ac1_epic_spent_exact_cents(pult, spents, expected):
    """Сумма трат задач эпика равна точному значению в центах, без хвоста ошибки представления.

    Сценарий: эпик с задачами $4,10 + $3,53 + $0,37 (дробная сумма
    7.999999999999999) и эпик с задачами $0,10 + $0,20 (дробная сумма
    0.30000000000000004 — выше точного); порядок задач случайный.
    `budget.epic_spent` сравнивается `==` с `8.0` и `0.3`.

    Ловит мутацию: округления в `epic_spent` нет — 7.999999999999999 и
    0.30000000000000004; округление вверх до цента — 0,10 + 0,20 даёт 0,31.
    """
    epic_id = pult.epic_with_spent(spents)
    got = budget.epic_spent(store.db(), epic_id)
    assert got == expected, pult.msg(f"{spents}: epic_spent = {got!r}")


def test_ac1_epic_spent_random_layout(pult):
    """Случайные N центов, разложенные по 1–7 задачам эпика, дают ровно `N / 100`.

    Сценарий: 40 эпиков; у каждого случайная сумма N центов разложена по
    случайному числу задач (1–7) целыми центами (около 14 % таких
    раскладок дают дробную сумму, отличную от `N / 100`).

    Ловит мутацию: округления нет — суммы дробных долларов вида 4,10 +
    3,53 + 0,37 расходятся с `N / 100` в последнем знаке; округление вверх
    или отбрасывание до цента сдвигает такие суммы на цент.
    """
    mismatches = []
    for _ in range(40):
        cents = pult.rng.randint(0, 200000)
        spents = split_cents(pult.rng, cents, pult.rng.randint(1, 7))
        epic_id = pult.epic_with_spent(spents)
        got = budget.epic_spent(store.db(), epic_id)
        if got != cents / 100:
            mismatches.append((spents, cents, got))
    assert not mismatches, pult.msg(f"(траты, N, epic_spent): {mismatches}")


@pytest.mark.parametrize("spents, expected", [
    ((5.00,), True),
    ((4.99,), False),
])
def test_ac1_threshold_reads_alert_ratio(pult, spents, expected):
    """При `EPIC_ALERT_RATIO = 0.5` предупреждение появляется на $5,00 из $10, на $4,99 — нет.

    Сценарий: эпик с тратами задач $5,00 (либо $4,99); на время теста
    `budget.EPIC_ALERT_RATIO` подменена на 0,5;
    `budget.epic_envelope_warning(budget.epic_spent(conn, epic_id), 10)`.

    Ловит мутацию: порог записан литералом 80 (или 0,8) вместо
    `EPIC_ALERT_RATIO` — $5,00 из $10 не даёт предупреждения.
    """
    epic_id = pult.epic_with_spent(spents)
    with mock.patch.object(budget, "EPIC_ALERT_RATIO", 0.5):
        conn = store.db()
        got = budget.epic_envelope_warning(budget.epic_spent(conn, epic_id), 10)
    assert got is expected, pult.msg(f"{spents} из $10 при 0,5: {got!r}")


def test_ac3_warning_on_rounded_epic_sum(pult):
    """Траты $4,10 + $3,53 + $0,37 по эпику — предупреждение 80 % от $10.

    Сценарий: эпик с тремя задачами $4,10, $3,53, $0,37 (порядок
    случайный); `epic_envelope_warning(epic_spent(conn, epic_id), 10)`.

    Ловит мутацию: округления суммы нет и сравнение в дробных долларах —
    7.999999999999999 < 8.0, предупреждения нет.
    """
    epic_id = pult.epic_with_spent((4.10, 3.53, 0.37))
    conn = store.db()
    assert budget.epic_envelope_warning(budget.epic_spent(conn, epic_id), 10) is True, \
        pult.msg(f"epic_spent = {budget.epic_spent(conn, epic_id)!r}")


def test_ac3_run_refused_when_rounded_sum_reaches_envelope(pult):
    """Потрачено $0,01 + $0,70 + $9,29 из $10 — `run` новой задачи эпика отказан до предполёта.

    Сценарий: эпик с конвертом $10, по его стартовавшим задачам потрачено
    $0,01, $0,70, $9,29 (дробная сумма 9.999999999999998); новая задача
    эпика в случайном агентском состоянии без «agent run started».
    `run` отказывает текстом с «исчерпан конверт эпика»; агент не запущен,
    рабочий каталог не готовился, предполёт не вызывался.

    Ловит мутацию: округление сделано в предупреждении, а сумма из
    `epic_spent` для проверки исчерпания осталась дробной — `run` уходит
    в предполёт.
    """
    epic_id = pult.epic_with_spent((0.01, 0.70, 9.29), envelope=10)
    task_id = pult.new_task(pult.rng.choice(STEP_STATES), epic_id)
    result = pult.run(task_id)
    note = pult.msg(f"исход {result['outcome']}; вывод:\n{result['text']}\n"
                    f"журнал:\n{rows_text(result['rows'])}")
    assert result["outcome"] == "exit", note
    assert REFUSAL_WORDS in result["text"], note
    pult.spawn.assert_not_called()
    pult.ensure.assert_not_called()
    pult.preflight.assert_not_called()
    assert pult.started(task_id) == 0, note


def test_ac3_run_passes_when_rounded_sum_below_envelope(pult):
    """Потрачено $4,10 + $3,52 + $2,37 = $9,99 из $10 — `run` новой задачи эпика доходит до предполёта.

    Сценарий: эпик с конвертом $10, по его стартовавшим задачам потрачено
    $4,10, $3,52, $2,37; новая задача эпика в случайном агентском
    состоянии без «agent run started», `start_after` пуст. `run` доходит
    до предполёта, в выводе нет «исчерпан конверт эпика», записи отказа о
    конверте в журнале задачи нет.

    Ловит мутацию: `epic_spent` округляет вверх до доллара или прибавляет
    цент — $9,99 становится $10 и `run` отказан по исчерпанию конверта.
    """
    epic_id = pult.epic_with_spent((4.10, 3.52, 2.37), envelope=10)
    task_id = pult.new_task(pult.rng.choice(STEP_STATES), epic_id)
    result = pult.run(task_id)
    note = pult.msg(f"исход {result['outcome']}; вывод:\n{result['text']}\n"
                    f"журнал:\n{rows_text(result['rows'])}")
    assert result["outcome"] == "preflight", note
    assert REFUSAL_WORDS not in result["text"], note
    assert not [r for r in result["rows"]
                if "конверт" in f"{r['action']} {r['detail']}".lower()], note
